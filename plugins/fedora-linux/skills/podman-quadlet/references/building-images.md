# Building images for Podman (Amazon Linux 2023 base)

Podman builds images with the same `Containerfile` syntax as a Dockerfile (it uses Buildah under the hood). This reference focuses on building lean, secure images on an Amazon Linux 2023 base, which is the preferred foundation here.

## Contents
- Containerfile is a Dockerfile
- AL2023 base vs minimal
- A solid AL2023 Containerfile (full base)
- Multi-stage build onto the minimal image
- Layer hygiene
- Run as a non-root user
- Build commands
- Pushing to a registry (including ECR)
- Building as a Quadlet `.build` unit

## Containerfile is a Dockerfile

`podman build -t name:tag -f Containerfile .` works exactly like `docker build`. The file can be named `Containerfile` or `Dockerfile`; Podman finds either. Every instruction (`FROM`, `RUN`, `COPY`, `ENV`, `USER`, `ENTRYPOINT`, `CMD`) behaves as you expect. So existing Dockerfiles build unchanged. What follows is about making good choices on the AL2023 base, not about Podman-specific syntax.

## AL2023 base vs minimal

Two AL2023 images on Amazon ECR Public, and the difference matters at build time:

- **Base**: `public.ecr.aws/amazonlinux/amazonlinux:2023`. Around 52 MB. Ships the full, Python-based `dnf` with all subcommands.
- **Minimal**: `public.ecr.aws/amazonlinux/amazonlinux:2023-minimal`. Around 35 MB. Ships `microdnf`, a smaller standalone package manager, **symlinked as `dnf`**. It is the base of the `provided.al2023` Lambda runtime.

The trap: minimal's `microdnf` is not the full `dnf`. Subcommands that full-image examples rely on are missing or limited, notably `dnf swap` and `dnf localinstall`. A Containerfile copied from a full-image tutorial can fail on the minimal image for exactly this reason. Use the full base unless image size is a hard constraint; if you need minimal, stick to plain `dnf install` and avoid `swap`/`localinstall`.

Both support the same install-then-clean pattern. Always clean the cache in the same layer to keep the image small:

```dockerfile
RUN dnf install -y <packages> && dnf clean all && rm -rf /var/cache/dnf
```

## A solid AL2023 Containerfile (full base)

A Python web service, as an example. The principles transfer to any language.

```dockerfile
FROM public.ecr.aws/amazonlinux/amazonlinux:2023

# Install runtime deps and clean the cache in the same layer.
RUN dnf install -y python3 python3-pip shadow-utils \
    && dnf clean all \
    && rm -rf /var/cache/dnf

# Create an unprivileged user to run the app (see "Run as a non-root user").
RUN groupadd --system app && useradd --system --gid app --home-dir /app --no-create-home app

WORKDIR /app

# Copy dependency manifest first so this layer caches when only source changes.
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt

# Copy source after deps so editing code does not bust the dependency layer.
COPY --chown=app:app . .

USER app
EXPOSE 8080
ENTRYPOINT ["python3", "-m", "myapp"]
```

Order matters for build-cache reuse: things that change rarely (base, system packages, dependency installs) go near the top; things that change often (your source) go near the bottom. Editing a source file then only rebuilds the final layers.

## Multi-stage build onto the minimal image

To get a small final image, build in a stage that has the full toolchain and copy only the artifact into a minimal final stage. This pattern shines for compiled languages (Go, Rust) and for any case where build tools should not ship in the running image.

A Go binary onto the minimal AL2023 base:

```dockerfile
# Build stage: full toolchain, discarded after.
FROM public.ecr.aws/docker/library/golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -ldflags "-s -w" -o /out/app ./cmd/app

# Final stage: minimal AL2023, only the binary and any runtime libs.
FROM public.ecr.aws/amazonlinux/amazonlinux:2023-minimal
RUN dnf install -y ca-certificates shadow-utils \
    && dnf clean all && rm -rf /var/cache/dnf \
    && useradd --system --no-create-home app
COPY --from=build /out/app /usr/local/bin/app
USER app
ENTRYPOINT ["/usr/local/bin/app"]
```

