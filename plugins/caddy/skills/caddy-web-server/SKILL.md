---
name: caddy-web-server
description: Installs, configures, runs and troubleshoots the Caddy v2 web server, covering Caddyfile authoring, reverse proxying, static sites and SPAs, automatic HTTPS and ACME DNS challenges, systemd and container deployment, custom builds with xcaddy plugins, and Caddy v1 to v2 migration. Use when a task mentions Caddy, a Caddyfile, xcaddy or caddy-dns, or needs a web server or TLS-terminating reverse proxy and Caddy is the chosen or existing server. Not for nginx, Apache, Traefik or HAProxy configuration, except when converting it to Caddy.
compatibility: Commands need caddy v2 on PATH, or Podman or Docker. Custom builds need Go and xcaddy, or the caddy builder image. Checked against Caddy 2.11.9 and xcaddy 0.4.7.
---

# Caddy web server

Caddy is a single static binary. Its native config is JSON; the Caddyfile is an adapter that compiles to that JSON. Plugins are compiled in, not loaded at runtime, so adding one means replacing the binary.

Two defaults cause most surprises:

- **A hostname or IP in the site address turns on HTTPS** and an HTTP to HTTPS redirect. `example.com` asks a public CA for a certificate as soon as the config loads. `:8080` and `http://example.com` stay plain HTTP.
- **Directives run in a fixed built-in order**, not the order written. Use `handle` for exclusive branches and `route` for literal order.

## Workflow

1. **Inspect what exists.** Changing a running server is different from starting a new one.

   ```bash
   caddy version
   caddy list-modules --skip-standard --versions # plugins in this binary
   systemctl status caddy                        # unit file, user and config path
   ```

   Config is usually `/etc/caddy/Caddyfile`. Find the real path in the unit's `ExecStart` or the container's mounts. If the server is configured through the admin API (`caddy-api.service` or `--resume`), do not switch it to a file: the two workflows overwrite each other.

2. **Pick the reference** from the table below and write the smallest config that does the job. Leave TLS versions, ciphers and proxy headers alone unless there is a stated requirement; the defaults are secure and already set `X-Forwarded-*`.

3. **Format and validate** before touching a running server.

   ```bash
   caddy fmt --overwrite Caddyfile
   caddy validate --config Caddyfile --adapter caddyfile
   ```

   Pass `--adapter caddyfile` whenever the filename does not start with `Caddyfile` or end in `.caddyfile`; otherwise Caddy parses the file as JSON.

   `validate` provisions modules for real. It creates log files named in the config and local CA keys in the data directory, owned by whoever runs it. For a system service, run it as the service user, or the service can later fail with permission errors:

   ```bash
   sudo -u caddy env HOME=/var/lib/caddy caddy validate --config /etc/caddy/Caddyfile
   ```

   Values that come from the unit's `Environment=` or `EnvironmentFile=` are not visible here. Supply them with `--envfile`, or expect errors about empty tokens.

4. **Apply with a reload, never stop and start.** A failed reload leaves the old config running.

   ```bash
   sudo systemctl reload caddy              # packaged service
   caddy reload --config /path/to/Caddyfile # foreground or `caddy start` process
   ```

   Restart only for a new binary, changed unit environment variables, or changed options on an existing log file.

