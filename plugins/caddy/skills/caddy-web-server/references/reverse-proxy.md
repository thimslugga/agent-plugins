# Reverse proxy

- [Defaults](#defaults)
- [Upstream addresses](#upstream-addresses)
- [Paths and prefixes](#paths-and-prefixes)
- [Load balancing and health checks](#load-balancing-and-health-checks)
- [HTTPS upstreams](#https-upstreams)
- [Behind a CDN or another proxy](#behind-a-cdn-or-another-proxy)
- [WebSockets, streaming and timeouts](#websockets-streaming-and-timeouts)
- [Maintenance page](#maintenance-page)

## Defaults

`reverse_proxy localhost:3000` is usually complete. Do not port nginx boilerplate:

- `Host` passes through unchanged. For `https://` upstreams, Caddy 2.11 and later sets it to the upstream's host.
- `X-Forwarded-For`, `X-Forwarded-Proto` and `X-Forwarded-Host` are set. Values sent by untrusted clients are dropped.
- WebSockets and server-sent events need no configuration.

`X-Real-IP` is not set. Add `header_up X-Real-IP {client_ip}` if the application requires it.

## Upstream addresses

| Form                          | Meaning                    |
| ----------------------------- | -------------------------- |
| `localhost:3000`              | Plain HTTP                 |
| `https://backend.example.com` | TLS                        |
| `h2c://localhost:50051`       | Cleartext HTTP/2, for gRPC |
| `unix//run/app.sock`          | Unix socket                |
| `localhost:8001-8004`         | One upstream per port      |

An upstream cannot contain a path; `http://host:9000/api` is rejected. Use a `rewrite`. All upstreams in one block must share a scheme.

In containers, use the service name and the port the application listens on inside its container: with `ports: ["3030:3000"]`, that is `app:3000`. To reach a service on the host, use `host.docker.internal` (Docker Desktop) or `host.containers.internal` (Podman).

## Paths and prefixes

```caddyfile
example.com {
	# Backend receives /api/users
	handle /api/* {
		reverse_proxy localhost:9000
	}

	# Backend receives /users for /v1/users
	redir /v1 /v1/
	handle_path /v1/* {
		reverse_proxy localhost:9001
	}

	# Backend receives /new/users for /old/users
	handle_path /old/* {
		rewrite /new{path}
		reverse_proxy localhost:9002
	}

	handle {
		respond "Not found" 404
	}
}
```

`handle_path /v1/*` does not match a bare `/v1`; hence the `redir`.

Stripping a prefix often breaks an application's assets, links and redirects, because it does not know its public prefix. Set the application's base-path option if it has one and use `handle`. Otherwise give it a subdomain.

## Load balancing and health checks

```caddyfile
example.com {
	reverse_proxy node1:80 node2:80 node3:80 {
		lb_policy least_conn
		lb_try_duration 5s

		# Active: poll in the background
		health_uri /healthz
		health_interval 10s
		health_timeout 2s

		# Passive: learn from real requests
		fail_duration 30s
		max_fails 3
	}
}
```

- Both kinds of health check, and retries, are off by default. With multiple upstreams and no checks, a dead backend keeps receiving traffic.
- The default policy is `random`. Others include `round_robin`, `weighted_round_robin`, `least_conn`, `first`, `ip_hash`, `client_ip_hash`, `cookie`, `header` and `uri_hash`.
- `first` gives primary and standby failover, but only with health checks on.
- `cookie` gives sticky sessions. Set a secret: `lb_policy cookie lb {env.LB_SECRET}`.
- Active checks expect status 200. Use `health_status 2xx` to widen that. Redirects count as failures.
- After a connection succeeds, only `GET` requests are retried by default. Do not widen this to non-idempotent methods.
- For changing backends, use `dynamic a <name> <port>` or `dynamic srv <name>`. Active checks do not run on dynamic upstreams.

Upstream state: `curl -s localhost:2019/reverse_proxy/upstreams`

## HTTPS upstreams

```caddyfile
example.com {
	reverse_proxy https://10.0.0.5:8443 {
		transport http {
			tls_trust_pool file /etc/caddy/backend-ca.pem
			tls_server_name app.internal
		}
	}
}
```

- For a publicly trusted certificate, `reverse_proxy https://backend.example.com` is enough.
- `tls_server_name` must match the certificate when connecting by IP.
- If the backend routes by the original hostname, add `header_up Host {hostport}`.
- On a trusted private network, plain HTTP is more honest than `tls_insecure_skip_verify`.

## Behind a CDN or another proxy

Without `trusted_proxies`, `{client_ip}`, logs and `X-Forwarded-For` show the front proxy, and applications may build `http://` URLs.

```caddyfile
{
	servers {
		trusted_proxies static 10.0.0.0/8
		trusted_proxies_strict
	}
}

http://app.example.com {
	reverse_proxy app:8080
}
```

- List only addresses you control or the CDN's published ranges. A client in a trusted range can forge its IP.
- `trusted_proxies_strict` reads the header right to left. Use it with proxies that append, such as AWS ALB, CloudFront, Cloudflare and HAProxy.
- For another header, add `client_ip_headers CF-Connecting-IP` in the same block.
- If the front proxy terminates TLS, use an `http://` address here. Otherwise Caddy redirects to HTTPS, which can loop.

## WebSockets, streaming and timeouts

- A reload closes open WebSockets. Set `stream_close_delay 5m` to let them finish.
- For buffered streaming responses, set `flush_interval -1`. It is automatic for `text/event-stream` and responses of unknown length.
- The dial timeout is 3s. There is no response timeout by default; set one in the transport:

```caddyfile
example.com {
	reverse_proxy localhost:3000 {
		stream_close_delay 5m
		transport http {
			dial_timeout 2s
			response_header_timeout 60s
		}
	}
}
```

Intermittent 502 with "connection reset by peer" usually means the backend closes idle connections before Caddy does. Set `keepalive` in the transport below the backend's keep-alive timeout.

## Maintenance page

```caddyfile
example.com {
	reverse_proxy localhost:3000

	handle_errors 502 503 {
		root * /srv/maintenance
		rewrite * /index.html
		file_server
	}
}
```

The page is served with the original error status, so clients know the outage is temporary.

Full directive: <https://caddyserver.com/docs/caddyfile/directives/reverse_proxy>
