#!/usr/bin/env bash
set -euo pipefail

# Install the latest tools using mise. Requires Bash 4.2+ and mise on PATH.
# Run from the project whose mise configuration you want to update.
# Only editorconfig-checker is configured globally, matching the source list.

readonly TOOLS=(
  # Languages and package managers
  python
  uv
  node
  pnpm
  bun
  ruby
  go
  rust
  java

  # Automation
  ansible-core
  ansible

  # Development tools
  neovim
  tmux
  herdr
  zmx
  fzf
  zoxide
  bottom
  jq
  yq
  fx
  ripgrep
  ag
  fd
  ast-grep
  semgrep
  sd
  just
  task
  delta
  git-lfs
  gh
  act
  glab
  git-cliff
  gitleaks
  betterleaks
  trufflehog
  lazygit
  jj
  prek
  awscli
  aws-sam-cli
  aws-cdk
  aws-amplify
  amazon-ecr-credential-helper
  aws-vault
  sops
  age
  cosign
  opentofu
  terraform
  packer
  vault
  terragrunt
  kubectl
  oc
  helm
  trivy
  cargo-binstall
  osv-scanner
  ffmpeg
  pandoc
  direnv
  watchexec
  pkl
  hugo
  websocat
  gum
  glow
  devcontainer-cli
  dive

  # Database
  sqlite

  # Agent and browser tools
  rtk
  agent-browser
  playwright

  # Linters and formatters
  shellcheck
  shfmt
  ruff
  ty
  golangci-lint
  gofumpt
  rust-analyzer
  stylua
  oxlint
  oxfmt
  prettier
  yamllint
  yamlfmt
  cfn-lint
  tombi
  taplo
  hadolint
  actionlint
  tflint
  rumdl
  lychee
  vale
  typos
)

log() {
  printf '[%(%Y-%m-%dT%H:%M:%S%z)T] %s %s\n' -1 "$1" "$2" >&2
}

main() {
  local tool
  local status

  if ! command -v mise >/dev/null 2>&1; then
    log ERROR 'mise is required. Install it and add it to PATH first.'
    exit 1
  fi

  for tool in "${TOOLS[@]}"; do
    log INFO "Installing ${tool}@latest"
    if mise use "${tool}@latest"; then
      continue
    else
      status="$?"
      log ERROR "mise use ${tool}@latest failed (exit ${status})."
      exit "${status}"
    fi
  done

  log INFO 'Installing editorconfig-checker@latest globally'
  if mise use -g editorconfig-checker@latest; then
    :
  else
    status="$?"
    log ERROR "Global editorconfig-checker installation failed (exit ${status})."
    exit "${status}"
  fi

  # https://ryl-docs.pages.dev/getting-started/installation/
  # ryl-pre-commit supplies project hooks; installing ryl supplies the CLI.
  log INFO 'Installing ryl via npm:@owenlamont/ryl@latest'
  if mise use npm:@owenlamont/ryl@latest; then
    log INFO 'All tools installed successfully.'
  else
    status="$?"
    log ERROR "ryl installation failed (exit ${status})."
    exit "${status}"
  fi
}

main "$@"