A statically linked binary (`CGO_ENABLED=0`) needs almost nothing at runtime, so the minimal base is a good fit. If your binary needs no OS packages at all, you can even copy into `scratch`, but the minimal AL2023 image is a pragmatic middle ground that still gives you a shell and `dnf` for debugging.

## Layer hygiene

Smaller, cache-friendly images come from a few habits:

- **One `RUN` for install plus clean.** Splitting install and `dnf clean all` into separate `RUN`s leaves the cache in an earlier layer, so the cleanup saves nothing. Chain them with `&&`.
- **Order from least to most volatile.** Base, then system packages, then language deps, then source. Maximizes cache hits.
- **Use a `.containerignore`.** Same idea as `.dockerignore`. Keep `.git`, local venvs, build output, and secrets out of the build context so they neither bloat the image nor leak in.
- **Pin versions.** `:2023` floats; for reproducible builds pin to a dated tag like `:2023.6.20241121`. Pin language and dependency versions too.
- **Prefer `COPY` over `ADD`.** `ADD` has surprising URL-fetch and auto-extract behavior. Use `COPY` unless you specifically want extraction.

## Run as a non-root user

Even though rootless Podman already maps container-root to an unprivileged host UID, running the application as a non-root user *inside* the container is still good practice (defense in depth, and it matches how the image would behave under other runtimes). The pattern:

```dockerfile
RUN useradd --system --no-create-home app
# ... set up files, chown what the app must write ...
USER app
```

Two interactions to keep in mind:

- Make sure the app user owns the paths it writes to (`COPY --chown=app:app`, or `chown` in a `RUN`). A non-root user cannot write to root-owned directories.
- The container's user maps through your host user namespace. A file the container writes as its `app` user appears on a host bind mount owned by some high host UID from your subuid range, not by your login user. For data you need to read directly on the host, prefer named volumes or plan the UID mapping deliberately.

## Build commands

```bash
podman build -t myapp:1.4.2 -f Containerfile .          # build and tag
podman build -t myapp:1.4.2 -t myapp:latest .           # multiple tags
podman build --platform linux/arm64 -t myapp:1.4.2 .    # cross-build for a target arch
podman build --no-cache -t myapp:1.4.2 .                # ignore the layer cache
podman build --build-arg VERSION=1.4.2 -t myapp:1.4.2 . # pass a build arg
podman images                                           # confirm the result
podman image inspect myapp:1.4.2                        # check labels, layers, config
```

Builds run rootless too, using the same user namespace as runtime. For ARM-on-x86 or vice versa you may need `qemu-user-static` registered so the foreign-arch instructions can execute.

## Pushing to a registry (including ECR)

Tag with the full registry path, then push. For Amazon ECR, authenticate Podman using the AWS CLI to mint a token:

```bash
# Authenticate Podman to a private ECR registry
aws ecr get-login-password --region us-east-1 \
  | podman login --username AWS --password-stdin \
    111122223333.dkr.ecr.us-east-1.amazonaws.com

# Tag and push
podman tag myapp:1.4.2 111122223333.dkr.ecr.us-east-1.amazonaws.com/myapp:1.4.2
podman push 111122223333.dkr.ecr.us-east-1.amazonaws.com/myapp:1.4.2
```

For auto-update to work later, the image reference in your Quadlet file must be the fully-qualified registry path with a moving tag (for example `:1.4` or `:stable`), because auto-update re-pulls that exact reference and compares digests. A pinned immutable digest never updates, which is sometimes what you want and sometimes not. Choose the tag strategy to match your update policy.

## Building as a Quadlet `.build` unit

For a host build, place these two units in the same Quadlet directory. The example assumes the Containerfile and build context are in the deploy user's `~/src/myapp`.

`myapp.build`:

```ini
[Build]
ImageTag=localhost/myapp:latest
File=%h/src/myapp/Containerfile
SetWorkingDirectory=%h/src/myapp
```

`myapp.container`:

```ini
[Container]
Image=myapp.build
```

The `.build` suffix tells Quadlet to use the build's image tag and order `myapp.service` after `myapp-build.service`. After reloading the user manager, run `systemctl --user cat myapp.service` and check for both `Requires=myapp-build.service` and `After=myapp-build.service`.
