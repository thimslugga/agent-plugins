# Custom builds

- [Choose a method](#choose-a-method)
- [Find and vet a plugin](#find-and-vet-a-plugin)
- [Build in a container image](#build-in-a-container-image)
- [Build with xcaddy](#build-with-xcaddy)
- [Install the binary](#install-the-binary)
- [Embed a site](#embed-a-site)
- [Develop a plugin](#develop-a-plugin)
- [Build failures](#build-failures)

Plugins are Go packages compiled into the binary. First check whether the standard build already covers the need: `caddy list-modules`.

## Choose a method

| Method                       | Use when                                                                                                                             |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Builder image                | Deploying as a container, or Go is not installed                                                                                     |
| `xcaddy`                     | Building a binary for a host, cross-compiling, or developing plugins                                                                 |
| Download page                | Quick trial. <https://caddyserver.com/download> has registered plugins only.                                                         |
| `caddy add-package <module>` | Replaces the current binary in place with the latest release plus the plugin. Experimental, so avoid it on package-managed installs. |

Pin the Caddy version and every plugin version. An unpinned build changes whenever it is rerun.

## Find and vet a plugin

Search <https://caddyserver.com/download>, and <https://github.com/caddy-dns> for DNS providers. A plugin runs with all of Caddy's privileges, including access to private keys, so check its source, maintenance and v2 support before using it.

Find the latest version without cloning:

```bash
curl -s https://proxy.golang.org/github.com/caddy-dns/cloudflare/@latest
```

For uppercase letters in a module path, that URL needs `!` plus the lowercase letter.

## Build in a container image

```dockerfile
FROM docker.io/library/caddy:2.11.9-builder AS builder

RUN xcaddy build v2.11.9 \
    --with github.com/caddy-dns/cloudflare@v0.2.4 \
    --with github.com/mholt/caddy-ratelimit@v0.1.0
RUN setcap cap_net_bind_service=+p /usr/bin/caddy

FROM docker.io/library/caddy:2.11.9

COPY --from=builder /usr/bin/caddy /usr/bin/caddy
```

Keep all three version numbers equal. The second stage keeps the image small.

The `setcap` line matters for hardened containers. The builder sets the capability as `+ep`, and such a binary fails with `Operation not permitted` under `--cap-drop=ALL`. The official image uses `+p`, which starts. It needs Caddy 2.11.8 or later; for older versions, remove the line.

```bash
podman build -t localhost/caddy-custom:2.11.9 .
podman run --rm localhost/caddy-custom:2.11.9 caddy list-modules --skip-standard --versions
```

In Compose, replace `image:` with `build: .`.

## Build with xcaddy

Needs Go; Caddy 2.11 requires Go 1.26 or later. Install xcaddy from <https://github.com/caddyserver/xcaddy/releases>, or:

```bash
go install github.com/caddyserver/xcaddy/cmd/xcaddy@v0.4.7
```

```bash
xcaddy build v2.11.9 \
    --with github.com/caddy-dns/cloudflare@v0.2.4 \
    --output ./caddy
./caddy list-modules --skip-standard --versions
```

Run `./caddy`, not `caddy`; the latter is still the installed binary.

| Need                                      | Argument                                          |
| ----------------------------------------- | ------------------------------------------------- |
| Plugin at a tag, branch or commit         | `--with module@version`                           |
| Local fork of a plugin                    | `--with module=../path`                           |
| Remote fork                               | `--with module=github.com/me/fork@branch`         |
| Fork of Caddy itself                      | `--with github.com/caddyserver/caddy/v2=../caddy` |
| Replace a dependency that is not a plugin | `--replace module=../path`                        |

Cross-compile with the usual Go variables: `GOOS=linux GOARCH=arm64 xcaddy build v2.11.9 --output ./caddy-arm64`.

| Variable                | Effect                                             |
| ----------------------- | -------------------------------------------------- |
| `CADDY_VERSION`         | Default Caddy version                              |
| `XCADDY_SETCAP=1`       | Set the low-port capability, using sudo if present |
| `XCADDY_SKIP_CLEANUP=1` | Keep the generated module for debugging            |
| `XCADDY_GO_BUILD_FLAGS` | Replace the default build flags                    |
| `XCADDY_WHICH_GO`       | Go command to use                                  |

xcaddy only generates a `main.go` that imports the plugins and runs `go build`. If it gets in the way, copy [Caddy's main.go](https://github.com/caddyserver/caddy/blob/master/cmd/caddy/main.go), add imports, and build it yourself.

## Install the binary

Validate the live config with the new binary first, as described in the skill's workflow.

Debian and Ubuntu, keeping the package's unit and config. The diversion stops upgrades from overwriting the custom binary:

```bash
sudo dpkg-divert --divert /usr/bin/caddy.default --rename /usr/bin/caddy
sudo mv ./caddy /usr/bin/caddy.custom
sudo update-alternatives --install /usr/bin/caddy caddy /usr/bin/caddy.default 10
sudo update-alternatives --install /usr/bin/caddy caddy /usr/bin/caddy.custom 50
sudo systemctl restart caddy
```

Switch back with `sudo update-alternatives --config caddy`. From now on, security updates are your job: rebuild for each Caddy release.

Elsewhere, install to `/usr/local/bin/caddy`, point the unit's `ExecStart` and `ExecReload` at it with `systemctl edit`, and set the [SELinux label](install-and-run.md#selinux) if needed.

## Embed a site

`--embed` packs files into the binary. The optional alias becomes a subdirectory:

```bash
xcaddy build v2.11.9 --embed app:./dist --output ./caddy
```

```caddyfile
{
	filesystem assets embedded
}

:8080 {
	root * /app
	file_server {
		fs assets
	}
}
```

## Develop a plugin

From inside the plugin's Go module, plain `xcaddy` acts like `go run` with the plugin included:

```bash
xcaddy list-modules
xcaddy -- run --config Caddyfile
```

Put `--` before Caddy flags, or xcaddy rejects them. `--with` is not accepted here; to combine plugins, build:

```bash
xcaddy build --with github.com/me/my-plugin=. --with github.com/caddy-dns/cloudflare@v0.2.4
```

Module lifecycle: register in `init()`, decode JSON, `Provision`, `Validate`, use, `Cleanup`. During a reload the old and new configs run at the same time, so do not claim an exclusive resource in `Provision` without sharing it, for example through a `caddy.UsagePool`. Guides: <https://caddyserver.com/docs/extending-caddy> and <https://caddyserver.com/docs/architecture>

## Build failures

| Message                                | Fix                                                                                                          |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `cannot find module providing package` | Wrong import path; some plugins live in a subpackage. For a non-plugin dependency, use `--replace`.          |
| `go.mod requires go >= X`              | Upgrade Go, or use a newer builder image. The image sets `GOTOOLCHAIN=local`, so Go does not upgrade itself. |
| Compile errors inside a dependency     | The plugin does not support this Caddy version. Try a newer plugin tag, then an older Caddy.                 |
| Plugin missing from `list-modules`     | The wrong binary is running. Check `command -v caddy` and the unit's `ExecStart`.                            |
