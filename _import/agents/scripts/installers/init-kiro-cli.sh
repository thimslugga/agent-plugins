#!/usr/bin/env bash
set -Eeuo pipefail

# Set here rather than in the shebang so that "bash init-kiro-cli.sh" behaves
# the same way. -E makes the ERR trap fire inside functions.

# Scaffold and harden the Kiro CLI V3 user directory (~/.kiro).
#
# Creates the documented global directories and a few starter files when they
# are missing, writes .gitignore, .editorconfig and .rumdl.toml, and removes
# group/other access from everything under the directory and from the Kiro CLI
# data directory (sign-ins and the session database). It never overwrites an
# existing file and never creates files that Kiro CLI manages itself
# (settings/cli.json, settings/sandbox.json), because a stub could break them.
#
# Portable to macOS (bash 3.2, BSD tools) and Linux (bash 4+, GNU tools).
#
# Usage: init-kiro-cli.sh [OPTIONS]

SCRIPT_NAME="${BASH_SOURCE[0]##*/}"
readonly SCRIPT_NAME

# Directories you author. Each one gets a .gitkeep so git tracks it empty.
readonly AUTHORED_DIRS=(
  agents
  context
  hooks
  powers
  prompts
  settings
  skills
  steering
  workflows
)

# Directories Kiro CLI writes on its own. Creating them early is harmless
# and lets the permission pass cover them from day one.
readonly APP_DATA_DIRS=(
  sessions
  workspace-roots
)

kiro_home=''
dry_run='false'
verbose='false'
skip_app_data='false'
skip_perms='false'
created_count=0
skipped_count=0

#######################################
# Print usage information.
# Outputs:
#   Writes help text to stdout.
#######################################
usage() {
  cat <<EOF
Usage: ${SCRIPT_NAME} [OPTIONS]

Create the missing directories and files under the Kiro CLI V3 user
directory, tighten permissions, and add .gitignore, .editorconfig and
.rumdl.toml. Existing files are never overwritten.

Options:
  -d, --dir DIR       Target directory (absolute path)
                      (default: \$KIRO_HOME, else \$HOME/.kiro)
  -n, --dry-run       Show what would change without changing anything
  -A, --no-app-data   Only create the directories you author, not the ones
                      Kiro CLI creates on its own
  -P, --no-perms      Skip the permission pass
  -v, --verbose       Print debug output to stderr
  -h, --help          Show this help and exit

Exit codes:
  0  success
  1  runtime failure
  2  usage error

Examples:
  ${SCRIPT_NAME} --dry-run
  ${SCRIPT_NAME}
  KIRO_HOME=\$HOME/.kiro-work ${SCRIPT_NAME}
EOF
}

#######################################
# Write a timestamped message to stderr.
# Arguments:
#   Severity label, then the message words.
# Outputs:
#   Writes to stderr.
#######################################
log() {
  local level="$1"
  shift
  local timestamp
  timestamp="$(date +'%Y-%m-%dT%H:%M:%S%z')"
  printf '%s [%-5s] %s\n' "${timestamp}" "${level}" "$*" >&2
}

info() { log 'INFO' "$@"; }

warn() { log 'WARN' "$@"; }

debug() {
  if [[ ${verbose} == 'true' ]]; then
    log 'DEBUG' "$@"
  fi
}

#######################################
# Report a runtime failure and exit 1.
#######################################
die() {
  trap - ERR
  log 'ERROR' "$@"
  exit 1
}

#######################################
# Report a usage error, print help, and exit 2.
#######################################
die_usage() {
  trap - ERR
  log 'ERROR' "$@"
  usage >&2
  exit 2
}

#######################################
# Report the first failing command, then exit with its status.
#######################################
on_err() {
  local rc=$?
  trap - ERR
  log 'ERROR' "command failed at ${SCRIPT_NAME}:${BASH_LINENO[0]} (exit ${rc})"
  exit "${rc}"
}

