# Security

Secure-coding rules for Go: which API to use, which never to use, and what to check in review. Read it when writing or reviewing code that handles untrusted input, SQL, subprocesses, templates, file paths, outbound URLs, crypto, secrets, cookies, sessions, TLS, `unsafe` or cgo, or when running a security audit.

## Contents

- [Threat modeling in brief](#threat-modeling-in-brief)
- [Injection](#injection)
- [Cryptography](#cryptography)
- [Secrets](#secrets)
- [Cookies, sessions and CSRF](#cookies-sessions-and-csrf)
- [Filesystem](#filesystem)
- [Network, HTTP and TLS](#network-http-and-tls)
- [Memory safety: integers, unsafe, cgo, races](#memory-safety-integers-unsafe-cgo-races)
- [Logging, errors and data sent to third parties](#logging-errors-and-data-sent-to-third-parties)
- [Secure architecture](#secure-architecture)
- [Dependencies and tools](#dependencies-and-tools)
- [Review checklist](#review-checklist)
- [Related](#related)

## Threat modeling in brief

Before writing or reviewing, answer three questions:

1. **Where are the trust boundaries?** Every place untrusted data enters: HTTP requests, uploads, queue messages, environment, files, and database rows written by other services.
2. **What can the attacker control, and which sinks does it reach?** SQL, shell, HTML, file paths, outbound URLs, deserializers, allocation sizes.
3. **What is the blast radius if this control fails?** Data leak, remote code execution, privilege escalation, denial of service.

Every flow that crosses a boundary needs authentication, input validation and authorization, in that order.

STRIDE, applied to each process, data store and data flow:

| Threat                 | Question                                    | Go control                                                              |
| ---------------------- | ------------------------------------------- | ----------------------------------------------------------------------- |
| Spoofing               | Can a caller impersonate a user or service? | Authentication on every route; validated tokens; mTLS between services  |
| Tampering              | Can data be changed in transit or at rest?  | TLS; HMAC on webhooks and callbacks; parameterized queries              |
| Repudiation            | Can an actor deny an action?                | Structured audit log: who, what, when, from where                       |
| Information disclosure | Can data leak?                              | Generic client errors; no secrets or PII in logs; no public pprof       |
| Denial of service      | Can the service be exhausted?               | Server timeouts, `http.MaxBytesReader`, rate limits, bounded allocation |
| Elevation of privilege | Can a user gain rights?                     | Server-side authorization per request and per object                    |

Severity: score Damage, Reproducibility, Exploitability, Affected users and Discoverability from 1 to 10 and take the mean (DREAD).

| Level    | Score    | Typical finding                                                        | Action                       |
| -------- | -------- | ---------------------------------------------------------------------- | ---------------------------- |
| Critical | 8 to 10  | RCE, SQL or command injection, hardcoded credentials, full data breach | Fix immediately              |
| High     | 6 to 7.9 | Auth bypass, broken crypto, path traversal, SSRF, exploitable race     | Fix in the current iteration |
| Medium   | 4 to 5.9 | Missing cookie flags, missing timeouts, verbose errors, timing leak    | Fix in the next iteration    |
| Low      | 1 to 3.9 | Missing hardening header, minor information disclosure                 | Fix opportunistically        |

Reporting rules:

- Trace the data from its origin before reporting. A value that never crosses a trust boundary, or is already parsed into an `int`, is not the same finding as raw request input.
- Upstream validation lowers severity; it does not delete the finding. Report it at the adjusted level and name the defense it depends on.
- When a flagged pattern is safe, record why next to the code, for example `// security: column name comes from the sortColumns allowlist`.

## Injection

One rule covers every case: keep untrusted data out of the code channel. Pass it as a parameter, an argument or template data, never as part of the query, command line or template text.

### SQL

```go
// Bad: input becomes SQL.
q := fmt.Sprintf("SELECT id FROM users WHERE name = '%s'", name)

// Good: placeholder ($1 for PostgreSQL, ? for MySQL and SQLite).
row := db.QueryRowContext(ctx, "SELECT id FROM users WHERE name = $1", name)

// Good: an identifier cannot be a placeholder, so map the input to a fixed column name.
col, ok := sortColumns[r.URL.Query().Get("sort")] // map[string]string
if !ok {
	col = "created_at"
}
q = "SELECT id, name FROM users ORDER BY " + col
```

- Use placeholders even for values that are already integers, so that review can rely on one rule.
- Placeholders bind values only. Table names, column names and `ASC`/`DESC` come from an allowlist, as above.
- Dynamic `IN (...)` and optional filters: generate the placeholders (`$1,$2,...`) and append each value to `args`. Only placeholder text and constants are concatenated.
- A query builder or ORM does not remove the problem: its raw-fragment methods take strings. Review those calls like hand-written SQL.

### Commands

```go
// Bad: the shell interprets ; | $( ) in name.
exec.Command("sh", "-c", "convert "+name+" out.png")

// Good: no shell, fixed program, arguments passed separately, "--" ends option parsing.
exec.CommandContext(ctx, "convert", "--", name, "out.png")
```

- Never pass untrusted input to `sh -c`, `bash -c` or `cmd /C`.
- Separate arguments stop shell injection but not *option* injection: a value starting with `-` is read as a flag. Put `--` before positional arguments where the program supports it, and validate against an allowlist or a strict pattern.
- The program name itself must never come from input. Use `CommandContext` so that the process has a timeout.

### Templates and XSS

- Render HTML with `html/template`, which escapes by context (HTML, attribute, JavaScript, CSS, URL). `text/template` escapes nothing and must not produce HTML.
- `template.HTML`, `template.JS`, `template.URL`, `template.CSS` and `template.HTMLAttr` mark a value as already safe. Converting untrusted input to one of them is XSS.
- Never build template *source* from input (`template.New("t").Parse(userText)`): template text can call methods on the data passed to `Execute`.
- HTML written outside a template (`fmt.Fprintf(w, "<p>%s</p>", v)`) needs `html.EscapeString`; prefer a template.
- Set `Content-Type` explicitly on every response. For JSON use `application/json` so that a browser does not render it as HTML.

### Path traversal

`filepath.Join` and `filepath.Clean` normalize a path; they do not confine it. `filepath.Join("/srv/files", "../../etc/passwd")` is `/etc/passwd`, and a `strings.HasPrefix(path, base)` check is also wrong (`/srv/files-private` has the prefix `/srv/files`).

```go
root, err := os.OpenRoot("/srv/files")
if err != nil {
	return err
}
defer root.Close()

f, err := root.Open(userPath) // fails if the path, or a symlink in it, leaves the root
```

- `os.Root` confines `Open`, `Create`, `OpenFile`, `Stat`, `Mkdir`, `Remove`, and with Go 1.25+ also `ReadFile`, `WriteFile`, `MkdirAll`, `RemoveAll` and `Rename`. `root.FS()` gives an `fs.FS`; `os.OpenInRoot(dir, name)` is the one-shot form.
- It is not a sandbox: it does not stop access through bind mounts, device files or `/proc`-style filesystems inside the root. Choose a root that holds none of those.
- `filepath.IsLocal(p)` is a lexical check only (relative, no `..` escape, no reserved names). Use it to reject names early, not as the confinement.
- A file *name* from input (upload name, archive entry) must satisfy `filepath.Base(name) == name`; better, generate the stored name yourself.

### SSRF

A URL from input must not let the caller reach internal services or the cloud metadata endpoint (`169.254.169.254`). Checking the hostname before the request is not enough: DNS can answer differently at connect time, and redirects change the target. Enforce the rule on the resolved address at dial time:

```go
func denyInternal(_, address string, _ syscall.RawConn) error {
	ap, err := netip.ParseAddrPort(address)
	if err != nil {
		return fmt.Errorf("parse dial address %q: %v", address, err)
	}
	ip := ap.Addr().Unmap()
	if ip.IsLoopback() || ip.IsPrivate() || ip.IsLinkLocalUnicast() || ip.IsMulticast() || ip.IsUnspecified() {
		return fmt.Errorf("dial %s: destination not allowed", ip)
	}
	return nil
}

var fetchClient = &http.Client{
	Timeout: 10 * time.Second,
	Transport: &http.Transport{
		DialContext: (&net.Dialer{Timeout: 5 * time.Second, Control: denyInternal}).DialContext,
	},
}
```

- Also require `u.Scheme` to be `http` or `https`, and prefer an allowlist of hosts when the set of destinations is known.
- `Control` sees every connection, including those made for redirects. Keep `Transport.Proxy` unset on this client: with a proxy the dialed address is the proxy's.
- Cap the response with `io.LimitReader`, and do not return the raw upstream body or error text to the caller.

### Deserialization and parsers

- Never decode `encoding/gob` from an untrusted source: it is not hardened against adversarial input.
- Decode JSON into typed structs, not `any`. Wrap the body in `http.MaxBytesReader` first and call `dec.DisallowUnknownFields()` for strict APIs.
- `encoding/json` matches keys case-insensitively and keeps the last duplicate key. Do not let a proxy or another service validate JSON that Go then parses differently.
- `encoding/xml` does not resolve external entities or DTDs, so classic XXE does not apply to it. It does apply to libxml2 bindings and other third-party parsers: disable entity loading there.
- Do not build XPath, LDAP filters, or generated source code by concatenating input. Use an allowlist or a numeric key.

## Cryptography

| Need                                       | Use                                                                                          | Never                                                                     |
| ------------------------------------------ | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| Random tokens, keys, salts, nonces         | `crypto/rand`: `rand.Text()` (Go 1.24+) for a token string, `rand.Read` for bytes            | `math/rand`, `math/rand/v2`, time-based or sequential values              |
| Symmetric encryption                       | AES-256-GCM (`cipher.NewGCM`), or ChaCha20-Poly1305 (`golang.org/x/crypto/chacha20poly1305`) | DES, 3DES, RC4, raw `Block.Encrypt` (ECB), CBC or CTR without a MAC       |
| Password storage                           | Argon2id (`golang.org/x/crypto/argon2`), or bcrypt (`golang.org/x/crypto/bcrypt`)            | MD5, SHA-1, plain or salted SHA-256: fast hashes are cheap to brute-force |
| Key from a password where FIPS is required | `crypto/pbkdf2` (Go 1.24+) with HMAC-SHA256 and at least 600,000 iterations                  | Low iteration counts                                                      |
| Key from key material                      | `crypto/hkdf` (Go 1.24+)                                                                     | Hashing a key with a counter by hand                                      |
| Integrity and authentication               | HMAC-SHA256 (`crypto/hmac`), verified with `hmac.Equal`                                      | HMAC-MD5, HMAC-SHA1, a bare hash as a "signature"                         |
| General hashing                            | `crypto/sha256`, `crypto/sha512`, `crypto/sha3` (Go 1.24+)                                   | `crypto/md5`, `crypto/sha1` for anything security-relevant                |
| Signatures                                 | Ed25519, or ECDSA P-256; RSA only as RSA-PSS                                                 | RSA keys under 2048 bits                                                  |
| RSA encryption                             | RSA-OAEP                                                                                     | RSA PKCS #1 v1.5 encryption (padding oracle)                              |
| Key exchange                               | X25519 or ECDH P-256 (`crypto/ecdh`), ephemeral                                              | Static RSA key transport                                                  |
| Comparing secrets                          | `subtle.ConstantTimeCompare`, `hmac.Equal`                                                   | `==`, `bytes.Equal`                                                       |
| Transport                                  | TLS 1.2 minimum, 1.3 preferred                                                               | TLS 1.0, 1.1, SSLv3                                                       |

Minimum key sizes: AES 128 bits (prefer 256), RSA 2048 bits, ECDSA P-256.

Authenticated encryption with a nonce that cannot repeat (Go 1.24+):

```go
block, err := aes.NewCipher(key) // 32-byte key selects AES-256
if err != nil {
	return nil, fmt.Errorf("init cipher: %v", err)
}
aead, err := cipher.NewGCMWithRandomNonce(block)
if err != nil {
	return nil, fmt.Errorf("init gcm: %v", err)
}
return aead.Seal(nil, nil, plaintext, nil), nil // random nonce is prepended; Open extracts it
```

- Never design a cipher, a MAC construction or a protocol. Compose the primitives above, or use a reviewed library.
- **A GCM nonce must never repeat under one key.** A repeat destroys both confidentiality and authenticity. With plain `cipher.NewGCM`, fill `make([]byte, aead.NonceSize())` from `crypto/rand` for every message and call `aead.Seal(nonce, nonce, plaintext, aad)` so that the nonce travels with the ciphertext. Random nonces are safe for about 2^32 messages per key; rotate the key before that.
- **Check every crypto error and fail closed.** `_, _ = encrypt(data)` continues with plaintext. If `Open` returns an error, discard the output.
- `crypto/rand.Read` never returns an error from Go 1.24 on (it aborts the program instead), so there is no fallback path to write.
- `subtle.ConstantTimeCompare` returns at once when the lengths differ, which reveals the length. For variable-length secrets compare fixed-size digests (SHA-256 or HMAC of both sides).
- **Passwords.** Argon2id with a random 16-byte salt per password; `argon2.IDKey(pw, salt, 3, 64*1024, 4, 32)` (3 passes, 64 MiB, 4 threads, 32-byte key) is a sound starting point. Store algorithm, parameters, salt and hash together so that parameters can be raised later, and compare the recomputed hash in constant time. bcrypt is simpler (`GenerateFromPassword`, `CompareHashAndPassword`, cost 10 or more, salt handled internally) but rejects passwords over 72 bytes with `ErrPasswordTooLong`.
- **Key rotation.** Use envelope encryption: encrypt data with a random per-object data key, and encrypt that data key with a key-encryption key held in a KMS or secret manager. Rotating the key-encryption key then re-wraps only the small data keys.
- **SSH clients.** Never `ssh.InsecureIgnoreHostKey()`. Use `ssh.FixedHostKey(key)` or the `knownhosts` package from `golang.org/x/crypto/ssh`.

## Secrets

- No secret in source, in test fixtures, in a container image layer or in a committed config file. Git history, CI logs and backups keep it forever. A secret that was committed is compromised: rotate it, do not just delete the line.
- Load secrets from the environment or a secret manager at startup, and return an error from startup when a required one is empty. Never fall back to a built-in default.
- Do not pass secrets as command-line arguments (visible in the process list) or in URLs and query strings (logged by proxies and stored in browser history).
- Use different secrets per environment. A staging leak must not open production.
- Build DSNs from separately loaded parts; never embed a password literal in a connection string.
- Keep secrets out of logs, errors, metrics labels and traces. A dedicated type makes that the default (see below).
- `.gitignore` must cover `.env`, `.env.*`, `*.key`, `*.pem`, `*.p12`, `*.pfx`. Files that hold secrets are mode `0600`.
- Signs of a hardcoded secret in review: `password =`, `secret =`, `token =`, `apiKey =` assigned a string literal; `AKIA...`, `sk_live_...`, `-----BEGIN ... PRIVATE KEY-----`; `user:pass@` inside a DSN. gosec rule G101 flags some of these.

```go
// Secret hides its value from fmt and slog.
type Secret string

func (Secret) String() string       { return "[REDACTED]" }
func (Secret) GoString() string     { return "[REDACTED]" }
func (Secret) LogValue() slog.Value { return slog.StringValue("[REDACTED]") }
```

## Cookies, sessions and CSRF

```go
http.SetCookie(w, &http.Cookie{
	Name:     "__Host-session",
	Value:    sessionID,
	Path:     "/",
	MaxAge:   3600,
	Secure:   true,
	HttpOnly: true,
	SameSite: http.SameSiteLaxMode,
})
```

| Attribute   | Rule                                                                                                                      |
| ----------- | ------------------------------------------------------------------------------------------------------------------------- |
| `HttpOnly`  | Always on session and auth cookies; keeps them from JavaScript                                                            |
| `Secure`    | Always in production; HTTPS only                                                                                          |
| `SameSite`  | `Lax` by default, `Strict` for high-value actions. `None` only for a real cross-site need, and then `Secure` is mandatory |
| `Domain`    | Leave empty (host-only) unless subdomains must share the cookie                                                           |
| `MaxAge`    | Short. Delete with `MaxAge: -1` and the same `Name` and `Path`                                                            |
| Name prefix | `__Host-` makes the browser require `Secure`, `Path=/` and no `Domain`; `__Secure-` requires `Secure`                     |

Sessions:

- The session ID is an opaque value from `crypto/rand` (`rand.Text()`), with the state kept server-side. If state lives in the cookie, it must be authenticated (HMAC) or encrypted (AEAD) with a key from the secret store; never trust an unsigned cookie value.
- Issue a new session ID on login and on any privilege change (prevents session fixation).
- Logout and expiry invalidate the session server-side; clearing the cookie alone is not enough. Enforce both an idle and an absolute lifetime.
- Session libraries (for example `gorilla/sessions`, only where the project already uses one): keys come from the secret store, never a literal, with separate authentication and encryption keys and the same cookie options as above.

CSRF: with Go 1.25+ wrap the mux in `http.NewCrossOriginProtection().Handler(mux)`. It rejects cross-origin requests that use unsafe methods, based on `Sec-Fetch-Site` and `Origin`; add partner origins with `AddTrustedOrigin`. This holds only if `GET`, `HEAD` and `OPTIONS` handlers never change state. Keep `SameSite` as a second layer. A token scheme (synchronizer or double-submit) is the fallback when very old browsers must be supported.

## Filesystem

- **Confine untrusted paths with `os.Root`**; see [Path traversal](#path-traversal).
- **Archive extraction (zip, tar).** Entry names are attacker-controlled (`../../etc/cron.d/x`, absolute paths, symlinks). Extract through an `os.Root` opened on the destination (`root.OpenFile(entry.Name, ...)`), accept only regular files and directories (`entry.Mode().IsRegular()`, `IsDir()`), and cap entry count, per-entry size and total size. Running with `GODEBUG=zipinsecurepath=0,tarinsecurepath=0` makes the archive readers report `ErrInsecurePath` for non-local names.
- **Decompression bombs.** Never `io.Copy` from a gzip, zip or zstd reader without a limit, and do not trust the size in the archive header. Copy at most limit+1 bytes and fail when the extra byte arrives (see below).
- **Temporary files:** `os.CreateTemp` (random name, mode `0600`) and `os.MkdirTemp` (mode `0700`). Never a fixed name under `/tmp`: another local user can pre-create it or plant a symlink.
- **Permissions:** `0600` for secrets, keys and private data, `0640` for logs, `0750` for directories, never `0666` or `0777`.
- **Check-then-use races:** do not `os.Stat` a path and then `os.Open` it; the file can be swapped in between. Open first, then inspect with `f.Stat()`.
- **Uploads:** limit the size with `http.MaxBytesReader` before parsing, ignore the client's file name and `Content-Type` (sniff with `http.DetectContentType` if the type matters), store under a generated name outside any served directory.

```go
n, err := io.Copy(dst, io.LimitReader(src, maxSize+1))
if err != nil {
	return fmt.Errorf("decompress: %v", err)
}
if n > maxSize {
	return ErrTooLarge
}
```

## Network, HTTP and TLS

```go
srv := &http.Server{
	Addr:              addr,
	Handler:           handler,
	ReadHeaderTimeout: 5 * time.Second,
	ReadTimeout:       15 * time.Second,
	WriteTimeout:      30 * time.Second,
	IdleTimeout:       120 * time.Second,
	MaxHeaderBytes:    1 << 20,
}
```

- `http.ListenAndServe(addr, h)` has no timeouts at all, which allows a Slowloris attack: clients that send headers slowly hold connections open forever. `ReadHeaderTimeout` is the minimum. `WriteTimeout` also cuts off long streaming responses, so set it per route (`http.ResponseController.SetWriteDeadline`) when the server streams.
- Limit every request body: `r.Body = http.MaxBytesReader(w, r.Body, 1<<20)` before decoding.
- Outbound clients set `Timeout` (or use a context deadline) and cap the response with `io.LimitReader`.
- Rate-limit authentication endpoints and expensive operations. `golang.org/x/time/rate` provides the token bucket. A per-client limiter map must be bounded and evicted, or it becomes the memory leak.
- Client address: use `r.RemoteAddr`. Trust `X-Forwarded-For` or `X-Real-IP` only when the direct peer is your own proxy, and then take the entry that proxy appended, not the first one.
- Bind debug, admin and metrics listeners to loopback or an internal interface, never to all interfaces. Public listeners bind to what the deployment requires.
- **pprof:** the blank import of `net/http/pprof` registers handlers on `http.DefaultServeMux`. Serve it only from a separate internal listener with its own mux, or leave it out of production builds.
- **Open redirect:** do not redirect to a URL taken from input. Accept only local paths (starts with `/`, second character is neither `/` nor `\`), or parse the URL and match the host against an allowlist.
- **Input validation:** allowlist, not blocklist. Anchor patterns with `^...$`. Prefer a parser to a regexp (`net/mail.ParseAddress`, `netip.ParseAddr`, `url.Parse`, `strconv`). Go's `regexp` runs in linear time, so there is no catastrophic backtracking, but input length must still be capped.

Response headers, set once in middleware:

| Header                      | Value                                                |
| --------------------------- | ---------------------------------------------------- |
| `Content-Security-Policy`   | `default-src 'self'` as the base; widen deliberately |
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains`                |
| `X-Content-Type-Options`    | `nosniff`                                            |
| `X-Frame-Options`           | `DENY` (or CSP `frame-ancestors 'none'`)             |
| `Referrer-Policy`           | `strict-origin-when-cross-origin`                    |
| `Permissions-Policy`        | `geolocation=(), microphone=(), camera=()`           |

TLS:

- The zero-value `tls.Config` is secure: TLS 1.2 minimum, a safe cipher order, certificate verification on. Do not set `CipherSuites` or lower `MinVersion`. Raise to `tls.VersionTLS13` when every peer supports it.
- Never `InsecureSkipVerify: true`, including "temporarily" and in code that tests share with production. For a private CA set `RootCAs`; in tests use the client from `httptest.NewTLSServer`.
- mTLS between services: the server sets `ClientAuth: tls.RequireAndVerifyClientCert` and `ClientCAs`; the client sets `Certificates` and `RootCAs`. Rotate certificates without a restart through `GetCertificate` and `GetClientCertificate`.

## Memory safety: integers, unsafe, cgo, races

```go
// Sizes from input: check before multiplying, converting or allocating.
if rows <= 0 || cols <= 0 || rows > maxCells/cols {
	return nil, ErrTooLarge
}
buf := make([]byte, rows*cols)
```

- **Integer overflow wraps silently**, and a narrowing conversion truncates. Range-check sizes, counts and offsets from input as above.
- Cap anything whose cost grows with input: slice and map sizes, recursion depth, `math/big` operand length, decompressed size, number of multipart parts.
- **`unsafe` does not belong in application code.** Where a low-level library needs it:
  - Use `unsafe.Slice`, `unsafe.String`, `unsafe.StringData` and `unsafe.SliceData`. Do not use `reflect.StringHeader` or `reflect.SliceHeader`.
  - A `uintptr` is not a reference. Convert pointer to `uintptr` and back within one expression; never keep a `uintptr` in a variable across a statement.
  - Bytes obtained from a string through `unsafe` must never be written.
  - For bit reinterpretation use `math.Float64bits`, `math.Float64frombits` and `encoding/binary`.
  - `go vet` (`unsafeptr`) catches some misuse. Isolate `unsafe` in one small, reviewed file.
- **cgo removes Go's guarantees.** C code has no bounds checks, is not seen by the race detector, and a memory error there is exploitable in the classic way.
  - Validate lengths before handing a buffer to C. Free every `C.CString` and `C.CBytes` result with `C.free`.
  - C must not keep a Go pointer after the call returns, and Go memory passed to C must not itself contain Go pointers unless they are pinned with `runtime.Pinner`. Pass handles (`runtime/cgo.Handle`) for callbacks.
  - Keep the default `GODEBUG=cgocheck=1`; build tests with `GOEXPERIMENT=cgocheck2` for the thorough check.
  - Prefer a pure-Go implementation when one exists; `CGO_ENABLED=0` then yields a binary with no C attack surface.
- **Data races are security bugs.** A race on a session map, a permission cache or a check-then-act sequence can bypass authorization, and a race on a multi-word value (interface, slice, string) can corrupt memory. `go test -race ./...` must pass in CI.

## Logging, errors and data sent to third parties

- Never log passwords, tokens, API keys, session IDs, `Authorization` or `Cookie` headers, full request bodies, or personal data. `log.Printf("%+v", user)` and `slog.Any("req", req)` on a struct that holds a secret field are the usual leak; log named fields and give sensitive types a `LogValue` method.
- **Log injection:** `slog`'s JSON and text handlers quote values, so a newline in input cannot forge a record. With `log.Printf` or hand-built lines, format untrusted strings with `%q`.
- **Error responses:** log the detail with a request ID (`slog.ErrorContext(ctx, "load user", "err", err)`), then send a generic message and a status (`http.Error(w, "internal server error", http.StatusInternalServerError)`). Never write `err.Error()`, a stack trace, SQL text or a file path into a response.
- Authentication failures must not reveal which part was wrong: "invalid credentials", not "unknown user".
- **Audit log:** authentication success and failure, authorization denials, privilege changes, access to sensitive records, admin actions; each with actor, action, target, source address and UTC time.
- Log files are not world-readable, and rotation keeps them from filling the disk.
- **Error trackers, APM, analytics and tracing are outbound data flows.** Strip `Authorization`, `Cookie` and body data before events leave the process (the tracker's scrubbing hook, for example `BeforeSend` in `sentry-go`). Send internal IDs, not email, phone or address. Keep PII out of span attributes and metric labels. A truncated plain hash of an email is not anonymization; use a keyed HMAC when correlation is needed.

## Secure architecture

- **Defense in depth.** Perimeter (rate limiting, WAF), network (TLS, mTLS, segmentation), application (validation, authentication, authorization), data (encryption at rest, least-privilege database accounts). Each layer assumes the one before it failed.
- **Validate at the boundary, authorize at the resource.** Authentication middleware establishes who the caller is. Each handler still checks that this caller may act on *this* object; put ownership in the query (`WHERE id = $1 AND owner_id = $2`) so that a guessed ID returns nothing.
- **Zero trust.** Network position grants nothing: authenticate and authorize every request, including service-to-service ones. Use short-lived credentials (minutes for access tokens, days for refresh tokens).
- **Fail closed.** On an error in authentication, authorization, signature or crypto code, deny. Default-deny routing: a new route is protected unless it is explicitly public.
- **Least privilege** for the process (non-root, read-only filesystem where possible), its database role and its cloud role.
- Identity comes from a verified token or session, never from a client-supplied header or body field (`X-User-ID`, `X-Is-Admin`, `role`).
- Hidden URLs, client-side checks and obscurity are not controls.

Choosing an authentication mechanism:

| Caller              | Mechanism                                                                | Package                                                              |
| ------------------- | ------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| Browser application | OAuth 2.0 authorization code with PKCE, OIDC; server-side session cookie | `golang.org/x/oauth2`                                                |
| API client          | Short-lived signed token plus refresh token                              | A maintained JWT library, for example `github.com/golang-jwt/jwt/v5` |
| Service to service  | mTLS with rotated certificates                                           | `crypto/tls`                                                         |
| CLI and automation  | Random API key, stored hashed, compared in constant time                 | `crypto/rand`, `crypto/sha256`, `crypto/subtle`                      |
| High assurance      | WebAuthn / FIDO2                                                         | `github.com/go-webauthn/webauthn`                                    |

JWT validation, whichever library is used:

- Pin the accepted algorithm to what the server issues (`jwt.WithValidMethods([]string{"RS256"})` in `golang-jwt`). Taking the algorithm from the token header allows `none` and the RS256-to-HS256 confusion attack, where the public key is used as an HMAC secret.
- Require and check `exp`, `iss` and `aud` (`jwt.WithExpirationRequired()`, `jwt.WithIssuer`, `jwt.WithAudience`).
- Never base a decision on an unverified parse of the token.
- Split the `Authorization` header with `strings.CutPrefix(h, "Bearer ")` and reject it when the prefix is absent.

## Dependencies and tools

```bash
# Known vulnerabilities that the code actually reaches (call-graph based)
go run golang.org/x/vuln/cmd/govulncheck@latest ./...
go run golang.org/x/vuln/cmd/govulncheck@latest -test ./...            # include test code
go run golang.org/x/vuln/cmd/govulncheck@latest -show verbose ./...    # also imported-but-not-called findings
go run golang.org/x/vuln/cmd/govulncheck@latest -mode=binary ./bin/app # scan a built binary
go run golang.org/x/vuln/cmd/govulncheck@latest -format sarif ./...    # for code-scanning upload

# Static security analysis
go run github.com/securego/gosec/v2/cmd/gosec@latest ./...
go run github.com/securego/gosec/v2/cmd/gosec@latest -exclude-generated -severity medium -confidence medium ./...
go run github.com/securego/gosec/v2/cmd/gosec@latest -fmt sarif -out gosec.sarif ./...

# Dynamic checks
go test -race ./...
go test -run '^$' -fuzz '^FuzzParse$' -fuzztime 30s ./internal/parser # one fuzz target, one package

# Module integrity
go mod verify
go list -m -u all
```

- A project that tracks tools in `go.mod` (`go get -tool golang.org/x/vuln/cmd/govulncheck`, Go 1.24+) runs them as `go tool govulncheck ./...`; this pins the tool version.
- `govulncheck` in its default text format exits non-zero when a reachable vulnerability exists; gate CI on that. The `json` and `sarif` formats exit zero whatever they find. Fix by upgrading the module (`go get module@version`, then `go mod tidy`); a standard-library finding means upgrading the Go toolchain.
- `gosec` is noisy, so it is not part of the house `assets/.golangci.yml` gate. Run it separately during a security review and triage the output. Suppress a confirmed false positive on its line with `// #nosec G204 -- arguments are fixed constants`: always the rule ID and a reason.
- The house lint config already catches several security-relevant bugs: `errcheck`, `bodyclose`, `sqlclosecheck`, `rowserrcheck`, `nilerr`, `govet`, `staticcheck`.
- Write a fuzz test for every parser and decoder that takes untrusted bytes.
- Commit `go.sum`. Do not turn off checksum verification (`GOSUMDB=off`, a broad `GONOSUMDB`) for public modules; scope `GOPRIVATE` to the private module paths only.
- Before adding a dependency, check its maintenance, its transitive dependencies (`go mod graph`) and its advisories. Fewer dependencies means less attack surface.

Common gosec rule IDs:

| ID                       | Finding                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------- |
| G101                     | Hardcoded credentials                                                                   |
| G104                     | Unchecked error                                                                         |
| G107, G108               | HTTP request to a variable URL (SSRF); pprof endpoint exposed                           |
| G110, G305               | Decompression bomb; archive extraction path traversal                                   |
| G112, G114               | Missing `ReadHeaderTimeout`; `http.ListenAndServe` without timeouts                     |
| G115                     | Integer overflow in conversion                                                          |
| G201, G202               | SQL built with format string or concatenation                                           |
| G203, G204               | Unescaped data in HTML template; subprocess launched with variable                      |
| G301, G302, G306         | Directory or file permissions too broad                                                 |
| G304                     | File path from variable (traversal)                                                     |
| G401, G405, G501 to G505 | Weak hash (MD5, SHA-1) or cipher (DES, RC4) used or imported                            |
| G402, G403               | Insecure TLS settings (`InsecureSkipVerify`, low `MinVersion`); RSA key under 2048 bits |
| G404                     | `math/rand` used where `crypto/rand` is needed                                          |

## Review checklist

Severity in brackets: C critical, H high, M medium, L low.

### Input, injection and files

- [ ] [H] All external input is validated at the trust boundary with allowlists and length limits
- [ ] [C] Every SQL statement uses placeholders; identifiers come from an allowlist; raw fragments in query builders are reviewed
- [ ] [C] No `sh -c` or other shell with input; `exec.Command` has a fixed program, separate arguments and `--` where needed
- [ ] [H] HTML is rendered with `html/template`; no input converted to `template.HTML`, `template.JS` or `template.URL`; no template parsed from input
- [ ] [H] File access for untrusted paths goes through `os.Root`; archive extraction is confined and size-limited
- [ ] [H] Outbound requests to user-supplied URLs block internal addresses at dial time
- [ ] [C] No `gob` or other unsafe deserialization of untrusted data; JSON is decoded into typed structs with a body limit
- [ ] [M] Files with sensitive data are `0600`, directories `0750` or tighter; temporary files use `os.CreateTemp`

### Cryptography and secrets

- [ ] [H] `crypto/rand` for every token, key, salt and nonce; no `math/rand`
- [ ] [H] AES-GCM or ChaCha20-Poly1305 with a unique nonce; no ECB, DES, RC4, MD5 or SHA-1
- [ ] [H] Passwords are hashed with Argon2id or bcrypt
- [ ] [M] Secrets, tokens and MACs are compared with `subtle.ConstantTimeCompare` or `hmac.Equal`
- [ ] [C] No hardcoded secrets; loaded from environment or secret manager; different per environment
- [ ] [C] Crypto errors are checked and fail closed

### Web, authentication and authorization

- [ ] [H] TLS 1.2 or later; no `InsecureSkipVerify`; no `ssh.InsecureIgnoreHostKey`
- [ ] [M] `http.Server` sets `ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout` and `IdleTimeout`
- [ ] [M] Request bodies are limited with `http.MaxBytesReader`; outbound clients have timeouts
- [ ] [M] Session cookies set `HttpOnly`, `Secure` and `SameSite`
- [ ] [M] State-changing requests have CSRF protection; safe methods do not change state
- [ ] [M] Redirect targets are local paths or allowlisted hosts
- [ ] [M] Security headers are set: CSP, HSTS, `X-Content-Type-Options`, `X-Frame-Options`; [L] `Referrer-Policy`, `Permissions-Policy`
- [ ] [M] Authentication endpoints and expensive operations are rate-limited
- [ ] [H] pprof and other debug endpoints are not reachable from outside
- [ ] [H] Authorization is checked server-side on every privileged action and per object (no IDOR)
- [ ] [H] Session IDs come from `crypto/rand`, are regenerated on login and invalidated server-side on logout and expiry
- [ ] [H] JWT: algorithm pinned; `exp`, `iss` and `aud` verified
- [ ] [H] No identity or role taken from client-controlled headers or fields

### Errors, logs, memory and dependencies

- [ ] [M] Clients get generic errors; no stack traces, SQL or internal paths in responses
- [ ] [M] No secrets or PII in logs, traces, metrics or third-party events
- [ ] [M] Security-relevant actions are audit-logged
- [ ] [H] `go test -race ./...` passes; shared state is synchronized
- [ ] [H] Sizes from input are range-checked before arithmetic, conversion and allocation
- [ ] [H] No `unsafe` in application code; cgo boundaries validate lengths and free C memory
- [ ] [H] `govulncheck ./...` is clean; dependencies and the Go toolchain are current
- [ ] [M] New dependencies were reviewed; `go.sum` is committed; `go mod verify` passes

## Related

- `references/database.md`: query construction, transactions and connection handling.
- `references/safety.md`: non-exploitable defensive bugs (nil, slices, maps, conversions).
- `references/errors.md`: what to wrap, what to expose, error messages at boundaries.
- `references/concurrency.md`: synchronizing shared state.
- `references/observability.md`: structured logging, audit trails, tracing.
- `references/dependency-management.md`: upgrades, `govulncheck` in the dependency workflow, module proxies.
- `references/ci.md`: wiring `govulncheck`, `gosec` and `-race` into pipelines.
- `references/testing.md`: fuzz tests.
- `references/troubleshooting.md`: races, leaks and the bug patterns behind many of these findings.

## Sources

- Go security best practices: <https://go.dev/doc/security/best-practices>
- govulncheck: <https://pkg.go.dev/golang.org/x/vuln/cmd/govulncheck>
- gosec: <https://github.com/securego/gosec>
- OWASP Go Secure Coding Practices: <https://owasp.org/www-project-go-secure-coding-practices-guide/>
