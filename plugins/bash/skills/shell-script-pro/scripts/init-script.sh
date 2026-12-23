#!/usr/bin/env bash
set -euo pipefail

# Scaffold a new shell script from the Shell Script Pro template.
#
# Usage: init-script.sh [-t minimal|full] [-s] <path> [description]
#
# The templates below live in quoted heredocs (<<'EOF') so they pass through
# byte-for-byte; @DESCRIPTION@, @NAME@, and @GUARD@ are substituted afterwards
# with bash string replacement (no sed, no escaping pitfalls).

SCRIPT_NAME="${BASH_SOURCE[0]##*/}"
readonly SCRIPT_NAME

# Arguments: None. Outputs: help on stdout. Returns: 0 on success.
usage() {
  cat <<EOF
Usage: ${SCRIPT_NAME} [-t minimal|full] [-s] <path> [description]

Scaffold a new bash script following the Shell Script Pro standard:
shebang, strict mode, header comment, readonly constants,
logging/usage helpers, error handling with traps, and a main entry point.

Options:
  -t TEMPLATE  Choose minimal or full (default: full).
  -s           Make an executable safe to source without running main.
  -h           Show this help.

Examples:
  ${SCRIPT_NAME} deploy "Deploy the webapp to staging"
  ${SCRIPT_NAME} -t minimal -s check "Check service health"
  ${SCRIPT_NAME} lib/string.sh "String helpers library"
EOF
}

