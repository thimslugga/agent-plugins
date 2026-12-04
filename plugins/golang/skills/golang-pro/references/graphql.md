# GraphQL

Applies when the project exposes a GraphQL API or already imports `github.com/99designs/gqlgen` or `github.com/graph-gophers/graphql-go`. Covers library choice, schema rules, gqlgen and graphql-go specifics, dataloaders, query limits, error handling, subscriptions and tests. Do not add GraphQL where a handful of REST or gRPC endpoints serves the callers.

## Contents

- [Library choice](#library-choice)
- [Schema design](#schema-design)
- [Resolvers](#resolvers)
- [N+1 and dataloaders](#n1-and-dataloaders)
- [Authentication and authorization](#authentication-and-authorization)
- [gqlgen](#gqlgen)
- [graphql-go](#graphql-go)
- [Query limits and introspection](#query-limits-and-introspection)
- [Error handling](#error-handling)
- [Subscriptions](#subscriptions)
- [Testing](#testing)
- [Review checklist](#review-checklist)

## Library choice

An existing project keeps the library it has. For a new server:

| Library                               | Model                         | Checked at             | Build step                | Choose when                                                                                 |
| ------------------------------------- | ----------------------------- | ---------------------- | ------------------------- | ------------------------------------------------------------------------------------------- |
| `github.com/99designs/gqlgen`         | Schema-first, code generation | Compile time           | `go tool gqlgen generate` | Default. Large schemas, Apollo Federation, file uploads, generated typed resolvers          |
| `github.com/graph-gophers/graphql-go` | Schema-first, reflection      | Schema parse (startup) | None                      | Small or medium schema where a codegen step is unwanted, or the schema is built at run time |
| `github.com/graphql-go/graphql`       | Code-first                    | Run time               | None                      | Only when already in use: verbose, no SDL                                                   |

Federation, file uploads and a WebSocket transport are built into gqlgen and manual with graphql-go. In this file "graphql-go" means `graph-gophers/graphql-go`.

## Schema design

```graphql
type User {
  id: ID!            # opaque ID scalar, never Int
  email: String!     # non-null: the server can always produce it
  bio: String        # nullable: may be unset
  posts(first: Int = 10, after: String): PostConnection!
}

type CreateUserPayload {
  user: User
  errors: [UserError!]!
}
```

- Nullability: mark a field `!` only when the server can always return it. An error on a non-null field nulls the nearest nullable parent, so one failed lookup can blank a whole subtree; an error on a nullable field nulls only that field.
- The reverse mistake costs clients: data that is always present but declared nullable forces a null check at every use.
- IDs are `ID`, opaque strings. An `Int` ID leaks storage details and breaks client caches.
- Lists that can grow use Relay cursor connections (`Connection`, `Edge`, `PageInfo`), not offset pagination. Cursors stay stable under concurrent writes.
- Mutations return a payload type carrying the result plus a typed `errors` list. Business failures (validation, conflicts) go there; the top-level `errors` array is for faults the client cannot act on field by field.

## Resolvers

- Resolvers are transport. They convert GraphQL input to a domain call and the domain result to a GraphQL type. No SQL and no business rules in resolvers.
- One resolver type per GraphQL type (`queryResolver`, `userResolver`), not one struct with every field of the schema.
- Dependencies (services, stores) are fields on the root resolver set at startup. Request-scoped values (identity, dataloaders) travel in `ctx`.
- Every resolver takes `ctx` and passes it down; the client disconnecting cancels it.

## N+1 and dataloaders

A child resolver such as `User.posts` runs once per parent. With a direct query inside, 50 users cost 51 queries. A dataloader collects the keys requested during a short window and issues one batched query.

- Create dataloaders per request, in HTTP middleware. A loader also caches; a package-level loader serves stale data and can leak one user's data to another.
- The batch function returns results in the same order and length as the keys, with a per-key error or empty value for misses.
- A wait of 1 to 2 ms lets sibling resolvers register keys before the batch fires.
- Resolvers for batched fields call the loader, never the store.

```go
type loadersKey struct{}

type Loaders struct {
	PostsByUserID *dataloadgen.Loader[string, []*domain.Post]
}

func LoaderMiddleware(store *Store, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		l := &Loaders{
			PostsByUserID: dataloadgen.NewLoader(store.PostsByUserIDs, dataloadgen.WithWait(time.Millisecond)),
		}
		next.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), loadersKey{}, l)))
	})
}

// PostsByUserIDs has the batch signature:
// func(ctx context.Context, ids []string) ([][]*domain.Post, []error)

func (r *userResolver) Posts(ctx context.Context, obj *model.User) ([]*model.Post, error) {
	posts, err := loadersFrom(ctx).PostsByUserID.Load(ctx, obj.ID)
	if err != nil {
		return nil, err
	}
	return toModelPosts(posts), nil
}
```

Loader libraries: `github.com/vikstrous/dataloadgen` (generic, shown above) with gqlgen; `github.com/graph-gophers/dataloader` with graphql-go (`dataloader.NewBatchedLoader`, keys as `dataloader.StringKey`, `Load` returns a thunk to call). A dataloader is a dependency with a real job here; do not hand-roll one.

## Authentication and authorization

Two layers:

1. HTTP middleware validates the token and stores the identity in `ctx` under an unexported key type. Reject with 401 only when every operation requires a login; otherwise store "anonymous" and let field rules decide.
2. Field-level rules: schema directives in gqlgen, explicit checks at the top of the resolver in graphql-go. Keep the policy decision in the domain layer when it depends on the data being accessed.

WebSocket subscriptions do not pass through per-request header middleware the same way; authenticate in the connection init hook (see [Subscriptions](#subscriptions)).

## gqlgen

```bash
go run github.com/99designs/gqlgen init          # scaffold a new project
go get -tool github.com/99designs/gqlgen@latest  # pin the generator in go.mod
go tool gqlgen generate                          # after every schema change
```

- Regenerate after every `.graphql` or `gqlgen.yml` change; a stale build fails with resolver interface mismatches. Add `//go:generate go tool gqlgen generate` next to the root resolver and run a regenerate-and-diff check in CI.
- Never edit `generated.go` or `models_gen.go`; generation overwrites them. To change a model, bind your own type.

`gqlgen.yml`:

```yaml
schema:
  - graph/schema/*.graphql

exec:
  filename: graph/generated.go
  package: graph

model:
  filename: graph/model/models_gen.go
  package: model

resolver:
  layout: follow-schema          # one resolver file per schema file
  dir: graph
  package: graph
  filename_template: "{name}.resolvers.go"

autobind:
  - github.com/me/app/internal/domain

models:
  User:
    model: github.com/me/app/internal/domain.User
    fields:
      posts:
        resolver: true           # dedicated resolver method, required for dataloader fields

omit_slice_element_pointers: true
struct_fields_always_pointers: false
resolvers_always_return_pointers: true
```

| Key                                                                                                | Effect                                                                                                          |
| -------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| `autobind`                                                                                         | Reuse Go structs from a package for GraphQL types with matching names; fields match by name, case-insensitively |
| `models.<Type>.model`                                                                              | Back one GraphQL type with a specific Go type                                                                   |
| `models.<Type>.fields.<field>.resolver: true`                                                      | Generate a resolver method instead of reading the struct field. Needed for any batched or computed field        |
| `struct_fields_always_pointers`, `resolvers_always_return_pointers`, `omit_slice_element_pointers` | Choose `*T` or `T` in generated code; set once to match the domain types                                        |

Resolver wiring: you own `graph/resolver.go`; generated per-type resolvers embed it. `obj` is the parent object.

```go
type Resolver struct {
	users *user.Service
}

type userResolver struct{ *Resolver }

func (r *userResolver) Posts(ctx context.Context, obj *model.User) ([]*model.Post, error)
```

Directive for field authorization:

```graphql
directive @hasRole(role: Role!) on FIELD_DEFINITION

type Query {
  adminStats: Stats! @hasRole(role: ADMIN)
}
```

```go
func HasRole(ctx context.Context, obj any, next graphql.Resolver, role model.Role) (any, error) {
	u, ok := auth.UserFromContext(ctx)
	if !ok || u.Role != role {
		return nil, &gqlerror.Error{
			Message:    "access denied",
			Extensions: map[string]any{"code": "FORBIDDEN"},
		}
	}
	return next(ctx)
}

cfg := graph.Config{Resolvers: &graph.Resolver{}}
cfg.Directives.HasRole = HasRole
```

Production handler. Build it with `handler.New` and explicit transports, so nothing is enabled by default:

```go
srv := handler.New(graph.NewExecutableSchema(cfg))
srv.AddTransport(transport.Options{})
srv.AddTransport(transport.GET{})
srv.AddTransport(transport.POST{})
srv.AddTransport(transport.MultipartForm{MaxUploadSize: 10 << 20, MaxMemory: 5 << 20})

srv.SetQueryCache(lru.New[*ast.QueryDocument](1000))
srv.Use(extension.AutomaticPersistedQuery{Cache: lru.New[string](100)})
srv.Use(extension.FixedComplexityLimit(200))
if cfgEnv.IntrospectionEnabled {
	srv.Use(extension.Introspection{})
}

mux.Handle("/query", AuthMiddleware(LoaderMiddleware(store, srv)))
```

- Hooks for logging, tracing and timing: `srv.AroundOperations(func(ctx context.Context, next graphql.OperationHandler) graphql.ResponseHandler)` per operation, `srv.AroundFields(func(ctx context.Context, next graphql.Resolver) (any, error))` per field. Keep `AroundFields` cheap; it runs for every field of every response.
- File uploads: `scalar Upload` in the schema; the resolver receives `graphql.Upload` (`File`, `Filename`, `Size`, `ContentType`). Always set `MaxUploadSize`.
- Federation v2: add `federation: {filename: graph/federation.go, version: 2}` to `gqlgen.yml`, declare `extend schema @link(url: "https://specs.apollo.dev/federation/v2.3", import: ["@key", "@shareable", "@external"])`, mark entities with `@key(fields: "id")`, and implement the generated entity resolver (`FindUserByID`).

## graphql-go

```go
schema := graphql.MustParseSchema(sdl, &RootResolver{users: users},
	graphql.MaxDepth(10),
	graphql.MaxParallelism(10),
	graphql.UseFieldResolvers(),
)
mux.Handle("/graphql", &relay.Handler{Schema: schema})
```

- `MustParseSchema` panics on invalid SDL or any resolver mismatch. Call it once at startup so a bad schema stops the deploy, never lazily on a request path. Use `graphql.ParseSchema` where a returned error is easier to handle.
- One exported method per schema field; names match case-insensitively. `graphql.UseFieldResolvers()` also resolves from exported struct fields.
- Arguments arrive as one struct parameter: `func (r *QueryResolver) User(ctx context.Context, args struct{ ID graphql.ID }) (*UserResolver, error)`.
- Return resolver wrapper types (`*UserResolver`), not storage structs, so the GraphQL projection stays separate from persistence.

Type mapping (a mismatch is a schema parse error):

| GraphQL             | Go                                                                                                                           | Note                                                                                                  |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `ID`                | `graphql.ID`                                                                                                                 | String type                                                                                           |
| `Int`               | `int32`                                                                                                                      | Not `int`                                                                                             |
| `Float`             | `float64`                                                                                                                    |                                                                                                       |
| `String`, `Boolean` | `string`, `bool`                                                                                                             |                                                                                                       |
| `T!`                | `T`                                                                                                                          |                                                                                                       |
| nullable `T`        | `*T`                                                                                                                         | Applies to arguments too: a nullable argument declared without `*` fails when the client sends `null` |
| `[T!]!`             | `[]T` or `[]*TResolver`                                                                                                      |                                                                                                       |
| Enum                | String type                                                                                                                  |                                                                                                       |
| Custom scalar       | Type with `ImplementsGraphQLType(name string) bool`, `UnmarshalGraphQL(input any) error` and `MarshalJSON() ([]byte, error)` |                                                                                                       |
| Interface, union    | Resolver with one `ToTypeName() (*TypeNameResolver, bool)` method per concrete type                                          |                                                                                                       |

```go
type SearchResultResolver struct{ result any }

func (r *SearchResultResolver) ToUser() (*UserResolver, bool) {
	u, ok := r.result.(*domain.User)
	return &UserResolver{user: u}, ok
}
```

- Tracing: `graphql.Tracer(otel.DefaultTracer())` from `github.com/graph-gophers/graphql-go/trace/otel` emits spans per request, validation and field.
- A panic in a resolver is recovered by the library and returned as a GraphQL error.

## Query limits and introspection

A GraphQL endpoint lets the client choose the cost of the request. Limits are mandatory on any server reachable by untrusted clients.

| Control               | gqlgen                                                                             | graphql-go                                                                                                                                                                                             |
| --------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Cost cap              | `srv.Use(extension.FixedComplexityLimit(200))`                                     | `graphql.MaxDepth(10)`                                                                                                                                                                                 |
| Field concurrency     |                                                                                    | `graphql.MaxParallelism(10)`                                                                                                                                                                           |
| Introspection         | Off unless added: `srv.Use(extension.Introspection{})` only when enabled by config | On unless restricted: `graphql.RestrictIntrospection(func(ctx context.Context) bool { ... })`; return `false` to deny. `graphql.DisableIntrospection()` is the deprecated shorthand for always `false` |
| Request size and time | `http.MaxBytesReader`, server timeouts, `ctx` deadline                             | Same                                                                                                                                                                                                   |

- gqlgen counts each field as cost 1 by default, so `posts(first: 1000)` costs the same as `posts(first: 1)`. Give list fields a multiplier in the generated complexity root:

```go
cfg.Complexity.User.Posts = func(childComplexity int, first *int, after *string) int {
	n := 10 // schema default
	if first != nil {
		n = *first
	}
	return n * childComplexity
}
```

- Also cap `first` in the resolver; a complexity limit does not bound a single huge page.
- Disabling introspection hides the schema from casual discovery. It is not access control; field authorization still applies.

## Error handling

Resolver errors reach the client. Raw errors leak SQL text, hostnames and internals, so every server needs one place that decides what is safe to show.

- Domain code returns typed or sentinel errors. The transport layer maps the known ones to a client message plus a stable `extensions.code` (`NOT_FOUND`, `FORBIDDEN`), and masks everything else as a generic internal error after logging it.
- Clients branch on `extensions.code`, never on message text.

gqlgen: set an error presenter and a recover function.

```go
srv.SetErrorPresenter(func(ctx context.Context, e error) *gqlerror.Error {
	err := graphql.DefaultErrorPresenter(ctx, e) // keeps path and locations

	var appErr *apperr.Error
	switch {
	case errors.As(e, &appErr):
		err.Message = appErr.PublicMessage
		err.Extensions = map[string]any{"code": appErr.Code}
	case errors.Unwrap(err) != nil: // a non-GraphQL error wrapped by gqlgen
		slog.ErrorContext(ctx, "resolver error", "err", e)
		err.Message = "internal server error"
		err.Extensions = map[string]any{"code": "INTERNAL"}
	}
	return err
})

srv.SetRecoverFunc(func(ctx context.Context, p any) error {
	slog.ErrorContext(ctx, "panic in resolver", "panic", p, "stack", string(debug.Stack()))
	return errors.New("internal server error")
})
```

- gqlgen wraps a plain resolver error in a `*gqlerror.Error` before the presenter runs, so `errors.As(e, &gqlErr)` succeeds for every error and is not a test for "safe to show". Match your own error types, as above, and add a test asserting that an internal error is masked.
- Errors without a wrapped cause (parse and validation errors, and `*gqlerror.Error` values a resolver or directive built on purpose) pass through unchanged.
- Partial results: `graphql.AddError(ctx, err)` records an error while the resolver still returns data.

graphql-go: an error type with an `Extensions() map[string]any` method has its extensions included in the response. Convert errors at the resolver boundary; anything else is sent with its `Error()` text.

```go
type ResolverError struct {
	Message string
	Code    string
}

func (e *ResolverError) Error() string              { return e.Message }
func (e *ResolverError) Extensions() map[string]any { return map[string]any{"code": e.Code} }
```

## Subscriptions

A subscription resolver returns a channel and starts a goroutine. That goroutine must stop when the client disconnects, which is signaled only through `ctx`.

```go
func (r *subscriptionResolver) MessageAdded(ctx context.Context, room string) (<-chan *model.Message, error) {
	sub, err := r.pubsub.Subscribe(ctx, room) // subscribe before returning, so no event is missed
	if err != nil {
		return nil, fmt.Errorf("subscribe to room: %v", err)
	}

	out := make(chan *model.Message, 1)
	go func() {
		defer close(out) // tells the library the stream ended
		defer sub.Close()
		for {
			select {
			case <-ctx.Done():
				return
			case msg, ok := <-sub.Messages():
				if !ok {
					return
				}
				select {
				case out <- msg:
				case <-ctx.Done():
					return
				}
			}
		}
	}()
	return out, nil
}
```

- Both selects are required. A bare `out <- msg` blocks forever once the client is gone, leaking the goroutine and the upstream subscription.
- graphql-go has the same shape: the method returns `<-chan *MessageResolver`. Its WebSocket transport is not bundled; add one separately.
- gqlgen transport:

```go
srv.AddTransport(transport.Websocket{
	KeepAlivePingInterval: 10 * time.Second,
	Upgrader: websocket.Upgrader{
		CheckOrigin: func(r *http.Request) bool { return r.Header.Get("Origin") == allowedOrigin },
	},
	InitFunc: func(ctx context.Context, p transport.InitPayload) (context.Context, *transport.InitPayload, error) {
		u, err := verify(ctx, p.Authorization())
		if err != nil {
			return ctx, nil, errors.New("unauthenticated")
		}
		return auth.WithUser(ctx, u), &p, nil
	},
})
```

- Never ship `CheckOrigin` returning `true`; it permits cross-site WebSocket hijacking. Authenticate in `InitFunc`; browsers cannot set headers on the WebSocket handshake.
- gqlgen speaks both the `graphql-ws` and `graphql-transport-ws` subprotocols.

## Testing

Test at two levels with stdlib `testing`: resolver methods called directly (construct the resolver, pass `t.Context()`), and whole operations through the HTTP handler so directives, middleware, the error presenter and dataloaders are exercised.

gqlgen, with `github.com/99designs/gqlgen/client`:

```go
func TestCreateUser(t *testing.T) {
	c := client.New(newTestHandler(t)) // same middleware chain as production

	var resp struct {
		CreateUser struct {
			User   struct{ ID, Email string }
			Errors []struct{ Message string }
		}
	}
	err := c.Post(`
		mutation ($email: String!) {
			createUser(input: {email: $email}) { user { id email } errors { message } }
		}`, &resp,
		client.Var("email", "alice@example.com"),
		client.AddHeader("Authorization", "Bearer test-token"),
	)
	if err != nil {
		t.Fatalf("createUser: %v", err)
	}
	if got := resp.CreateUser.User.Email; got != "alice@example.com" {
		t.Errorf("email = %q, want %q", got, "alice@example.com")
	}
}
```

- `c.Post` returns the response's `errors` array as its error; `c.MustPost` panics on it. To assert on `extensions.code`, use `c.RawPost(query, opts...)` and decode the `Errors` field (`json.RawMessage`) of the returned response.
- Wrap the test handler in the dataloader and auth middleware; a handler without them panics or bypasses the path under test.
- Directives are plain functions: call `HasRole(ctx, nil, next, model.RoleAdmin)` with a stub `next` and assert on the returned error with `errors.As`.
- Subscriptions: `sub := c.Websocket(query)`, publish an event, `sub.Next(&event)`, `sub.Close()`.
- Required cases: a masked internal error (the client sees the generic message), a denied field, a query above the complexity limit, and a list query whose SQL statement count stays constant as parents grow.

graphql-go, with `github.com/graph-gophers/graphql-go/gqltesting`:

```go
gqltesting.RunTests(t, []*gqltesting.Test{
	{
		Schema:         schema,
		Query:          `{ user(id: "1") { name email } }`,
		ExpectedResult: `{"user":{"name":"Alice","email":"alice@example.com"}}`,
	},
	{
		Schema: schema,
		Query:  `{ user(id: "999") { name } }`,
		ExpectedErrors: []*gqlerrors.QueryError{
			{Message: "user not found", Extensions: map[string]any{"code": "NOT_FOUND"}},
		},
	},
})
```

`gqlerrors` is `github.com/graph-gophers/graphql-go/errors`. For HTTP-level tests drive `(&relay.Handler{Schema: schema}).ServeHTTP` with `httptest.NewRecorder` and a JSON POST body.

## Review checklist

- [ ] No resolver queries the store per parent; batched fields use a per-request dataloader.
- [ ] No package-level dataloader.
- [ ] Complexity or depth limit set; list arguments capped; introspection off in production.
- [ ] One error presenter (or resolver error type) masks internal errors and sets `extensions.code`.
- [ ] Non-null (`!`) only on fields the server can always return.
- [ ] Subscription goroutines select on `ctx.Done()` for both receive and send, and close the channel.
- [ ] gqlgen: generated files untouched and regenerated; `resolver: true` on dataloader fields.
- [ ] graphql-go: `int32` for `Int`, pointers for nullable fields and arguments, schema parsed at startup.

## Related

`references/database.md`, `references/context.md`, `references/errors.md`, `references/concurrency.md`, `references/security.md`, `references/observability.md`, `references/testing.md`

## Sources

- <https://gqlgen.com/>
- <https://github.com/99designs/gqlgen>
- <https://github.com/graph-gophers/graphql-go>
- <https://relay.dev/graphql/connections.htm>
