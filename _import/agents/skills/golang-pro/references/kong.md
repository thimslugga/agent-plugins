# Kong command-line parsing

Use `github.com/alecthomas/kong` as the preferred parser for new Go applications. Describe the command tree with Go structs so parsing, help and dispatch share one definition. A one-off script with a few flags can use the standard library `flag` package. When extending an existing Cobra application, follow its command tree.

## Define and run a command

Install Kong in the application module with `go get github.com/alecthomas/kong`. This command accepts `greet Ada --prefix=Hi` and writes `Hi, Ada` to stdout.

```go
package main

import (
	"fmt"
	"io"
	"os"

	"github.com/alecthomas/kong"
)

type greetCmd struct {
	Name   string `arg:"" help:"Name to greet."`
	Prefix string `short:"p" default:"Hello" help:"Greeting prefix."`
}

func (c *greetCmd) Run(out io.Writer) error {
	_, err := fmt.Fprintf(out, "%s, %s\n", c.Prefix, c.Name)
	return err
}

func execute(args []string, stdout, stderr io.Writer) (int, error) {
	var cli struct {
		Greet greetCmd `cmd:"" help:"Greet one person."`
	}
	parser, err := kong.New(&cli, kong.Name("hello"), kong.Writers(stdout, stderr),
		kong.BindTo(stdout, (*io.Writer)(nil)))
	if err != nil {
		return 1, err
	}
	ctx, err := parser.Parse(args)
	if err != nil {
		return 2, err
	}
	if err := ctx.Run(); err != nil {
		return 1, err
	}
	return 0, nil
}

func main() {
	code, err := execute(os.Args[1:], os.Stdout, os.Stderr)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
	}
	os.Exit(code)
}
```

`cmd:""` introduces a subcommand. `arg:""` declares a positional argument. Other exported scalar fields become flags. Put shared flags on the root and command-specific flags on the command struct. Add `enum:"json,text"` for a closed set of values. Use a command's `Validate() error` for relationships between parsed fields.

`kong.New` builds the grammar. `parser.Parse(args)` populates the struct, then `ctx.Run()` calls the selected command's `Run` method. Bind application services by type. The example binds an `io.Writer` so the same command can write to stdout in production and a buffer in tests. Keep file and network operations in the command handler so help can run without them.

## Combine Kong with configuration

If Koanf owns a setting's defaults, file and environment sources, give the Kong override a pointer type such as `Port *int`. With no `default` or `env` tag, an omitted flag leaves the pointer nil. An explicit `--port=0` gives a non-nil pointer to zero. Pass that pointer to the loader after parsing. Validate required effective settings after all sources have been merged.

## Test the command contract

Create a fresh CLI struct and parser for each case. Call `execute` with explicit arguments and buffer-backed writers. Cover the default greeting, an explicit prefix, a missing name and an unknown command. For `--help`, run the built executable in a subprocess and check its output and status 0. Kong's built-in help uses its configured exit function, which defaults to `os.Exit`.

For a larger example of nested commands and shared flags, see the Docker CLI model in the examples directory. [Kong CLI examples](https://github.com/alecthomas/kong/tree/master/_examples)

Find the complete tag list in the project guide and the signatures for `New`, `Parse`, `BindTo` and `Context.Run` in the API docs. [Kong guide](https://github.com/alecthomas/kong) · [Go package documentation](https://pkg.go.dev/github.com/alecthomas/kong)