#######################################
# Run a side-effecting command, honouring --dry-run.
# Globals:
#   dry_run
# Arguments:
#   A command and its arguments. No pipes, no redirection.
#######################################
run() {
  if [[ ${dry_run} == 'true' ]]; then
    info "DRY-RUN: $*"
    return 0
  fi
  debug "exec: $*"
  "$@"
}

#######################################
# Decide whether a KIRO_HOME value is one Kiro CLI would accept. Kiro ignores
# a relative path, a filesystem root, the home directory and its ancestors,
# and falls back to ~/.kiro; this mirrors that rule.
# Globals:
#   HOME
# Arguments:
#   Candidate path, without a trailing slash.
# Returns:
#   0 if usable, 1 otherwise.
#######################################
is_valid_kiro_home() {
  local path="$1"
  local home="${HOME%/}"

  if [[ ${path} != /* || ${path} == '/' ]]; then
    return 1
  fi
  # The home directory itself, or an ancestor of it.
  if [[ ${path} == "${home}" || ${home} == "${path}"/* ]]; then
    return 1
  fi
  return 0
}

#######################################
# Create a directory if it does not exist. umask 077 (set in main) makes
# every created level mode 700.
# Globals:
#   created_count, skipped_count, dry_run
# Arguments:
#   Directory path.
#######################################
ensure_dir() {
  local dir="$1"
  if [[ -d ${dir} ]]; then
    debug "exists: ${dir}/"
    skipped_count=$((skipped_count + 1))
    return 0
  fi
  if [[ -e ${dir} || -L ${dir} ]]; then
    die "path exists but is not a directory: ${dir}"
  fi
  created_count=$((created_count + 1))
  if [[ ${dry_run} == 'true' ]]; then
    info "DRY-RUN: would create ${dir}/"
    return 0
  fi
  mkdir -p -- "${dir}"
  info "created: ${dir}/"
}

#######################################
# Write stdin to a file with mode 600, only if the file is missing.
# Writes through a temp file in the same directory and renames it, so a
# failure never leaves a half-written file behind.
# Globals:
#   created_count, skipped_count, dry_run
# Arguments:
#   Destination path.
# Inputs:
#   The file content on stdin. Always consumed, even when skipped.
#######################################
write_if_missing() {
  local dest="$1"
  local tmp

  if [[ -e ${dest} || -L ${dest} ]]; then
    cat >/dev/null
    debug "exists, left untouched: ${dest}"
    skipped_count=$((skipped_count + 1))
    return 0
  fi
  if [[ ${dry_run} == 'true' ]]; then
    cat >/dev/null
    info "DRY-RUN: would create ${dest}"
    created_count=$((created_count + 1))
    return 0
  fi

  tmp="$(mktemp "${dest}.XXXXXX")"
  if ! cat >"${tmp}"; then
    rm -f -- "${tmp:?}"
    die "failed to write ${dest}"
  fi
  chmod 600 -- "${tmp}"
  mv -- "${tmp}" "${dest}"
  info "created: ${dest}"
  created_count=$((created_count + 1))
}

#######################################
# Emit the starter global steering file. Steering files in ~/.kiro/steering
# apply to every workspace.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_steering_personal_md() {
  cat <<'EOF'
---
inclusion: always
---

# Personal conventions

Global steering: loaded in every workspace. Keep it short and put
topic-specific guidance in its own file in this directory.

## Preferences

- Editor for commands that need editing: vim.
EOF
}

#######################################
# Emit the starter user-scope permissions.yaml. Effects resolve by
# restrictiveness (deny > ask > allow), so these deny rules cannot be
# loosened by a workspace or agent allow rule.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_permissions_yaml() {
  cat <<'EOF'
# ~/.kiro/settings/permissions.yaml - user-scope permissions (Kiro CLI V3)
# https://kiro.dev/docs/permissions/
#
# Effects resolve by restrictiveness: deny > ask > allow.
# Workspace rules live in ~/.kiro/workspace-roots/<hash>/permissions.yaml.

rules:
  # Never read secrets, at any depth.
  - capability: fs_read
    effect: deny
    match:
      - "**/.env"
      - "**/.env.*"
      - "**/*.pem"
      - "**/*.key"
      - "~/.aws/credentials"
      - "~/.ssh/id_*"

  # Never write secrets.
  - capability: fs_write
    effect: deny
    match:
      - "**/.env"
      - "**/.env.*"
      - "**/*.pem"
      - "**/*.key"

  # Always ask before destructive or privileged shell commands.
  - capability: shell
    effect: ask
    match:
      - "rm -rf *"
      - "sudo *"
EOF
}

#######################################
# Emit the starter MCP configuration with no servers.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_mcp_json() {
  cat <<'EOF'
{
  "mcpServers": {}
}
EOF
}

#######################################
# Emit the allowlist .gitignore: ignore everything, then re-include only
# the files you author. New Kiro CLI state files stay ignored by default.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_gitignore() {
  cat <<'EOF'
# ~/.kiro/.gitignore
#
# Allowlist: ignore everything, then re-include only what you author.
# Sign-ins, sessions, per-workspace state and any new state file that a
# future Kiro CLI version adds stay out of git by default.

/*

# Repo tooling
!/.gitignore
!/.editorconfig
!/.rumdl.toml
!/README.md

# Configuration you author
!/agents/
!/hooks/
!/powers/
!/prompts/
!/skills/
!/steering/
!/workflows/

# Settings: allow the directory, then pick files
!/settings/
/settings/*
!/settings/cli.json
!/settings/permissions.yaml
!/settings/sandbox.json
# mcp.json can hold tokens in env or headers. Uncomment only if every
# secret in it is an environment-variable reference.
# !/settings/mcp.json

# Never commit these, even if a rule above changes
*.sqlite3
*.sqlite3-*
*.db
*.jsonl
*.local.*
*.log
*.tmp
*.swp
*~

# OS and editor noise
.DS_Store
._*
Thumbs.db
.idea/
.vscode/
EOF
}

#######################################
# Emit the .editorconfig.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_editorconfig() {
  cat <<'EOF'
# ~/.kiro/.editorconfig - https://editorconfig.org/
root = true

[*]
charset = utf-8
end_of_line = lf
indent_style = space
indent_size = 2
insert_final_newline = true
trim_trailing_whitespace = true

# Markdown: steering, skills, powers, prompts, agent profiles.
# Trailing whitespace is trimmed; use a backslash for a hard line break.
[*.md]
max_line_length = off

[*.{json,jsonc}]
indent_size = 2

# Session transcripts are written by Kiro CLI. Do not touch them.
[*.jsonl]
insert_final_newline = unset
trim_trailing_whitespace = unset

[*.{yml,yaml,toml}]
indent_size = 2

[*.{js,mjs,cjs,ts}]
indent_size = 2

[*.py]
indent_size = 4
max_line_length = 88

[*.go]
indent_style = tab

[*.sh]
indent_size = 2
language_dialect = bash
simplify = true
binary_next_line = true
case_indent = true

# Extensionless hook scripts: shfmt matches these by shebang.
# [[bash]] sections are shfmt-specific and outside the EditorConfig spec.
[[bash]]
indent_size = 2
language_dialect = bash
simplify = true
binary_next_line = true
case_indent = true

[{Makefile,*.mk}]
indent_style = tab
EOF
}

#######################################
# Emit the .rumdl.toml for linting the Markdown in ~/.kiro.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_rumdl_toml() {
  cat <<'EOF'
# ~/.kiro/.rumdl.toml - https://github.com/rvben/rumdl
#
#   rumdl check ~/.kiro          # lint
#   rumdl check --fix ~/.kiro    # lint and fix
#   rumdl fmt ~/.kiro            # format only

[global]
flavor = "gfm"
line-length = 120
respect-gitignore = true
editorconfig = true
# Do not leave a .rumdl_cache/ directory inside ~/.kiro.
cache = false

# rumdl applies .gitignore only inside a git repository, so list the
# Kiro CLI state directories explicitly as well.
exclude = [
  "sessions/**",
  "workspace-roots/**",
  "settings/**",
]

disable = [
  # Prompts are prose with long lines. Wrapping them adds noise to diffs.
  "MD013",
  # Prompts often use XML-style tags such as <example> and <rules>.
  "MD033",
]

# Steering, skills, powers, prompts and Markdown agent profiles start with
# YAML front matter, not with a heading.
[per-file-ignores]
"steering/**/*.md" = ["MD041"]
"skills/**/*.md" = ["MD041"]
"powers/**/*.md" = ["MD041"]
"prompts/**/*.md" = ["MD041"]
"agents/**/*.md" = ["MD041"]

[MD003]
style = "atx"

[MD004]
style = "dash"

[MD024]
siblings-only = true

[MD046]
style = "fenced"

[MD048]
style = "backtick"

[MD049]
style = "underscore"

[MD050]
style = "asterisk"
EOF
}

