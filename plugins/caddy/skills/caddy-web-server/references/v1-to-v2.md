# Caddy v1 to v2

A v1 Caddyfile does not run on v2. Signs of v1: `proxy`, `gzip`, `basicauth` with a plaintext password, `fastcgi`, `browse`, `ext`, `header_upstream`, or `caddy -conf`.

## Behavior changes

- The default port is 443, or 80 if no host is given; v1 used 2015.
- Every site with a hostname or IP gets HTTPS, including local names. Prefix the address with `http://` to opt out.
- Paths match **exactly**. v1's `/foo` prefix match becomes `/foo/*`, or `/foo /foo/*` in a named matcher.
- Static files are served only with an explicit `file_server`.
- Logs are structured JSON.
- `CADDYPATH` is gone; storage follows `XDG_DATA_HOME` or `HOME`. Expect new certificates to be issued.
- v1 plugins do not work in v2. Many are no longer needed.

## Command line

| v1                                       | v2                              |
| ---------------------------------------- | ------------------------------- |
| `caddy`                                  | `caddy run`                     |
| `caddy` with no config, as a file server | `caddy file-server`             |
| `caddy -conf FILE`                       | `caddy run --config FILE`       |
| `caddy -validate`                        | `caddy validate`                |
| Other flags                              | Global options in the Caddyfile |

## Directives

| v1                                           | v2                                                                                  |
| -------------------------------------------- | ----------------------------------------------------------------------------------- |
| `proxy / localhost:9005`                     | `reverse_proxy localhost:9005`                                                      |
| `proxy ... { transparent }`                  | Drop it; this is the default. Add `header_up X-Real-IP {client_ip}` only if needed. |
| `proxy ... { websocket }`                    | Drop it; WebSockets just work                                                       |
| `proxy ... { without /api }`                 | `handle_path /api/* { reverse_proxy ... }`                                          |
| `header_upstream`, `header_downstream`       | `header_up`, `header_down`                                                          |
| `policy`, `try_duration`                     | `lb_policy`, `lb_try_duration`                                                      |
| `gzip`                                       | `encode`                                                                            |
| `basicauth /secret/ Bob pass`                | `basic_auth /secret/* { Bob <hash> }`                                               |
| `browse /files/`                             | `file_server /files/* browse`                                                       |
| `errors { 404 404.html }`                    | `handle_errors { rewrite /{err.status_code}.html` and `file_server }`               |
| `ext .html`                                  | `try_files {path}.html {path}`                                                      |
| `fastcgi / localhost:9000 php`               | `php_fastcgi localhost:9000`, without `php`                                         |
| `header / Name value`                        | `header Name value`                                                                 |
| `rewrite { if ... to ... }`                  | A named matcher plus `rewrite @name /target`                                        |
| `status 404 /secrets/`                       | `respond /secrets/* 404`                                                            |
| `log /path/access.log`                       | `log { output file /path/access.log }`                                              |
| `root`, `redir`, `templates`, `tls cert key` | Same syntax                                                                         |

Blocks shown on one line must be written across several lines.

## Example

v1:

```text
example.com {
	root /var/www
	gzip
	proxy /api localhost:9000 {
		transparent
		websocket
		without /api
	}
}
```

v2:

```caddyfile
example.com {
	encode

	handle_path /api/* {
		reverse_proxy localhost:9000
	}

	handle {
		root /var/www
		file_server
	}
}
```

## Steps

1. Convert directives, checking each path matcher for the exact-match change.
2. Remove workarounds: rewrite chains, `transparent`, `websocket`.
3. Run `caddy fmt --overwrite` and `caddy validate`.
4. Test on a high port or against ACME staging, comparing key URLs with the old server.
5. Switch over, keeping the v1 binary and config for rollback.

Full guide: <https://caddyserver.com/docs/v2-upgrade>
