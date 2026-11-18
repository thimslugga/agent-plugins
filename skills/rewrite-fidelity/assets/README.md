# Examples

Each folder contains `original.txt`, `rewrite.txt`, and `expected-exit`, the expected exit code from `scripts/rewrite-fidelity.py`.

Run all examples from the skill directory:

```bash
sh assets/run-examples.sh
```

| Folder | Rewrite quality | Script result | What it shows |
|---|---|---|---|
| `en-good-split` | good | 0 errors, 2 warnings | Splitting a sentence repeats "if" and adds a negation. Review the warnings; the claims are preserved. |
| `en-hedge-promoted` | bad | 3 errors, 2 warnings | Possibilities become facts; the upper bound and "before" condition are dropped. |
| `en-deployment-split` | good | 0 errors, 0 warnings | The deployment checks and migration exception survive a shorter sentence structure. |
| `en-meaning-drift` | bad | 6 errors, 4 warnings | A recommendation becomes a requirement, a possibility becomes a fact, and the approximation and migration exception disappear. |
| `en-detached-condition` | bad | 0 errors, 0 warnings | "Unless all migrations have already been completed manually" becomes a separate sentence. Every marker survives, but the condition no longer attaches to the instruction. Only Pass 2 catches this. |

The detached-condition example is why [SKILL.md](../SKILL.md) requires both the mechanical check and the claim check.
