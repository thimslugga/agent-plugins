# Patterns

Copy-ready solutions for recurring tasks, written in the Google shell style:
2 space indent, braced variables, `(( ))` for numbers, arrays for lists.

## Argument parsing

`getopts` is the built-in option. It handles short flags, bundling (`-vf`),
and option arguments, but it cannot do long options:

```bash
verbose='false'
config=''
while getopts ':hvf:' flag; do
  case "${flag}" in
    h) usage; exit 0 ;;
    v) verbose='true' ;;
    f) config="${OPTARG}" ;;
    :) die_usage "option -${OPTARG} needs an argument" ;;
    *) die_usage "unknown option: -${OPTARG}" ;;
  esac
done
shift $((OPTIND - 1))
```

`getopts` handles short options only. A manual `case`/`shift` loop handles long options. To also accept
`--config=path`:

```bash
--config=*)
  config="${1#*=}"
  shift
  ;;
--config)
  if (( $# < 2 )); then
    die_usage '--config needs a value'
  fi
  config="$2"
  shift 2
  ;;
```

## Reading input

Line by line, keeping whitespace and the final line when it has no newline:

```bash
while IFS= read -r line || [[ -n "${line}" ]]; do
  printf 'line: %s\n' "${line}"
done < "${input_file}"
```

Whole file into an array:

```bash
readarray -t lines < "${input_file}"
```

Never `for line in $(cat file)`. That splits on every space and expands globs.

## Capturing command output into a loop

Piping into `while` puts the loop in a subshell, so anything it sets is lost.
Use process substitution or `readarray`:

```bash
local last=''
while IFS= read -r line; do
  last="${line}"
done < <(some_command)
printf 'last: %s\n' "${last}"
```

Or, with the input generation written before the loop:

```bash
readarray -t lines < <(some_command)
```

## Iterating over files

```bash
while IFS= read -r -d '' file; do
  process "${file}"
done < <(find /var/log -type f -name '*.log' -print0)
```

When the action is a single command, skip the loop:

```bash
find /var/log -type f -name '*.log' -mtime +30 -print0 | xargs -0 -r rm -f --
```

Note: `-r` stops `xargs` running the command with no input, which is GNU-specific; BSD
`xargs` already behaves that way.

## Running work in parallel

```bash
find . -name '*.jpg' -print0 | xargs -0 -P 4 -n 1 -- ./convert_one.sh
```

Four at a time, one file per invocation. `xargs` returns non-zero if any
invocation failed. Anything more complex than this belongs in Python.

## Only one copy at a time

Cron jobs overlap when a run outlasts the interval. `flock` addresses it:

```bash
exec 9> /var/lock/myjob.lock
if ! flock -n 9; then
  echo 'already running' >&2
  exit 0
fi

# Work here. The lock releases when the script exits.
```

Or wrap it in the crontab entry:

```bash
flock -n /var/lock/myjob.lock /usr/local/bin/myjob.sh
```

## Retry with backoff

The Bash scaffold in `scripts/init-script.sh` provides
`retry ATTEMPTS DELAY COMMAND [ARG ...]`. `ATTEMPTS` includes the first call.
Use a positive integer for attempts and a non-negative integer for the initial
delay in seconds, without leading zeros. A delay of 0 retries immediately.

The delay doubles between failures. The helper stops on success and does not
sleep after the final failure. It returns 0 on success, 1 when attempts run out
or `sleep` fails, and 2 for invalid arguments. Command output passes through;
retry warnings and errors go to stderr.

```bash
retry 5 2 curl -fsS --max-time 10 -o out.json https://api.example.com/status
```

Only retry work that is safe to repeat. Retried shell functions must check
failures explicitly: Bash disables `set -e` inside commands tested by `until`.

Note: `curl` needs `-f` to treat HTTP 500 as a failure. Without it, curl exits 0 and
writes the error page into the output file.

## Timeouts

```bash
rc=0
timeout 30s slow_command || rc=$?
if (( rc == 124 )); then
  die 'slow_command timed out'
elif (( rc != 0 )); then
  die "slow_command failed with rc: ${rc}"
fi
```

Exit code 124 means the timeout fired. Add `-k 10s` to send SIGKILL when the
process ignores SIGTERM.

Capture the status with `|| rc=$?` rather than inside `if ! cmd; then`. The
`!` inverts the status, so `$?` is 0 in the branch that handles the failure.

## Temp files and directories

