# Command-line programs

Framework-independent design of Go CLIs: `main` structure, exit codes, flags, streams, signals, configuration precedence, terminal detection, output formats, version info and tests. Read it when you create, extend or review a `package main` that people or scripts run from a shell.

## Contents

- [Choosing the mechanism](#choosing-the-mechanism)
- [Structure of main](#structure-of-main)
- [Exit codes](#exit-codes)
- [Flags with the standard library](#flags-with-the-standard-library)
- [Stdout, stderr and stdin](#stdout-stderr-and-stdin)
- [Signals and graceful shutdown](#signals-and-graceful-shutdown)
- [Configuration precedence](#configuration-precedence)
- [Terminal and color detection](#terminal-and-color-detection)
- [Output formats](#output-formats)
- [Version information](#version-information)
- [Shell completion](#shell-completion)
- [Testing a CLI](#testing-a-cli)
- [Review checklist](#review-checklist)
- [Related](#related)

## Choosing the mechanism

| Situation                                                                                  | Use                                                                                 |
| ------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| One-off program run with `go run`                                                          | `scripts/new-script` scaffolds a single `package main` with the script lint profile |
| Small standalone tool with a handful of flags                                              | stdlib `flag`                                                                       |
| New application command-line parser, including subcommands and paired short and long flags | Kong, see `references/kong.md`                                                      |
| Single JSON config file                                                                    | stdlib `encoding/json`                                                              |
| Layered configuration, multiple file formats or remote sources                             | Koanf v2, see `references/koanf.md`                                                 |

- Keep the established parser and loader when extending an existing application. The Cobra and Viper references cover those projects.
- Keep `main.go` thin. Put it in `cmd/<name>/` when the module has more than one binary or also exports packages; put the logic in an importable package so tests do not need a subprocess.

## Structure of main

`main` does three things: build the root context, call `run`, turn the returned error into a message and an exit code. Everything else lives in `run`, which takes its inputs as parameters so a test can call it.

```go
// errUsage marks a failure that is already reported on stderr together with the usage text.
var errUsage = errors.New("usage error")

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	err := run(ctx, os.Args[1:], os.Stdin, os.Stdout, os.Stderr)
	stop() // os.Exit does not run deferred calls

	switch {
	case err == nil, errors.Is(err, flag.ErrHelp):
	case errors.Is(err, errUsage):
		os.Exit(2)
	default:
		fmt.Fprintln(os.Stderr, "myapp:", err)
		os.Exit(1)
	}
}

func run(ctx context.Context, args []string, stdin io.Reader, stdout, stderr io.Writer) error {
	fs := flag.NewFlagSet("myapp", flag.ContinueOnError)
	fs.SetOutput(stderr)
	asJSON := fs.Bool("json", false, "write JSON to stdout")
	if err := fs.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return err
		}
		return errUsage // Parse already printed the message and the usage text
	}
	if fs.NArg() != 1 {
		fmt.Fprintln(stderr, "myapp: need exactly one FILE argument")
		fs.Usage()
		return errUsage
	}
	return process(ctx, fs.Arg(0), stdin, stdout, *asJSON)
}
```

- `os.Exit` and `log.Fatal` appear in `main` only. Anywhere else they skip deferred cleanup and make the code untestable; return an error instead.
- `run` never touches `os.Args`, `os.Stdin`, `os.Stdout`, `os.Stderr` or the global `flag.CommandLine`. If it reads the environment and tests need `t.Parallel`, also pass `getenv func(string) string`.
- Print each error once, in `main`, prefixed with the program name. Inner layers return errors and do not log them as well.
- Do not `panic` for user errors. A stack trace is a bug report, not a diagnostic.

## Exit codes

| Code  | Meaning                                                                                                             |
| ----- | ------------------------------------------------------------------------------------------------------------------- |
| 0     | Success, including `-h`/`--help` and `--version`                                                                    |
| 1     | Runtime failure                                                                                                     |
| 2     | Usage error: bad flag, missing or extra argument                                                                    |
| 128+N | Stopped by signal N (130 for SIGINT, 143 for SIGTERM); use it when callers must tell an interruption from a failure |

- Add more codes only when a caller branches on them (for example a `diff`-style 1 for "differences found"), and document each in the help text. Carry the code on an error type and extract it in `main` with `errors.As`:

```go
type exitError struct {
	code int
	err  error
}

func (e *exitError) Error() string { return e.err.Error() }
func (e *exitError) Unwrap() error { return e.err }
```

- Do not return 126 or 127 yourself; the shell uses them for "cannot execute" and "command not found".
- A partial failure (some items failed) is a failure: finish the work, then exit non-zero.

## Flags with the standard library

- Use `flag.NewFlagSet(name, flag.ContinueOnError)` and `fs.SetOutput(stderr)`. The package-level functions use `flag.ExitOnError` and global state.
- `-h` and `-help` make `Parse` print the usage text and return `flag.ErrHelp`. That is success, not an error.
- With `ContinueOnError`, `Parse` writes the error and the usage text to the FlagSet output itself. Do not print the returned error a second time.
- Parsing stops at the first non-flag argument, so `myapp FILE -v` leaves `-v` in `fs.Args()`. Document the order `myapp [flags] FILE`, or use Kong for an application that needs interspersed flags.
- `-name` and `--name` are the same flag. There is no short/long pairing and no `-abc` grouping; for an alias, register a second name on the same variable.
- A boolean flag takes its value only as `-v=false`. In `-v false`, `false` is a positional argument.
- Parse into typed values at the flag boundary: `fs.Duration`, `fs.TextVar` for any `encoding.TextUnmarshaler` (`netip.Addr`, `slog.Level`), `fs.Func` for custom validation or repeatable flags, `fs.BoolFunc` for value-less flags with a side effect.
- `fs.Visit` walks only the flags the user set; `fs.VisitAll` walks every flag. Use `Visit` to tell "set to the default value" from "not given".
- Replace `fs.Usage` when the default text is not enough. Show the synopsis and one example first, then call `fs.PrintDefaults()`.
- Subcommands: `switch args[0]`, one `FlagSet` per subcommand named `"myapp sub"`, global flags parsed by a first `FlagSet` before the switch. An unknown subcommand is a usage error.
- Never accept a secret as a flag value. It shows in `ps` output and shell history. Read it from an env var, a file named by a flag, or stdin.

## Stdout, stderr and stdin

- Stdout carries the result only: the data a pipe or `$(...)` should receive. Stderr carries everything else: errors, warnings, logs, progress, prompts.
- Point `slog` or `log` at stderr. A log line on stdout corrupts the stream for the next program.
- On success print nothing beyond the result. Put chatter behind `-v`/`--verbose` and offer `-q`/`--quiet` for scripts.
- Wrap stdout in `bufio.NewWriter` when writing many lines, and return the `Flush` error. A discarded write error turns a full disk or a closed pipe into silent truncation.
- A write to a closed stdout or stderr pipe (`myapp | head`) ends the process with SIGPIPE by default. That is the wanted behavior; do not catch SIGPIPE to "fix" it.
- Accept `-` as a file argument meaning stdin or stdout when the tool reads or writes one file.
- Read stdin only when asked to (`-`, or no file arguments for a filter). Never block on a terminal waiting for input the user did not know about.
- Prompt only when stdin is a terminal, and provide a flag (`--yes`, `--force`) that answers the prompt for scripts. If stdin is not a terminal and the flag is absent, fail with a message that names the flag.

## Signals and graceful shutdown

- Create the root context once in `main` with `signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)` and pass it down. Every blocking call takes that `ctx`.
- Call `stop()` as soon as `ctx.Done()` fires. It restores the default signal behavior, so a second Ctrl-C ends a shutdown that hangs.
- Give cleanup its own deadline on a context that is not already canceled: `context.WithTimeout(context.WithoutCancel(ctx), 10*time.Second)`.
- After an interruption exit non-zero. Do not print `context canceled` as if it were a failure; test with `errors.Is(err, context.Canceled)` and exit quietly.
- A short-lived tool with no cleanup needs no signal handling. The default action already ends it.

```go
func serve(ctx context.Context, stop context.CancelFunc, srv *http.Server) error {
	errc := make(chan error, 1)
	go func() { errc <- srv.ListenAndServe() }()

	select {
	case err := <-errc:
		return fmt.Errorf("listen on %s: %v", srv.Addr, err)
	case <-ctx.Done():
		stop()
	}

	shutdownCtx, cancel := context.WithTimeout(context.WithoutCancel(ctx), 10*time.Second)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil {
		return fmt.Errorf("shut down: %v", err)
	}
	return nil
}
```

- `ListenAndServe` returns `http.ErrServerClosed` after `Shutdown`; compare with `errors.Is`, never `!=`.
- Wait for `Shutdown` to return before `main` exits. Calling it in a goroutine that nothing waits for cuts in-flight requests.

## Configuration precedence

Highest wins: flags, then environment variables, then the config file, then built-in defaults. Resolve once at startup into a typed struct and pass that struct (or its fields) down. Do not read the environment from deep inside the program.

Stdlib pattern: parse the flags first to learn `--config`, load file and env into the struct, then lay only the explicitly set flags on top.

```go
type config struct {
	Addr    string        `json:"addr"`
	Timeout time.Duration `json:"timeout"`
}

func loadConfig(fs *flag.FlagSet, args []string, getenv func(string) string) (config, error) {
	cfg := config{Addr: ":8080", Timeout: 30 * time.Second} // defaults

	path := fs.String("config", "", "config file (JSON)")
	addr := fs.String("addr", cfg.Addr, "listen address (env MYAPP_ADDR)")
	timeout := fs.Duration("timeout", cfg.Timeout, "request timeout (env MYAPP_TIMEOUT)")
	if err := fs.Parse(args); err != nil {
		return cfg, err
	}

	if err := readFile(&cfg, *path); err != nil { // file over defaults
		return cfg, err
	}
	if v := getenv("MYAPP_ADDR"); v != "" { // env over file
		cfg.Addr = v
	}
	if v := getenv("MYAPP_TIMEOUT"); v != "" {
		d, err := time.ParseDuration(v)
		if err != nil {
			return cfg, fmt.Errorf("MYAPP_TIMEOUT: %v", err)
		}
		cfg.Timeout = d
	}
	fs.Visit(func(f *flag.Flag) { // flags over env, only those the user set
		switch f.Name {
		case "addr":
			cfg.Addr = *addr
		case "timeout":
			cfg.Timeout = *timeout
		}
	})
	return cfg, validate(cfg)
}
```

- A missing config file at the default location is not an error. A missing file that the user named with `--config` is.
- Default location: `filepath.Join(dir, "myapp", "config.json")` with `dir` from `os.UserConfigDir()`. Do not write dotfiles into `$HOME`.
- Prefix every env var with the program name (`MYAPP_ADDR`). A bare `PORT` or `DEBUG` collides with other tools.
- Name the env var in the flag's help text so `--help` documents both layers.
- Reject unknown keys in the config file (`json.Decoder.DisallowUnknownFields`) so a typo fails instead of being ignored.
- Validate the merged struct once, after all layers. Report which source gave a bad value when you can.
- Secrets come from env vars or files with restricted permissions, never from flags, and are never echoed by `--verbose` or a `config show` command.
- This pattern costs a few lines per setting. Use Koanf v2 when settings come from multiple sources or file formats.

## Terminal and color detection

```go
// isCharDevice reports whether f is a character device. It is true for terminals and also for /dev/null.
func isCharDevice(f *os.File) bool {
	fi, err := f.Stat()
	return err == nil && fi.Mode()&os.ModeCharDevice != 0
}
```

- The stdlib check is enough to decide on color and progress output. When the answer must be exact (password prompts, raw mode), use `term.IsTerminal(int(f.Fd()))` from `golang.org/x/term`.
- Check the stream you write to. Stdout can be a pipe while stderr is still a terminal.
- Color is on only if all hold: the stream is a terminal, `NO_COLOR` is unset or empty, `TERM` is not `dumb`. A `--color=auto|always|never` flag overrides the detection when users need it.
- Emit plain ANSI escapes from a small helper. Add a color library only when the project already has one.
- Spinners, progress bars and cursor movement go to stderr and only when stderr is a terminal. In a log file they become noise.
- Never make color or layout the only carrier of information. The piped form must hold the same facts.
- Ask the terminal for its width (`term.GetSize`) only for human output, and fall back to 80 columns when it fails.

## Output formats

- Human-readable text is the default. Offer `--json` when scripts consume the output; move to `--output text|json|...` only when there is a third format.
- Align columns with `text/tabwriter`, and call `Flush`. No table library is needed.
- Treat the JSON shape as API: stable field names set with struct tags, additions only, no fields that appear or vanish with terminal state.
- For a stream of records write one JSON object per line (`json.Encoder.Encode` per record) so consumers can process it incrementally. For a single result write one document.
- A nil slice encodes as `null`. Initialise it (`items := []item{}`) when consumers expect `[]`.
- With `--json`, stdout holds JSON and nothing else. Errors and warnings still go to stderr as text and the exit code still reports failure.
- Human output must not change shape when piped (apart from color). Scripts that parse the text form should not break because of a TTY check.

## Version information

Default: read what the toolchain already stamps into the binary. `go build` records the VCS revision, and the main module version is derived from the VCS tag (with `+dirty` for a modified tree); `go install pkg@v1.2.3` records the module version.

```go
// version is set by -ldflags "-X main.version=v1.2.3" when the build has no VCS information.
var version string

func buildVersion() string {
	if version != "" {
		return version
	}
	if info, ok := debug.ReadBuildInfo(); ok && info.Main.Version != "" {
		return info.Main.Version
	}
	return "(devel)"
}
```

- `info.Settings` holds `vcs.revision`, `vcs.time` and `vcs.modified`; `info.GoVersion` holds the toolchain version. Print them in a verbose version output.
- Use the `-ldflags "-X ..."` override when the build runs outside a VCS checkout or with `-buildvcs=false` (source tarballs, some container builds).
- `-X` sets only package-level `string` variables, addressed by full import path. A variable in `package main` is always `main.name`, whatever the directory. A wrong path fails silently and the variable keeps its zero value.
- Do not hard-code a version constant that someone must remember to bump.
- `--version` prints to stdout and exits 0. Print `myapp v1.2.3` on the first line so scripts can parse it.

## Shell completion

- Stdlib `flag` has no completion support. For a small tool, skip it.
- For a Kong application, select a completion integration that supports the target shells and test the installed script. Existing Cobra applications can generate completion scripts from their command tree.
- Whatever the mechanism, completion code must be fast and must not have side effects. It runs on every Tab press.

## Testing a CLI

- Test `run` in-process with table-driven cases: args, stdin and env in; stdout, stderr and the error out. No subprocess is needed for most behavior.

```go
func TestRun(t *testing.T) {
	tests := []struct {
		name    string
		args    []string
		stdin   string
		want    string
		wantErr error
	}{
		{name: "json", args: []string{"-json", "-"}, stdin: "a\n", want: `{"lines":1}` + "\n"},
		{name: "no file", args: nil, wantErr: errUsage},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var stdout, stderr bytes.Buffer
			err := run(t.Context(), tt.args, strings.NewReader(tt.stdin), &stdout, &stderr)
			if !errors.Is(err, tt.wantErr) {
				t.Fatalf("run() error = %v, want %v (stderr: %s)", err, tt.wantErr, &stderr)
			}
			if got := stdout.String(); got != tt.want {
				t.Errorf("stdout = %q, want %q", got, tt.want)
			}
		})
	}
}
```

- Tests of `package main` live in the same package, since `main` cannot be imported. Keep that file small and put the logic in a package that a black-box `_test` package can cover.
- Assert on stdout and stderr separately. A test that merges them cannot catch a log line that leaks into stdout.
- `t.Setenv` and `t.Chdir` forbid `t.Parallel` in that test and its parents. Inject `getenv` and use `t.TempDir()` paths when the tests must run in parallel.
- Large or structured output: compare with golden files under `testdata/`, rewritten by a `-update` test flag (`var update = flag.Bool("update", false, "rewrite golden files")`). Review the diff of regenerated files like code.
- Cancellation: pass a context you cancel and assert that `run` returns promptly with the expected error.
- Exit codes and real signal handling need the built binary. Build it once in `TestMain` into a temp dir (`go build -o`), run it with `exec.CommandContext`, and check `cmd.ProcessState.ExitCode()`. Keep these tests few.

## Review checklist

- [ ] `os.Exit` and `log.Fatal` only in `main`; everything else returns errors.
- [ ] Exit code is 0 on success and help, 2 on usage errors, non-zero on every failure including partial ones.
- [ ] Results on stdout; errors, logs, progress and prompts on stderr.
- [ ] Each error printed once, with the program name, with enough context to act on.
- [ ] Root context from `signal.NotifyContext`; cleanup bounded by a timeout; second Ctrl-C not swallowed.
- [ ] Precedence is flag over env over file over default, and an unset flag does not mask an env var with its default.
- [ ] No secrets in flags, help output, logs or verbose dumps.
- [ ] Color and progress only on a terminal; `NO_COLOR` respected.
- [ ] Machine-readable output available where scripts need it, and stable.
- [ ] No prompt without a terminal; a flag exists to bypass every prompt.
- [ ] `--help` lists every flag with its default and env var, and shows one example.
- [ ] `run` is covered by table-driven tests that check stdout, stderr and the error.

## Related

- `references/kong.md` for new application command trees and dispatch.
- `references/koanf.md` for new layered configuration loaders.
- `references/cobra.md` for existing Cobra command trees, pflag and generated completions.
- `references/viper.md` for existing Viper configuration loaders.
- `references/project-layout.md` for `cmd/` and `internal/` placement.
- `references/context.md` for cancellation and deadlines.
- `references/observability.md` for `slog` setup.
- `references/testing.md` for table-driven tests and golden files.
