# OpenAPI and Swagger with swag

Applies when the project documents an HTTP API with `swaggo/swag` (it imports `github.com/swaggo/swag`, `github.com/swaggo/http-swagger`, `gin-swagger`, `echo-swagger` or `github.com/swaggo/files`), or the user asks for Swagger docs generated from Go comments. Covers annotations, the `swag` CLI, serving the UI and keeping the generated spec in sync in CI.

## Contents

- [When swag fits](#when-swag-fits)
- [Workflow](#workflow)
- [swag CLI](#swag-cli)
- [General API info](#general-api-info)
- [Operation annotations](#operation-annotations)
- [Security definitions](#security-definitions)
- [Struct tags](#struct-tags)
- [Serving the UI](#serving-the-ui)
- [Keeping the spec in sync in CI](#keeping-the-spec-in-sync-in-ci)
- [Common mistakes](#common-mistakes)

## When swag fits

- swag parses comment annotations and emits a Swagger 2.0 document (`docs/swagger.json`, `docs/swagger.yaml`) plus a `docs/docs.go` that registers it at run time.
- The code is the source of truth and the spec is derived. Nothing checks that a handler actually behaves as annotated; reviews and tests must.
- For a gRPC service exposed over HTTP, use grpc-gateway's own OpenAPI generator, not swag.
- If the project does not already use swag and the API is small, a hand-written spec file served statically is the least mechanism. Add swag when the user asks for it or the annotation workflow is already in place.

## Workflow

1. Put the general API info block above `main` (or in the file passed with `-g`).
2. Annotate each handler.
3. `swag fmt`, then `swag init`. Commit `docs/`.
4. Import the generated `docs` package and mount the UI handler.
5. Rerun step 3 after every annotation or model change; CI verifies it.

## swag CLI

Pin the generator in `go.mod` so every developer and CI produce identical output, and run it through the toolchain:

```bash
go get -tool github.com/swaggo/swag/cmd/swag
go tool swag init -g cmd/api/main.go
```

A standalone binary works the same (`go install github.com/swaggo/swag/cmd/swag@<version>`, then `swag ...`).

```bash
swag init                                    # parse ./main.go, write ./docs
swag init -g cmd/api/main.go                 # general info lives in another file
swag init -d ./cmd/api,./internal/handlers   # directories to parse; the general-info file must be in the first
swag init -o ./api/docs                      # output directory (default ./docs)
swag init --exclude ./internal/gen           # skip directories or files
swag init --outputTypes go,json              # limit generated files (default go,json,yaml)
swag init --parseInternal                    # also parse internal/ packages
swag init --parseDependency                  # also parse types defined in dependencies
swag init --requiredByDefault                # every struct field is required unless stated
swag init -p snakecase                       # property naming: snakecase, camelcase (default), pascalcase
swag init --tags Users,Products              # only operations with these tags
swag init --tags '!Internal'                 # exclude a tag
swag init --templateDelims "[[,]]"           # when descriptions contain {{ }}
swag init -q                                 # quiet

swag fmt                                     # format annotation comments
swag fmt -d ./internal/handlers --exclude ./internal/gen
```

- A model that swag reports as not found usually lives in `internal/` or in a dependency: add `--parseInternal` or `--parseDependency`.
- `swag fmt` aligns annotations with tabs, which gofmt only preserves after a normal doc comment. Every annotated function needs a real doc sentence before the first `@` line.

## General API info

```go
// @title        Orders API
// @version      1.0
// @description  Order management for the storefront.
// @host         localhost:8080
// @BasePath     /api/v1
// @schemes      http https

// @contact.name   API Support
// @contact.email  support@example.com
// @license.name   Apache 2.0

// @securityDefinitions.apikey  Bearer
// @in                          header
// @name                        Authorization
// @description                 Type "Bearer", a space, then the token.
func main() {
```

Values that differ per environment are set at startup through the generated package, not by regenerating:

```go
import docs "example.com/orders/docs"

docs.SwaggerInfo.Host = cfg.PublicHost
docs.SwaggerInfo.BasePath = "/api/v1"
docs.SwaggerInfo.Schemes = []string{"https"}
```

`SwaggerInfo` also exposes `Title`, `Description` and `Version`.

## Operation annotations

```go
// ShowAccount returns the account with the given ID.
//
// @Summary      Get account by ID
// @Description  Returns account details for the given ID.
// @Tags         accounts
// @Accept       json
// @Produce      json
// @Param        id      path      int     true   "Account ID"
// @Param        filter  query     string  false  "Optional search filter"
// @Success      200     {object}  model.Account
// @Failure      400     {object}  api.ErrorResponse
// @Failure      404     {object}  api.ErrorResponse
// @Header       200     {string}  X-Request-ID  "Request identifier"
// @Security     Bearer
// @Router       /accounts/{id} [get]
func (h *Handler) ShowAccount(w http.ResponseWriter, r *http.Request) {
```

Start with a normal doc comment (a sentence beginning with the function name), then the annotations. The `// ShowAccount godoc` placeholder seen in swag examples is not required and fails the doc-comment standard.

`@Param <name> <in> <type> <required> "<description>" [attributes]`

| `<in>`     | Source                                                                            |
| ---------- | --------------------------------------------------------------------------------- |
| `path`     | Path segment; the name must match `{name}` in `@Router`, and `required` is `true` |
| `query`    | Query string                                                                      |
| `header`   | Request header                                                                    |
| `body`     | Request body; one per operation, normally a named struct                          |
| `formData` | Form or multipart field (`file` type for uploads)                                 |

Optional attributes: `default(v)`, `minimum(n)`, `maximum(n)`, `minLength(n)`, `maxLength(n)`, `Enums(a,b,c)`, `example(v)`, `collectionFormat(multi)`.

`@Success <code> {<kind>} <type> "<description>"` (same form for `@Failure`)

| Form                                                           | Meaning                                          |
| -------------------------------------------------------------- | ------------------------------------------------ |
| `{object} model.Account`                                       | One struct                                       |
| `{array} model.Account`                                        | Slice of structs                                 |
| `{string} string`, `{integer} int`                             | Primitive                                        |
| `204 "No content"`                                             | No body                                          |
| `{object} api.Envelope{data=model.User}`                       | Override a field's type in the documented schema |
| `{object} api.Envelope{data=[]model.User,meta=api.Pagination}` | Several overrides                                |
| `{object} api.Response[model.User]`                            | Generic type instantiation                       |

- Document every status code the handler can return, including the error body type. Use one shared error response struct.
- `@Tags` takes a comma-separated list and groups operations in the UI.
- `@Header 200,400 {string} Name "desc"` documents response headers; `all` applies to every response.
- `@Router` uses `{param}` syntax regardless of the router's own syntax (`:id`, `{id}`), and the path is relative to `@BasePath`.
- A struct declared inside a handler is referenced as `<package>.<Function>.<type>`, for example `@Param req body main.CreateUser.request true "input"`.

`@Accept` and `@Produce` aliases:

| Alias                   | Content type                           |
| ----------------------- | -------------------------------------- |
| `json`, `xml`           | `application/json`, `application/xml`  |
| `plain`, `html`         | `text/plain`, `text/html`              |
| `mpfd`                  | `multipart/form-data`                  |
| `x-www-form-urlencoded` | `application/x-www-form-urlencoded`    |
| `octet-stream`          | `application/octet-stream`             |
| `png`, `jpeg`, `gif`    | `image/png`, `image/jpeg`, `image/gif` |
| `event-stream`          | `text/event-stream`                    |

## Security definitions

Declare schemes once in the general info block; apply them per operation with `@Security`.

```go
// @securityDefinitions.apikey  Bearer
// @in                          header
// @name                        Authorization

// @securityDefinitions.apikey  ApiKeyAuth
// @in                          header
// @name                        X-API-Key

// @securityDefinitions.basic  BasicAuth

// @securityDefinitions.oauth2.authorizationCode  OAuth2
// @authorizationUrl                              https://example.com/oauth/authorize
// @tokenUrl                                      https://example.com/oauth/token
// @scope.read                                    Read access
// @scope.write                                   Write access
```

| Annotation on the operation            | Meaning                        |
| -------------------------------------- | ------------------------------ |
| `// @Security Bearer`                  | Scheme required                |
| `// @Security OAuth2[read, write]`     | Scheme with scopes             |
| Two `@Security` lines                  | Either scheme is accepted (OR) |
| `// @Security BasicAuth && ApiKeyAuth` | Both required (AND)            |

Swagger 2.0 has no HTTP bearer scheme, so a JWT is modeled as an `apikey` in the `Authorization` header; the user types the `Bearer` prefix in the UI. An operation without `@Security` is documented as public: annotate every protected route.

## Struct tags

```go
type CreateUserRequest struct {
	Name   string `json:"name" example:"Jane Doe" minLength:"2" maxLength:"100"`
	Role   string `json:"role" enums:"admin,user,guest" example:"user"`
	Age    int    `json:"age" minimum:"18" maximum:"120"`
	Avatar []byte `json:"avatar" swaggertype:"string" format:"base64"`
	Secret string `json:"-" swaggerignore:"true"`
}
```

| Tag                                                      | Purpose                                                                                                                  |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `example`                                                | Example value shown in the UI                                                                                            |
| `enums`                                                  | Comma-separated allowed values                                                                                           |
| `minimum`, `maximum`, `minLength`, `maxLength`, `format` | Schema constraints                                                                                                       |
| `swaggertype`                                            | Override the inferred type: `"string"`, `"primitive,integer"` for a struct that serializes as a number, `"array,number"` |
| `swaggerignore:"true"`                                   | Leave the field out of the schema                                                                                        |
| `extensions`                                             | OpenAPI extensions: `extensions:"x-nullable,x-abc=def"`                                                                  |

- Types with custom JSON marshaling (`sql.NullInt64`, decimal and timestamp wrappers) are documented by their Go structure unless overridden with `swaggertype`.
- These tags document constraints; they do not enforce them. Validation remains the handler's job, and the two must agree.

## Serving the UI

The spec is registered by importing the generated package. Blank import when only serving; named import when also setting `docs.SwaggerInfo`.

```go
import (
	httpSwagger "github.com/swaggo/http-swagger"

	_ "example.com/orders/docs"
)

mux.Handle("/swagger/", httpSwagger.WrapHandler) // net/http, chi, gorilla
```

| Router                 | Package                                                                       | Mount                                                                                                   |
| ---------------------- | ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| net/http, chi, gorilla | `github.com/swaggo/http-swagger`                                              | `mux.Handle("/swagger/", httpSwagger.WrapHandler)`; chi: `r.Get("/swagger/*", httpSwagger.WrapHandler)` |
| Gin                    | `github.com/swaggo/gin-swagger` with `swaggerFiles "github.com/swaggo/files"` | `r.GET("/swagger/*any", ginSwagger.WrapHandler(swaggerFiles.Handler))`                                  |
| Echo                   | `github.com/swaggo/echo-swagger`                                              | `e.GET("/swagger/*", echoSwagger.WrapHandler)`                                                          |
| Fiber                  | `github.com/swaggo/fiber-swagger`                                             | `app.Get("/swagger/*", fiberSwagger.WrapHandler)`                                                       |

- The UI is at `/swagger/index.html`; the document it loads is `/swagger/doc.json`. Use `httpSwagger.Handler(httpSwagger.URL("/swagger/doc.json"))` to point the UI at a different URL.
- The UI and spec describe the full API surface. In production either do not mount the route or put it behind the same authentication as the API; decide by configuration, not by build.
- The UI packages pull in embedded assets. If only the spec is needed, serve `docs/swagger.json` as a static file and skip them.

## Keeping the spec in sync in CI

`docs/` is generated but committed, so it can drift. Make drift a build failure:

```bash
go tool swag fmt
go tool swag init -g cmd/api/main.go
git diff --exit-code -- docs/ '*.go'
```

- Use exactly the same `swag init` flags locally and in CI; put the command in one place (`//go:generate go tool swag init -g cmd/api/main.go` or a Makefile target) and have CI call that.
- Different swag versions produce different output. Pin the version (`go get -tool`, or `go install ...@vX.Y.Z` in CI); never `@latest` in a pipeline.
- Do not pass `--generatedTime`; a timestamp in `docs.go` makes every run a diff.
- `docs/docs.go` is generated code: do not hand-edit or reformat it. Its header reads `// Package docs Code generated by swaggo/swag. DO NOT EDIT`, which does not match the strict `// Code generated ... DO NOT EDIT.` line form, so golangci-lint's `generated: strict` exclusion does not skip it. If it produces findings, add a path exclusion for `docs/docs.go` to the project's `.golangci.yml`.
- The diff check proves the spec matches the annotations, not that annotations match behavior. Cover the status codes and response shapes you document with handler tests.

## Common mistakes

| Mistake                                       | Symptom                                         | Fix                                             |
| --------------------------------------------- | ----------------------------------------------- | ----------------------------------------------- |
| `docs` package never imported                 | UI loads but fails to fetch `doc.json`          | Add the blank import where the server is wired  |
| `docs/` not regenerated                       | Clients see an outdated schema                  | Regenerate; add the CI diff check               |
| General info block not in the file swag reads | Spec has no title, host or security definitions | Pass `-g <file>` or move the block above `main` |
| Protected route without `@Security`           | No lock icon; "Try it out" sends no credentials | Annotate every authenticated operation          |
| Model in `internal/` or a dependency          | `swag init` fails to resolve the type           | `--parseInternal` or `--parseDependency`        |
| Annotations after a missing doc comment       | `swag fmt` output mangled by gofmt              | Start with a real doc sentence                  |
| UI exposed in production                      | Full API surface published                      | Gate or omit the route                          |

## Related

`references/documentation.md`, `references/security.md`, `references/ci.md`, `references/grpc.md`

## Sources

- <https://github.com/swaggo/swag>
- <https://github.com/swaggo/http-swagger>