#######################################
# Remove group and other access from every directory and regular file under
# a path that still has any. Uses only POSIX find primaries, so it behaves
# the same with GNU and BSD find. Symlinks are not followed.
# Arguments:
#   Path to harden.
# Outputs:
#   Logs the number of paths changed.
#######################################
harden_tree() {
  local root="$1"
  local -a loose=(
    '(' -perm -g=r -o -perm -g=w -o -perm -g=x
    -o -perm -o=r -o -perm -o=w -o -perm -o=x ')'
  )
  local count

  count="$(find "${root}" '(' -type d -o -type f ')' "${loose[@]}" -print \
    | wc -l)"
  count="${count// /}"

  if [[ ${dry_run} == 'true' ]]; then
    info "DRY-RUN: would remove group/other access from ${count} path(s) under ${root}"
    return 0
  fi
  if [[ ${count} == '0' ]]; then
    debug "no loose permissions under ${root}"
    return 0
  fi

  find "${root}" -type d "${loose[@]}" -exec chmod u+rwx,go-rwx {} +
  find "${root}" -type f "${loose[@]}" -exec chmod go-rwx {} +
  info "removed group/other access from ${count} path(s) under ${root}"
}

#######################################
# Print the Kiro CLI data directory for this OS. On Linux it holds the
# session database and, without a keyring, the sign-in tokens.
# Globals:
#   HOME, XDG_DATA_HOME
# Outputs:
#   Writes the path to stdout.
#######################################
kiro_data_dir() {
  case "$(uname -s)" in
    Darwin)
      printf '%s\n' "${HOME}/Library/Application Support/kiro-cli"
      ;;
    *)
      printf '%s\n' "${XDG_DATA_HOME:-${HOME}/.local/share}/kiro-cli"
      ;;
  esac
}

