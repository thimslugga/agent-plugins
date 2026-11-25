#!/usr/bin/env bash
# gen-ssh-key.sh — generate a new SSH keypair with sane defaults.
#
# Thin wrapper around ssh-keygen that picks good defaults per key type,
# refuses to clobber existing keys (unless --force), fixes permissions,
# and prints the fingerprint + public key when done.
#
# Supported types:
#   ed25519      (default) fast, small, modern — use this unless you can't
#   ed25519-sk   ed25519 bound to a FIDO2 hardware token (YubiKey etc.)
#   ecdsa        NIST curves; -b 256|384|521 (default 521)
#   ecdsa-sk     ecdsa P-256 bound to a FIDO2 hardware token
#   rsa          legacy compat; -b >= 2048 (default 4096)
#
# Examples:
#   ./gen-ssh-key.sh                                  # ~/.ssh/id_ed25519, prompts for passphrase
#   ./gen-ssh-key.sh -n github -C "me@laptop github"  # ~/.ssh/id_ed25519_github
#   ./gen-ssh-key.sh -t rsa -b 4096 -n legacy-box
#   ./gen-ssh-key.sh -t ed25519-sk -n yubi --resident # key handle stored on token
#   ./gen-ssh-key.sh -t ecdsa -b 384 --no-passphrase -f /tmp/test_key
#   ./gen-ssh-key.sh --add-agent -n work              # also ssh-add it
#   ./gen-ssh-key.sh --dry-run -t rsa                 # show what would run

set -Eeuo pipefail

die()  { echo "error: $*" >&2; exit 1; }
warn() { echo "warning: $*" >&2; }
info() { echo ">> $*"; }

usage() {
  sed -n '2,/^$/{s/^# \{0,1\}//;p}' "$0"
  cat <<'EOF'
Options:
  -t, --type TYPE        ed25519 | ed25519-sk | ecdsa | ecdsa-sk | rsa  (default: ed25519)
  -b, --bits N           key size (rsa: >=2048, default 4096; ecdsa: 256|384|521)
  -n, --name NAME        suffix for default filename: ~/.ssh/id_<type>_<NAME>
  -f, --file PATH        explicit private key path (overrides --name)
  -C, --comment TEXT     key comment (default: user@host-YYYY-MM-DD)
  -a, --rounds N         KDF rounds protecting the private key (default: 100)
  -N, --no-passphrase    create an unencrypted key (not recommended)
      --resident         (-sk types) store key handle on the token
      --verify-required  (-sk types) require PIN on each use
      --add-agent        ssh-add the new key afterwards
      --force            overwrite an existing key at the target path
      --dry-run          print the ssh-keygen command without running it
  -h, --help             show this help
EOF
}

# --- Security policy -------------------------------------------------------
# Called after argument parsing, before key generation. Inspect the chosen
# TYPE / BITS / NO_PASS / ROUNDS and decide what's acceptable:
#   - call `warn "..."` for choices that are allowed but discouraged
#   - call `die "..."`  for choices you want to hard-refuse
# Return 0 to proceed.
key_policy_check() {
  # TODO(you): define your key policy here (see notes in chat).
  return 0
}

# --- Defaults --------------------------------------------------------------
TYPE=ed25519
BITS=""
NAME=""
FILE=""
COMMENT=""
ROUNDS=100
NO_PASS=0
RESIDENT=0
VERIFY_REQ=0
ADD_AGENT=0
FORCE=0
DRY_RUN=0

while (($#)); do
  case "$1" in
    -t|--type)          TYPE="${2:?missing value for $1}"; shift 2 ;;
    -b|--bits)          BITS="${2:?missing value for $1}"; shift 2 ;;
    -n|--name)          NAME="${2:?missing value for $1}"; shift 2 ;;
    -f|--file)          FILE="${2:?missing value for $1}"; shift 2 ;;
    -C|--comment)       COMMENT="${2:?missing value for $1}"; shift 2 ;;
    -a|--rounds)        ROUNDS="${2:?missing value for $1}"; shift 2 ;;
    -N|--no-passphrase) NO_PASS=1; shift ;;
    --resident)         RESIDENT=1; shift ;;
    --verify-required)  VERIFY_REQ=1; shift ;;
    --add-agent)        ADD_AGENT=1; shift ;;
    --force)            FORCE=1; shift ;;
    --dry-run)          DRY_RUN=1; shift ;;
    -h|--help)          usage; exit 0 ;;
    *)                  usage >&2; die "unknown argument: $1" ;;
  esac
