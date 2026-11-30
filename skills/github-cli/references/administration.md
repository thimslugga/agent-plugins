# Administration and local tools

| Task | Starting point | Decision |
| --- | --- | --- |
| Organization membership | `gh org list`, `gh api --paginate orgs/ORG/members --jq '.[].login'` | Results reflect the authenticated account's visibility. |
| Repository rules | `gh ruleset check BRANCH -R OWNER/REPO` | Inspect the target branch's rules before changing settings. |
| Secrets and variables | `gh secret list`, `gh variable list` | Select repository, organization, or environment scope. Supply secret values through stdin. |
| Account and deploy keys | `gh ssh-key list`, `gh gpg-key list`, `gh repo deploy-key list` | For additions, supply a public key in the format expected by the selected command. |
| Artifact provenance | `gh attestation verify FILE --repo OWNER/REPO` | Require the expected source repository when verifying the artifact. |
| Gists | `gh gist list`, `gh gist view ID --files` | Check the file set and intended visibility before creating a gist. |
| Codespaces | `gh codespace list`, `gh codespace ports forward --help` | Use the codespace name to distinguish workspaces for the same repository. |
| Extensions and aliases | `gh extension list`, `gh alias list` | Extensions install executable code. Inspect the source and requested revision. |
| Local configuration | `gh config get git_protocol`, `gh help environment`, `gh completion --help` | Apply settings to the requested host or shell. |
| Notifications and browsing | `gh status`, `gh browse --no-browser` | Return a URL when working in a headless environment. |
| Preview features and agent tasks | `gh preview --help`, `gh agent-task --help` | Use the commands available in the installed version. |