# Emit helpers shared by executable templates.
# Arguments: None. Outputs: Bash source on stdout. Returns: 0 on success.
render_common_functions() {
  cat <<'TEMPLATE_EOF'
# Write timestamped diagnostics; message text is never interpreted as escapes.
# Arguments: At least 2: level, tag color (may be empty), then message parts.
# Outputs: Stderr: timestamped message. Stdout: None.
# Returns: 0 on success; nonzero if logging fails.
log() {
  local level="$1"
  local tag_color="$2"
  shift 2
  local timestamp

  if ((BASH_VERSINFO[0] * 100 + BASH_VERSINFO[1] >= 402)); then
    printf -v timestamp '%(%Y-%m-%dT%H:%M:%S%z)T' -1
  else
    timestamp="$(date +'%Y-%m-%dT%H:%M:%S%z')"
  fi
  printf '[%s] %s%-5s%s %s\n' \
    "${timestamp}" "${tag_color}" "${level}" "${color_reset:-}" "$*" >&2
}

# Arguments: Zero or more message parts.
# Outputs: ERROR on stderr; stdout: None.
# Returns: 0 on success; nonzero if logging fails.
error() {
  log 'ERROR' "${color_red:-}" "$@"
}

# Log an error and terminate. An EXIT trap, if installed, handles cleanup.
# Arguments: Zero or more: optional --status=N (default 1), then message parts.
# Outputs: Stderr: ERROR message. Stdout: None.
# Returns: Does not return; exits with the requested status.
die() {
  local status=1
  if [[ ${1:-} == --status=* ]]; then
    status="${1#--status=}"
    shift
  fi
  error "$@"
  exit "${status}"
}

# Require a minimum Bash version before using version-specific features.
# Arguments: Exactly 2: required major and minor, decimal integers.
# Outputs: Stderr: ERROR if arguments are invalid or Bash is too old.
# Returns: 0 when supported; otherwise exits 2. Stdout: None.
require_bash_version() {
  if (($# != 2)) \
    || [[ ! $1 =~ ^[1-9][0-9]*$ || ! $2 =~ ^(0|[1-9][0-9]*)$ ]]; then
    die --status=2 'Usage: require_bash_version MAJOR MINOR'
  fi
  local required_major="$1"
  local required_minor="$2"
  if ((BASH_VERSINFO[0] < required_major || (\
    BASH_VERSINFO[0] == required_major && \
    BASH_VERSINFO[1] < required_minor))); then
    die --status=2 \
      "Bash ${required_major}.${required_minor} or newer required; found ${BASH_VERSION}."
  fi
  return 0
}
TEMPLATE_EOF
}

# Emit a template with placeholders resolved.
# Arguments: Exactly 4: kind (minimal|full|library), description, name, sourceable.
# Outputs: rendered template on stdout. Returns: 0 on success.
render_template() {
  local kind="$1"
  local description="$2"
  local name="$3"
  local sourceable="$4"
  local guard="__${name//[^a-zA-Z0-9_]/_}_LOADED"
  local content
  local common_functions=''
  local entry_guard=''
  if [[ ${kind} != library ]]; then
    common_functions="$(render_common_functions)"
  fi
  if [[ ${sourceable} == true ]]; then
    # shellcheck disable=SC2016 # The generated script expands this guard.
    entry_guard='if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
  return 0
fi'
  fi

  if [[ ${kind} == 'library' ]]; then
    content="$(
      cat <<'TEMPLATE_EOF'
#!/usr/bin/env bash

# @DESCRIPTION@
#
# Library: source this file, do not execute it.
#   source "${BASH_SOURCE[0]%/*}/@NAME@"
#
# Libraries must NOT set shell options or traps: that state belongs to the
# script doing the sourcing. Keep this file to pure functions.

# Guard against double-sourcing.
if [[ -n ${@GUARD@:-} ]]; then
  return 0
fi
readonly @GUARD@=1

#######################################
# Print the supplied message.
# Globals:
#   None.
# Arguments:
#   Exactly 1: $1 - message to print.
# Outputs:
#   Stdout: message followed by a newline. Stderr: None.
# Returns:
#   0 on success, 1 if writing the message fails.
#######################################
my_module::my_func() {
  local message="$1"

  printf '%s\n' "${message}" || return 1
  return 0
}
TEMPLATE_EOF
    )"
  elif [[ ${kind} == minimal ]]; then
    content="$(
      cat <<'TEMPLATE_EOF'
#!/usr/bin/env bash

# @DESCRIPTION@
# Usage: @NAME@ [-h]

@COMMON_FUNCTIONS@

# Arguments: None. Outputs: usage on stdout. Returns: 0 on success.
usage() {
  printf 'Usage: %s [-h]\n' "${BASH_SOURCE[0]##*/}"
}

# Enable execution settings without changing a caller that only sources helpers.
# Arguments: None. Outputs: None. Returns: 0 on success.
setup_runtime() {
  set -euo pipefail
  set -o errtrace
  shopt -s inherit_errexit 2>/dev/null || true # Bash < 4.4 lacks this option.
  trap 'die --status="$?" "Command failed at line ${LINENO}."' ERR
  return 0
}

# Parse help options. OPTIND identifies remaining arguments.
# Arguments: Zero or more arguments; accepts -h.
# Outputs: Usage on stdout; errors on stderr.
# Returns: 0 on success; exits 0 for help or 2 for bad options.
parse_args() {
  local option
  while getopts ':h' option; do
    case "${option}" in
      h)
        usage
        exit 0
        ;;
      *) die --status=2 "Unexpected option '-${OPTARG}' (use -h)." ;;
    esac
  done
  return 0
}

# Coordinate execution. Runtime settings apply only when main runs.
# Arguments: Zero or more arguments, passed to parse_args.
# Outputs: Usage on stdout; errors on stderr.
# Returns: Does not return; exits 1 for this placeholder or 0/2 for options.
main() {
  setup_runtime
  require_bash_version 3 2
  parse_args "$@"
  shift $((OPTIND - 1))

  # TODO(username): implement; raise the version requirement for newer features.
  error "not implemented yet"
  exit 1
}
@ENTRY_GUARD@
main "$@"
TEMPLATE_EOF
    )"
  else
    content="$(
      cat <<'TEMPLATE_EOF'
#!/usr/bin/env bash

# @DESCRIPTION@
#
# Usage: @NAME@ [options] [args]

#######################################
# Functions
#######################################

@COMMON_FUNCTIONS@