done

command -v ssh-keygen >/dev/null || die "ssh-keygen not found (install openssh-clients)"
[[ "$ROUNDS" =~ ^[0-9]+$ ]] || die "--rounds must be an integer"

# --- Per-type validation / defaults ----------------------------------------
case "$TYPE" in
  ed25519|ed25519-sk)
    [[ -z "$BITS" ]] || warn "--bits is ignored for $TYPE (fixed size)"
    BITS=""
    ;;
  ecdsa)
    BITS="${BITS:-521}"
    [[ "$BITS" =~ ^(256|384|521)$ ]] || die "ecdsa bits must be 256, 384 or 521"
    ;;
  ecdsa-sk)
    [[ -z "$BITS" || "$BITS" == 256 ]] || warn "ecdsa-sk only supports P-256; ignoring --bits"
    BITS=""
    ;;
  rsa)
    BITS="${BITS:-4096}"
    if ! [[ "$BITS" =~ ^[0-9]+$ ]] || ((BITS < 2048)); then
      die "rsa bits must be an integer >= 2048"
    fi
    ;;
  dsa)
    die "dsa is removed from modern OpenSSH; use ed25519"
    ;;
  *)
    die "unsupported type: $TYPE (see --help)"
    ;;
esac

if [[ "$TYPE" != *-sk ]] && ((RESIDENT || VERIFY_REQ)); then
  die "--resident / --verify-required only apply to -sk (FIDO2) key types"
fi

key_policy_check

# --- Target path & comment -------------------------------------------------
if [[ -z "$FILE" ]]; then
  base="id_${TYPE//-/_}"                       # ed25519-sk -> id_ed25519_sk
  FILE="$HOME/.ssh/${base}${NAME:+_$NAME}"
fi
COMMENT="${COMMENT:-${USER:-$(id -un)}@$(hostname -s)-$(date +%F)}"

if [[ -e "$FILE" || -e "$FILE.pub" ]]; then
  ((FORCE)) || die "$FILE already exists (use --force to overwrite, or -n/-f for another name)"
  warn "overwriting existing key at $FILE"
fi

# --- Build ssh-keygen command ----------------------------------------------
cmd=(ssh-keygen -t "$TYPE" -f "$FILE" -C "$COMMENT" -a "$ROUNDS")
[[ -n "$BITS" ]]  && cmd+=(-b "$BITS")
((NO_PASS))       && cmd+=(-N "")
((RESIDENT))      && cmd+=(-O resident)
((VERIFY_REQ))    && cmd+=(-O verify-required)

if ((DRY_RUN)); then
  printf '%q ' "${cmd[@]}"; echo
  exit 0
fi

dir="$(dirname -- "$FILE")"
mkdir -p -- "$dir"
[[ "$dir" == "$HOME/.ssh" ]] && chmod 700 -- "$dir"

# ssh-keygen prompts "Overwrite (y/n)?" itself; we've already decided, so
# remove the old pair up front when --force was given.
((FORCE)) && rm -f -- "$FILE" "$FILE.pub"

[[ "$TYPE" == *-sk ]] && info "touch your security key when it blinks..."
info "generating $TYPE${BITS:+ ($BITS bits)} key -> $FILE"
"${cmd[@]}"

chmod 600 -- "$FILE"
chmod 644 -- "$FILE.pub"

# --- Summary ----------------------------------------------------------------
echo
info "fingerprint:"
ssh-keygen -lf "$FILE.pub"
echo
info "public key ($FILE.pub):"
cat -- "$FILE.pub"

if ((ADD_AGENT)); then
  echo
  if [[ -n "${SSH_AUTH_SOCK:-}" ]]; then
    ssh-add -- "$FILE" && info "added to ssh-agent"
  else
    warn "no ssh-agent running (SSH_AUTH_SOCK unset); skipping ssh-add"
  fi
fi
