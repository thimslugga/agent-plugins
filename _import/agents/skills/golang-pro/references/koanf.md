# Koanf v2 configuration

Use `github.com/knadh/koanf/v2` as the preferred configuration library for Go applications that combine multiple sources or formats. A **provider** reads a source. A **parser** decodes bytes into a settings map. Each provider and parser is a separate Go module, so an application reading TOML files can install just the file provider and TOML parser. Existing Viper applications can keep their current loader.

## Choose the modules

Install the modules that the loader imports. The example below uses these five.

```sh
go get github.com/knadh/koanf/v2
go get github.com/knadh/koanf/providers/confmap github.com/knadh/koanf/providers/file
go get github.com/knadh/koanf/providers/env/v2 github.com/knadh/koanf/parsers/toml
```

| Input                                      | Provider                                                      | Parser                                                                    |
| ------------------------------------------ | ------------------------------------------------------------- | ------------------------------------------------------------------------- |
| File or embedded bytes                     | `file`, `fs` or `rawbytes`                                    | Choose the actual format, such as `json`, `yaml`, `toml`, `huml` or `hcl` |
| Environment variables                      | `env/v2`                                                      | `nil`. The provider supplies a map                                        |
| Defaults or explicitly supplied Kong flags | `confmap`                                                     | `nil`                                                                     |
| Existing stdlib flags or pflags            | `basicflag` for `flag.FlagSet`, `posflag` for `pflag.FlagSet` | `nil`                                                                     |
| Object in S3                               | `s3`                                                          | Choose the parser for the stored object                                   |
| Secrets in Vault                           | `vault/v2`                                                    | `nil`. The provider returns a settings map                                |

Custom sources implement `koanf.Provider`. `Load(provider, nil)` calls `Read` for a map. `Load(provider, parser)` calls `ReadBytes` and passes the bytes to `parser.Unmarshal`. A custom format implements `koanf.Parser`, including `Marshal` and `Unmarshal`. Choose module paths individually. For example, the core and environment provider use `/v2`, while the file provider has its own version sequence.

## Load settings in precedence order

Load defaults first, then the file, environment and explicit flags. Later scalar values win, nested maps merge recursively and a later slice replaces the earlier slice. In this example `port = 9000` under the TOML table `[server]`, `APP_SERVER_PORT=7000` in the environment, and `--port=0` on the command line all address `server.port`. Zero requests an OS-assigned port.

```go
package config

import (
	"fmt"
	"strings"

	"github.com/knadh/koanf/parsers/toml"
	"github.com/knadh/koanf/providers/confmap"
	"github.com/knadh/koanf/providers/env/v2"
	"github.com/knadh/koanf/providers/file"
	"github.com/knadh/koanf/v2"
)

// Server contains the resolved listener configuration.
type Server struct {
	Port int `koanf:"port"`
}

// Load resolves server settings. A nonempty path names a required TOML file.
func Load(path string, port *int) (Server, error) {
	k := koanf.New(".")
	if err := k.Load(confmap.Provider(map[string]any{"server.port": 8080}, "."), nil); err != nil {
		return Server{}, fmt.Errorf("load defaults: %w", err)
	}
	if path != "" {
		if err := k.Load(file.Provider(path), toml.Parser()); err != nil {
			return Server{}, fmt.Errorf("load %s: %w", path, err)
		}
	}
	vars := env.Provider(".", env.Opt{
		Prefix: "APP_SERVER_",
		TransformFunc: func(key, value string) (string, any) {
			return "server." + strings.ToLower(strings.TrimPrefix(key, "APP_SERVER_")), value
		},
	})
	if err := k.Load(vars, nil); err != nil {
		return Server{}, fmt.Errorf("load environment: %w", err)
	}
	if port != nil {
		if err := k.Set("server.port", *port); err != nil {
			return Server{}, fmt.Errorf("apply --port: %w", err)
		}
	}
	var cfg Server
	if err := k.Unmarshal("server", &cfg); err != nil {
		return Server{}, fmt.Errorf("decode server settings: %w", err)
	}
	if cfg.Port < 0 || cfg.Port > 65535 {
		return Server{}, fmt.Errorf("port %d is outside 0–65535", cfg.Port)
	}
	return cfg, nil
}
```

For several Kong flags, collect only the supplied values in a map and load it last with `confmap.Provider(overrides, ".")`. Keep defaults in the loader so an omitted flag preserves the file or environment value. Hand the validated struct to the application. If the project supports reload, build and validate a fresh snapshot before publishing it to readers. A failed reload should leave the last valid snapshot in use.

Test each layer alone, then set all four to different values. Check that an absent flag preserves `APP_SERVER_PORT`, that an explicit zero wins, and that an invalid port or unreadable explicit file returns an error. Use `t.Setenv` for serial tests or the environment provider's `EnvironFunc` for isolated input.

For additional providers, parser modules and merge options, see the project guide and core API. [Koanf project guide](https://github.com/knadh/koanf) · [Koanf v2 package documentation](https://pkg.go.dev/github.com/knadh/koanf/v2)
