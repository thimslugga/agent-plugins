#!/usr/bin/env bash
set -Eeuo pipefail

# Set here rather than in the shebang so that "bash init-claude-code.sh" behaves
# the same way. -E makes the ERR trap fire inside functions.

# Scaffold and harden the Claude Code user directory (~/.claude).
#
# Creates the documented directories and the user-authored files when they are
# missing, writes .gitignore, .editorconfig and .rumdl.toml, and removes
# group/other access from everything under the directory. It never overwrites
# an existing file and never creates files that Claude Code owns
# (.credentials.json, history.jsonl, caches), because a stub could break them.
#
# Portable to macOS (bash 3.2, BSD tools) and Linux (bash 4+, GNU tools).
#
# Usage: init-claude-code.sh [OPTIONS]

SCRIPT_NAME="${BASH_SOURCE[0]##*/}"
readonly SCRIPT_NAME

readonly SETTINGS_SCHEMA_URL='https://json.schemastore.org/claude-code-settings.json'

# Directories you author. Each one gets a .gitkeep so git tracks it empty.
readonly AUTHORED_DIRS=(
  agents
  agent-memory
  commands
  hooks
  output-styles
  rules
  skills
  themes
  workflows
)

# Directories Claude Code writes on its own. Creating them early is harmless
# and lets the permission pass cover them from day one.
readonly APP_DATA_DIRS=(
  backups
  cache
  debug
  file-history
  image-cache
  paste-cache
  plans
  plugins
  projects
  session-env
  sessions
  shell-snapshots
  tasks
  uploads
)

# Directories from older Claude Code versions. Reported, never created.
readonly LEGACY_DIRS=(todos statsig logs)

claude_home=''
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

Create the missing directories and files under the Claude Code user directory,
tighten permissions, and add .gitignore, .editorconfig and .rumdl.toml.
Existing files are never overwritten.

Options:
  -d, --dir DIR       Target directory
                      (default: \$CLAUDE_CONFIG_DIR, else \$HOME/.claude)
  -n, --dry-run       Show what would change without changing anything
  -A, --no-app-data   Only create the directories you author, not the ones
                      Claude Code creates on its own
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
  CLAUDE_CONFIG_DIR=~/.config/claude-work ${SCRIPT_NAME}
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
# Create a directory with mode 700 if it does not exist.
# Globals:
#   created_count, skipped_count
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

  # umask 077 (set in main) makes every created level mode 700.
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
# Emit the starter CLAUDE.md.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_claude_md() {
  cat <<'EOF'
# Personal instructions

Loaded at the start of every Claude Code session in every project.
Keep this file short. Put topic-specific guidance in `rules/*.md`.

## Preferences

- Editor for commands that need editing: vim.

EOF
}

#######################################
# Emit the starter settings.json.
# Globals:
#   SETTINGS_SCHEMA_URL
# Outputs:
#   Writes the file content to stdout.
#######################################
content_settings_json() {
  cat <<EOF
{
  "\$schema": "${SETTINGS_SCHEMA_URL}",
  "cleanupPeriodDays": 30,
  "permissions": {
    "deny": [
      "Read(~/.claude/.credentials.json)",
      "Read(~/.claude.json)",
      "Read(~/.aws/credentials)",
      "Read(~/.ssh/id_*)"
    ]
  }
}
EOF
}

#######################################
# Emit the allowlist .gitignore: ignore everything, then re-include only
# the files you author. New Claude Code state files stay ignored by default.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_gitignore() {
  cat <<'EOF'
# ~/.claude/.gitignore
#
# Allowlist: ignore everything, then re-include only what you author.
# Credentials, transcripts, prompt history, caches and any new state file
# that a future Claude Code version adds stay out of git by default.

