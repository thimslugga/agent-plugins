# Impeccable, local edition

This suite adapts Impeccable skill 4.11.1 and engine 0.1.31 for offline frontend design reviews. It bundles a Linux x86-64 executable built with a dedicated local command dispatcher. It reads project files and writes reports in the project.

## Run from the project

Use the absolute path to this skill's launcher while keeping the current working directory in the project.

```sh
"$skill_dir/scripts/impeccable" context --target src
"$skill_dir/scripts/impeccable" detect --json src
"$skill_dir/scripts/impeccable" detect --list-rules
"$skill_dir/scripts/impeccable" foundations .
```

The detector has 62 rules. Local HTML uses its static HTML engine. Framework source gets source-level checks. For rendered states, use the [offline browser workflow](reference/live-setup.md). It starts an optional local dev server and a clean Chromium profile together inside a Linux network namespace with only loopback. It requires locally installed bubblewrap, Python Playwright and Chromium. The scanner itself needs none of those tools.

On another platform, build the local executable for that platform or follow the manual workflow in [SKILL.md](SKILL.md). The launchers resolve only a sibling local-edition executable. Existing local project assets and recordings can be used directly.

## Provenance and maintenance

Upstream is [pbakaus/impeccable at skill-v4.11.1](https://github.com/pbakaus/impeccable/tree/2fc5e1459efbbf06d92c7306517c286bf12490cf). The playbooks derive from that release. The suite maintains its own routing, offline preview and inline review workflows. The local entry point links the static detector, HTML engine, file-based foundations and selected design-context functions. It calls the critique and audit stores directly. The detector patch removes the automatic dev-server HTTP probe and URL-scan suggestions. The suite also carries upstream's [license](LICENSE) and [third-party notice](NOTICE.md).

To rebuild, use a **disposable local checkout** of that exact upstream commit with the Rust toolchain and locked dependencies available. Set `skill_dir` to this skill's absolute directory. From the checkout:

```sh
git apply "$skill_dir/engine/local-detect.patch"
mkdir -p crates/local-cli/src
cp "$skill_dir/engine/Cargo.toml" crates/local-cli/
cp "$skill_dir/engine/src/main.rs" crates/local-cli/src/
cargo build --locked --offline --release -p impeccable-local
```

The artifact is `target/release/impeccable-local` (with `.exe` on Windows). Place it at `scripts/bin/<os>-<arch>/impeccable`, retaining the Windows extension. The bundled Linux x86-64 executable uses a static C runtime. To reproduce that configuration on a host with static libc and libm, set `RUSTFLAGS="-C target-feature=+crt-static"` and pass `--target x86_64-unknown-linux-gnu` to Cargo. The resulting executable is under `target/x86_64-unknown-linux-gnu/release/`. Verify `engine-probe`, the [regression tests](tests/test_local.py), and the [binary checksum](scripts/bin/SHA256SUMS) when updating.
