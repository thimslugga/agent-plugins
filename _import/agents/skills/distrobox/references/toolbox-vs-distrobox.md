# Toolbox vs Distrobox

| | Toolbx | Distrobox |
| --- | --- | --- |
| Goal | Simple dev and debug shell, Fedora-first | Any distro, any OCI image, more knobs |
| Written in | Go | Stable 1.x: POSIX shell. 2.x (RC): Go |
| Backends | Podman | Podman, Docker, Lilipod |
| Home | Shared | Shared by default; `--home` for a separate one |
| Init/systemd inside | No | Yes (`--init`) |
| Declarative setup | No (use a Containerfile) | `distrobox assemble` manifest |
| Export apps/bins | No | `distrobox-export`, app-menu entries |
| Host exec | host-spawn / flatpak-spawn | `distrobox-host-exec` (bundles host-spawn) |
| Nested Docker/Podman/LXC | No | Yes (rootful + `--unshare-all`) |
| Isolation | None beyond the host shell | None; rootful mode adds root risk |

Choose Toolbx for a plain Fedora dev shell on Silverblue. Choose Distrobox
when you need another distro, systemd, a separate HOME, exports, or
manifests. They can coexist, and community `toolbx-images` work in both.
