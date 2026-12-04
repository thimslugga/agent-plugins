# Resumable plan runner

Enforces the lifecycle: done must fail first, every step is gated, and the run finishes only when done passes.

```bash
#!/usr/bin/env bash
# run-plan.sh <plan.yaml>: requires yq; EXECUTOR is the command that works one step
set -euo pipefail
plan="$1"
: "${EXECUTOR:?set EXECUTOR to the command that runs one step, called as: \$EXECUTOR <plan> <step-id>}"
mkdir -p .harness

run_checks() {
  local c
  while IFS= read -r -d '' c; do
    bash -c "$c" || return 1
  done < <(yq -0 -r '.done[]' "$plan")
}

if [[ ! -s .harness/done ]] && run_checks; then
  echo "Definition of done already passes: nothing to do, or the checks are too weak" >&2
  exit 1
fi

while IFS= read -r id; do
  grep -qx "$id" .harness/done 2>/dev/null && continue        # resumable
  echo ">> $id"
  "$EXECUTOR" "$plan" "$id"
  verify=$(yq -r ".steps[] | select(.id == \"$id\") | .verify" "$plan")
  if ! bash -c "$verify"; then
    echo "GATE FAILED: $id. Stop and re-plan." >&2
    exit 1
  fi
  echo "$id" >> .harness/done
done < <(yq -r '.steps[].id' "$plan")

if run_checks; then
  echo "DONE: all definition-of-done checks pass"
else
  echo "All steps passed but done failed: the plan is missing a step" >&2
  exit 1
fi
```
