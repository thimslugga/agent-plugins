#!/usr/bin/env bash
set -euo pipefail

# Validate the structure of an Agent SOP (.sop.md) file.
# Modified from the Strands Agents validator. See ../LICENSE and ../NOTICE.
#
# Exit status: 0 = no errors (warnings allowed), 1 = errors, 2 = usage.

usage() {
  echo "Usage: ${0##*/} <path-to-sop.sop.md>"
}

if [[ $# -ne 1 ]]; then
  usage >&2
  exit 2
fi

if [[ "$1" == "-h" || "$1" == "--help" ]]; then
  usage
  exit 0
fi

sop_file="$1"
errors=0
warnings=0

err() {
  echo "❌ $*"
  errors=$((errors + 1))
}

warn() {
  echo "⚠️  $*"
  warnings=$((warnings + 1))
}

ok() {
  echo "✅ $*"
}

if [[ ! -f "${sop_file}" ]]; then
  echo "❌ File not found: ${sop_file}" >&2
  exit 1
fi

echo "Validating: ${sop_file}"
echo ""

if [[ ! "${sop_file}" =~ \.sop\.md$ ]]; then
  err "File must use .sop.md extension"
fi

check_section() {
  local section="$1" pattern="$2"
  if grep -q "${pattern}" "${sop_file}"; then
    ok "Section present: ${section}"
  else
    err "Missing required section: ${section}"
  fi
}

check_section "Title (H1)" "^# "
check_section "Overview" "^## Overview"
check_section "Parameters" "^## Parameters"
check_section "Steps" "^## Steps"

if grep -q "^## Parameters" "${sop_file}"; then
  if grep -A 20 "^## Parameters" "${sop_file}" | grep -q "Constraints for parameter acquisition"; then
    ok "Parameter constraints present"
  else
    err "Parameters section missing 'Constraints for parameter acquisition' (must appear within 20 lines of the heading)"
  fi

  if grep -A 1 "^## Parameters[[:space:]]*$" "${sop_file}" | sed -n '2p' | grep -q "^[[:space:]]*$"; then
    ok "Blank line after Parameters heading"
  else
    err "Parameters section must have blank line after heading"
  fi
fi

if grep -q "^### [0-9]\+\." "${sop_file}"; then
  ok "Numbered steps present"
else
  err "No numbered steps found (format: ### 1. Step Name)"
fi

if grep -q "^\*\*Constraints:\*\*" "${sop_file}"; then
  ok "Constraints sections present"
else
  err "No Constraints sections found in steps"
fi

if grep -qE "You (MUST|SHOULD|MAY)" "${sop_file}"; then
  ok "RFC 2119 keywords present"
else
  warn "No RFC 2119 keywords found (MUST, SHOULD, MAY)"
fi

# Negative constraints should say why. Match the reason words as whole words.
no_context="$(grep -nE "You (MUST NOT|SHOULD NOT)" "${sop_file}" \
  | grep -viE "\b(because|since|as|to avoid|so that|otherwise)\b" || true)"
if [[ -n "${no_context}" ]]; then
  warn "Negative constraints without context (add 'because', 'since', etc.):"
  # shellcheck disable=SC2001 # prefix every line, not one substring
  sed 's/^/     /' <<< "${no_context}"
fi

if ! grep -q "^## Examples" "${sop_file}"; then
  warn "Recommended section missing: Examples"
fi
if ! grep -q "^## Troubleshooting" "${sop_file}"; then
  warn "Recommended section missing: Troubleshooting"
fi

echo ""
echo "Validation complete:"
echo "  Errors: ${errors}"
echo "  Warnings: ${warnings}"

[[ "${errors}" -eq 0 ]]
