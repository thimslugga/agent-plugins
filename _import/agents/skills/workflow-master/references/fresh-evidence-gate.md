# Verification ledger check

```bash
#!/usr/bin/env bash
# gate.sh <step-id>: allow marking done only if verify passed after the last edit
set -euo pipefail
step="$1"
ledger=".harness/ledger.tsv"   # columns: epoch  step  kind(edit|verify)  exit

last_edit=$(awk -F'\t' -v s="$step" '$2==s && $3=="edit"{t=$1} END{print t+0}' "$ledger")
last_ok=$(awk -F'\t' -v s="$step" '$2==s && $3=="verify" && $4==0{t=$1} END{print t+0}' "$ledger")

if (( last_ok > 0 && last_ok >= last_edit )); then
  printf '%s\tdone\n' "$step" >> .harness/state.tsv
else
  echo "REFUSED: no passing verify for '$step' since last edit" >&2
  exit 1
fi
```
