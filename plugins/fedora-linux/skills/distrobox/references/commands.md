# Command cheatsheet

Verified against the 1.x (`legacy` branch) usage docs and 1.8.2.5 `--help`. Check `distrobox <cmd> --help` on the target host; 2.x (`main`) differs.

## Outside the container

| Command | Notes |
| --- | --- |
| `distrobox create` | See flag table in SKILL.md. `--compatibility` lists tested images. |
| `distrobox enter NAME [-- CMD]` | Flags: `--no-tty/-T`, `--no-workdir/-nw`, `--clean-path`, `--additional-flags/-a`, `--root/-r`, `--dry-run/-d`. |
| `distrobox ephemeral` | Inherits all `create` flags; deletes the container on exit. |
| `distrobox list` / `ls` | `--no-color`, `--root`. |
| `distrobox stop NAME` | `--all`, `--yes`. |
| `distrobox rm NAME...` | `--all`, `--force`, `--rm-home` (remove a custom HOME). |
| `distrobox upgrade NAME` | `--all`, `--running`. Runs the container's package manager upgrade. |
| `distrobox generate-entry NAME` | `--delete`, `--icon auto|PATH`, `--all`. |
| `distrobox assemble create|rm` | Reads `./distrobox.ini` by default. `--file PATH|URL`, `--name/-n NAME`, `--replace/-R`, `--dry-run/-d`. |

All take `--root/-r` for rootful containers and `--verbose/-v`.

## Inside the container

| Command | Notes |
| --- | --- |
| `distrobox-export` | `--app/-a NAME|DESKTOPFILE`, `--bin/-b PATH` (use one, not both), `--list-apps`, `--list-binaries`, `--delete/-d`, `--export-label/-el`, `--export-path/-ep`, `--extra-flags/-ef`, `--enter-flags/-nf`, `--sudo/-S`. |
| `distrobox-host-exec` | Run a host command; wraps host-spawn. `--yes/-Y` installs host-spawn without asking (default when non-interactive). No command runs `$SHELL` on the host. |
| `distrobox-init` | Entrypoint. Never run it by hand. |

## Environment variables

`CONTAINER_ID` (inside a distrobox), `DBX_CONTAINER_MANAGER` (`podman`,
`docker`, `lilipod`), `DBX_CONTAINER_IMAGE`, `DBX_CONTAINER_NAME`,
`DBX_CONTAINER_ALWAYS_PULL`, `DBX_CONTAINER_CUSTOM_HOME`,
`DBX_CONTAINER_ENTRY`, `DBX_NON_INTERACTIVE`, `DBX_SKIP_WORKDIR`,
`DBX_SUDO_PROGRAM` (for example `pkexec` or `sudo --askpass`).

## Config file keys (distrobox.conf)

`container_always_pull`, `container_generate_entry`, `container_manager`,
`container_image_default`, `container_name_default`,
`container_user_custom_home`, `container_init_hook`,
`container_pre_init_hook`, `container_manager_additional_flags`,
`container_additional_volumes`, `non_interactive`, `skip_workdir`,
`distrobox_sudo_program`. In 2.x use absolute paths; there is no `$HOME`
expansion.

## Assemble manifest

INI file, one section per container. Default `./distrobox.ini`. Key types:
bool, string, or string_list (a string_list key may repeat and the values
add up). Each key maps to a `create` flag.

| Key | Type | Meaning |
| --- | --- | --- |
| `image`, `hostname`, `home`, `clone`, `include` | string | `clone` needs a stopped, initialized container. `include` copies another entry's attributes. |
| `additional_flags`, `additional_packages`, `init_hooks`, `pre_init_hooks`, `volume` | string_list | |
| `exported_apps`, `exported_bins` | string_list | Exported after creation. |
| `exported_bins_path` | string | Default `$HOME/.local/bin`. |
| `init`, `nvidia`, `pull`, `root`, `entry`, `start_now` | bool | All default false. |
| `replace` | bool | Replace an existing container on `assemble create`. |
| `unshare_groups`, `unshare_ipc`, `unshare_netns`, `unshare_process`, `unshare_devsys`, `unshare_all` | bool | |

Test with `distrobox assemble create --dry-run`. See
`assets/distrobox.ini.example`.

## Images

Any OCI image. Good defaults:

- `registry.fedoraproject.org/fedora-toolbox:<N>` (default on Fedora hosts).
- Toolbx community images work too: `quay.io/toolbx-images/<distro>-toolbox:<tag>` (AlmaLinux, Alpine, Amazon Linux, CentOS Stream, Debian, openSUSE, Rocky, Wolfi). Source: https://github.com/toolbx-images/images.
- Init-ready images: `docker.io/almalinux/8-init`, `registry.access.redhat.com/ubi{7,8,9}/ubi-init`, `registry.opensuse.org/opensuse/{leap,tumbleweed}:latest`.
- Run `distrobox create --compatibility` for the tested list.
