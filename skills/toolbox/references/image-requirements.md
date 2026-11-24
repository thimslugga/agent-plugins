# Custom image requirements (from containertoolbx.org/doc)

MUST:

- No entry point (`ENTRYPOINT []`).
- Empty `/home`.
- `sudo` enabled for the `sudo` or `wheel` group, and that group exists.
- `ldconfig` (needed for the proprietary NVIDIA driver).
- `capsh`, `mount`, `passwd`, `test`, `useradd`, `usermod`.
- `/etc/host.conf`, `/etc/hosts`, `/etc/resolv.conf` are regular files or absent.
- `/etc/timezone`, `/etc/machine-id` are regular files or absent.
- `/etc/localtime`, if present, is a symlink into `/usr/share/zoneinfo`.

SHOULD:

- `nss-myhostname`, ordered before `dns` and `mdns4_minimal` in `nsswitch.conf` (wrong order causes timeouts).
- Label `com.github.containers.toolbox="true"`.
- `flatpak-spawn` (or host-spawn) so `toolbox` works inside containers.
- Empty `/usr/share/empty` (avoids SELinux problems).
- VTE scripts `/etc/profile.d/vte.sh` and `vte.csh`.
- p11-kit-client PKCS #11 module for CA sync.
- Writable-by-root dirs where present: `/etc/krb5.conf.d`, `/etc/ld.so.conf.d`, `/etc/pkcs11/modules`, `/usr/lib/rpm/macros.d`.
- Empty sudo passwords allowed (`nullok` in PAM or `NOPASSWD` in sudoers).

Easiest path: start `FROM registry.fedoraproject.org/fedora-toolbox:<N>` or a
`quay.io/toolbx-images/*` image. They already meet these rules.