#######################################
# Tighten modes on ~/.kiro and on the Kiro CLI data directory.
# Globals:
#   kiro_home
#######################################
fix_permissions() {
  local data_dir

  if [[ -d ${kiro_home} ]]; then
    harden_tree "${kiro_home}"
  fi

  data_dir="$(kiro_data_dir)"
  if [[ -d ${data_dir} ]]; then
    harden_tree "${data_dir}"
  else
    debug "no Kiro CLI data directory at ${data_dir}"
  fi
}

#######################################
# Parse command line options.
# Globals:
#   kiro_home, dry_run, skip_app_data, skip_perms, verbose
# Arguments:
#   The script's command line arguments.
#######################################
parse_args() {
  while (($# > 0)); do
    case "$1" in
      -h | --help)
        usage
        exit 0
        ;;
      -d | --dir)
        if (($# < 2)) || [[ -z $2 ]]; then
          die_usage "$1 needs a directory argument"
        fi
        kiro_home="$2"
        shift 2
        ;;
      --dir=*)
        kiro_home="${1#--dir=}"
        shift
        ;;
      -n | --dry-run)
        dry_run='true'
        shift
        ;;
      -A | --no-app-data)
        skip_app_data='true'
        shift
        ;;
      -P | --no-perms)
        skip_perms='true'
        shift
        ;;
      -v | --verbose)
        verbose='true'
        shift
        ;;
      *)
        die_usage "unknown argument: $1"
        ;;
    esac
  done
}