5. **Verify the behavior**, not only that the process is up. See [Validation](#validation).

## Quick starts

No config file needed. Both commands disable the admin API, so they do not collide with another instance.

```bash
caddy file-server --root ./public --listen :8080
caddy reverse-proxy --from :8080 --to :9000
```

A typical production Caddyfile:

```caddyfile
{
	email admin@example.com
}

example.com {
	encode
	reverse_proxy localhost:3000
}

static.example.com {
	root /srv/static
	encode
	file_server
}

www.example.com {
	redir https://example.com{uri}
}
```

## References

| Task                                                                                                                                      | Read                                             |
| ----------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| Write or fix a Caddyfile: addresses, matchers, directive order, snippets, env vars, static files, SPA, PHP, auth, logging, global options | [Caddyfile](references/caddyfile.md)             |
| Proxy to one or more backends: load balancing, health checks, HTTPS upstreams, WebSockets, path prefixes, being behind a CDN              | [Reverse proxy](references/reverse-proxy.md)     |
| Certificates: public, local, wildcard, DNS challenge, on-demand, staging, or a failed issuance                                            | [Automatic HTTPS](references/automatic-https.md) |
| Install or upgrade Caddy; run it with systemd, Docker or Podman; look up a CLI command or the admin API                                   | [Install and run](references/install-and-run.md) |
| Add a plugin or module, build with xcaddy, or develop a plugin                                                                            | [Custom builds](references/custom-builds.md)     |
| Convert a Caddy v1 config                                                                                                                 | [v1 to v2](references/v1-to-v2.md)               |

For a directive or option not covered, read its page at `https://caddyserver.com/docs/caddyfile/directives/<name>` rather than guessing at subdirectives. Global options are at `https://caddyserver.com/docs/caddyfile/options`.

## Safety rules

- **Test ACME issuance against staging.** Production rate limits can block a domain for up to a week. Set `acme_ca https://acme-staging-v02.api.letsencrypt.org/directory` globally, then remove it. See [Automatic HTTPS](references/automatic-https.md#test-with-staging).
- **Keep the data directory persistent.** It holds private keys and certificates and is not a cache. Do not delete it to fix a problem; that forces reissuance and can hit rate limits.
- **Do not expose the admin API.** It listens on `localhost:2019` with no authentication and can replace the whole config.
- **Keep secrets out of the Caddyfile.** Use `{env.NAME}` or `{file./run/secrets/name}`. `basic_auth` takes only hashes, made with `caddy hash-password`; let it prompt or pipe the password in, since `--plaintext` lands in shell history.
- **Never enable `on_demand` TLS on a public server without an `ask` endpoint.** Anyone could trigger unlimited issuance.
- **Avoid `tls_insecure_skip_verify`.** Trust the upstream's CA with `tls_trust_pool` instead.
- Ask before running `caddy trust`; it adds a root CA to the system trust store.

## Validation

The task is done when these hold:

1. `caddy fmt` exits 0 (it exits 1 if the file still needs formatting) and `caddy validate` prints `Valid configuration`.

2. The reload succeeded and the logs have no new errors: `journalctl -u caddy --since '5 min ago' --no-pager`.

3. A request to each changed route returns the expected status and body. Include one that must not match. Test before DNS points at the server with:

   ```bash
   curl -sv --resolve example.com:443:127.0.0.1 https://example.com/ -o /dev/null
   ```

4. For a new public site, the certificate issuer is the expected CA, not staging or `Caddy Local Authority`.

5. For a custom build, `caddy list-modules --skip-standard` lists each requested plugin.

## Common failures

| Symptom                                                                 | Cause and fix                                                                                                                                                                          |
| ----------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `module not registered: dns.providers.X` or `unrecognized directive: X` | The binary lacks the plugin. Run `caddy list-modules --skip-standard`, then see [Custom builds](references/custom-builds.md). For a directive, also check the spelling.                |
| `config is not valid JSON ... did you mean to use a config adapter`     | Add `--adapter caddyfile`.                                                                                                                                                             |
| Empty `200` response with no body                                       | No site or `handle` matched the request, often because the `Host` header differs from the site address.                                                                                |
| `502`                                                                   | Caddy cannot reach the backend. In a container, `localhost` is the container itself; use the service name and its internal port. On SELinux hosts, check `ausearch -m avc -ts recent`. |
| `bind: permission denied` on 80 or 443                                  | Use the packaged unit, which grants the capability, or see [low ports](references/install-and-run.md#low-ports).                                                                       |
| `bind: address already in use`                                          | Find the other process with `ss -ltnp`. On port 2019, another Caddy instance is running.                                                                                               |
| Config edits have no effect                                             | It was not reloaded, or the service reads another file. Compare with `curl -s localhost:2019/config/`.                                                                                 |
| `403` or `404` for files under `/home`                                  | The `caddy` user cannot traverse `/home`. Serve from `/srv` or `/var/www/html`.                                                                                                        |
| Certificate not issued                                                  | See [failed issuance](references/automatic-https.md#diagnose-a-failed-issuance).                                                                                                       |

For more detail, add `debug` to the global options, reload, and read the logs. Access logs are separate and off until a site has a `log` directive.