/*

# Repo tooling
!/.gitignore
!/.editorconfig
!/.rumdl.toml
!/README.md

# Configuration you author
!/CLAUDE.md
!/settings.json
!/keybindings.json
!/agents/
!/commands/
!/hooks/
!/output-styles/
!/rules/
!/skills/
!/themes/
!/workflows/

# Re-ignore machine-managed content inside the allowed directories
/skills/.trash/
/skills/synced/

# Subagent memory can hold project details. Uncomment to version it.
# !/agent-memory/

# Never commit these, even if a rule above changes
.credentials.json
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
.codex/
.kiro/
.agents/
.pi/

EOF
}

#######################################
# Emit the .editorconfig.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_editorconfig() {
  cat <<'EOF'
# .editorconfig - https://editorconfig.org/
root = true

[*]
charset = utf-8
end_of_line = lf
indent_style = space
indent_size = 2
insert_final_newline = true
trim_trailing_whitespace = true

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

[{justfile,.justfile,Justfile}]
indent_size = 4

[*.py]
indent_size = 4
max_line_length = 100

[*.{js,jsx,mjs,cjs,ts,tsx}]
indent_size = 2

[*.go]
indent_style = tab
indent_size = 4

[*.{json,jsonc,json5}]
indent_size = 2

# Transcripts and history are written by Claude Code. Do not touch them.
[*.jsonl]
indent_size = 2
insert_final_newline = unset
trim_trailing_whitespace = unset

[*.{yml,yaml,yamllint}]
indent_size = 2

[*.toml]
indent_size = 4

# Markdown: CLAUDE.md, rules, skills, agents, commands, output styles.
# Trailing whitespace is trimmed; use a backslash for a hard line break.
[*.md]
indent_size = 2
max_line_length = off

EOF
}

#######################################
# Emit the .rumdl.toml for linting the Markdown prompts in ~/.claude.
# Outputs:
#   Writes the file content to stdout.
#######################################
content_rumdl_toml() {
  cat <<'EOF'
# ~/.claude/.rumdl.toml - https://github.com/rvben/rumdl
#
#   rumdl check ~/.claude          # lint
#   rumdl check --fix ~/.claude    # lint and fix
#   rumdl fmt ~/.claude            # format only

[global]
flavor = "gfm"
line-length = 120
respect-gitignore = true
editorconfig = true
# Do not leave a .rumdl_cache/ directory inside ~/.claude.
cache = false

# rumdl applies .gitignore only inside a git repository, so list the
# Claude Code state directories explicitly as well.
exclude = [
  "projects/**",
  "plugins/**",
  "file-history/**",
  "paste-cache/**",
  "image-cache/**",
  "uploads/**",
  "plans/**",
  "debug/**",
  "cache/**",
  "backups/**",
  "session-env/**",
  "sessions/**",
  "shell-snapshots/**",
  "tasks/**",
  "feedback/**",
  "feedback-bundles/**",
  "usage-data/**",
  "agent-memory/**",
  "skills/.trash/**",
  "skills/synced/**",
  "todos/**",
  "statsig/**",
  "logs/**",
]

disable = [
  # Prompts are prose with long lines. Wrapping them adds noise to diffs.
  "MD013",
  # Prompts often use XML-style tags such as <example> and <rules>.
  "MD033",
]

# Skills, agents, commands, output styles and rules start with YAML front
# matter (name/description), not with a heading.
[per-file-ignores]
"skills/**/*.md" = ["MD041"]
"agents/**/*.md" = ["MD041"]
"commands/**/*.md" = ["MD041"]
"output-styles/**/*.md" = ["MD041"]
"rules/**/*.md" = ["MD041"]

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
# Tighten modes on the files that matter most and on the whole tree.
# Globals:
#   claude_home, dry_run, HOME
#######################################
fix_permissions() {
  local state_file="${HOME}/.claude.json"

  if [[ -d ${claude_home} ]]; then
    harden_tree "${claude_home}"
  fi

  # ~/.claude.json holds the OAuth session and MCP server secrets. It lives
  # next to the directory, so the tree pass does not reach it.
  if [[ -f ${state_file} ]]; then
    run chmod 600 -- "${state_file}"
  fi
  # Backups next to it, for example ~/.claude.json.backup.
  local f
  for f in "${HOME}"/.claude.json.*; do
    if [[ -f ${f} ]]; then
      run chmod 600 -- "${f}"
    fi
  done

  if [[ -f "${claude_home}/.credentials.json" ]]; then
    run chmod 600 -- "${claude_home}/.credentials.json"
  fi

}

#######################################
# Parse command line options.
# Globals:
#   claude_home, dry_run, skip_app_data, skip_perms, verbose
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
        claude_home="$2"
        shift 2
        ;;
      --dir=*)
        claude_home="${1#--dir=}"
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
# Scaffold and harden the Claude Code user directory.
# Arguments:
#   The script's command line arguments.
#######################################
main() {
  trap 'die "interrupted"' INT TERM
  trap on_err ERR

  parse_args "$@"

  if [[ -z ${HOME:-} ]]; then
    die 'HOME is not set'
  fi
  if [[ -z ${claude_home} ]]; then
    claude_home="${CLAUDE_CONFIG_DIR:-${HOME}/.claude}"
  fi
  # Strip one trailing slash so log lines read cleanly.
  claude_home="${claude_home%/}"
  if [[ -z ${claude_home} || ${claude_home} == '/' ]]; then
    die "refusing to use '/' as the Claude directory"
  fi
  if [[ ${EUID} == '0' && ${claude_home} != /root/* ]]; then
    warn "running as root on ${claude_home}: files will be owned by root"
  fi

  # New files and directories start private: 600 / 700.
  umask 077

  if [[ ${dry_run} == 'true' ]]; then
    info "target: ${claude_home} (dry run, nothing will change)"
  else
    info "target: ${claude_home}"
  fi

  ensure_dir "${claude_home}"

  local dir
  for dir in "${AUTHORED_DIRS[@]}"; do
    ensure_dir "${claude_home}/${dir}"
    if [[ ${dir} != 'agent-memory' ]]; then
      write_if_missing "${claude_home}/${dir}/.gitkeep" </dev/null
    fi
  done

  if [[ ${skip_app_data} != 'true' ]]; then
    for dir in "${APP_DATA_DIRS[@]}"; do
      ensure_dir "${claude_home}/${dir}"
    done
  fi

  for dir in "${LEGACY_DIRS[@]}"; do
    if [[ -d "${claude_home}/${dir}" ]]; then
      warn "legacy directory, no longer written by Claude Code: ${claude_home}/${dir}/"
    fi
  done

  content_claude_md | write_if_missing "${claude_home}/CLAUDE.md"
  content_settings_json | write_if_missing "${claude_home}/settings.json"
  content_gitignore | write_if_missing "${claude_home}/.gitignore"
  content_editorconfig | write_if_missing "${claude_home}/.editorconfig"
  content_rumdl_toml | write_if_missing "${claude_home}/.rumdl.toml"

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