#######################################
# Enable ANSI colors when stderr is a terminal and NO_COLOR is unset.
# Globals:
#   color_red, color_yellow, color_cyan, color_gray, color_reset
# Arguments:
#   None.
# Outputs:
#   None.
# Returns:
#   0.
#######################################
setup_colors() {
  if [[ -t 2 && -z ${NO_COLOR:-} ]]; then
    color_red=$'\033[0;31m'
    color_yellow=$'\033[0;33m'
    color_cyan=$'\033[0;36m'
    color_gray=$'\033[2;37m'
    color_reset=$'\033[0m'
  fi

  return 0
}

# Arguments: Zero or more message parts.
# Outputs: INFO on stderr unless quiet; stdout: None.
# Returns: 0 on success or when quiet; nonzero if logging fails.
info() {
  [[ ${quiet:-${QUIET:-false}} == 'true' ]] && return 0
  log 'INFO' "${color_cyan:-}" "$@"
}

# Arguments: Zero or more message parts.
# Outputs: WARN on stderr; stdout: None.
# Returns: 0 on success; nonzero if logging fails.
warn() {
  log 'WARN' "${color_yellow:-}" "$@"
}

# Arguments: Zero or more message parts.
# Outputs: DEBUG on stderr when verbose; stdout: None.
# Returns: 0 on success or when disabled; nonzero if logging fails.
debug() {
  [[ ${verbose:-${VERBOSE:-false}} == 'true' ]] || return 0
  log 'DEBUG' "${color_gray:-}" "$@"
}

#######################################
# Run a side-effecting command, honouring -n / DRY_RUN.
# Globals:
#   dry_run
# Arguments:
#   At least 1: command name followed by its arguments.
#   No pipes or redirection.
# Outputs:
#   Command output passes through; dry-run/debug messages go to stderr.
# Returns:
#   0 in dry-run mode, otherwise the command's exit status.
#######################################
run_cmd() {
  if [[ ${dry_run:-${DRY_RUN:-false}} == 'true' ]]; then
    info "DRY-RUN: $*"
    return 0
  fi

  debug "exec: $*"
  "$@"
}