#######################################
# Pick the target directory: --dir, then KIRO_HOME, then ~/.kiro.
# --dir must pass Kiro's KIRO_HOME rules; an unusable KIRO_HOME falls back to
# ~/.kiro with a warning, exactly as Kiro CLI does.
# Globals:
#   kiro_home, HOME, KIRO_HOME
#######################################
# The validity check is a predicate and is meant to run inside if.
# shellcheck disable=SC2310 # predicate tested with if; set -e not needed
resolve_kiro_home() {
  local env_home="${KIRO_HOME:-}"

  if [[ -n ${kiro_home} ]]; then
    kiro_home="${kiro_home%/}"
    if ! is_valid_kiro_home "${kiro_home}"; then
      die_usage "--dir must be an absolute path that is not /, \$HOME or an ancestor of \$HOME: ${kiro_home}"
    fi
    if [[ -n ${env_home} && ${env_home%/} != "${kiro_home}" ]]; then
      warn "KIRO_HOME is ${env_home}; Kiro CLI will not read ${kiro_home} unless you change it"
    fi
    return 0
  fi

  if [[ -n ${env_home} ]]; then
    if is_valid_kiro_home "${env_home%/}"; then
      kiro_home="${env_home%/}"
      return 0
    fi
    warn "KIRO_HOME=${env_home} is ignored by Kiro CLI (relative, /, \$HOME or an ancestor); using ${HOME}/.kiro"
  fi
  kiro_home="${HOME%/}/.kiro"
}

#######################################
# Scaffold and harden the Kiro CLI user directory.
# Arguments:
#   The script's command line arguments.
#######################################
main() {
  trap 'die "interrupted"' INT TERM
  trap on_err ERR

  parse_args "$@"

  if [[ -z ${HOME:-} || ${HOME} == '/' ]]; then
    die 'HOME is not set to a usable directory'
  fi
  resolve_kiro_home
  if [[ ${EUID} == '0' && ${kiro_home} != /root/* ]]; then
    warn "running as root on ${kiro_home}: files will be owned by root"
  fi

  # New files and directories start private: 600 / 700.
  umask 077

  if [[ ${dry_run} == 'true' ]]; then
    info "target: ${kiro_home} (dry run, nothing will change)"
  else
    info "target: ${kiro_home}"
  fi

  ensure_dir "${kiro_home}"
  ensure_dir "${kiro_home}/settings"

  local dir
  for dir in "${AUTHORED_DIRS[@]}"; do
    ensure_dir "${kiro_home}/${dir}"
    write_if_missing "${kiro_home}/${dir}/.gitkeep" </dev/null
  done

  if [[ ${skip_app_data} != 'true' ]]; then
    for dir in "${APP_DATA_DIRS[@]}"; do
      ensure_dir "${kiro_home}/${dir}"
    done
  fi

  content_steering_personal_md \
    | write_if_missing "${kiro_home}/steering/personal.md"
  content_permissions_yaml \
    | write_if_missing "${kiro_home}/settings/permissions.yaml"
  content_mcp_json | write_if_missing "${kiro_home}/settings/mcp.json"
  content_gitignore | write_if_missing "${kiro_home}/.gitignore"
  content_editorconfig | write_if_missing "${kiro_home}/.editorconfig"
  content_rumdl_toml | write_if_missing "${kiro_home}/.rumdl.toml"

  if [[ ${skip_perms} != 'true' ]]; then
    fix_permissions
  fi

  if [[ ${dry_run} == 'true' ]]; then
    info "dry run: ${created_count} would be created, ${skipped_count} already present"
  else
    info "done: ${created_count} created, ${skipped_count} already present"
  fi
}

main "$@"
