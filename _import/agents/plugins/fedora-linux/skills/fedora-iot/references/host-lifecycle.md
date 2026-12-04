# Host lifecycle

## Inspect before changing deployments

On an rpm-ostree-managed host:

```bash
rpm-ostree status -v
rpm-ostree status --json
ostree admin status
```

Inspect pending changes, requested layers, overrides, and the origin. Preserve
unrelated staged work. `rpm -q PACKAGE` describes the running deployment; it
does not prove that a staged install failed. A requested package can also be
inactive because the base image already supplies it.

## Install host packages or update

Examples below mutate deployment state; run only when they implement the
authorized task. Replace uppercase arguments with actual verified values.

```bash
sudo rpm-ostree install PACKAGE
sudo rpm-ostree uninstall LAYERED_PACKAGE
sudo rpm-ostree upgrade
```

These normally stage changes for a later boot. Batch related packages in one
transaction. Afterward inspect status and explain what is pending. Do not
repeat installs because the current shell cannot find a newly staged binary.
Do not overlap transactions or kill an active deployment operation as a first
response to a busy daemon.

For an authorized reboot, check service/data readiness and remote recovery,
then use `sudo systemctl reboot`. After reconnecting, compare the booted
deployment/version with the intended target and check affected services,
Greenboot results, and the actual workload. An interrupted SSH connection
does not establish that the new deployment booted successfully.

On a bootc-managed image, inspect `bootc status` and installed documentation.
Use the established image build/update process and its supported tooling.
Do not layer RPMs or switch ownership between bootc and rpm-ostree merely to
make an installation command succeed. Keep the image reference, architecture,
verification policy, and deployment-specific customization explicit.

## Rollback and recovery

For a confirmed rpm-ostree rollback task, inspect available deployments and
use `sudo rpm-ostree rollback`; reboot separately when authorized. Verify the
booted state after reconnecting. If protecting a known-good deployment is
needed, identify its current index with `ostree admin status` before using
`sudo ostree admin pin INDEX`; pending deployments can change the indices.

Rolling back does not undo application migrations or shared `/var` contents.
Inspect configuration compatibility as well. Preserve the useful fallback
until recovery succeeds. Commands such as `rpm-ostree reset`, override reset,
`cleanup --pending`, and `cleanup --rollback` have different consequences;
none is a generic update fix. Read installed help and identify exactly what
would be discarded before choosing one.

For rebase requests, discover configured OSTree remotes and available refs;
do not copy an old release/ref example. Verify supported upgrade paths and
signature trust from current Fedora guidance. For bootc, use its documented
switch/rollback workflow for the installed version instead.

## Automation and provisioning

Inspect the actual timers and their configuration before assuming automatic
updates are enabled or that staging also schedules reboot:

```bash
systemctl list-timers --all --no-pager
systemctl cat rpm-ostreed-automatic.timer rpm-ostreed-automatic.service
```

Missing units are evidence of a different configuration, not a reason to
create them blindly. Check bootc timers or local orchestration when relevant.

For device provisioning, first determine image type, hardware, console access,
disk identity, and existing enrollment. Use current Fedora IoT guidance for
that release; verify any Zezere, FDO, or other enrollment tooling actually
present. Do not enroll an existing device, replace keys, or flash storage as
a discovery step. Avoid release-specific remote names and credentials in
reusable instructions. For fleets, test a small cohort and verify workload
health and recovery before expanding an authorized rollout.

## Sources

- [rpm-ostree client administration](https://coreos.github.io/rpm-ostree/administrator-handbook/)
- [OSTree filesystem model](https://ostreedev.github.io/ostree/adapting-existing/)
- [Fedora IoT documentation](https://docs.fedoraproject.org/en-US/iot/)
- [bootc upstream documentation](https://bootc-dev.github.io/bootc/)

Fedora documentation can be protected by a browser challenge. If unavailable,
use installed documentation or the project's upstream sources; report the gap
rather than treating a challenge page as documentation.