#######################################
# Retry a command with exponential backoff between failed attempts.
# Arguments:
#   At least 3 arguments.
#   $1 - total attempts: positive decimal integer, no leading zeros.
#   $2 - initial delay in seconds: non-negative integer, no leading zeros.
#   $@ - command and arguments after the first two arguments.
# Outputs:
#   Command output passes through; retry diagnostics go to stderr.
# Returns:
#   0 on success, 1 on exhaustion or sleep failure, 2 on invalid arguments.
#######################################
retry() {
  if (($# < 3)) \
    || [[ ! $1 =~ ^[1-9][0-9]*$ || ! $2 =~ ^(0|[1-9][0-9]*)$ || -z $3 ]]; then
    error 'Usage: retry ATTEMPTS DELAY COMMAND [ARG ...]'
    return 2
  fi

  local attempts="$1"
  local delay="$2"
  local n=1
  shift 2

  until "$@"; do
    if ((n >= attempts)); then
      warn "giving up after ${n} attempts"
      return 1
    fi
    warn "attempt ${n} failed, retrying in ${delay}s"
    if ! sleep "${delay}"; then
      error 'retry sleep failed'
      return 1
    fi
    n=$((n + 1))
    delay=$((delay * 2))
  done

  return 0
}

#######################################
# Kill leftover background jobs of this shell.
# Arguments:
#   None.
# Outputs:
#   None.
# Returns:
#   0 always.
#######################################
kill_children() {
  local -a child_pids=()
  read -ra child_pids < <(jobs -p 2>/dev/null || true) \
    || true # No background jobs means read reaches EOF without a line.
  if ((${#child_pids[@]} > 0)); then
    kill -9 -- "${child_pids[@]}" 2>/dev/null || true
  fi

  return 0
}

#######################################
# ERR trap handler: report the failed command, its line, and its status.
# Never fires for *checked* failures: if/while conditions, &&/|| lists,
# or commands whose status you handle yourself. A bare `return` reaching
# the trap is main's deliberate exit status (already logged), not a crash.
# Arguments:
#   Exactly 3 arguments.
#   $1 - exit status of the failed command.
#   $2 - line number where it failed.
#   $3 - the failed command text.
# Outputs:
#   Stdout: None. Stderr: error details unless suppressed for this frame.
# Returns:
#   Does not return; exits with the failed status, or 1 on re-entry.
#######################################
__on_error() {
  local status="$1"
  local lineno="$2"
  local command="$3"

  # Inside a subshell (command substitution, ( ) group, pipeline segment,
  # process substitution): stay quiet and let the parent shell's trap emit
  # the single report. This exit ends only the subshell; the failing parent
  # command still trips the trap in the parent frame.
  if ((BASH_SUBSHELL > 0)); then
    exit "${status}"
  fi

  # If logging itself fails, exit rather than recurse into the trap.
  [[ ${__on_error_active:-false} == 'true' ]] && exit 1
  __on_error_active='true'

  # Deliberate `return N` from main: exit quietly with its status. This is
  # why main is invoked bare at the bottom of the script: wrapping the call
  # in ||, &&, or if would suppress set -e and this trap inside main.
  if [[ ${command} == return || ${command} == return\ * ]]; then
    exit "${status}"
  fi

  die --status="${status}" \
    "command failed (exit ${status}) at line ${lineno}: ${command}"
}

#######################################
# Kill leftover background jobs and remove temporary artifacts on exit.
# Globals:
#   tmp_dir
# Arguments:
#   None.
# Outputs:
#   Stdout: None. Stderr: cleanup errors, if present.
# Returns:
#   0 after cleanup; unchecked errors go to the script's ERR handler.
#######################################
cleanup() {
  kill_children

  if [[ -n ${tmp_dir:-} && -d ${tmp_dir} ]]; then
    rm -rf "${tmp_dir}"
  fi

  return 0
}

#######################################
# Abort unless every named variable is set and non-empty.
# Arguments:
#   Zero or more variable names to require.
# Outputs:
#   Stdout: None. Stderr: ERROR naming an unset or empty variable.
# Returns:
#   0 if all variables are nonempty; otherwise exits 1 via die.
#######################################
require_vars() {
  local value
  local name
  for name in "$@"; do
    value="${!name:-}" # indirection: the variable NAMED by $name
    if [[ -z ${value} ]]; then
      die "required variable '${name}' is not set"
    fi
  done

  return 0
}

#######################################
# Load literal KEY=value pairs into explicitly allowed shell variables.
# Existing variables (including empty values) take precedence.
# Arguments:
#   At least 2 arguments.
#   $1 - path to a readable config file.
#   $@ - allowed uppercase variable names after the file argument.
# Outputs:
#   Stdout: None. Stderr: unknown-key warnings or errors.
#   Assigns the allowed shell variables after parsing succeeds.
# Returns:
#   0 on success; exits 1 on file errors, 2 on invalid arguments or targets.
#######################################
load_config() {
  if (($# < 2)); then
    die --status=2 'Usage: load_config FILE NAME [NAME ...]'
  fi
  local file="$1"
  shift
  local names=("$@")
  local values=()
  local key
  local value
  local declaration
  local line
  local line_number=0
  local index

  for key in "${names[@]}"; do
    if [[ ! ${key} =~ ^[A-Z_][A-Z0-9_]*$ ]]; then
      die --status=2 "Invalid config variable name: ${key}"
    fi
    # Integer, array, and nameref targets can evaluate otherwise literal data.
    if declaration="$(declare -p "${key}" 2>/dev/null)"; then
      case "${declaration}" in
        'declare -- '* | 'declare -x '*) ;;
        *) die --status=2 "Config variable ${key} must be a plain scalar." ;;
      esac
    fi
  done
  [[ -f ${file} && -r ${file} ]] || die "Cannot read config file: ${file}"

  while IFS= read -r line || [[ -n ${line} ]]; do
    line_number=$((line_number + 1))
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    [[ -z ${line} || ${line} == \#* ]] && continue
    [[ ${line} == *=* ]] || die "Invalid config entry at ${file}:${line_number}"
    key="${line%%=*}"
    key="${key%"${key##*[![:space:]]}"}"
    [[ ${key} =~ ^[A-Z_][A-Z0-9_]*$ ]] \
      || die "Invalid config key at ${file}:${line_number}"
    value="${line#*=}"
    value="${value#"${value%%[![:space:]]*}"}"
    value="${value%"${value##*[![:space:]]}"}"
    if [[ ${value} == \"* || ${value} == \'* ]]; then
      if ((${#value} < 2)) || [[ ${value: -1} != "${value:0:1}" ]]; then
        die "Unmatched config quote at ${file}:${line_number}"
      fi
      value="${value:1:${#value}-2}"
    fi

    for ((index = 0; index < ${#names[@]}; index++)); do
      if [[ ${key} == "${names[index]}" ]]; then
        values[index]="${value}"
        break
      fi
    done
    if ((index == ${#names[@]})); then
      warn "ignoring unknown config key ${key} at ${file}:${line_number}"
    fi
  done <"${file}"

  # Apply only after the entire file parses; duplicate keys use the last value.
  for ((index = 0; index < ${#names[@]}; index++)); do
    key="${names[index]}"
    if [[ -n ${values[index]+set} && -z ${!key+set} ]]; then
      printf -v "${key}" '%s' "${values[index]}" \
        || die "Cannot assign config variable: ${key}"
    fi
  done

  return 0
}

#######################################
# Check whether the effective user is root.
# Globals:
#   EUID
# Arguments:
#   None.
# Outputs:
#   None.
# Returns:
#   0 for root, 1 otherwise.
#######################################
is_root() {
  ((EUID == 0))
}

#######################################
# Abort unless the effective user is root. Does not invoke sudo.
# Arguments:
#   None.
# Outputs:
#   Stdout: None. Stderr: ERROR if not root.
# Returns:
#   0 for root; otherwise exits 1 via die.
#######################################
require_root() {
  # shellcheck disable=SC2310 # is_root is a status-only predicate.
  if ! is_root; then
    die 'This script must be run as root.'
  fi

  return 0
}

#######################################
# Print usage information.
# Globals:
#   SCRIPT_NAME
# Arguments:
#   None.
# Outputs:
#   Stdout: usage text. Stderr: None.
# Returns:
#   0 on success; nonzero if writing usage fails.
#######################################
usage() {
  cat <<USAGE
Usage: ${SCRIPT_NAME:-${BASH_SOURCE[0]##*/}} [options] [args]

@DESCRIPTION@

Options:
  -h    Show this help and exit.
  -n    Dry run: print side-effecting commands instead of running them.
  -v    Enable debug output (same as VERBOSE=true).

Arguments:
  args  TODO(username): document positional arguments.
USAGE
}

#######################################
# Validate preconditions before doing work.
# Globals:
#   None
# Arguments:
#   Zero or more command names to check on PATH.
# Outputs:
#   Stdout: None. Stderr: ERROR listing missing commands.
# Returns:
#   0 if all preconditions hold; otherwise exits via die.
#######################################
check_preconditions() {
  local missing=()
  local cmd
  for cmd in "$@"; do
    if ! command -v "${cmd}" >/dev/null 2>&1; then
      missing+=("${cmd}")
    fi
  done

  if ((${#missing[@]} > 0)); then
    die "missing required commands: ${missing[*]}"
  fi

  return 0
}

#######################################
# Parse command-line options. Leaves OPTIND set so the caller can shift.
# Globals:
#   dry_run, verbose
# Arguments:
#   Zero or more command-line arguments; accepts -h, -n, and -v.
# Outputs:
#   Stdout: usage for -h. Stderr: error and usage for a bad option.
# Returns:
#   0 on success; exits 0 for -h and 2 for a bad option.
#######################################
parse_args() {
  local arg

  while getopts ':hnv' arg; do
    case "${arg}" in
      h)
        usage
        exit 0
        ;;
      n)
        dry_run='true'
        ;;
      v)
        verbose='true'
        ;;
      *)
        error "Unexpected option '-${OPTARG}'"
        usage >&2
        exit 2
        ;;
    esac
  done

  return 0
}

# Initialize runtime settings and state only when execution is requested.
# Arguments: None. Outputs: None. Returns: 0 on success.
setup_runtime() {
  set -euo pipefail
  set -o errtrace
  shopt -s inherit_errexit 2>/dev/null || true # Bash < 4.4 lacks this option.

  SCRIPT_NAME="${BASH_SOURCE[0]##*/}"
  readonly SCRIPT_NAME
  verbose="${VERBOSE:-false}"
  quiet="${QUIET:-false}"
  dry_run="${DRY_RUN:-false}"
  color_red=''
  color_yellow=''
  color_cyan=''
  color_gray=''
  color_reset=''
  tmp_dir=''
  __on_error_active='false'

  trap cleanup EXIT
  trap '__on_error "$?" "${LINENO}" "${BASH_COMMAND}"' ERR
  return 0
}

# Coordinate script setup and execution.
# Arguments: Zero or more command-line arguments, passed to parse_args.
# Outputs: status and errors on stderr; usage on stdout for -h.
# Returns: 1 for this unimplemented scaffold; option parsing may exit 0 or 2.
main() {
  setup_runtime
  require_bash_version 3 2

  setup_colors
  parse_args "$@"
  shift $((OPTIND - 1))

  check_preconditions awk

  info "starting ${SCRIPT_NAME}"
  debug "arguments: $*"

  # TODO(username): implement.
  error "not implemented yet"
  return 1
}

# Bare invocation: main's deliberate `return N` is a normal, already-logged
# exit status (exited quietly by __on_error), while any unchecked failure
# inside main still trips set -e and the ERR trap. Do NOT wrap this call in
# ||, &&, or if: that would suppress both for the whole of main.
@ENTRY_GUARD@
main "$@"
TEMPLATE_EOF
    )"
  fi

  content="${content//@COMMON_FUNCTIONS@/"${common_functions}"}"
  content="${content//@ENTRY_GUARD@/"${entry_guard}"}"
  content="${content//@DESCRIPTION@/"${description}"}"
  content="${content//@NAME@/"${name}"}"
  content="${content//@GUARD@/"${guard}"}"
  printf '%s\n' "${content}"
}

# Create the requested script without overwriting an existing file.
# Arguments: Options -t minimal|full, -s, -h, then path and optional description.
# Outputs: created path on stdout; usage on stdout or errors on stderr.
# Returns: 0 on success; exits 1 if the target exists or 2 for missing args.
main() {
  local kind='full'
  local sourceable='false'
  local option
  while getopts ':t:sh' option; do
    case "${option}" in
      t) kind="${OPTARG}" ;;
      s) sourceable='true' ;;
      h)
        usage
        exit 0
        ;;
      *)
        usage >&2
        exit 2
        ;;
    esac
  done
  shift $((OPTIND - 1))
  if [[ ${kind} != minimal && ${kind} != full ]] \
    || (($# < 1 || $# > 2)); then
    usage >&2
    exit 2
  fi

  local target="$1"
  local description="${2:-TODO(username): describe what this script does}"
  local name
  name="${target##*/}"

  if [[ -e ${target} ]]; then
    echo "error: '${target}' already exists" >&2
    exit 1
  fi

  # Libraries (.sh under a lib/ dir, meant to be sourced) get a library
  # variant.
  if [[ ${target} == *.sh ]] \
    && [[ ${target} == lib/* || ${target} == */lib/* ]]; then
    if [[ ${kind} == minimal || ${sourceable} == true ]]; then
      printf '%s\n' 'error: -t minimal and -s apply only to executables' >&2
      exit 2
    fi
    kind='library'
  fi

  if [[ ${target} == */* ]]; then
    mkdir -p "${target%/*}"
  fi
  render_template "${kind}" "${description}" "${name}" "${sourceable}" >"${target}"

  if [[ ${kind} == 'library' ]]; then
    # Libraries are sourced, never executed.
    chmod -x "${target}"
  else
    chmod +x "${target}"
  fi
  echo "created ${target}"
}

main "$@"
