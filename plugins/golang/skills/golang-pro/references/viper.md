# spf13/viper

Use Viper when the project already uses it or the user requests it. Prefer Koanf v2 for new applications that read multiple configuration sources or formats. This file holds the library specifics: sources and precedence, env and flag binding, unmarshalling, reload, instance handling, test isolation and pitfalls.

## Contents

- [Default shape](#default-shape)
- [Sources and precedence](#sources-and-precedence)
- [Config files](#config-files)
- [Env binding and key replacers](#env-binding-and-key-replacers)
- [Binding pflags](#binding-pflags)
- [Unmarshalling into structs](#unmarshalling-into-structs)
- [Watch and reload](#watch-and-reload)
- [Avoiding the global instance](#avoiding-the-global-instance)
- [Test isolation](#test-isolation)
- [Pitfalls](#pitfalls)
- [Related](#related)
- [Sources](#sources)

## Default shape

One loader owns a private `*viper.Viper`, resolves everything once and returns a typed struct. The rest of the program never imports viper.

```go
type Config struct {
	Addr     string        `mapstructure:"addr"`
	Timeout  time.Duration `mapstructure:"timeout"`
	Database struct {
		DSN     string `mapstructure:"dsn"`
		MaxConn int    `mapstructure:"max_conn"`
	} `mapstructure:"database"`
}

func Load(flags *pflag.FlagSet, path string) (Config, error) {
	v := viper.New()

	// A default for every key: documents the schema and makes env-only values visible to Unmarshal.
	v.SetDefault("addr", ":8080")
	v.SetDefault("timeout", 30*time.Second)
	v.SetDefault("database.dsn", "")
	v.SetDefault("database.max_conn", 10)

	v.SetEnvPrefix("MYAPP")
	v.SetEnvKeyReplacer(strings.NewReplacer(".", "_", "-", "_"))
	v.AutomaticEnv()

	if path != "" {
		v.SetConfigFile(path) // named by the user: a missing file is an error
	} else {
		v.SetConfigName("config")
		v.AddConfigPath("$HOME/.config/myapp")
	}
	if err := v.ReadInConfig(); err != nil {
		var notFound viper.ConfigFileNotFoundError
		if !errors.As(err, &notFound) {
			return Config{}, fmt.Errorf("read config: %v", err)
		}
	}

	if err := v.BindPFlag("addr", flags.Lookup("addr")); err != nil {
		return Config{}, fmt.Errorf("bind flag: %v", err)
	}

	var cfg Config
	if err := v.UnmarshalExact(&cfg); err != nil {
		return Config{}, fmt.Errorf("decode config: %v", err)
	}
	return cfg, validate(cfg)
}
```

- With cobra, call `Load(cmd.Flags(), cfgPath)` from the root `PersistentPreRunE` (flags are parsed by then) and hand the struct to the commands.
- Validate the struct after decoding. Viper checks types loosely and never checks ranges or required values.

## Sources and precedence

Highest wins. The order is fixed.

| Rank | Source                         | Set by                                              |
| ---- | ------------------------------ | --------------------------------------------------- |
| 1    | Explicit override              | `v.Set(key, value)`                                 |
| 2    | Flag given on the command line | `v.BindPFlag`, `v.BindPFlags`                       |
| 3    | Environment variable           | `v.AutomaticEnv`, `v.BindEnv`                       |
| 4    | Config file                    | `v.ReadInConfig`, `v.MergeInConfig`, `v.ReadConfig` |
| 5    | Remote key/value store         | `v.AddRemoteProvider` + `v.ReadRemoteConfig`        |
| 6    | Default                        | `v.SetDefault(key, value)`                          |
| 7    | Default value of a bound flag  | the pflag definition                                |

- A bound flag ranks 2 only when the user passed it (`flag.Changed`). Otherwise its default is the last resort, below `SetDefault`, so an unset flag never masks env or file values.
- `v.Set` beats everything, flags included. Do not use it to load configuration; keep it for tests and deliberate runtime overrides.
- When a value "should" come from the file but does not, look upward in the table: an exported env var or a passed flag is shadowing it. `v.AllSettings()` shows the resolved result.

## Config files

- `v.SetConfigFile(path)` names one file and takes the format from its extension. `v.SetConfigName("config")` plus one or more `v.AddConfigPath(dir)` searches the dirs in the order added and stops at the first match.
- The two fail differently when the file is absent. The search returns `viper.ConfigFileNotFoundError`; `SetConfigFile` returns the OS error (`errors.Is(err, fs.ErrNotExist)`). That matches the usual policy: an optional file found by search, an explicit path that must exist.
- `viper.ConfigFileNotFoundError` is returned by value. The `errors.As` target must be the value type, as in the loader above. A `*viper.ConfigFileNotFoundError` target compiles and never matches, so a missing optional file becomes a fatal error.
- Any other `ReadInConfig` error (permissions, syntax) must stop startup.
- `v.SetConfigType("yaml")` is needed when the file has no extension and when reading from an `io.Reader`.
- `v.ConfigFileUsed()` returns the path that was loaded. Log it at startup.
- Formats in viper core (1.20+): JSON, TOML, YAML, dotenv. HCL, INI and Java properties need a codec from `github.com/go-viper/encoding` registered through `viper.NewWithOptions(viper.WithCodecRegistry(r))`; without it reading fails with `decoder not found for this format`.
- Layering files: read the base with `ReadInConfig`, then `v.SetConfigFile(override)` and `v.MergeInConfig()`. Keys in the later file win; untouched keys stay.
- Embedded defaults: `v.SetConfigType("yaml")`, then `v.ReadConfig(bytes.NewReader(embedded))` with a `//go:embed` file, then `MergeInConfig` for the user's file. `v.MergeConfig(r)` and `v.MergeConfigMap(m)` do the same for a reader or a map.
- Remote stores (etcd, Consul and others) are enabled by a blank import of `github.com/spf13/viper/remote`. They add a network dependency to startup; use them only when the project already depends on that store for configuration.

## Env binding and key replacers

Set all three together. Without the replacer, the nested key `database.max_conn` is looked up as `MYAPP_DATABASE.MAX_CONN`, which no shell can export.

```go
v.SetEnvPrefix("MYAPP")
v.SetEnvKeyReplacer(strings.NewReplacer(".", "_", "-", "_"))
v.AutomaticEnv()
```

- The lookup name is prefix + `_` + key, upper-cased, with the replacer applied: `database.max_conn` reads `MYAPP_DATABASE_MAX_CONN`. Add `"-", "_"` to the replacer when keys contain dashes (keys taken from flag names usually do).
- Always set a prefix. A bare `PORT` or `DEBUG` collides with other tools.
- `v.BindEnv("google.credentials", "GOOGLE_APPLICATION_CREDENTIALS")` binds one key to exact variable names; the prefix is not added. Use it for third-party variables. With one argument, `v.BindEnv("port")` binds the key to its prefixed name.
- `AutomaticEnv` only answers lookups for a key you ask for; it does not enumerate the environment. `Unmarshal` and `AllSettings` iterate over known keys, so a value that exists only as an env var is skipped unless the key has a default, appears in the config file, or was bound with `BindEnv`. Fix: `SetDefault` for every key, as in the loader.
- An env var set to the empty string counts as unset. `v.AllowEmptyEnv(true)` makes an empty value override lower layers.
- Env values are read at each `Get`, not cached. A struct produced by `Unmarshal` is a snapshot.
- Env values are strings. `GetStringSlice` splits them on whitespace, while `Unmarshal` into a `[]string` field splits on commas. Pick one access path per key; the loader pattern uses `Unmarshal` only.

## Binding pflags

- `v.BindPFlag("addr", flags.Lookup("addr"))` binds one flag to one key. `v.BindPFlags(flags)` binds every flag in the set under its own name.
- The key is the flag name unless you choose another. A flag `--db-max-conn` bound with `BindPFlags` becomes the top-level key `db-max-conn`, not `database.max_conn`. For nested keys bind one by one with the dotted key.
- `BindPFlags` also binds flags that are not configuration (`--config`, `--help`). With `UnmarshalExact` those surface as unknown keys, so bind configuration flags individually.
- Bind before the first read of the key. Binding can happen before or after flag parsing; viper consults the flag's `Changed` state at read time.
- One key holds one flag. If two cobra subcommands each define `--port` and both bind it to `port` at construction time, the last binding wins and the executing command's flag may be ignored. Bind in the hook that runs for the executing command (`PersistentPreRunE` with the `cmd` it receives), not in constructors or `init`.
- `BindPFlag` returns an error when the flag is nil (misspelled name in `Lookup`). Check it.
- A flag marked required in cobra is satisfied only by the command line. If env or file may supply the value, drop the `MarkFlagRequired` and validate the resolved struct.

## Unmarshalling into structs

- Tag every field with `mapstructure:"key"`. `yaml` and `json` tags are ignored. Untagged fields match by case-insensitive name only, so `MaxConn` matches `maxconn` but not `max_conn`, and the field silently keeps its zero value.
- `v.UnmarshalExact(&cfg)` fails on keys that have no field. Use it by default so a typo in a config file is an error. `v.Unmarshal(&cfg)` ignores unknown keys.
- Viper's default decoding already converts strings to `time.Duration`, splits comma-separated strings into slices, and coerces weakly between scalars (`"8080"` to `int`, `"true"` to `bool`), which is what env values need.
- Passing `viper.DecodeHook(...)` replaces the default hooks. Include them again when adding your own:

```go
decode := viper.DecodeHook(mapstructure.ComposeDecodeHookFunc(
	mapstructure.StringToTimeDurationHookFunc(),
	mapstructure.StringToSliceHookFunc(","),
	mapstructure.TextUnmarshallerHookFunc(), // netip.Addr, slog.Level, any encoding.TextUnmarshaler
))
if err := v.UnmarshalExact(&cfg, decode); err != nil {
	return Config{}, fmt.Errorf("decode config: %v", err)
}
```

- Import mapstructure from the module the project's viper version depends on: `github.com/go-viper/mapstructure/v2` for viper 1.20+, `github.com/mitchellh/mapstructure` before. The wrong one does not compile against `viper.DecodeHook`.
- The hook option applies to that one call. Every `Unmarshal` (including the one in a reload callback) needs it, so keep decoding in a single function. `viper.NewWithOptions(viper.WithDecodeHook(h))` sets it per instance where the project's viper version has that option (present in 1.21).
- Embedded structs: tag the embedded field `mapstructure:",squash"` to read its keys at the same level. Without it the keys are expected under a sub-key named after the type.
- `mapstructure:",remain"` on a `map[string]any` field collects keys that have no field, when extensions are wanted instead of an error.
- Sub-trees: `v.UnmarshalKey("database", &db)` decodes one branch, but it reads the branch as stored and ignores env overrides of the keys inside it. `v.Sub("database")` honors them and returns nil when the key is missing or is not a map; check for nil. Prefer one `Unmarshal` of the whole struct and pass `cfg.Database` on.
- Getters (`GetInt`, `GetDuration`, `GetBool`) return the zero value when the key is missing or the value cannot be converted, with no error. `v.IsSet(key)` tells missing from zero. This is another reason to decode into a struct and validate it.

## Watch and reload

Reload only what can change safely at run time (log level, limits, feature switches). Listen addresses, DSNs and pool sizes need a restart; do not pretend otherwise.

```go
var current atomic.Pointer[Config]

func watch(v *viper.Viper, logger *slog.Logger) {
	v.OnConfigChange(func(fsnotify.Event) {
		var next Config
		if err := v.UnmarshalExact(&next); err != nil {
			logger.Error("config reload rejected", "err", err)
			return
		}
		if err := validate(next); err != nil {
			logger.Error("config reload rejected", "err", err)
			return
		}
		current.Store(&next)
	})
	v.WatchConfig()
}
```

- Register `OnConfigChange` before `WatchConfig`, and call `WatchConfig` after the config paths are set and the file was read.
- A viper instance is not safe for concurrent use. `WatchConfig` re-reads the file on its own goroutine, so any other goroutine that calls `v.Get*` during a reload races and can panic. After startup, read from the immutable snapshot (`current.Load()`), never from viper.
- Keep the previous snapshot when the new file fails to decode or validate. A bad edit must not take the service down.
- The callback can fire more than once per save. Make the reload idempotent, or debounce it (restart a `time.AfterFunc` of about 100 ms on each event).
- The watcher observes the file's directory. It picks up in-place writes, atomic rename saves and Kubernetes ConfigMap symlink swaps.
- There is no call to stop the watcher. It lives until the process exits, and it ends silently if the config file is deleted. If the watcher cannot be created, viper logs and calls `os.Exit(1)`.
- Only the file layer is reloaded. Flags and env keep their precedence, so a key that is set by flag or env does not change when the file does.
- Consumers that cached a value (a logger level, a rate limiter) do not see the new snapshot by themselves. Apply changes explicitly in the callback, or have consumers read `current.Load()` per use.

## Avoiding the global instance

- The package-level functions (`viper.Get`, `viper.Set`, `viper.ReadInConfig`) act on one process-wide instance. It is hidden shared state: any package can read or change any key, tests interfere with each other, and call sites are checked only at run time.
- Create the instance with `viper.New()` inside the loader and keep it there. Pass the typed `Config`, or the single field a component needs, to constructors. Do not pass `*viper.Viper` around and do not call `v.GetString("some.key")` from business code.
- When the project already uses the global instance throughout, do not convert it piecemeal. Wrap access in one package that returns typed values, and pass `viper.GetViper()` where an instance parameter is needed.
- `viper.NewWithOptions(viper.KeyDelimiter("::"))` changes the nesting delimiter when keys must contain dots.

## Test isolation

- Each test builds its own instance with `viper.New()` (or calls the loader). Nothing leaks between tests and no cleanup is needed.
- Feed files without touching disk: `v.SetConfigType("yaml")` then `v.ReadConfig(strings.NewReader(doc))`. For file-path behavior use `testdata/` or `t.TempDir()`.
- Env layers: `t.Setenv("MYAPP_PORT", "9090")` restores the variable afterwards. It forbids `t.Parallel` in that test, because the environment is process-wide.
- Flag layers: build a fresh `pflag.FlagSet`, call `Parse` with the test's arguments, pass it to the loader.
- Cover the precedence the program promises with one table-driven test: the same key given by default, file, env and flag in combinations, asserting which one wins.

```go
func TestLoadEnvOverridesFile(t *testing.T) {
	path := filepath.Join(t.TempDir(), "config.yaml")
	if err := os.WriteFile(path, []byte("database:\n  max_conn: 5\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("MYAPP_DATABASE_MAX_CONN", "50")

	flags := pflag.NewFlagSet("test", pflag.ContinueOnError)
	flags.String("addr", ":8080", "")

	cfg, err := config.Load(flags, path)
	if err != nil {
		t.Fatalf("Load() error = %v", err)
	}
	if got, want := cfg.Database.MaxConn, 50; got != want {
		t.Errorf("Database.MaxConn = %d, want %d", got, want)
	}
}
```

- Code stuck on the global instance: `viper.Reset()` clears it. Call it in `t.Cleanup`, keep those tests serial, and note that it does not stop a running watcher. A snapshot/restore through `viper.AllSettings()` loses defaults and bindings; do not rely on it.

## Pitfalls

| Mistake                                                             | Effect                                                                                               | Fix                                                                           |
| ------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| `errors.As` with a `*viper.ConfigFileNotFoundError` target          | never matches; missing optional file is fatal                                                        | value-type target                                                             |
| `AutomaticEnv` without `SetEnvKeyReplacer`                          | nested keys never resolve from env                                                                   | replacer `".", "_"` (and `"-", "_"`)                                          |
| No prefix                                                           | `PORT`, `HOME`-style collisions                                                                      | `SetEnvPrefix`                                                                |
| Env-only key with no default, then `Unmarshal`                      | field stays zero although `v.Get` returns the value                                                  | `SetDefault` (or `BindEnv`) for every key                                     |
| Missing or wrong `mapstructure` tags, or `yaml`/`json` tags         | fields silently zero                                                                                 | tag every field; `UnmarshalExact`                                             |
| Relying on key case                                                 | keys are case-insensitive and stored lower-case; map-valued settings come back with lower-cased keys | do not put case-sensitive data in keys; use a list of `{name, value}` entries |
| Dots inside a key (hostnames, file names as map keys)               | split into nested keys                                                                               | list of entries, or `viper.KeyDelimiter`                                      |
| `UnmarshalKey` on a branch with env overrides                       | overrides ignored                                                                                    | unmarshal the whole struct                                                    |
| Custom `DecodeHook` without the defaults                            | durations and comma lists stop decoding                                                              | compose the defaults back in                                                  |
| Same key bound from flags of two commands                           | last binding wins                                                                                    | bind in the executing command's hook                                          |
| Reading `v.Get*` on request paths while `WatchConfig` runs          | data race, possible panic                                                                            | immutable snapshot behind `atomic.Pointer`                                    |
| Trusting `GetInt` and friends                                       | zero on missing or malformed value                                                                   | decode to a struct, validate                                                  |
| Global `viper.*` calls in tests                                     | order-dependent tests                                                                                | `viper.New()` per test                                                        |
| `v.Set` used to load config                                         | outranks flags and env                                                                               | `SetDefault` or a config layer                                                |
| Secrets in a config file dumped by `AllSettings` or a debug command | leak in logs                                                                                         | redact before printing; keep secrets in env or a secret store                 |

## Related

- `references/cli.md` for the stdlib precedence pattern that needs no dependency, and for exit codes and streams.
- `references/cobra.md` for defining the pflags that get bound here.
- `references/testing.md` for table-driven tests.
- `references/concurrency.md` for `atomic.Pointer` and snapshot patterns.
- `references/security.md` for handling secrets.

## Sources

- <https://pkg.go.dev/github.com/spf13/viper>
- <https://github.com/spf13/viper/blob/master/UPGRADE.md>
- <https://pkg.go.dev/github.com/go-viper/mapstructure/v2>
