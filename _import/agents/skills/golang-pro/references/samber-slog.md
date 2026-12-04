# samber/slog-* handlers

Use this file only when the project already imports a `github.com/samber/slog-*` package or the user asks for one. The house default is stdlib `log/slog` with a JSON handler, as described in `references/observability.md`; that file also covers levels, attributes, context and a stdlib request-logging middleware. This file covers handler pipelines (`slog-multi`), sampling (`slog-sampling`), attribute formatting (`slog-formatter`), HTTP middlewares and backend handlers.

## Contents

- [When the stdlib is enough](#when-the-stdlib-is-enough)
- [Pipeline order](#pipeline-order)
- [slog-multi: composition](#slog-multi-composition)
- [Router predicates](#router-predicates)
- [Pipe and inline middleware](#pipe-and-inline-middleware)
- [slog-sampling](#slog-sampling)
- [slog-formatter](#slog-formatter)
- [HTTP middlewares](#http-middlewares)
- [Backend handlers](#backend-handlers)
- [Shutdown and flushing](#shutdown-and-flushing)
- [Reference pipeline](#reference-pipeline)
- [Pitfalls](#pitfalls)
- [Related](#related)
- [Sources](#sources)

## When the stdlib is enough

| Need                                                | Stdlib answer                                     | Package that adds more                                         |
| --------------------------------------------------- | ------------------------------------------------- | -------------------------------------------------------------- |
| Send every record to several handlers               | `slog.NewMultiHandler` (Go 1.26+)                 | `slog-multi` `Fanout`                                          |
| Route by level or attribute, failover, load-balance | Hand-written handler                              | `slog-multi` `Router`, `Failover`, `Pool`                      |
| Redact or reshape one type                          | `slog.LogValuer` on the type                      | `slog-formatter` for types you do not own, or by key           |
| Rename or drop top-level keys                       | `HandlerOptions.ReplaceAttr`                      | `slog-formatter`                                               |
| Drop repeated or excess records                     | Nothing built in                                  | `slog-sampling`                                                |
| Log HTTP requests                                   | The middleware in `references/observability.md`   | `slog-http`, `slog-gin`, `slog-echo`, `slog-fiber`, `slog-chi` |
| Ship to a vendor                                    | JSON on stdout plus a collector agent (preferred) | `slog-datadog`, `slog-loki`, `slog-sentry` and others          |

All of these packages implement or wrap the standard `slog.Handler`, so call sites stay plain `slog` and a package can be removed without touching them.

## Pipeline order

```text
record -> sampling -> pipe middleware (redaction, trace IDs) -> router -> handlers
```

- Sample first. Formatting a record that is then dropped wastes CPU.
- Format before routing, so every destination receives the cleaned attributes.
- Records at Warn and above bypass sampling (see [slog-sampling](#slog-sampling)).

## slog-multi: composition

Import as `slogmulti "github.com/samber/slog-multi"`.

| Constructor                                | Behaviour                                                   | Cost per record                   | Use when                                             |
| ------------------------------------------ | ----------------------------------------------------------- | --------------------------------- | ---------------------------------------------------- |
| `Fanout(h...)`                             | Every enabled handler, one after another                    | Sum of all handlers               | Every destination needs every record                 |
| `Router().Add(h, preds...).Handler()`      | Every handler whose predicates match                        | Sum of matching handlers          | Destinations need different subsets                  |
| `Router().Add(...).FirstMatch().Handler()` | First matching handler only, in `Add` order                 | One handler                       | Priority routing, each record handled once           |
| `Failover()(h...)`                         | Tries in order until one returns a nil error                | Primary handler on the happy path | Unreliable network destination with a local fallback |
| `Pool()(h...)`                             | One handler chosen at random; the next is tried if it fails | One handler                       | Spreading load over equivalent destinations          |
| `Pipe(mw...).Handler(h)`                   | Middleware chain in front of one handler                    | Middleware plus handler           | Sampling, redaction, enrichment                      |

- `Failover()` and `Pool()` are curried: call them once with no arguments, then with the handlers.
- `Fanout` and `Router` run handlers synchronously on the logging goroutine. A slow network handler slows every log call; prefer handlers that batch, and set their timeouts.
- `Pool` is not parallel fan-out. Each record reaches one handler.
- `Add` with no predicate matches everything. A `Router` without such a catch-all silently drops records that match nothing.

```go
logger := slog.New(
	slogmulti.Router().
		Add(sentryHandler, slogmulti.LevelIs(slog.LevelError)).
		Add(slog.NewJSONHandler(os.Stdout, nil)). // catch-all
		Handler(),
)
```

```go
logger := slog.New(slogmulti.Failover()(
	lokiHandler,
	slog.NewJSONHandler(os.Stderr, nil), // last resort
))
```

## Router predicates

A predicate is `func(ctx context.Context, r slog.Record) bool`. Several predicates on one `Add` must all match.

| Predicate                                           | Matches                             |
| --------------------------------------------------- | ----------------------------------- |
| `LevelIs(levels...)`, `LevelIsNot(levels...)`       | Exact levels                        |
| `MessageIs(msg)`, `MessageIsNot(msg)`               | Whole message                       |
| `MessageContains(part)`, `MessageNotContains(part)` | Substring of the message            |
| `AttrValueIs(key, value, ...)`                      | Attribute equals value              |
| `AttrKindIs(key, kind, ...)`                        | Attribute has the given `slog.Kind` |

Write a custom predicate with `r.Attrs(func(slog.Attr) bool)`. The router hands predicates a copy of the record that also contains the attributes added earlier with `logger.With(...)`.

## Pipe and inline middleware

A `slogmulti.Middleware` is `func(slog.Handler) slog.Handler`. Chain with `Pipe(a).Pipe(b).Handler(h)`; `a` sees the record first.

| Helper                                                           | Purpose                                                              |
| ---------------------------------------------------------------- | -------------------------------------------------------------------- |
| `NewHandleInlineMiddleware(func(ctx, record, next) error)`       | Enrich, rewrite or drop a record without writing a handler type      |
| `NewHandleInlineHandler(func(ctx, groups, attrs, record) error)` | Terminal handler from a function; use it in tests to capture records |
| `RecoverHandlerError(func(ctx, record, err))`                    | Reports errors and panics from handlers further down the pipe        |

```go
addService := slogmulti.NewHandleInlineMiddleware(
	func(ctx context.Context, r slog.Record, next func(context.Context, slog.Record) error) error {
		r.AddAttrs(slog.String("service", "orders"))
		return next(ctx, r)
	},
)
```

Keep chains to two to four middlewares; each adds a call and often an allocation per record. Remove a `Pipe()` that has no middleware.

## slog-sampling

Import as `slogsampling "github.com/samber/slog-sampling"`. Each option struct has `NewMiddleware()`, used inside `slogmulti.Pipe`.

| Option                    | Fields                                 | Behaviour                                                          | Use for                           |
| ------------------------- | -------------------------------------- | ------------------------------------------------------------------ | --------------------------------- |
| `UniformSamplingOption`   | `Rate`                                 | Keeps a fixed fraction of all records                              | Development and staging only      |
| `ThresholdSamplingOption` | `Tick`, `Threshold`, `Rate`, `Matcher` | Per group: first `Threshold` records each `Tick` pass, then `Rate` | Production default                |
| `AbsoluteSamplingOption`  | `Tick`, `Max`, `Matcher`               | At most `Max` records per `Tick` per group                         | Hard ingestion budget             |
| `CustomSamplingOption`    | `Sampler func(ctx, record) float64`    | Returned rate in 0.0 to 1.0 per record                             | Rules by level, time or attribute |

- `NewMiddleware()` panics on a `Rate` outside 0.0 to 1.0 and on a `Max` of 0.
- All options accept `OnAccepted` and `OnDropped` hooks, `func(context.Context, slog.Record)`. Increment Prometheus counters there to see the real drop ratio.
- A matcher decides which records share a counter:

| Matcher                                                 | Groups by                   |
| ------------------------------------------------------- | --------------------------- |
| `MatchByLevelAndMessage()`                              | Level and message (default) |
| `MatchAll()`                                            | One counter for everything  |
| `MatchByLevel()`, `MatchByMessage()`, `MatchBySource()` | Level, message, call site   |
| `MatchByAttribute(groups, key)`                         | Value of an attribute       |
| `MatchByContextValue(key)`                              | Value stored in the context |

- Message-based matchers only deduplicate when messages are constant strings. An interpolated message is a new group every time and is never sampled.
- Uniform sampling drops errors at the same rate as debug records. Never sample Warn and Error: route them around the sampler with a `FirstMatch` router, or return `1.0` for them in a custom sampler.
- Stack a per-message threshold and a global cap with two `Pipe` calls: threshold first, absolute second.

```go
sampled := slogmulti.Pipe(slogsampling.ThresholdSamplingOption{
	Tick:      5 * time.Second,
	Threshold: 10,
	Rate:      0.1,
}.NewMiddleware()).Handler(sink)

logger := slog.New(
	slogmulti.Router().
		Add(sink, slogmulti.LevelIs(slog.LevelWarn, slog.LevelError)). // never sampled
		Add(sampled).
		FirstMatch().
		Handler(),
)
```

## slog-formatter

Import as `slogformatter "github.com/samber/slog-formatter"`. `NewFormatterMiddleware(formatters...)` returns a `slogmulti.Middleware`; `NewFormatterHandler(formatters...)` returns a plain `func(slog.Handler) slog.Handler` for use without `slog-multi`.

| Formatter                                                                                                                                 | Effect                                       |
| ----------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------- |
| `PIIFormatter(key)`                                                                                                                       | Masks the values under `key`                 |
| `IPAddressFormatter(key)`                                                                                                                 | Masks an IP address                          |
| `ErrorFormatter(key)`                                                                                                                     | Expands an `error` into structured fields    |
| `TimeFormatter(layout, loc)`, `UnixTimestampFormatter(precision)`, `TimezoneConverter(loc)`                                               | Rewrites `time.Time` values                  |
| `HTTPRequestFormatter(ignoreHeaders)`, `HTTPResponseFormatter(ignoreHeaders)`                                                             | Expands `*http.Request` and `*http.Response` |
| `FormatByType[T](fn)`, `FormatByKey(key, fn)`, `FormatByKind(kind, fn)`, `FormatByGroup(groups, fn)`, `FormatByGroupKey(groups, key, fn)` | Custom rewrite by type, key, kind or group   |

- Formatters run in order on every attribute of every record. For a type the project owns, implement `slog.LogValuer` instead: it costs nothing when the record is dropped and cannot be forgotten in a pipeline.
- Treat `PIIFormatter` as a safety net. The primary control is not logging personal data at all.

```go
h := slogmulti.Pipe(slogformatter.NewFormatterMiddleware(
	slogformatter.PIIFormatter("user"),
	slogformatter.IPAddressFormatter("client_ip"),
	slogformatter.ErrorFormatter("error"),
)).Handler(slog.NewJSONHandler(os.Stdout, nil))
```

## HTTP middlewares

One package per router, all with the same shape: `New(logger)` and `NewWithConfig(logger, Config{...})`.

| Router     | Package                                    | Install                                |
| ---------- | ------------------------------------------ | -------------------------------------- |
| `net/http` | `sloghttp "github.com/samber/slog-http"`   | `handler := sloghttp.New(logger)(mux)` |
| chi        | `slogchi "github.com/samber/slog-chi"`     | `r.Use(slogchi.New(logger))`           |
| Gin        | `sloggin "github.com/samber/slog-gin"`     | `r.Use(sloggin.New(logger))`           |
| Echo       | `slogecho "github.com/samber/slog-echo"`   | `e.Use(slogecho.New(logger))`          |
| Fiber      | `slogfiber "github.com/samber/slog-fiber"` | `app.Use(slogfiber.New(logger))`       |

`Config` fields (defaults from `DefaultConfig()`):

| Field                                        | Default           | Purpose                                                                            |
| -------------------------------------------- | ----------------- | ---------------------------------------------------------------------------------- |
| `DefaultLevel`                               | `slog.LevelInfo`  | Level for 2xx and 3xx                                                              |
| `ClientErrorLevel`                           | `slog.LevelWarn`  | Level for 4xx                                                                      |
| `ServerErrorLevel`                           | `slog.LevelError` | Level for 5xx                                                                      |
| `WithRequestID`, `WithTraceID`, `WithSpanID` | off               | Add the request ID and OpenTelemetry IDs                                           |
| `WithUserAgent`, `WithClientIP`              | off               | Add client details                                                                 |
| `WithRequestBody`, `WithResponseBody`        | off               | Add bodies, capped at 64 KB each by `RequestBodyMaxSize` and `ResponseBodyMaxSize` |
| `WithRequestHeader`, `WithResponseHeader`    | off               | Add headers, minus `HiddenRequestHeaders` and `HiddenResponseHeaders`              |
| `Filters`                                    | none              | Decide which requests are logged                                                   |

- Filters come in `Accept*` and `Ignore*` pairs over method, status, path and host: `IgnorePath(...)`, `IgnorePathPrefix(...)`, `IgnoreStatus(...)`, `AcceptMethod(...)`, `AcceptStatusGreaterThanOrEqual(n)`, and `Accept(fn)` or `Ignore(fn)` for custom rules.
- Always ignore health and metrics endpoints.
- Leave bodies and headers off unless a redaction step follows; they carry credentials and personal data.
- Add attributes to the request's log record from a handler with `AddCustomAttributes` (it takes the router's request or context type; `*http.Request` for `slog-http` and `slog-chi`).
- Namespace the middleware's keys with `sloghttp.New(logger.WithGroup("http"))`.
- Package variables `TraceIDKey`, `SpanIDKey`, `RequestIDKey` and `RequestIDHeaderKey` set the attribute and header names. Set them before building the middleware.

```go
handler := sloghttp.NewWithConfig(logger, sloghttp.Config{
	DefaultLevel:     slog.LevelInfo,
	ClientErrorLevel: slog.LevelWarn,
	ServerErrorLevel: slog.LevelError,
	WithRequestID:    true,
	WithTraceID:      true,
	Filters:          []sloghttp.Filter{sloghttp.IgnorePath("/healthz", "/metrics")},
})(mux)
```

## Backend handlers

Every backend follows `pkg.Option{...}.NewXxxHandler()` and returns a `slog.Handler`.

| Kind                     | Packages                                                   |
| ------------------------ | ---------------------------------------------------------- |
| Log platforms            | `slog-datadog`, `slog-loki`, `slog-sentry`, `slog-graylog` |
| Pipelines                | `slog-kafka`, `slog-fluentd`, `slog-logstash`, `slog-nats` |
| Notifications            | `slog-slack`, `slog-telegram`, `slog-webhook`              |
| Storage                  | `slog-parquet`                                             |
| Bridges to older loggers | `slog-zap`, `slog-zerolog`, `slog-logrus`                  |

Common `Option` fields:

| Field                      | Purpose                                                                          |
| -------------------------- | -------------------------------------------------------------------------------- |
| `Level`                    | Minimum level, a `slog.Leveler`; defaults to Debug, so set it                    |
| `AddSource`, `ReplaceAttr` | As in `slog.HandlerOptions`                                                      |
| `Converter`                | Builds the backend payload from the record                                       |
| `AttrFromContext`          | `[]func(ctx context.Context) []slog.Attr`, adds attributes read from the context |

- Most backend packages carry a major version in the import path (`slog-datadog/v2`, `slog-loki/v3`, `slog-sentry/v2`). Copy the path already in `go.mod`.
- Build each handler once. `slog-loki` takes a `*loki.Client`; creating a client per handler leaks connections when loggers are derived with `With`.
- `slog-loki` sends attributes as Loki labels by default. With request or trace IDs that is a label explosion; set `HandleRecordsWithMetadata: true` to send them as structured metadata.
- `slog-sentry` treats attributes keyed `error` or `err` as the error object, and reads `slog.Group("user", ...)` and `slog.Group("tags", ...)` as Sentry user and tags. Give it `Level: slog.LevelError` or `slog.LevelWarn`.
- Notification handlers (`slog-slack`, `slog-telegram`, `slog-webhook`) are for rare, high-severity records. Route by level and put sampling in front, or an incident floods the channel.
- `AttrFromContext` functions return nothing unless something earlier, usually HTTP middleware, stored the value in the context.
- Bridges exist to migrate towards `slog` while output still goes through the old logger: `slogzap.Option{Level: slog.LevelInfo, Logger: zapLogger}.NewZapHandler()`. Remove the bridge when the migration ends.
- Tokens, webhook URLs and API keys in `Option` structs come from configuration or a secret store, never from source.

## Shutdown and flushing

Buffered records are lost unless the handler or its client is flushed during graceful shutdown.

| Package                         | Flush with                                                 | Buffered when                                              |
| ------------------------------- | ---------------------------------------------------------- | ---------------------------------------------------------- |
| `slog-datadog`                  | `Stop(ctx)` on the `*DatadogHandler`; `Flush(ctx)` mid-run | `Option.Batching` is true (`BatchDuration` defaults to 5s) |
| `slog-loki`                     | `lokiClient.Stop()`                                        | Always                                                     |
| `slog-kafka`                    | `writer.Close()` on the `*kafka.Writer`                    | Always with `Async: true`                                  |
| `slog-parquet`                  | `buffer.Flush(true)`                                       | Always                                                     |
| `slog-sentry`                   | `sentry.Flush(timeout)`                                    | Sentry transport queue                                     |
| `slog-fluentd`, `slog-logstash` | `Close()` on the client or connection                      | Connection-owned buffers                                   |

`NewDatadogHandler()` returns the `slog.Handler` interface; keep the concrete value to reach `Stop`:

```go
h := slogdatadog.Option{Level: slog.LevelInfo, Client: ddClient, Context: ddCtx, Batching: true}.NewDatadogHandler()
dd, ok := h.(*slogdatadog.DatadogHandler)
if !ok {
	return errors.New("unexpected datadog handler type")
}
defer func() {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if err := dd.Stop(ctx); err != nil {
		fmt.Fprintln(os.Stderr, "flush datadog logs:", err)
	}
}()
```

## Reference pipeline

Redact everything, send Warn and Error unsampled to both destinations, sample the rest.

```go
redact := slogformatter.NewFormatterMiddleware(
	slogformatter.PIIFormatter("user"),
	slogformatter.IPAddressFormatter("client_ip"),
)
report := slogmulti.RecoverHandlerError(func(ctx context.Context, r slog.Record, err error) {
	fmt.Fprintln(os.Stderr, "slog handler error:", err)
})
sample := slogsampling.ThresholdSamplingOption{
	Tick: 5 * time.Second, Threshold: 20, Rate: 0.1,
}.NewMiddleware()

stdout := slog.NewJSONHandler(os.Stdout, nil)
urgent := slogmulti.Fanout(stdout, sentryHandler)

logger := slog.New(
	slogmulti.Pipe(redact).Pipe(report).Handler(
		slogmulti.Router().
			Add(urgent, slogmulti.LevelIs(slog.LevelWarn, slog.LevelError)).
			Add(slogmulti.Pipe(sample).Handler(stdout)).
			FirstMatch().
			Handler(),
	),
)
```

Redaction sits in front of the sampler here on purpose: it must cover the unsampled branch too. When redaction is expensive, move it inside each branch after the sampler.

Test a pipeline by putting `slogmulti.NewHandleInlineHandler` at the end and asserting on the records it receives. Benchmark it with `go test -bench` and `b.ReportAllocs()` before production use.

## Pitfalls

| Mistake                                              | Effect                                                           | Fix                                                              |
| ---------------------------------------------------- | ---------------------------------------------------------------- | ---------------------------------------------------------------- |
| Sampler placed after formatters                      | CPU spent on records that are dropped                            | Sampler first in the branch it guards                            |
| `Router` without a catch-all `Add`                   | Unmatched records vanish                                         | Add a handler with no predicate                                  |
| Expecting `Pool` to deliver to all handlers          | Each record reaches one handler                                  | Use `Fanout`                                                     |
| `Fanout` over several network handlers               | Log calls block for the sum of all latencies                     | Batch in the handler, or route so few records take the slow path |
| No flush on shutdown                                 | Last seconds of logs lost, usually the ones explaining the crash | See [Shutdown and flushing](#shutdown-and-flushing)              |
| Uniform sampling in production                       | Errors dropped with the noise                                    | Threshold sampling plus an unsampled route for Warn and Error    |
| Interpolated log messages                            | Per-message sampling never triggers                              | Constant messages, values in attributes                          |
| `Level` left unset on a backend `Option`             | Debug records shipped to a paid backend                          | Set `Level` explicitly                                           |
| Request bodies and headers logged by HTTP middleware | Credentials and personal data in logs                            | Keep the `With*Body` and `With*Header` switches off              |

## Related

`references/observability.md`, `references/errors.md`, `references/security.md`, `references/samber-oops.md`.

## Sources

- <https://github.com/samber/slog-multi>
- <https://github.com/samber/slog-sampling>
- <https://github.com/samber/slog-formatter>
- <https://github.com/samber/slog-http>
- <https://go.dev/wiki/Resources-for-slog>
