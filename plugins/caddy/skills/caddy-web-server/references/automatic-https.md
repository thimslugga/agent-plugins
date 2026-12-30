# Automatic HTTPS

- [Choose a certificate source](#choose-a-certificate-source)
- [Requirements for public certificates](#requirements-for-public-certificates)
- [Test with staging](#test-with-staging)
- [Local and internal names](#local-and-internal-names)
- [DNS challenge and wildcards](#dns-challenge-and-wildcards)
- [Your own certificate](#your-own-certificate)
- [On-demand TLS](#on-demand-tls)
- [Mutual TLS](#mutual-tls)
- [Storage](#storage)
- [Diagnose a failed issuance](#diagnose-a-failed-issuance)

## Choose a certificate source

| Situation                                                     | Use                                                            |
| ------------------------------------------------------------- | -------------------------------------------------------------- |
| Public name, ports 80 or 443 reachable from the internet      | Nothing; it is automatic                                       |
| Public name, server not reachable, or a wildcard              | DNS challenge; needs a `caddy-dns` plugin                      |
| `localhost`, private IPs, `.internal`, `.local`, `.home.arpa` | Local CA; automatic                                            |
| Public-looking name used only internally                      | `tls internal`, or the DNS challenge for a trusted certificate |
| `*.ts.net`                                                    | Fetched from the local Tailscale daemon; automatic             |
| Certificate supplied by someone else                          | `tls cert.pem key.pem`                                         |
| Customer domains not known in advance                         | On-demand TLS with `ask`                                       |

## Requirements for public certificates

Check these before the first load, because failed attempts count against rate limits:

1. Public A and AAAA records point at this server. A stale AAAA record is a common cause of failure.
2. Port 80 (HTTP challenge) or 443 (TLS-ALPN challenge) reaches Caddy from the internet, through any firewall, security group and NAT. Open `443/udp` as well for HTTP/3.
3. The data directory is writable and persistent.

Caddy tries Let's Encrypt, then ZeroSSL. It retries in the background with backoff for up to 30 days, so the server can be up while certificates are still missing.

## Test with staging

```caddyfile
{
	email admin@example.com
	acme_ca https://acme-staging-v02.api.letsencrypt.org/directory
}

example.com {
	respond "ok"
}
```

Staging certificates are not trusted, so test with `curl -k`. When issuance works, remove `acme_ca` and reload. Then confirm the issuer:

```bash
openssl s_client -connect example.com:443 -servername example.com </dev/null 2>/dev/null |
    openssl x509 -noout -issuer -dates
```

## Local and internal names

`localhost` needs no config. For another name, use `tls internal`:

```caddyfile
app.home.arpa {
	tls internal
	reverse_proxy localhost:3000
}
```

Caddy creates a root CA and tries to install it in the system trust store. An unprivileged service or a container cannot, so clients show warnings until the root is trusted:

- On the same machine: `sudo caddy trust` while Caddy is running. This changes the system trust store, so ask first.
- On other devices: install `pki/authorities/local/root.crt` from the data directory. Copy only `root.crt`, never `root.key`.
- For one-off tests: `curl --cacert root.crt https://app.home.arpa/`.

Some browsers use their own trust store and need the root imported there. Set `skip_install_trust` in the global options to stop the automatic attempt.

## DNS challenge and wildcards

Wildcard certificates require the DNS challenge, and it is the only one that works without inbound access. It needs a build with the provider's plugin; see [Custom builds](custom-builds.md). Provider names and parameters are in each repository at <https://github.com/caddy-dns>.

```caddyfile
{
	acme_dns cloudflare {env.CF_API_TOKEN}
}

*.example.com {
	@app host app.example.com
	handle @app {
		reverse_proxy localhost:3000
	}

	@wiki host wiki.example.com
	handle @wiki {
		reverse_proxy localhost:4000
	}

	handle {
		abort
	}
}
```

- To limit it to one site, use `tls { dns cloudflare {env.CF_API_TOKEN} }` there, on separate lines, instead of `acme_dns`.
- Since 2.10, a separate `app.example.com` site reuses a configured wildcard certificate. Use `tls force_automate` to get its own.
- `*.example.com` does not cover `example.com` or `a.b.example.com`.
- Scope the API token to editing DNS records in the one zone. Supply it through the service environment or a mounted secret, not the Caddyfile.
- An error that the API token `''` is invalid means the variable is not set in Caddy's environment.
- If propagation checks fail because of split-horizon DNS, set `resolvers 1.1.1.1` in the `tls` block.
- If your provider has no plugin, point a CNAME from `_acme-challenge` to a zone that does and set `dns_challenge_override_domain` to the full CNAME target.

## Your own certificate

```caddyfile
example.com {
	tls /etc/caddy/certs/fullchain.pem /etc/caddy/certs/key.pem
	reverse_proxy localhost:3000
}
```

Include intermediates in the certificate file, and make the key readable by the `caddy` user only. Caddy does not renew these. After replacing the files, run `caddy reload --force`; an unchanged config is otherwise skipped. The packaged unit's reload already uses `--force`.

## On-demand TLS

Issues a certificate during the first handshake for an unknown name. Use it only when domains are not known in advance, for example customer domains.

```caddyfile
{
	on_demand_tls {
		ask http://localhost:5555/check
	}
}

https:// {
	tls {
		on_demand
	}
	reverse_proxy localhost:3000
}
```

Caddy calls `ask` with `?domain=<name>`, and any 2xx allows issuance. The endpoint must reject unknown domains and answer within milliseconds.

## Mutual TLS

```caddyfile
example.com {
	tls {
		client_auth {
			mode require_and_verify
			trust_pool file /etc/caddy/client-ca.pem
		}
	}
	reverse_proxy localhost:3000
}
```

`mode require` alone accepts any certificate without verifying it.

## Storage

| Setup             | Data directory                                      |
| ----------------- | --------------------------------------------------- |
| systemd package   | `/var/lib/caddy/.local/share/caddy`                 |
| Official image    | `/data/caddy`                                       |
| Running as a user | `$XDG_DATA_HOME/caddy`, else `~/.local/share/caddy` |

It contains private keys, so protect backups. Instances that share a storage backend coordinate issuance as a cluster.

## Diagnose a failed issuance

```bash
journalctl -u caddy --no-pager | grep -E 'obtain|challenge|acme' | tail -50
dig +short A example.com @1.1.1.1
dig +short AAAA example.com @1.1.1.1
curl -sI http://example.com/ # run from outside the network
```

| Log or symptom                                   | Likely cause                                                                                                |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| Timeout or connection refused during a challenge | Firewall, NAT or security group blocks 80 and 443                                                           |
| Challenge reaches another server, or returns 404 | Wrong DNS record, stale AAAA, or a CDN in front. Behind a CDN, use the DNS challenge.                       |
| `rateLimited` or HTTP 429                        | Too many attempts. Stop reloading, switch to staging, and wait for the time in the message.                 |
| CAA error                                        | Add the CA to the domain's CAA record                                                                       |
| No attempt in the logs                           | The address uses `http://` or port 80, `auto_https` is off, or a loaded certificate already covers the name |

A reload cancels issuance in progress, so do not reload repeatedly while waiting.

More: <https://caddyserver.com/docs/automatic-https>. Encrypted ClientHello (`ech`) is covered there too; it needs a DNS plugin.
