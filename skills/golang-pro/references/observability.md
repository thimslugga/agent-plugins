# Observability

Always-on production signals for Go services: structured logs with `log/slog`, Prometheus metrics, OpenTelemetry traces, continuous profiling, alert rules, dashboards and server-side product analytics. Read it when instrumenting a service, reviewing instrumentation, or writing PromQL alerts for Go code.

## Contents

- [Signals and dependencies](#signals-and-dependencies)
- [Logging with slog](#logging-with-slog)
- [Log levels](#log-levels)
- [Messages and attributes](#messages-and-attributes)
- [Context and trace correlation](#context-and-trace-correlation)
- [Request logging middleware](#request-logging-middleware)
- [Migrating from zap, logrus or zerolog](#migrating-from-zap-logrus-or-zerolog)
- [Metrics with Prometheus](#metrics-with-prometheus)
- [Metric naming](#metric-naming)
- [Label cardinality](#label-cardinality)
- [What to measure: RED and USE](#what-to-measure-red-and-use)
- [PromQL patterns](#promql-patterns)
- [Tracing with OpenTelemetry](#tracing-with-opentelemetry)
- [Spans and errors](#spans-and-errors)
- [Trace propagation](#trace-propagation)
- [Continuous profiling](#continuous-profiling)
- [Alerting rules](#alerting-rules)
- [Dashboards](#dashboards)
- [Product analytics and RUM](#product-analytics-and-rum)
- [Review checklist](#review-checklist)
- [Related](#related)
- [Sources](#sources)

## Signals and dependencies

| Signal         | Question                        | Default tool                                                       | Notes                                    |
| -------------- | ------------------------------- | ------------------------------------------------------------------ | ---------------------------------------- |
| Logs           | What happened?                  | stdlib `log/slog`                                                  | No logging dependency by default         |
| Metrics        | How much, how fast?             | `github.com/prometheus/client_golang`                              | Accepted dependency                      |
| Traces         | Where did the time go?          | `go.opentelemetry.io/otel`                                         | Accepted dependency                      |
| Profiles       | Which code burns CPU or memory? | `net/http/pprof`; `github.com/grafana/pyroscope-go` for continuous | Add Pyroscope only when a backend exists |
| Product events | What do users do?               | Vendor SDK (PostHog, Segment)                                      | Only when the product needs it           |

- Add signals in the same change as the feature. A CLI or library needs logs at most; do not add metrics or tracing to code that is not a long-running service.
- A library must not configure global state (`slog.SetDefault`, the default Prometheus registry, the global tracer provider). Accept a `*slog.Logger`, a `prometheus.Registerer` or a `trace.TracerProvider` from the caller.

## Logging with slog

- Production: `slog.NewJSONHandler(os.Stdout, opts)`. Multi-line text output is split into separate records by log collectors. Development: `slog.NewTextHandler(os.Stderr, opts)`.
- Build the logger once in `main`. Pass `*slog.Logger` to components as a dependency; use `slog.SetDefault` only in `main`, and only so that stray package-level calls and the stdlib `log` package go to the same handler.
- Make the level adjustable at run time with `slog.LevelVar` (`level.Set(slog.LevelDebug)` from a signal handler or admin endpoint) instead of redeploying.
- Fan-out to several handlers: `slog.NewMultiHandler(h1, h2)` (Go 1.26+). Below that gate write a small handler that loops over its children; reach for a handler-composition library only when routing, sampling or failover is needed (see `references/samber-slog.md`).
- Tests: `slog.New(slog.DiscardHandler)` (Go 1.24+) to silence, or a `slog.NewJSONHandler` over a `bytes.Buffer` to assert. Check custom handlers with `testing/slogtest`.

```go
var level slog.LevelVar // zero value is Info

func newLogger(w io.Writer) *slog.Logger {
	h := slog.NewJSONHandler(w, &slog.HandlerOptions{Level: &level})
	return slog.New(h).With("service", "orders")
}
```

## Log levels

| Level | Use for                                                                       | Production     |
| ----- | ----------------------------------------------------------------------------- | -------------- |
| Debug | Developer detail: cache hits, payload shapes, branch taken                    | Off by default |
| Info  | Normal lifecycle and business events: started, order created                  | On             |
| Warn  | The operation succeeded but degraded: retry worked, fallback used, limit near | On             |
| Error | The operation failed and someone may need to act                              | On             |

- Warn or Error: ask "did the operation succeed?". Yes, with degradation, is Warn. No is Error.
- Debug in production multiplies volume and ingestion cost by 10x to 100x on a busy service. Enable it temporarily through the `LevelVar`.
- Guard expensive argument construction: `if logger.Enabled(ctx, slog.LevelDebug) { ... }`. slog arguments are evaluated even when the level is off.
- Hot paths: `logger.LogAttrs(ctx, level, msg, slog.String(...), slog.Int(...))` avoids the `any` allocations of the key-value form.
- Do not call `log.Fatal` or `os.Exit` outside `main`; return the error.

## Messages and attributes

- Keep the message a constant string. Put every variable (IDs, paths, counts, durations) in attributes. Log platforms group by message, and an interpolated message creates one group per value.
- Never build a message with `fmt.Sprintf`.
- Keys are `snake_case` and consistent across the code base: `error`, `user_id`, `request_id`, `duration`. Pick one error key (`error`) and keep it.
- Log an error once, at the place that handles it (HTTP handler, worker loop, `main`). Code that returns an error does not also log it; otherwise the same failure appears once per stack level. See `references/errors.md`.
- Never log secrets or personal data: passwords, tokens, emails, full request bodies. Log the identifier (`user_id`), not the person.
- Redact at the type, not at each call site, by implementing `slog.LogValuer`: `func (Token) LogValue() slog.Value { return slog.StringValue("[redacted]") }`. This also defers expensive formatting until the record is emitted.
- Use `logger.With(...)` for attributes shared by a component, and `logger.WithGroup("http")` to namespace a set of keys.
- Recovering a panic at a goroutine or handler boundary: log at Error with `"panic", v` and `"stack", string(debug.Stack())`. Re-panic `http.ErrAbortHandler` in HTTP middleware.

```go
// Bad: high-cardinality message, lost structure, and the error is also returned.
slog.Error(fmt.Sprintf("failed to charge user %s: %v", userID, err))
return err

// Good, at the place that handles the error:
logger.ErrorContext(ctx, "charge failed", "user_id", userID, "error", err)
```

## Context and trace correlation

- Call the `Context` variants (`InfoContext`, `ErrorContext`, `LogAttrs`) wherever a `ctx` exists. Without the context a handler cannot attach trace or request identifiers.
- The default for request-scoped attributes is a wrapping handler that reads them from `ctx`. It keeps one logger for the whole process and needs no logger stored in the context.
- A wrapping handler must override `WithAttrs` and `WithGroup`. If it only embeds `slog.Handler`, the first `logger.With(...)` returns the inner handler and the wrapper is lost.
- Attributes added in `Handle` land inside any group opened with `WithGroup`. Keep the logger that reaches this handler ungrouped, or accept nested keys.
- `go.opentelemetry.io/contrib/bridges/otelslog` is a different tool: `otelslog.NewHandler(name)` exports records through the OpenTelemetry Logs SDK. It does not add `trace_id` to JSON written to stdout. Use it only when logs are shipped over OTLP.

```go
type traceHandler struct{ slog.Handler }

func (h traceHandler) Handle(ctx context.Context, r slog.Record) error {
	if sc := trace.SpanContextFromContext(ctx); sc.IsValid() {
		r.AddAttrs(
			slog.String("trace_id", sc.TraceID().String()),
			slog.String("span_id", sc.SpanID().String()),
		)
	}
	return h.Handler.Handle(ctx, r)
}

func (h traceHandler) WithAttrs(attrs []slog.Attr) slog.Handler {
	return traceHandler{h.Handler.WithAttrs(attrs)}
}

func (h traceHandler) WithGroup(name string) slog.Handler {
	return traceHandler{h.Handler.WithGroup(name)}
}
```

Add a request ID the same way: middleware stores it with `context.WithValue` under an unexported key type, and the handler reads it back.

## Request logging middleware

One record per request, emitted after the handler returns, with level derived from the status.

- Log the route pattern, not the raw path. `r.Pattern` (Go 1.23+) holds the matched `ServeMux` pattern, for example `GET /users/{id}`. Read it after `next.ServeHTTP` returns: the mux sets it on the request during routing. It is empty when nothing matched.
- The wrapper must implement `Unwrap() http.ResponseWriter`, otherwise `http.NewResponseController` and handlers that need `http.Flusher` stop working.
- Skip health and metrics endpoints, or log them at Debug.
- Do not log request or response bodies, `Authorization`, or cookies.
- Use the same wrapper to record the request counter and duration histogram, so logs and metrics agree on status and route.

```go
type statusWriter struct {
	http.ResponseWriter
	status int
	bytes  int
}

func (w *statusWriter) WriteHeader(code int) {
	if w.status == 0 {
		w.status = code
	}
	w.ResponseWriter.WriteHeader(code)
}

func (w *statusWriter) Write(b []byte) (int, error) {
	if w.status == 0 {
		w.status = http.StatusOK
	}
	n, err := w.ResponseWriter.Write(b)
	w.bytes += n
	return n, err
}

func (w *statusWriter) Unwrap() http.ResponseWriter { return w.ResponseWriter }

func logRequests(logger *slog.Logger, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		sw := &statusWriter{ResponseWriter: w}
		next.ServeHTTP(sw, r)

		status := cmp.Or(sw.status, http.StatusOK)
		level := slog.LevelInfo
		switch {
		case status >= 500:
			level = slog.LevelError
		case status >= 400:
			level = slog.LevelWarn
		}
		logger.LogAttrs(r.Context(), level, "http request",
			slog.String("method", r.Method),
			slog.String("route", r.Pattern),
			slog.Int("status", status),
			slog.Duration("duration", time.Since(start)),
			slog.Int("bytes", sw.bytes),
		)
	})
}
```

## Migrating from zap, logrus or zerolog

Migrate only when asked or when the project has decided to; do not rewrite a working logger as a side effect of another task. First install a `slog.Handler` that writes through the existing logger so output does not change (zap ships `go.uber.org/zap/exp/zapslog`; logrus and zerolog bridges are third-party, see `references/samber-slog.md`). Then convert call sites package by package, and finally switch to `slog.NewJSONHandler` and remove the old dependency.

## Metrics with Prometheus

| Type      | Use for                                                   | Rule                                                     |
| --------- | --------------------------------------------------------- | -------------------------------------------------------- |
| Counter   | Events: requests, errors, bytes                           | Only goes up; query with `rate()` or `increase()`        |
| Gauge     | Current state: in-flight requests, queue depth, pool size | Query directly, or with `deriv()` and `predict_linear()` |
| Histogram | Distributions: latency, sizes                             | Default for anything that needs percentiles              |
| Summary   | Client-side quantiles                                     | Avoid: quantiles cannot be aggregated across instances   |

- Expose with `promhttp.Handler()` on `/metrics`, preferably on an internal listener.
- Applications may declare metrics as package variables with `promauto`, which registers on the default registry. Libraries, and code that tests need to isolate, take a `prometheus.Registerer` and use `promauto.With(reg)`; serve a private registry with `promhttp.HandlerFor(reg, promhttp.HandlerOpts{})`. A private registry has no Go runtime or process metrics until you register `collectors.NewGoCollector()` and `collectors.NewProcessCollector(collectors.ProcessCollectorOpts{})`.
- Registering the same metric name twice panics. Declare each metric once, at package level or in a constructor called once.
- Histogram buckets: `prometheus.DefBuckets` (5 ms to 10 s) suits HTTP latency. Any threshold used in an SLO query (`le="0.3"`) must be an exact bucket boundary, or the query returns nothing. Outbound calls with long timeouts need buckets up to the timeout.
- Every HTTP endpoint and every outbound dependency gets a request counter and a duration histogram.
- Write the dashboard and alert queries as a comment above the metric declaration. They are reviewed with the metric and stay in step with label or bucket changes.
- Exemplars link a latency bucket to a trace. They are served only in OpenMetrics format: set `promhttp.HandlerOpts{EnableOpenMetrics: true}`.

```go
// Dashboard: histogram_quantile(0.99, sum by (le, route) (rate(orders_http_request_duration_seconds_bucket[5m])))
// SLI:       sum(rate(orders_http_request_duration_seconds_bucket{le="0.3"}[5m])) / sum(rate(orders_http_request_duration_seconds_count[5m]))
// Alert:     P99 above 2 for 5m
var httpDuration = promauto.NewHistogramVec(prometheus.HistogramOpts{
	Namespace: "orders",
	Subsystem: "http",
	Name:      "request_duration_seconds",
	Help:      "HTTP request duration in seconds.",
	Buckets:   []float64{.005, .01, .025, .05, .1, .3, .5, 1, 2.5, 5, 10},
}, []string{"method", "route", "status"})

func observe(ctx context.Context, method, route string, status int, d time.Duration) {
	obs := httpDuration.WithLabelValues(method, route, strconv.Itoa(status))
	sc := trace.SpanContextFromContext(ctx)
	if eo, ok := obs.(prometheus.ExemplarObserver); ok && sc.IsSampled() {
		eo.ObserveWithExemplar(d.Seconds(), prometheus.Labels{"trace_id": sc.TraceID().String()})
		return
	}
	obs.Observe(d.Seconds())
}
```

## Metric naming

Pattern: `<namespace>_<subsystem>_<name>_<unit>`, `snake_case`, one unit and one quantity per metric.

| Rule                                  | Good                                    | Bad                      |
| ------------------------------------- | --------------------------------------- | ------------------------ |
| Single-word application prefix        | `orders_http_requests_total`            | `request_count`          |
| Counters end in `_total`              | `orders_errors_total`                   | `orders_errors`          |
| Base units, plural, as suffix         | `_seconds`, `_bytes`, `_ratio` (0 to 1) | `_ms`, `_kb`, `_percent` |
| Dimensions are labels, not name parts | `..._requests_total{method="GET"}`      | `..._get_requests_total` |
| Metadata as a constant-1 gauge        | `orders_build_info{version="1.4.2"}`    | Version in a metric name |

- `sum()` or `avg()` across all label values of one metric must make sense. If it does not, split the metric.
- Observe durations with `time.Since(start).Seconds()`.

## Label cardinality

Every distinct combination of label values is a separate time series held in memory by Prometheus.

- Never use as a label: user, request, session or trace IDs, emails, raw URL paths, error strings, timestamps.
- Use the route pattern (`/users/{id}`), not `r.URL.Path`. Map unmatched requests to one fixed value such as `unmatched`, or scanners create a series per probed path.
- Exact status codes are bounded and acceptable; use the class (`2xx`, `5xx`) when the series count needs cutting.
- Label values come from a closed set defined in code. Rule of thumb: more than about 100 possible values is too many.
- High-cardinality detail belongs in span attributes and log attributes.

## What to measure: RED and USE

| Method | Applies to                                                             | Measure                         | Typical instrument                                              |
| ------ | ---------------------------------------------------------------------- | ------------------------------- | --------------------------------------------------------------- |
| RED    | Request-driven code: HTTP and gRPC handlers, consumers, outbound calls | Rate, Errors, Duration          | Counter with a `status` label plus a duration histogram         |
| USE    | Resources: connection pools, worker pools, queues, memory              | Utilization, Saturation, Errors | Gauges for in-use and maximum, queue depth gauge, error counter |

The four golden signals (latency, traffic, errors, saturation) are RED plus the saturation part of USE. Alert on all four for every service.

## PromQL patterns

```promql
# Request rate, and rate by status
sum(rate(orders_http_requests_total[5m]))
sum by (status) (rate(orders_http_requests_total[5m]))

# Error ratio (SLI)
sum(rate(orders_http_requests_total{status=~"5.."}[5m])) / sum(rate(orders_http_requests_total[5m]))

# Percentiles: aggregate buckets first, always keep le
histogram_quantile(0.99, sum by (le) (rate(orders_http_request_duration_seconds_bucket[5m])))
histogram_quantile(0.99, sum by (le, route) (rate(orders_http_request_duration_seconds_bucket[5m])))

# Mean latency
sum(rate(orders_http_request_duration_seconds_sum[5m])) / sum(rate(orders_http_request_duration_seconds_count[5m]))

# Saturation, growth and prediction on gauges
orders_db_connections_active / orders_db_connections_max
deriv(orders_queue_messages_pending[10m])
predict_linear(orders_queue_messages_pending[30m], 3600) > 10000
```

- `rate()` on counters, never on gauges. `irate()` is for zoomed-in graphs only, never for alerts.
- Never average percentiles across instances. Sum the buckets by `le`, then apply `histogram_quantile`.
- The range must cover at least four scrape intervals.

## Tracing with OpenTelemetry

Set the tracer provider and the propagator in `main` before serving. In the example `sdktrace` is `go.opentelemetry.io/otel/sdk/trace` and `semconv` is `go.opentelemetry.io/otel/semconv/v1.26.0`. Without `otel.SetTextMapPropagator` the global propagator is a no-op, and `otelhttp` neither reads nor writes `traceparent`.

```go
// initTracing returns the provider's Shutdown. Call it with a fresh, bounded
// context during graceful shutdown, or batched spans are lost.
func initTracing(ctx context.Context, service, version string) (func(context.Context) error, error) {
	exp, err := otlptracegrpc.New(ctx) // endpoint from OTEL_EXPORTER_OTLP_* variables
	if err != nil {
		return nil, fmt.Errorf("create OTLP trace exporter: %v", err)
	}
	res, err := resource.New(ctx, resource.WithAttributes(
		semconv.ServiceName(service),
		semconv.ServiceVersion(version),
	))
	if err != nil {
		return nil, fmt.Errorf("create trace resource: %v", err)
	}
	tp := sdktrace.NewTracerProvider(
		sdktrace.WithBatcher(exp),
		sdktrace.WithResource(res),
		sdktrace.WithSampler(sdktrace.ParentBased(sdktrace.TraceIDRatioBased(0.1))),
	)
	otel.SetTracerProvider(tp)
	otel.SetTextMapPropagator(propagation.NewCompositeTextMapPropagator(
		propagation.TraceContext{}, propagation.Baggage{},
	))
	return tp.Shutdown, nil
}
```

- Sampling: wrap the ratio sampler in `sdktrace.ParentBased` so a service honours the caller's decision and traces stay complete. Start near 10% on busy services and adjust to volume and budget. Keeping only slow or failed traces (tail sampling) is done in the collector, not in the SDK.
- Use the `semconv` package version that matches the SDK version in `go.mod`.
- The shutdown context must not be the already-cancelled signal context; create one with `context.WithTimeout(context.Background(), ...)`.

## Spans and errors

- One tracer per package: `var tracer = otel.Tracer("example.com/orders/internal/billing")`.
- Start spans at boundaries: inbound requests, service-level operations, database queries, outbound calls, queue publish and consume. Not around small in-memory functions; each span costs serialization, network and storage.
- Always `defer span.End()` directly after `Start`, and pass the returned `ctx` down. A span that is never ended is never exported.
- Span names are low-cardinality: `OrderService.Create`, not `create order 8812`. Identifiers go in attributes. Do not attach payloads or personal data.
- On failure call both `span.RecordError(err)` and `span.SetStatus(codes.Error, msg)`. `RecordError` alone leaves the span status unset. Leave status unset on success.
- Record the error on the span where it happens. This is not logging; the log-once rule still applies to logs.

```go
func (s *Service) Create(ctx context.Context, req Request) (*Order, error) {
	ctx, span := tracer.Start(ctx, "Service.Create")
	defer span.End()
	span.SetAttributes(attribute.String("order.payment_method", req.PaymentMethod))

	order, err := s.store.Insert(ctx, req)
	if err != nil {
		span.RecordError(err)
		span.SetStatus(codes.Error, "insert order")
		return nil, fmt.Errorf("insert order: %w", err)
	}
	return order, nil
}
```

## Trace propagation

| Boundary       | Instrument with                                                                                           |
| -------------- | --------------------------------------------------------------------------------------------------------- |
| Inbound HTTP   | `otelhttp.NewHandler(mux, "server")` around the whole mux                                                 |
| Outbound HTTP  | `&http.Client{Transport: otelhttp.NewTransport(http.DefaultTransport)}` and `http.NewRequestWithContext`  |
| gRPC           | `grpc.StatsHandler(otelgrpc.NewServerHandler())` and `grpc.WithStatsHandler(otelgrpc.NewClientHandler())` |
| SQL            | Always the `Context` methods: `QueryContext`, `ExecContext`                                               |
| Message queues | Inject into and extract from message headers by hand (below)                                              |

```go
// Publisher
headers := map[string]string{}
otel.GetTextMapPropagator().Inject(ctx, propagation.MapCarrier(headers))

// Consumer
ctx = otel.GetTextMapPropagator().Extract(ctx, propagation.MapCarrier(headers))
ctx, span := tracer.Start(ctx, "orders.consume", trace.WithSpanKind(trace.SpanKindConsumer))
defer span.End()
```

- The trace breaks wherever a `ctx` is dropped: `context.Background()` in the middle of a call chain, `http.NewRequest` without context, `db.Query` instead of `db.QueryContext`.
- Work that must outlive the request keeps its trace with `context.WithoutCancel(ctx)`, which preserves values and drops cancellation.

## Continuous profiling

Local and on-demand `pprof` use is covered in `references/profiling.md`. This section is about the always-on kind.

- Continuous profiling costs roughly 2 to 5% CPU per instance, all the time. Gate it behind configuration so it can be switched without a new build, and in large fleets enable it on a fraction of replicas.
- Start with CPU and heap profile types. Add goroutine, mutex and block types when investigating.
- Mutex and block profiles stay empty until `runtime.SetMutexProfileFraction` and `runtime.SetBlockProfileRate` are set; both add overhead.
- Never expose `/debug/pprof` on a public listener. Serve it on an internal port or behind authentication: it leaks internals and a CPU profile request is a cheap denial-of-service lever.
- Keep credentials out of the server URL; take them from the environment or a secret store.

With `github.com/grafana/pyroscope-go`: `pyroscope.Start(pyroscope.Config{ApplicationName: ..., ServerAddress: ..., ProfileTypes: []pyroscope.ProfileType{pyroscope.ProfileCPU, pyroscope.ProfileAllocSpace, pyroscope.ProfileInuseSpace}})` returns a profiler; call its `Stop()` during shutdown.

## Alerting rules

| Severity   | Action       | `for:`     | Examples                                             |
| ---------- | ------------ | ---------- | ---------------------------------------------------- |
| `critical` | Page on-call | 2m to 5m   | Service down, error ratio above 5%, fast budget burn |
| `warning`  | Ticket       | 10m to 30m | P99 high, pool above 80%, goroutine growth           |

- Alert on symptoms users feel (error ratio, latency, saturation), not on causes.
- Every non-binary alert has a `for:` duration; without it one bad scrape fires the alert. `for: 0m` is only for binary conditions such as `up == 0`.
- Use `rate()`, never `irate()`, in alert expressions.
- Alert on a ratio, not on a raw error rate: `errors / total > 0.01`.
- Add a traffic alert for silence (zero requests, zero orders for 30m); an error-ratio alert cannot fire when nothing arrives.
- The Go client exports runtime metrics (`go_goroutines`, `go_gc_duration_seconds`, `go_threads`, `process_*`) with the default registry. The thresholds below are starting points; set them from the service's own baseline.

```yaml
groups:
  - name: orders
    rules:
      - alert: HighErrorRatio
        expr: sum(rate(orders_http_requests_total{status=~"5.."}[5m])) / sum(rate(orders_http_requests_total[5m])) > 0.01
        for: 5m
        labels: {severity: critical}
      - alert: HighLatencyP99
        expr: histogram_quantile(0.99, sum by (le) (rate(orders_http_request_duration_seconds_bucket[5m]))) > 2
        for: 5m
        labels: {severity: warning}
      - alert: GoroutineGrowth
        expr: go_goroutines > 1000
        for: 10m
        labels: {severity: warning}
      - alert: HighGCPause
        expr: go_gc_duration_seconds{quantile="1"} > 0.1
        for: 5m
        labels: {severity: warning}
      - alert: HighThreadCount
        expr: go_threads > 500
        for: 5m
        labels: {severity: warning}
```

For services with an SLO, replace fixed thresholds with multi-window burn-rate alerts. Each alert requires both windows to exceed the threshold: the long window proves the burn is sustained, the short one makes the alert stop soon after recovery. Values for a 99.9% SLO over 30 days (0.1% budget):

| Burn rate | Long window | Short window | Error ratio threshold | Severity   |
| --------- | ----------- | ------------ | --------------------- | ---------- |
| 14.4      | 1h          | 5m           | 0.0144                | `critical` |
| 6         | 6h          | 30m          | 0.006                 | `critical` |
| 1         | 3d          | 6h           | 0.001                 | `warning`  |

```promql
(sum(rate(orders_http_requests_total{status=~"5.."}[1h])) / sum(rate(orders_http_requests_total[1h])) > 0.0144)
and
(sum(rate(orders_http_requests_total{status=~"5.."}[5m])) / sum(rate(orders_http_requests_total[5m])) > 0.0144)
```

Rules for dependencies (PostgreSQL, Redis, Kafka, Kubernetes, reverse proxies) exist ready-made in the awesome-prometheus-alerts collection. They need the matching exporter deployed, and their thresholds adapted.

## Dashboards

Community Grafana dashboards for the default Go collector metrics. Import by ID under Dashboards, New, Import.

| ID    | Dashboard                   | Use                                                       |
| ----- | --------------------------- | --------------------------------------------------------- |
| 21221 | Go Host and Runtime Metrics | Default view of one service with its host                 |
| 6671  | Go Processes                | Compare services or replicas, for example during a deploy |
| 10826 | Go Metrics                  | Memory and GC investigation of one service                |

A service dashboard has one row per RED signal, built from the queries kept in the metric comments, plus saturation gauges for each pool and queue.

## Product analytics and RUM

Backend responsibilities when the product uses an analytics platform or a customer data platform.

- The identity key is the internal, immutable user ID, never the email address. An email is mutable (history splits when it changes) and is personal data sent to every vendor in the pipeline.
- Check the user's analytics consent before sending any event, server-side included.
- Track business events where they are decided (payment completed, plan upgraded) so they do not depend on the browser.
- Event properties carry no personal data, and event names are a closed set defined as constants.
- SDK clients buffer. Call `Close()` during graceful shutdown, and handle the error that `Enqueue` returns.
- Tracking must never fail the business operation: log the failure at Warn and continue.
- To join a browser session with a backend trace, copy the session ID header onto the current span as an attribute.
- Erasure and export requests must reach every system that holds user data: the database, the analytics platform and the customer data platform. Use each vendor's deletion API.
- Per-event pricing scales with traffic. Drop low-value events on the server before they reach the vendor.

## Review checklist

- Logs: `slog` with constant messages and attributes; `Context` variants used; no secrets or personal data; each error logged once, by its handler.
- Metrics: counter and duration histogram for each endpoint and dependency; names follow the pattern with base units; no unbounded label; queries in the comment above the declaration.
- Traces: spans at boundaries, ended with `defer`; `RecordError` and `SetStatus` on failure; `ctx` passed to every downstream call; propagator set.
- Shutdown: tracer provider, profiler and analytics clients are flushed with a bounded context.
- Alerts and dashboards exist for the new metrics, with `for:` durations and severities.
- pprof and `/metrics` are not reachable from the public listener.

## Related

`references/errors.md`, `references/context.md`, `references/profiling.md`, `references/performance.md`, `references/troubleshooting.md`, `references/security.md`, `references/samber-slog.md`, `references/samber-oops.md`.

## Sources

- <https://pkg.go.dev/log/slog>
- <https://prometheus.io/docs/practices/naming/>
- <https://opentelemetry.io/docs/languages/go/>
- <https://sre.google/workbook/alerting-on-slos/>
- <https://samber.github.io/awesome-prometheus-alerts/>
