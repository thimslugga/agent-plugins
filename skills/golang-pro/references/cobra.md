# spf13/cobra

Use Cobra when the project already uses it or the user requests it. Prefer Kong for new Go application command trees. This file holds the library specifics: command tree layout, `RunE`, argument validators, flags, hooks, completions, doc generators and tests. Generic CLI rules (exit codes, streams, signals, config precedence) are in `references/cli.md` and apply unchanged.

## Contents

- [Command tree layout](#command-tree-layout)
- [RunE and error output](#rune-and-error-output)
- [Hooks and their order](#hooks-and-their-order)
- [Argument validators](#argument-validators)
- [Flags](#flags)
- [Flag groups and constraints](#flag-groups-and-constraints)
- [Completions](#completions)
- [Help, version and doc generators](#help-version-and-doc-generators)
- [Testing commands](#testing-commands)
- [Pitfalls](#pitfalls)
- [Related](#related)
- [Sources](#sources)

## Command tree layout

- Build the tree with constructor functions, one file per command: `newRootCmd()`, `newServeCmd()`. Each call returns a fresh `*cobra.Command` with its own flags, which is what tests need.
- Many existing projects use package-level `var xxxCmd` plus `init()` registration (the `cobra-cli` scaffold). When editing such a project, match it; do not mix both styles in one tree.
- Flag values belong to the constructor (a local options struct captured by `RunE`), not to package-level variables.
- `main` stays as described in `references/cli.md`: build the context, execute, map the error to an exit code.

```go
func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	err := newRootCmd().ExecuteContext(ctx)
	stop()
	if err != nil {
		fmt.Fprintln(os.Stderr, "myapp:", err)
		os.Exit(1)
	}
}

func newRootCmd() *cobra.Command {
	root := &cobra.Command{
		Use:           "myapp",
		Short:         "One-line summary",
		Version:       buildVersion(),
		SilenceUsage:  true,
		SilenceErrors: true,
	}
	root.AddCommand(newServeCmd())
	return root
}

type serveOptions struct {
	addr string
}

func newServeCmd() *cobra.Command {
	var opts serveOptions
	cmd := &cobra.Command{
		Use:   "serve",
		Short: "Start the server",
		Args:  cobra.NoArgs,
		RunE: func(cmd *cobra.Command, _ []string) error {
			return serve(cmd.Context(), cmd.OutOrStdout(), opts)
		},
	}
	cmd.Flags().StringVar(&opts.addr, "addr", ":8080", "listen address")
	return cmd
}
```

- `Use` starts with the command name followed by the argument synopsis: `"get <resource> [name]"`. The first word is what users type.
- A command with no `Run`/`RunE` is a pure group: invoking it prints help.
- Help sections: set `GroupID` on subcommands and declare each group on the parent with `AddGroup(&cobra.Group{ID: "core", Title: "Core Commands:"})`. A `GroupID` with no matching group panics at `Execute`.
- `Hidden: true` keeps a command runnable but out of help. `Deprecated: "use X instead"` prints a warning on use. `Aliases` adds alternative names.
- `Annotations map[string]string` carries your own metadata (for example `"requires-auth": "true"`) for a root hook to read from the executing command.

## RunE and error output

- Use `RunE`, never `Run`. `Run` cannot report failure without `os.Exit` or `panic`, and both skip deferred cleanup. The same holds for every hook: use the `*E` form.
- Never call `os.Exit` inside a command. Return the error; `main` decides the exit code.
- Set `SilenceUsage: true` and `SilenceErrors: true` on the root. They apply to the whole tree. Without the first, every runtime error is followed by the full usage text; without the second, cobra prints `Error: ...` itself and `main` prints it again.
- `cobra.CheckErr(err)` prints to `os.Stderr` and calls `os.Exit(1)`. It cannot choose another exit code and belongs in `main` at most.
- To exit 2 on usage errors, tag them: `root.SetFlagErrorFunc(func(_ *cobra.Command, err error) error { return fmt.Errorf("%w: %v", errUsage, err) })`, then test `errors.Is(err, errUsage)` in `main`. That covers flag parse errors only; errors from `Args` validators and unknown subcommands arrive untagged.
- Write through the command: `cmd.OutOrStdout()`, `cmd.ErrOrStderr()`, `cmd.InOrStdin()`. Direct use of `os.Stdout` cannot be captured by `SetOut` in tests.
- `cmd.Print`, `cmd.Println` and `cmd.Printf` write to stderr unless `SetOut` was called. For results use `fmt.Fprintln(cmd.OutOrStdout(), ...)`.
- `cmd.Context()` returns the context given to `ExecuteContext` (or `context.Background()` after plain `Execute`). Pass it on as the first argument; do not store it.

## Hooks and their order

For the command being executed, cobra runs, in this order:

| Step                                    | Scope                                                      | Use for                                              |
| --------------------------------------- | ---------------------------------------------------------- | ---------------------------------------------------- |
| Flag parsing, then `Args` validation    | this command                                               |                                                      |
| `PersistentPreRunE`                     | nearest one found walking from this command up to the root | config load, logger setup, auth                      |
| `PreRunE`                               | this command                                               | checks that need parsed flags from this command only |
| Required-flag and flag-group validation | this command                                               |                                                      |
| `RunE`                                  | this command                                               | the work                                             |
| `PostRunE`                              | this command                                               | follow-up after success                              |
| `PersistentPostRunE`                    | nearest one, same lookup                                   | follow-up after success                              |

- The first error stops the chain. Post hooks do not run when `RunE` fails, so they are not a place for cleanup. Use `defer` inside `RunE`. (`cobra.OnFinalize` registers process-wide functions that also run after a failed `RunE`, but it is global state.)
- Required flags are validated after `PersistentPreRunE` and `PreRunE`. A hook cannot assume they are set.
- A child's `PersistentPreRunE` replaces the parent's; cobra does not chain them. Either call the parent hook from the child, or set the package variable `cobra.EnableTraverseRunHooks = true` (cobra 1.8+) so all persistent hooks run, root first for pre-run and command first for post-run.

```go
func newAdminCmd(root *cobra.Command) *cobra.Command {
	return &cobra.Command{
		Use: "admin",
		PersistentPreRunE: func(cmd *cobra.Command, args []string) error {
			if root.PersistentPreRunE != nil {
				if err := root.PersistentPreRunE(cmd, args); err != nil {
					return err
				}
			}
			return requireAdmin(cmd.Context())
		},
	}
}
```

- Inside a persistent hook, `cmd` is the command being executed, not the command that defines the hook.
- The root's `PersistentPreRunE` also runs for the generated `completion` command and for every hidden `__complete` request (each Tab press). Keep it fast and free of prompts and network calls, or skip it when `cmd.Name()` is `cobra.ShellCompRequestCmd`.

## Argument validators

Declare `Args` on every command. With `Args` unset, a leaf command accepts any number of positional arguments in silence, so `myapp serve extra typo` runs.

| Validator                                        | Accepts                                           |
| ------------------------------------------------ | ------------------------------------------------- |
| `cobra.NoArgs`                                   | none                                              |
| `cobra.ExactArgs(n)`                             | exactly n                                         |
| `cobra.MinimumNArgs(n)`, `cobra.MaximumNArgs(n)` | at least / at most n                              |
| `cobra.RangeArgs(min, max)`                      | between min and max                               |
| `cobra.OnlyValidArgs`                            | only values listed in `ValidArgs`                 |
| `cobra.ArbitraryArgs`                            | anything; say it explicitly when that is intended |
| `cobra.MatchAll(v1, v2, ...)`                    | all given validators pass                         |

- `cobra.ExactValidArgs(n)` is deprecated. Write `cobra.MatchAll(cobra.ExactArgs(n), cobra.OnlyValidArgs)`.
- A custom validator is any `func(cmd *cobra.Command, args []string) error`. Compose it with the count validators: `Args: cobra.MatchAll(cobra.ExactArgs(1), validPort)`.
- Do not check `len(args)` inside `RunE`. Validators run before the hooks and give uniform messages (`accepts 1 arg(s), received 2`).
- `ValidArgs` feeds both `OnlyValidArgs` and static completion.

## Flags

Cobra parses flags with `github.com/spf13/pflag` (GNU style: `--long`, `-s`, `-abc` grouping, flags interspersed with arguments).

| Set                     | Visible to                       | Typical use                                     |
| ----------------------- | -------------------------------- | ----------------------------------------------- |
| `cmd.Flags()`           | this command only                | `--addr` on `serve`                             |
| `cmd.PersistentFlags()` | this command and all descendants | `--config`, `--verbose`, `--output` on the root |

- Default to local flags. Make a flag persistent only when every descendant honors it.
- Bind to a variable with the `Var` forms (`StringVar`, `IntVar`, `DurationVar`); add the `P` suffix for a one-letter shorthand (`StringVarP(&o.out, "output", "o", "text", "...")`). Looking values up later with `cmd.Flags().GetString("name")` moves typos from compile time to run time.
- `cmd.Flags().Changed("port")` tells "user passed it" from "default value". Use it for precedence logic and for optional values where zero is meaningful.

| Need                              | pflag type                                     | Behavior                            |
| --------------------------------- | ---------------------------------------------- | ----------------------------------- |
| List, values never contain commas | `StringSlice`                                  | `--tag a,b --tag c` gives `[a b c]` |
| List, values may contain commas   | `StringArray`                                  | `--tag a,b --tag c` gives `[a,b c]` |
| Key/value pairs                   | `StringToString`                               | `--label k=v --label k2=v2`         |
| Verbosity level                   | `CountVarP(&v, "verbose", "v", ...)`           | `-vvv` gives 3                      |
| Enum or other validated type      | `Var(value, name, usage)` with a `pflag.Value` | error at parse time                 |

- A `pflag.Value` implements `String() string`, `Set(string) error` and `Type() string`. `Set` returning an error rejects the value during parsing, before any hook runs. `Type` is the placeholder shown in help.
- Boolean flags take a value only as `--flag=false`. In `--flag false`, `false` is a positional argument.
- Flags defined with stdlib `flag` (by a dependency, for example) are added with `cmd.Flags().AddGoFlagSet(flag.CommandLine)`.
- Retire a flag with `cmd.Flags().MarkDeprecated("old", "use --new")`; hide one with `MarkHidden`. Both return an error when the name is unknown.
- `MarkFlagRequired`, `MarkFlagFilename`, `MarkFlagDirname`, `RegisterFlagCompletionFunc` and `viper.BindPFlag` return an error that is non-nil only for a wrong flag name, which is a programming mistake. Do not drop it: `if err := cmd.MarkFlagRequired("output"); err != nil { panic(err) }` in the constructor.
- Prefer a sensible default over a required flag. A value that is always required is usually better as a positional argument.

## Flag groups and constraints

| Call                                                   | Rule         |
| ------------------------------------------------------ | ------------ |
| `cmd.MarkFlagRequired("output")`                       | must be set  |
| `cmd.MarkFlagsRequiredTogether("tls-cert", "tls-key")` | all or none  |
| `cmd.MarkFlagsMutuallyExclusive("json", "yaml")`       | at most one  |
| `cmd.MarkFlagsOneRequired("file", "stdin")`            | at least one |

- Combine `MarkFlagsOneRequired` and `MarkFlagsMutuallyExclusive` on the same names for "exactly one".
- The group calls panic when a named flag does not exist on the command, so define the flags first.
- A flag counts as set only when given on the command line. A value that arrives through an env var or config file does not satisfy `MarkFlagRequired`. When a setting has other sources, validate the resolved value in `PreRunE` or `RunE` instead.

## Completions

Cobra completes subcommand and flag names without extra code and adds a `completion` command that prints the script for bash, zsh, fish or PowerShell (`myapp completion zsh`). You supply values for arguments and flags.

| Mechanism                                         | For                                    |
| ------------------------------------------------- | -------------------------------------- |
| `ValidArgs: []string{"pod", "service"}`           | fixed set of positional values         |
| `ValidArgsFunction`                               | positional values computed at Tab time |
| `cmd.RegisterFlagCompletionFunc("namespace", fn)` | values of one flag                     |
| `cmd.MarkFlagFilename("config", "yaml", "yml")`   | file names with those extensions       |
| `cmd.MarkFlagDirname("dir")`                      | directories only                       |

```go
ValidArgsFunction: func(cmd *cobra.Command, args []string, toComplete string) ([]string, cobra.ShellCompDirective) {
	if len(args) > 0 {
		return nil, cobra.ShellCompDirectiveNoFileComp
	}
	names, err := listNames(cmd.Context(), toComplete)
	if err != nil {
		return nil, cobra.ShellCompDirectiveError
	}
	return names, cobra.ShellCompDirectiveNoFileComp
},
```

| Directive                         | Effect                                                                                |
| --------------------------------- | ------------------------------------------------------------------------------------- |
| `ShellCompDirectiveDefault`       | shell falls back to file completion when nothing matches                              |
| `ShellCompDirectiveNoFileComp`    | no file fallback; use whenever your list is the complete answer                       |
| `ShellCompDirectiveNoSpace`       | no space after the inserted word (for `key=` prefixes)                                |
| `ShellCompDirectiveFilterFileExt` | the returned strings are file extensions to filter by                                 |
| `ShellCompDirectiveFilterDirs`    | complete directories only; an optional returned string names the directory to look in |
| `ShellCompDirectiveKeepOrder`     | keep the returned order instead of sorting                                            |
| `ShellCompDirectiveError`         | an error occurred; show nothing                                                       |

- Directives are bit flags; combine with `|`.
- Add a description after a tab: `"json\tJSON output"`. Shells that support descriptions show it.
- Filter by `toComplete` where the source is large; return `nil` once all positionals are filled.
- Completion functions run inside a normal execution of the binary, hooks included. They must be fast, must not prompt and must not write to stdout.
- `root.CompletionOptions.DisableDefaultCmd = true` removes the generated `completion` command; `HiddenDefaultCmd = true` keeps it out of help. To emit a script yourself use `GenBashCompletionV2`, `GenZshCompletion`, `GenFishCompletion` or `GenPowerShellCompletionWithDesc` on the root.

## Help, version and doc generators

- Setting `Version` on the root adds `--version`. Adjust the line with `SetVersionTemplate`.
- Help text comes from `Short` (one line, shown in the parent's list), `Long` (shown on `--help`) and `Example`. Fill `Example` with real invocations.
- Customise with `SetUsageTemplate`, `SetHelpTemplate`, `SetUsageFunc` or `SetHelpFunc` on the root. Prefer editing a copy of `cmd.UsageTemplate()` to writing a template from nothing; the default handles groups, aliases and inherited flags.
- `github.com/spf13/cobra/doc` renders the whole tree, one file per command:

| Function                                                                     | Output           |
| ---------------------------------------------------------------------------- | ---------------- |
| `doc.GenMarkdownTree(root, dir)`                                             | Markdown         |
| `doc.GenManTree(root, &doc.GenManHeader{Title: "MYAPP", Section: "1"}, dir)` | man pages        |
| `doc.GenReSTTree(root, dir)`                                                 | reStructuredText |
| `doc.GenYamlTree(root, dir)`                                                 | YAML             |

- `GenMarkdown`, `GenMan`, `GenReST` and `GenYaml` write a single command to an `io.Writer`.
- Set `root.DisableAutoGenTag = true` before generating files that are committed. Otherwise each file ends with a dated footer and every run produces a diff.
- Run generation from a hidden subcommand or a small `go run` program wired to `go generate`, not at normal startup. The `doc` package pulls in extra dependencies; keeping it in a separate `package main` keeps them out of the shipped binary.
- `cobra-cli` (`init`, `add <name>`) scaffolds the package-variable style. Writing the constructor by hand is the default here.

## Testing commands

- Build a fresh tree per test case with `newRootCmd()`. A command instance keeps parsed flag values and `Changed` state between `Execute` calls, so a reused tree leaks one case into the next.
- Always call `SetArgs` with a non-nil slice; pass `[]string{}` for "no arguments". With nil args cobra reads `os.Args[1:]`, which holds the `go test` flags.
- Capture output with `SetOut` and `SetErr` on the root, and feed input with `SetIn`.

```go
func TestServe(t *testing.T) {
	tests := []struct {
		name    string
		args    []string
		want    string
		wantErr string
	}{
		{name: "default addr", args: []string{"serve", "--dry-run"}, want: "listening on :8080\n"},
		{name: "extra arg", args: []string{"serve", "x"}, wantErr: `unknown command "x"`},
		{name: "bad flag", args: []string{"serve", "--nope"}, wantErr: "unknown flag: --nope"},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			var stdout, stderr bytes.Buffer
			root := newRootCmd()
			root.SetOut(&stdout)
			root.SetErr(&stderr)
			root.SetArgs(tt.args)

			err := root.ExecuteContext(t.Context())
			switch {
			case tt.wantErr == "" && err != nil:
				t.Fatalf("Execute() error = %v (stderr: %s)", err, &stderr)
			case tt.wantErr != "" && (err == nil || !strings.Contains(err.Error(), tt.wantErr)):
				t.Fatalf("Execute() error = %v, want substring %q", err, tt.wantErr)
			}
			if got := stdout.String(); got != tt.want {
				t.Errorf("stdout = %q, want %q", got, tt.want)
			}
		})
	}
}
```

- Prefer `errors.Is`/`errors.As` on your own error values. Match message substrings only for cobra's built-in errors, which have no exported sentinels.
- Completion: execute `[]string{cobra.ShellCompRequestCmd, "get", ""}` (the last element is the word being completed). Stdout holds one candidate per line, then a final `:N` line with the directive as an integer (`:4` is `NoFileComp`).
- Inject dependencies (clients, clock, filesystem) through the constructor: `newRootCmd(deps)`. Do not reach for package-level state from `RunE`.
- Large help or table output: golden files, as in `references/cli.md`.
- Keep `RunE` a thin adapter that reads flags and calls a plain function. Test that function directly and keep the command tests for wiring: flags, args, exit paths.

## Pitfalls

| Mistake                                                     | Effect                                    | Fix                                                |
| ----------------------------------------------------------- | ----------------------------------------- | -------------------------------------------------- |
| `Run` instead of `RunE`                                     | failure needs `os.Exit` or `panic`        | `RunE`, return the error                           |
| `SilenceUsage` unset                                        | full usage text after every runtime error | set it on the root                                 |
| `SilenceErrors` unset while `main` prints the error         | message printed twice                     | set it on the root and print in `main`             |
| `Args` unset                                                | stray arguments accepted in silence       | declare `Args` on every command                    |
| Child defines `PersistentPreRunE`                           | root hook no longer runs for that subtree | call the parent, or `cobra.EnableTraverseRunHooks` |
| Cleanup in `PostRunE`/`PersistentPostRunE`                  | skipped when `RunE` fails                 | `defer` in `RunE`                                  |
| `cmd.Println` for results                                   | goes to stderr                            | `fmt.Fprintln(cmd.OutOrStdout(), ...)`             |
| `os.Stdout` in a command                                    | tests cannot capture it                   | `cmd.OutOrStdout()`                                |
| `StringSlice` for values with commas                        | values split                              | `StringArray`                                      |
| `MarkFlagRequired` on a setting that env or file can supply | users must repeat it as a flag            | validate the resolved value                        |
| Reusing one command tree across tests                       | flag state leaks between cases            | constructor per case                               |
| Slow or interactive root hook                               | every Tab press pays for it               | skip for `cobra.ShellCompRequestCmd`               |
| Ignored error from `MarkFlagRequired` and friends           | misspelled flag name goes unnoticed       | check it, `panic` in the constructor               |

## Related

- `references/cli.md` for exit codes, streams, signals, config precedence and version info.
- `references/viper.md` for binding pflags into layered configuration.
- `references/testing.md` for table-driven tests and golden files.
- `references/project-layout.md` for `cmd/` placement.

## Sources

- <https://pkg.go.dev/github.com/spf13/cobra>
- <https://github.com/spf13/cobra/tree/main/site/content>
- <https://pkg.go.dev/github.com/spf13/pflag>
