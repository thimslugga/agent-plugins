# Infrastructure checks

Apply syntax checks and the specialized validator for the file's actual role.
Use project configuration and check installed help before adapting these examples.

| Target | Check command | Required context |
| --- | --- | --- |
| YAML | `ryl check path/to/files` and `ryl format --check path/to/files` | `.ryl.toml` rules (none are enabled by default), generated-file exclusions. |
| Ansible | `ansible-lint` | Project root, roles, collections, and dependencies. |
| CloudFormation | `cfn-lint template.yaml` | Template transforms, region, and schema. |
| Dockerfile/Containerfile | `hadolint Dockerfile` and `dockerfmt -c Dockerfile` | Explicitly include Containerfiles too. |
| Terraform | `tflint --chdir=infra` and `trivy config --exit-code 1 infra` | Module root, provider rules, severity policy. |
| Kubernetes | `kubeconform -strict -summary manifests/` and `kube-linter lint manifests/` | Rendered manifests, Kubernetes version, CRD schemas. |
| GitHub Actions | `actionlint` and `zizmor .github/workflows/` | Workflow dependencies and security policy. |
| systemd units | `systemd-analyze verify path/to/example.service` | Target systemd version and referenced units. |
| RPM spec | `rpmlint packaging/example.spec` | Distribution macros and packaging policy. |

For dockerfmt writes, use the installed CLI's write option (`-w` where supported).
For Terraform, use `tflint --init` when plugin acquisition is in scope.
Use Trivy for Terraform misconfiguration scanning rather than adding tfsec.
Do not run `terraform apply`, install packages, or deploy resources to lint them.

Render Helm or Kustomize inputs before Kubernetes schema validation.
Pin the target Kubernetes version and provide schemas for CRDs.
Report missing schemas. Do not hide them with `-ignore-missing-schemas` and claim
complete validation. A schema-valid object can still fail policy linting.

Generic YAML checks do not replace Ansible, CloudFormation, Kubernetes, or Actions
checks. Configure ryl to tolerate valid domain constructs when necessary. ryl reads
yamllint configs but deprecates them. Keep yamllint in projects that already use
it until migration is requested (`ryl --migrate-configs`). ansible-lint also runs
yamllint internally, and ryl's edge-case behavior is still maturing.
For Actions, actionlint checks workflow correctness and zizmor checks security
properties such as expression injection and excessive token permissions.
Check zizmor's installed exit policy when using it as a CI gate.

## Quadlets

A `.container` or `.pod` file is generator input, not a native systemd unit.
Locate the installed Podman Quadlet generator and inspect its output first.
For example, for rootless inputs in a selected directory:

```bash
QUADLET_UNIT_DIRS=/path/to/quadlets /usr/lib/systemd/system-generators/podman-system-generator --user --dryrun
```

The generator path depends on the distribution. Check conversion diagnostics.
For units in generator search paths, verify the generated service:

```bash
systemd-analyze --user --generators=true verify example.service
```

For isolated checks, generate into temporary directories using the installed
generator's supported interface and verify those generated `.service` files.
Match rootless/system context and installed Podman/systemd versions.
Do not start services or reload the host manager just to check syntax.

## Sources

- [ryl](https://github.com/owenlamont/ryl), [yamllint](https://yamllint.readthedocs.io/), [ansible-lint](https://ansible.readthedocs.io/projects/lint/), [cfn-lint](https://github.com/aws-cloudformation/cfn-lint).
- [hadolint](https://github.com/hadolint/hadolint), [dockerfmt](https://github.com/reteps/dockerfmt).
- [TFLint](https://github.com/terraform-linters/tflint), [Trivy](https://trivy.dev/latest/docs/scanner/misconfiguration/).
- [kubeconform](https://github.com/yannh/kubeconform), [kube-linter](https://github.com/stackrox/kube-linter).
- [actionlint](https://github.com/rhysd/actionlint), [zizmor](https://docs.zizmor.sh/).
- [Quadlet](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html), [systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html), [rpmlint](https://github.com/rpm-software-management/rpmlint).