```bash
tmp_dir="$(mktemp -d)"
tmp_file="$(mktemp)"
trap 'rm -rf -- "${tmp_dir}" "${tmp_file}"' EXIT
```

Use `mktemp -d -t myapp.XXXXXX` when the name should be recognisable in
`/tmp`. The `X` characters are required and get replaced with random ones.

## Output that behaves in a pipe

```bash
if [[ -t 1 ]]; then
  readonly C_RED=$'\033[0;31m'
  readonly C_GREEN=$'\033[0;32m'
  readonly C_OFF=$'\033[0m'
else
  readonly C_RED=''
  readonly C_GREEN=''
  readonly C_OFF=''
fi

printf '%sok%s\n' "${C_GREEN}" "${C_OFF}"
```

The `[[ -t 1 ]]` test makes the escape codes disappear when output goes to a
file, a pipe, or a CI log. Honour `NO_COLOR` as well in user-facing tools.

## Confirmation prompts

```bash
confirm() {
  local reply
  read -rp "$1 [y/N] " reply || return 1
  [[ "${reply}" =~ ^[Yy]([Ee][Ss])?$ ]]
}

if [[ ! -t 0 ]]; then
  die 'refusing to prompt without a terminal, pass --yes'
fi

if ! confirm "Delete ${target}?"; then
  die 'aborted'
fi
```

Without the terminal check, the script hangs forever under cron.

## Configuration

The Bash scaffold provides `load_config` for literal key-value files.
Pass an explicit allowlist of uppercase variable names:

```bash
load_config "${config_file}" RETRIES ENDPOINT
RETRIES="${RETRIES:-3}"
require_vars ENDPOINT
```

Only listed names can be assigned; existing variables take precedence.
See [configuration files](layered-config.md#simple-key-value-files) for the
format and [security](security.md) for the risks of sourcing config as code.

## Handling JSON

```bash
require_cmd jq

local version
version="$(jq -re '.version' < response.json)"
```

`-r` strips the quotes; `-e` makes `jq` exit non-zero when the result is null
or missing, which turns an absent field into a caught error rather than the
literal string `null`.

A second or third `jq` call, or building JSON by string concatenation, is the
signal to move to Python.

## Strings without sed

Parameter expansion is a builtin, so it is faster and has no quoting
surprises:

```bash
path='/var/log/app/service.log'
printf '%s\n' "${path##*/}"        # service.log   (basename)
printf '%s\n' "${path%/*}"         # /var/log/app  (dirname)
printf '%s\n' "${path%.log}"       # strip suffix
printf '%s\n' "${name:-anon}"      # default when empty or unset
printf '%s\n' "${name:?required}"  # abort with a message when empty
name="${name// /_}"                # replace every space
```

Extraction with the regex operator instead of a `sed` pipe:

```bash
if [[ "${line}" =~ ^version:[[:space:]]*([0-9.]+) ]]; then
  version="${BASH_REMATCH[1]}"
fi
```

## Here-documents (heredoc)

```bash
# Quoted delimiter: nothing expands.
cat <<'EOF' > /etc/myapp/config
password=$NOT_EXPANDED
EOF

# Unquoted delimiter: variables expand.
cat <<EOF > /etc/myapp/config
host=${HOSTNAME}
EOF
```

`<<-EOF` allows leading tabs for indentation, and is the one place the style
guide permits a tab.

## Associative arrays

```bash
declare -A limits=([cpu]=2 [memory]=4096)
local key
for key in "${!limits[@]}"; do
  printf '%s=%s\n' "${key}" "${limits[${key}]}"
done
```

Iteration order is unspecified, so sort the keys when order matters. Not
available on macOS system bash 3.2.

## Idempotency

Automation gets re-run, so design for it:

```bash
mkdir -p "${dir}"
grep -qxF "${line}" "${file}" || printf '%s\n' "${line}" >> "${file}"
[[ -L "${link}" ]] || ln -s -- "${target}" "${link}"
systemctl is-active --quiet myapp || systemctl start myapp
```

## Making a script testable

Generate with `scripts/init-script.sh -s` when tests need to source helpers.
Keep runtime setup in `main` or a setup helper called only by `main`.
The generator adds a guard before the final bare call:

```bash
if [[ ${BASH_SOURCE[0]} != "$0" ]]; then
  return 0
}
main "$@"
```

See [scaffold variants](scaffolding.md#sourceable-executables). Do not put
the call to `main` inside the condition: that disables its error handling.

