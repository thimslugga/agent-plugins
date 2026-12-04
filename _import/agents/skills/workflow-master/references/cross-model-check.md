# Cross-model check

```bash
# Run the same step brief on each tier in separate worktrees, then compare gate results.
for m in haiku sonnet opus; do
  git worktree add -f "../wt-$m" HEAD
  (cd "../wt-$m" && claude -p --model "$m" "$(cat .harness/brief.md)" \
     && bash -c "$(yq -r '.steps[0].verify' plans/plan.yaml)"; echo "$m exit=$?")
done
```

Any tier that fails points to a missing gate, an ambiguous step, or a conflicting directive. Fix the harness, then rerun.
