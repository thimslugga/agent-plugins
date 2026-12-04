# gRPC

Applies when the project exposes or calls a gRPC API, or already imports `google.golang.org/grpc`. Covers proto layout and code generation, server and client setup, interceptors, status codes, deadlines, streaming, health and reflection, and tests with `bufconn`. Do not add gRPC to a project whose callers are served by plain HTTP and JSON.

## Contents

- [Packages and tools](#packages-and-tools)
- [Proto layout and conventions](#proto-layout-and-conventions)
- [Code generation](#code-generation)
- [Server](#server)
- [Interceptors](#interceptors)
- [Status codes and error mapping](#status-codes-and-error-mapping)
- [Client](#client)
- [Deadlines and cancellation](#deadlines-and-cancellation)
- [Streaming](#streaming)
- [Health and reflection](#health-and-reflection)
- [Security](#security)
- [Tuning](#tuning)
- [Testing with bufconn](#testing-with-bufconn)
- [Review checklist](#review-checklist)

## Packages and tools

| Concern                  | Package or tool                                                    |
| ------------------------ | ------------------------------------------------------------------ |
| Runtime                  | `google.golang.org/grpc`                                           |
| Codegen plugins          | `protoc-gen-go`, `protoc-gen-go-grpc`, driven by `buf` or `protoc` |
| Errors                   | `google.golang.org/grpc/status`, `google.golang.org/grpc/codes`    |
| Structured error details | `google.golang.org/genproto/googleapis/rpc/errdetails`             |
| Interceptor chaining     | `grpc.ChainUnaryInterceptor`, `grpc.ChainStreamInterceptor`        |
| Metadata                 | `google.golang.org/grpc/metadata`                                  |
| TLS, per-RPC credentials | `google.golang.org/grpc/credentials`                               |
| Health                   | `google.golang.org/grpc/health`, `.../health/grpc_health_v1`       |
| Reflection               | `google.golang.org/grpc/reflection`                                |
| In-memory test transport | `google.golang.org/grpc/test/bufconn`                              |

Write interceptors by hand first; they are short. Reach for `github.com/grpc-ecosystem/go-grpc-middleware` only when the project already uses it.

Treat gRPC as transport. Handlers decode the request, call domain code, and map the result to a response or a status. No business rules and no SQL in handlers.

## Proto layout and conventions

```text
proto/
├── user/v1/
│   ├── user.proto          # messages
│   └── user_service.proto  # service RPCs
├── order/v1/
│   └── ...
└── shared/v1/
    └── common.proto        # pagination, shared enums
gen/                        # generated Go, never hand-edited
```

```protobuf
syntax = "proto3";
package mycompany.user.v1;
option go_package = "github.com/mycompany/myservice/gen/user/v1;userv1";

service UserService {
  rpc GetUser(GetUserRequest) returns (GetUserResponse);
  rpc ListUsers(ListUsersRequest) returns (ListUsersResponse);
}

message GetUserRequest { string user_id = 1; }
message GetUserResponse { User user = 1; }
```

- List RPCs paginate with `page_size`/`page_token` in the request and `next_page_token` in the response.
- One directory per domain and version (`user/v1`). A breaking change gets `v2`, not an edit to `v1`.
- Every RPC takes its own `XxxRequest` and returns its own `XxxResponse`. A bare scalar or a shared message cannot gain a field later.
- `go_package` is `"import/path;alias"`; the alias is the Go package name, lowercase with the version suffix (`userv1`).
- Never reuse or renumber a field tag. Remove a field by marking its number and name `reserved`.
- Generate into `gen/`, separate from hand-written code.

## Code generation

Install the plugins (pin versions in CI rather than `@latest`):

```bash
go install google.golang.org/protobuf/cmd/protoc-gen-go@latest
go install google.golang.org/grpc/cmd/protoc-gen-go-grpc@latest
```

Default to `buf` when the project has more than a couple of proto files: one config covers generation, lint and breaking-change detection. Use plain `protoc` when the project already does, or for a single file.

`buf.yaml`:

```yaml
version: v2
modules:
  - path: proto
lint:
  use:
    - STANDARD
breaking:
  use:
    - FILE
```

`buf.gen.yaml`:

```yaml
version: v2
plugins:
  - remote: buf.build/protocolbuffers/go
    out: gen
    opt: paths=source_relative
  - remote: buf.build/grpc/go
    out: gen
    opt: paths=source_relative
```

```bash
buf generate                              # generate from buf.gen.yaml
buf lint                                  # lint proto files
buf breaking --against '.git#branch=main' # fail on incompatible changes
buf build                                 # check that protos compile
buf dep update                            # update proto dependencies
```

`protoc` equivalent:

```bash
protoc -I proto -I third_party \
    --go_out=gen --go_opt=paths=source_relative \
    --go-grpc_out=gen --go-grpc_opt=paths=source_relative \
    proto/user/v1/*.proto
```

`paths=source_relative` mirrors the proto tree under the output directory instead of the `go_package` import path; `-I` adds an import root for proto dependencies.

- Run `buf lint` and `buf breaking` in CI. Regenerate and fail on a diff so `gen/` never drifts from the protos.
- Implementations embed `userv1.UnimplementedUserServiceServer` by value, never `UnsafeUserServiceServer`. Adding an RPC to the proto then compiles and returns `Unimplemented` instead of breaking every implementation.

## Server

```go
func run(ctx context.Context, lis net.Listener, svc *userServer) error {
	srv := grpc.NewServer(
		grpc.ChainUnaryInterceptor(recoverUnary, logUnary, authUnary),
		grpc.ChainStreamInterceptor(recoverStream),
	)
	userv1.RegisterUserServiceServer(srv, svc)

	hs := health.NewServer()
	healthpb.RegisterHealthServer(srv, hs)

	errc := make(chan error, 1)
	go func() { errc <- srv.Serve(lis) }()

	select {
	case err := <-errc:
		return fmt.Errorf("serve: %v", err)
	case <-ctx.Done():
	}

	hs.Shutdown() // report NOT_SERVING so load balancers stop sending traffic
	stopped := make(chan struct{})
	go func() {
		srv.GracefulStop()
		close(stopped)
	}()
	select {
	case <-stopped:
	case <-time.After(15 * time.Second):
		srv.Stop() // long streams never drain on their own
	}
	return nil
}
```

- Drive `ctx` from `signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)`.
- `GracefulStop` waits for in-flight RPCs with no upper bound. Always pair it with a timeout that falls back to `Stop`.
- A panic in a handler kills the whole process; grpc-go does not recover. Install a recovery interceptor first in the chain.
- Handlers run concurrently, one goroutine per RPC. Server state needs the same synchronization as any shared state.

## Interceptors

The first interceptor passed to `ChainUnaryInterceptor` is the outermost. Order: recovery, then logging/metrics/tracing, then auth, then validation.

```go
func recoverUnary(ctx context.Context, req any, info *grpc.UnaryServerInfo, handler grpc.UnaryHandler) (resp any, err error) {
	defer func() {
		if r := recover(); r != nil {
			slog.ErrorContext(ctx, "panic in handler", "method", info.FullMethod, "panic", r, "stack", string(debug.Stack()))
			err = status.Error(codes.Internal, "internal error")
		}
	}()
	return handler(ctx, req)
}

func logUnary(ctx context.Context, req any, info *grpc.UnaryServerInfo, handler grpc.UnaryHandler) (any, error) {
	start := time.Now()
	resp, err := handler(ctx, req)
	slog.InfoContext(ctx, "rpc", "method", info.FullMethod, "code", status.Code(err).String(), "duration", time.Since(start))
	return resp, err
}

func authUnary(ctx context.Context, req any, info *grpc.UnaryServerInfo, handler grpc.UnaryHandler) (any, error) {
	md, _ := metadata.FromIncomingContext(ctx)
	tokens := md.Get("authorization") // metadata keys are lowercase
	if len(tokens) == 0 {
		return nil, status.Error(codes.Unauthenticated, "missing credentials")
	}
	user, err := verify(ctx, tokens[0])
	if err != nil {
		return nil, status.Error(codes.Unauthenticated, "invalid credentials")
	}
	return handler(withUser(ctx, user), req)
}
```

- Unary interceptors do not run for streaming RPCs. Every cross-cutting concern needs a stream twin with the signature `func(srv any, ss grpc.ServerStream, info *grpc.StreamServerInfo, handler grpc.StreamHandler) error`.
- To change the context of a stream, wrap `grpc.ServerStream` in a struct that embeds it and overrides `Context()`.
- Exempt the health service (`/grpc.health.v1.Health/Check`) from auth by matching `info.FullMethod`.
- Client side: `grpc.WithChainUnaryInterceptor` and `grpc.WithChainStreamInterceptor`. Attach outgoing metadata (tokens, trace IDs) with `metadata.AppendToOutgoingContext(ctx, "authorization", "Bearer "+token)`.

## Status codes and error mapping

Every error leaving a handler is a `status` error with a deliberate code. A plain `error` reaches the client as `codes.Unknown`, and clients choose between retry, fail and degrade by code.

| Code                 | Use when                                     | Client retries?             |
| -------------------- | -------------------------------------------- | --------------------------- |
| `InvalidArgument`    | Malformed input, independent of system state | No                          |
| `NotFound`           | Entity does not exist                        | No                          |
| `AlreadyExists`      | Create conflicts with an existing entity     | No                          |
| `FailedPrecondition` | System is not in the state the call requires | No, not until state changes |
| `PermissionDenied`   | Caller is known but not allowed              | No                          |
| `Unauthenticated`    | Missing or invalid credentials               | No                          |
| `ResourceExhausted`  | Rate limit or quota exceeded                 | After backoff               |
| `Unavailable`        | Transient failure, safe to retry             | Yes                         |
| `DeadlineExceeded`   | The deadline passed                          | Caller decides              |
| `Canceled`           | The caller canceled                          | No                          |
| `Internal`           | Bug or broken invariant                      | No                          |

Map domain errors to codes in one place, at the transport boundary:

```go
func toStatus(ctx context.Context, err error) error {
	switch {
	case err == nil:
		return nil
	case errors.Is(err, user.ErrNotFound):
		return status.Error(codes.NotFound, "user not found")
	case errors.Is(err, user.ErrEmailTaken):
		return status.Error(codes.AlreadyExists, "email already registered")
	case errors.Is(err, context.Canceled), errors.Is(err, context.DeadlineExceeded):
		return status.FromContextError(err).Err()
	default:
		slog.ErrorContext(ctx, "unhandled error", "err", err)
		return status.Error(codes.Internal, "internal error")
	}
}
```

- The status message crosses a trust boundary. Format with `%v`, never put raw database or upstream error text into it; log the detail and return a generic `Internal`.
- Do not use `Internal` as a catch-all. A wrong code breaks retry logic: `Unavailable` triggers retries, `InvalidArgument` must not.
- Field-level validation errors: attach `errdetails.BadRequest` with `status.New(codes.InvalidArgument, "invalid request").WithDetails(&errdetails.BadRequest{...})`, then return `st.Err()`.
- Do not forward a downstream service's status unchanged. Its `NotFound` or `PermissionDenied` usually means something different to your caller; translate it.
- Client side: `status.Code(err)` for the code, `status.FromError(err)` for message and details. Compare codes; never match on message text.

## Client

```go
conn, err := grpc.NewClient("dns:///user-service:50051",
	grpc.WithTransportCredentials(creds),
	grpc.WithDefaultServiceConfig(`{
		"loadBalancingPolicy": "round_robin",
		"methodConfig": [{
			"name": [{"service": ""}],
			"timeout": "5s",
			"retryPolicy": {
				"maxAttempts": 3,
				"initialBackoff": "0.1s",
				"maxBackoff": "1s",
				"backoffMultiplier": 2,
				"retryableStatusCodes": ["UNAVAILABLE"]
			}
		}]
	}`),
)
if err != nil {
	return nil, fmt.Errorf("create user client: %v", err)
}
client := userv1.NewUserServiceClient(conn)
```

- `grpc.NewClient` does not connect; the first RPC does. Use it in place of `grpc.Dial`/`grpc.DialContext`.
- One `*grpc.ClientConn` per target, created at startup, shared by all goroutines, closed at shutdown. HTTP/2 multiplexes RPCs; a connection per request wastes TCP and TLS handshakes.
- The default load-balancing policy is `pick_first`: one backend takes all traffic. For a Kubernetes headless service use the `dns:///` scheme with `round_robin`.
- Retry only idempotent methods, and only on `UNAVAILABLE`. Scope `retryPolicy` to named methods when the service has non-idempotent RPCs.
- Depend on the generated client through a small interface declared at the consumer, listing only the RPCs that consumer calls.

## Deadlines and cancellation

- Every client call carries a deadline: `ctx, cancel := context.WithTimeout(ctx, 2*time.Second)` with `defer cancel()`. Without one, a slow upstream pins goroutines and streams indefinitely. The service-config `timeout` is a backstop, not a substitute.
- Deadlines and cancellation propagate over the wire. Pass the handler's `ctx` to every downstream call (gRPC, SQL, HTTP) so abandoned work stops.
- Do not start from `context.Background()` inside a handler. Work that must outlive the RPC gets `context.WithoutCancel(ctx)` and its own timeout.
- Long handlers check `ctx.Err()` between steps and return `status.FromContextError(ctx.Err()).Err()`.
- Give each hop a budget smaller than what it received, so the caller's deadline does not fire first on every failure.

## Streaming

| Pattern          | Use for                                                            |
| ---------------- | ------------------------------------------------------------------ |
| Server streaming | Server sends a sequence: large result sets, log tailing, watches   |
| Client streaming | Client sends a sequence, server answers once: upload, batch ingest |
| Bidirectional    | Both sides send independently: chat, sync                          |

Prefer a stream over one very large message: it avoids the per-message size limit and bounds memory. Do not use a stream where a unary call fits; streams complicate load balancing, retries and observability.

```go
func (s *userServer) ListUsers(req *userv1.ListUsersRequest, stream grpc.ServerStreamingServer[userv1.User]) error {
	for u, err := range s.store.Users(stream.Context()) {
		if err != nil {
			return toStatus(stream.Context(), err)
		}
		if err := stream.Send(u); err != nil {
			return err // client gone or deadline passed
		}
	}
	return nil
}
```

- Generated stream types depend on the `protoc-gen-go-grpc` version: 1.5+ emits generic `grpc.ServerStreamingServer[T]`, `grpc.ClientStreamingServer[Req, Res]`, `grpc.BidiStreamingServer[Req, Res]`; older output uses `UserService_ListUsersServer`. Match what `gen/` contains.
- The stream's context is `stream.Context()`. Returning from the handler ends the stream; the returned error becomes its status.
- Server side of a client stream: loop on `Recv()` until `io.EOF`, then `SendAndClose(resp)`.
- Client side: read until `Recv()` returns `io.EOF` (clean end) or another error (the final status). A client that stops reading early must cancel the context, or the stream and its goroutine leak.
- Client side of client and bidi streams: call `CloseSend()` (or `CloseAndRecv()`) when done sending.
- One goroutine may call `Send` while another calls `Recv`, but neither method is safe for concurrent calls with itself. Funnel sends through one goroutine.
- Every goroutine a stream handler starts must exit when `stream.Context()` is done.

## Health and reflection

- Register `grpc_health_v1` on every server. Kubernetes gRPC probes and load balancers depend on it; without it pods are killed or receive traffic before they are ready.
- `health.NewServer()` reports `SERVING` for the empty service name. Set per-service state with `hs.SetServingStatus("mycompany.user.v1.UserService", healthpb.HealthCheckResponse_NOT_SERVING)` while a dependency is down, and call `hs.Shutdown()` before `GracefulStop`.
- Reflection (`reflection.Register(srv)`) lets `grpcurl` and similar tools discover the API. Enable it in development and staging only; in production it publishes the full API surface. Gate it behind configuration.

## Security

- TLS in production, always: credentials travel in metadata. Server `grpc.Creds(credentials.NewTLS(tlsCfg))`, client `grpc.WithTransportCredentials(credentials.NewTLS(tlsCfg))`.
- `insecure.NewCredentials()` is for tests and for traffic already encrypted by a service mesh sidecar.
- Service-to-service auth: mTLS (`tls.Config{ClientAuth: tls.RequireAndVerifyClientCert, ClientCAs: pool}`) or delegate to the mesh.
- End-user auth: the client sends a token through `credentials.PerRPCCredentials` (return `true` from `RequireTransportSecurity`); the server validates it in the auth interceptor.
- Validate every request field in the handler or a validation interceptor before it reaches domain code.

## Tuning

| Setting                                                            | Purpose                                             | Typical value                         |
| ------------------------------------------------------------------ | --------------------------------------------------- | ------------------------------------- |
| `keepalive.ServerParameters.Time`                                  | Ping interval on idle connections                   | 30s                                   |
| `keepalive.ServerParameters.Timeout`                               | Wait for the ping ack                               | 10s                                   |
| `grpc.MaxRecvMsgSize` (server), `grpc.MaxCallRecvMsgSize` (client) | Raise the 4 MB receive limit                        | 16 MB, only for RPCs that need it     |
| Several `ClientConn`s to one target                                | Very high load or heavy streaming on one connection | Profile first; most services need one |

Client keepalive pings faster than the server's `keepalive.EnforcementPolicy.MinTime` (default 5 minutes) make the server close the connection with `GOAWAY` and `too_many_pings`. Set `grpc.KeepaliveEnforcementPolicy` on the server whenever clients set `grpc.WithKeepaliveParams`.

## Testing with bufconn

`bufconn` is an in-memory listener. Tests run the real server and a real client, so serialization, interceptors, metadata and status codes are all exercised with no port.

```go
func newTestClient(t *testing.T, svc userv1.UserServiceServer, opts ...grpc.ServerOption) userv1.UserServiceClient {
	t.Helper()
	lis := bufconn.Listen(1 << 20)

	srv := grpc.NewServer(opts...)
	userv1.RegisterUserServiceServer(srv, svc)
	go func() {
		if err := srv.Serve(lis); err != nil {
			t.Errorf("serve: %v", err)
		}
	}()
	t.Cleanup(srv.Stop)

	conn, err := grpc.NewClient("passthrough:///bufconn",
		grpc.WithContextDialer(func(ctx context.Context, _ string) (net.Conn, error) {
			return lis.DialContext(ctx)
		}),
		grpc.WithTransportCredentials(insecure.NewCredentials()),
	)
	if err != nil {
		t.Fatalf("new client: %v", err)
	}
	t.Cleanup(func() {
		if err := conn.Close(); err != nil {
			t.Errorf("close conn: %v", err)
		}
	})
	return userv1.NewUserServiceClient(conn)
}
```

- The `passthrough:///` scheme is required: `grpc.NewClient` defaults to the DNS resolver, which cannot resolve a made-up name.
- Pass the production interceptor chain through `opts` to test auth, recovery and logging end to end.
- Assert status codes for every error path, table-driven:

```go
tests := []struct {
	name string
	req  *userv1.GetUserRequest
	want codes.Code
}{
	{"empty id", &userv1.GetUserRequest{}, codes.InvalidArgument},
	{"unknown id", &userv1.GetUserRequest{UserId: "nope"}, codes.NotFound},
}
for _, tt := range tests {
	t.Run(tt.name, func(t *testing.T) {
		_, err := client.GetUser(t.Context(), tt.req)
		if got := status.Code(err); got != tt.want {
			t.Errorf("GetUser() code = %s, want %s (err: %v)", got, tt.want, err)
		}
	})
}
```

- Server stream: call `Recv()` until `io.EOF`, collect, compare. Client stream: `Send` each item, then check `CloseAndRecv()`.
- Metadata and auth: once without the header expecting `Unauthenticated`, once with `metadata.NewOutgoingContext(ctx, metadata.Pairs("authorization", "Bearer valid-token"))`.
- Deadlines: a handler that blocks on `ctx.Done()`, a client context with a 50 ms timeout, expect `DeadlineExceeded`.
- Compare proto messages with `proto.Equal`, not `reflect.DeepEqual` or `==`; generated structs carry internal state.
- Tests against a deployed server or real dependencies go behind `//go:build integration`, run with `go test -tags=integration ./...`.

## Review checklist

- [ ] Every handler error is a `status` error with a specific code; no internal error text in messages.
- [ ] Every client call has a deadline; handlers pass `ctx` downstream.
- [ ] One shared `ClientConn` per target, created with `grpc.NewClient`.
- [ ] Recovery interceptor installed first; stream twins exist for unary interceptors.
- [ ] Health service registered; shutdown is `GracefulStop` with a timeout fallback to `Stop`.
- [ ] Reflection is off in production; TLS is on.
- [ ] Services embed `Unimplemented*Server`; RPCs use dedicated request and response messages.
- [ ] Streams: no concurrent `Send`, clients drain or cancel, handler goroutines stop with the stream context.
- [ ] `gen/` is reproducible: `buf lint`, `buf breaking` and a regenerate-and-diff step run in CI.

## Related

`references/context.md`, `references/errors.md`, `references/observability.md`, `references/security.md`, `references/testing.md`, `references/openapi-swagger.md`

## Sources

- <https://grpc.io/docs/languages/go/>
- <https://pkg.go.dev/google.golang.org/grpc>
- <https://grpc.io/docs/guides/status-codes/>
- <https://buf.build/docs/>
