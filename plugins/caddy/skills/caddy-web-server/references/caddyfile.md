# Caddyfile

- [Structure](#structure)
- [Site addresses](#site-addresses)
- [Matchers](#matchers)
- [Directive order, handle and route](#directive-order-handle-and-route)
- [Static files and SPAs](#static-files-and-spas)
- [PHP](#php)
- [Redirects, rewrites and errors](#redirects-rewrites-and-errors)
- [Headers](#headers)
- [Authentication and access control](#authentication-and-access-control)
- [Logging](#logging)
- [Snippets, imports and environment variables](#snippets-imports-and-environment-variables)
- [Global options](#global-options)

## Structure

```caddyfile
{
	# Global options. Must be the first block. Optional.
	email admin@example.com
}

(common) {
	# Snippet, reused with `import common`.
	encode
}

example.com {
	# Site block: matchers and directives go here.
	import common
	@api path /api/*
	reverse_proxy @api localhost:9000
	root /srv
	file_server
}
```

- `{` ends its line and has a space before it. `}` is on its own line.
- Braces may be omitted only if the file has a single site.
- Nothing is inherited between sites. A request is handled by exactly one site block, the most specific match.
- Quote values that contain spaces, with `"..."` or backticks. Backticks avoid escaping inner quotes.
- `#` starts a comment only at the start of a token.

`caddy adapt --pretty` prints the resulting JSON. Use it to see the real handler order.

## Site addresses

| Address                  | Result                                               |
| ------------------------ | ---------------------------------------------------- |
| `example.com`            | HTTPS, public certificate, HTTP redirect             |
| `*.example.com`          | HTTPS, wildcard certificate; needs the DNS challenge |
| `localhost`, `127.0.0.1` | HTTPS from Caddy's local CA                          |
| `localhost:8080`         | HTTPS on 8080, because a hostname is present         |
| `:8080`                  | Plain HTTP, any host                                 |
| `http://example.com`     | Plain HTTP, only that host                           |
| `https://`               | HTTPS for any host; used with on-demand TLS          |

A host in the address is also a `Host` filter: a site for `localhost` does not answer `127.0.0.1`. A wildcard covers exactly one label. Separate multiple addresses with a comma and a space. Each address may appear once per file.

## Matchers

A matcher goes right after the directive name:

- omitted or `*`: every request
- `/path`: **exact** path. `/api/*` matches below `/api/` but not `/api`; `/api*` also matches `/apiary`.
- `@name`: a named matcher defined in the same site

```caddyfile
example.com {
	@write {
		method POST PUT
		path /api/*
	}
	reverse_proxy @write localhost:9001

	@api path /api /api/*
	reverse_proxy @api localhost:9000

	@internal `client_ip('10.0.0.0/8') && !path('/public/*')`
	respond @internal "internal" 200
}
```

Different matchers in one set are ANDed; several values for one matcher are ORed. For anything more complex, use a CEL expression in backticks. Common matchers: `path`, `path_regexp`, `host`, `method`, `header`, `header_regexp`, `query`, `client_ip`, `remote_ip`, `file`, `protocol`, `not`, `expression`.

`remote_ip` is the immediate peer. `client_ip` honors `X-Forwarded-For`, but only from configured `trusted_proxies`.

If the first argument itself starts with `/`, it could be read as a matcher. `root /srv` works because it has one argument; `root * /srv` is always unambiguous.

## Directive order, handle and route

Default order of the common directives (first runs first):

```text
root, header, request_body, redir, method, rewrite, uri, try_files,
basic_auth, forward_auth, request_header, encode, templates,
handle, handle_path, route,
abort, error, respond, metrics, reverse_proxy, php_fastcgi, file_server
```

Consequences:

- `redir` and `rewrite` run before `basic_auth`.
- `basic_auth` runs before `respond`, so an unauthenticated health check needs its own `handle`, as shown under [Authentication](#authentication-and-access-control).
- `reverse_proxy` and `file_server` can sit side by side; the proxy takes what it matches.
- The same directive with different single-path matchers sorts longest path first. Named matchers keep the order written.

| Use                     | When                                                                             |
| ----------------------- | -------------------------------------------------------------------------------- |
| `handle [matcher]`      | Branches that must not overlap. The first match wins; no matcher means fallback. |
| `handle_path /prefix/*` | Same, and strips the prefix. Takes one path matcher only.                        |
| `route`                 | Directives must run in the order written.                                        |

A plugin directive either registers its own position or needs one from you. If adapting fails because the directive is not ordered, wrap it in `route`, or set `order <directive> before <other>` in the global options.

## Static files and SPAs

```caddyfile
example.com {
	root /srv/site
	encode
	file_server {
		hide .git .env
		precompressed
	}
}
```

- `file_server browse` turns on directory listings.
- `root` alone serves nothing; `file_server` is required.
- `hide` is not a security boundary. Keep secrets outside the root. Symlinks inside the root can lead outside it.
- `encode` defaults to zstd and gzip. `precompressed` serves existing `.br`, `.zst` and `.gz` files.

SPA with an API. Keep the API in its own `handle`, or `try_files` rewrites unknown API paths to `index.html`:

```caddyfile
example.com {
	encode

	handle /api/* {
		reverse_proxy localhost:8000
	}

	handle {
		root /srv/app
		route {
			try_files {path} /index.html
			header /index.html Cache-Control "public, max-age=0, must-revalidate"
		}
		file_server
	}
}
```

The `route` makes `header` see the rewritten path; by default `header` runs before `try_files`.

## PHP

```caddyfile
example.com {
	root /srv/public
	encode
	php_fastcgi unix//run/php/php-fpm.sock
	file_server
}
```

`php_fastcgi` handles `index.php` routing. Use `localhost:9000` for a TCP listener. The socket path varies by distribution, and the `caddy` user needs access to it.

## Redirects, rewrites and errors

```caddyfile
example.com {
	redir /old /new permanent
	redir /docs/* https://docs.example.com{uri}
	rewrite /health /healthz.txt

	root /srv
	file_server

	handle_errors 404 {
		rewrite /404.html
		file_server
	}
	handle_errors {
		respond "{err.status_code} {err.status_text}"
	}
}
```

`redir` is 302 unless told otherwise. Use `permanent` only once the target is settled, since browsers cache it. `rewrite` is internal and invisible to the client.

`handle_errors` catches errors that Caddy raises, including 502 and 503 when a proxy has no reachable backend. It does not catch error responses returned by a backend; for those, use `handle_response` or `intercept`.

## Headers

```caddyfile
example.com {
	header {
		X-Content-Type-Options nosniff
		-Server
		?Cache-Control "max-age=3600"
		>X-Frame-Options DENY
	}
	reverse_proxy localhost:3000
}
```

`header` changes responses; `request_header` changes requests. Prefixes: `+` add, `-` delete, `?` set if absent, `>` apply late. Use `>` to override a header the backend also sets, otherwise both values are sent.

HSTS (`Strict-Transport-Security`) is not set by default. Browsers remember it, so add it only when the site will stay on HTTPS.

## Authentication and access control

Create the hash. This prompts without echo:

```bash
caddy hash-password --algorithm argon2id
```

```caddyfile
example.com {
	handle /healthz {
		respond "ok"
	}

	handle {
		basic_auth argon2id {
			alice {env.ALICE_HASH}
		}
		reverse_proxy localhost:3000
	}
}
```

The default algorithm is bcrypt; name `argon2id` in both places if used. A hash contains `$`, which Docker Compose files and shells expand, so quote or escape it there.

Allow only private networks:

```caddyfile
example.com {
	@denied not client_ip private_ranges
	abort @denied
	reverse_proxy localhost:3000
}
```

Delegate to an auth gateway such as Authelia:

```caddyfile
app.example.com {
	forward_auth authelia:9091 {
		uri /api/authz/forward-auth
		copy_headers Remote-User Remote-Groups Remote-Name Remote-Email
	}
	reverse_proxy app:8080
}
```

## Logging

Access logs are off until `log` appears in the site. Runtime logs always go to stderr, which is journald under systemd.

```caddyfile
example.com {
	log {
		output file /var/log/caddy/access.log {
			roll_size 100MiB
			roll_keep 10
			roll_keep_for 720h
		}
	}
	reverse_proxy localhost:3000
}
```

- The directory must be writable by the service user. The file is created with mode `0600`.
- `Cookie`, `Set-Cookie`, `Authorization` and `Proxy-Authorization` are redacted by default. Query strings are not.
- Changing options for an existing log file needs a restart, not a reload.
- `log_skip /healthz` excludes requests.

## Snippets, imports and environment variables

```caddyfile
(proxy) {
	encode
	reverse_proxy {args[0]}
}

{$DOMAIN:localhost} {
	import proxy localhost:3000
}

admin.example.com {
	import proxy localhost:4000
}
```

`import sites/*.caddyfile` includes files, relative to the importing file. A glob with no matches is not an error, so check for typos.

| Syntax                         | Evaluated                                    | Use for                        |
| ------------------------------ | -------------------------------------------- | ------------------------------ |
| `{$NAME}` or `{$NAME:default}` | Before parsing; may expand to several tokens | Site addresses, upstream lists |
| `{env.NAME}`                   | At runtime, where the field supports it      | Secrets                        |
| `{file./abs/path}`             | At runtime                                   | Docker or systemd credentials  |

An unset variable becomes an empty string without an error. For a reload, `{$NAME}` is read from the environment of the `caddy reload` command, not from the running server.

Useful placeholders: `{host}`, `{uri}`, `{path}`, `{query}`, `{method}`, `{client_ip}`, `{header.X}`, `{labels.1}`, `{re.name.1}`.

## Global options

```caddyfile
{
	email admin@example.com
	debug
	grace_period 10s

	servers {
		trusted_proxies static private_ranges
		trusted_proxies_strict
	}
}

example.com {
	respond "ok"
}
```

| Option                    | Effect                                                                            |
| ------------------------- | --------------------------------------------------------------------------------- |
| `email`                   | ACME account contact; recommended                                                 |
| `debug`                   | Debug-level logs                                                                  |
| `acme_ca`                 | ACME directory URL, such as staging                                               |
| `acme_dns`                | DNS challenge for every site; needs a plugin                                      |
| `local_certs`             | Issue every certificate from the local CA                                         |
| `skip_install_trust`      | Do not install the local root CA                                                  |
| `auto_https off`          | Disable certificates and redirects. `disable_redirects` turns off only redirects. |
| `http_port`, `https_port` | Internal ports, when 80 and 443 are forwarded to others                           |
| `admin off`               | Disable the admin API. `caddy reload` stops working.                              |
| `grace_period`            | Limit for draining connections; unlimited by default, which can stall reloads     |
| `storage`                 | Certificate storage; share it between instances to form a cluster                 |
| `order`                   | Position of a plugin directive                                                    |

Full list: <https://caddyserver.com/docs/caddyfile/options>
