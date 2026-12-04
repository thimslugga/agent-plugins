# Kernel Development Skills

## What the agent gets

The upstream repository stores the skill at `plugins/kernel-development-skills/skills/kernel-development-skills/`.

| Path | Contents |
| --- | --- |
| [`SKILL.md`](SKILL.md) | Principles, gotchas, a verification matrix, and a routing table. |
| [`references/`](references/) | Eleven guides. The agent opens each guide only when the task needs it. |
| [`scripts/`](scripts/) | Change triage, deprecated API checks, and an indexer for the kernel's `Documentation/` tree. |

## The 11 references

| Reference | Open it for |
| --- | --- |
| [`tree.md`](references/tree.md) | Work outside plain mainline, including linux-next, subsystem trees, stable, Android GKI, and vendor BSPs. |
| [`archaeology.md`](references/archaeology.md) | Why code works the way it does, who owns it, and how others solved similar problems. |
| [`build.md`](references/build.md) | Kernel configuration, builds, cross-compilation, fast VM boots, and per-commit builds. |
| [`drivers.md`](references/drivers.md) | Driver development. |
| [`devicetree.md`](references/devicetree.md) | Devicetree bindings, DTS, overlays, and schema checks. |
| [`debugging.md`](references/debugging.md) | Any failure. The guide groups failures by symptom. |
| [`testing.md`](references/testing.md) | KUnit, kselftest, fault injection, fuzzing, and test evidence. |
| [`review.md`](references/review.md) | Patch review and a catalog of bug classes reviewers catch. |
| [`patches.md`](references/patches.md) | Commit messages, tags, AI attribution, and how to send a patch series. |
| [`regressions.md`](references/regressions.md) | Regression reports, syzbot, the kernel test robot, and KernelCI. |
| [`stable.md`](references/stable.md) | Stable rules, backports, vendor intake, security fixes, and CVEs. |

## Development

Use the root of the [upstream checkout](https://github.com/UtsavBalar1231/kernel-development-skills) for the commands in this section.

### Validate

```bash
claude plugin validate plugins/kernel-development-skills
claude plugin validate .
python3 -m py_compile plugins/kernel-development-skills/skills/kernel-development-skills/scripts/*.py
gh skill publish --dry-run
npx skills add . --list
```

If you have the Codex system skills, run these checks too.

```bash
python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py plugins/kernel-development-skills/skills/kernel-development-skills
python3 ~/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py plugins/kernel-development-skills
```

In Claude Code, `/validate-plugin` runs all of these checks.

### Evals

The upstream repository keeps trigger and behavior evals in `plugins/kernel-development-skills/evals/` because some harnesses load every file in the skill directory.

Run the 20-query trigger suite.

```bash
claude plugin eval plugins/kernel-development-skills --tag trigger \
  --ablation none --runs 3 --threshold 0.5 --model sonnet --no-publish
```

### Index a kernel tree's documentation

From the upstream checkout, use this command. The brackets mark the optional output argument.

```text
python3 plugins/kernel-development-skills/skills/kernel-development-skills/scripts/index_kernel_docs.py \
  /path/to/linux [--out DIR]
```

From this installed skill directory, use `python3 scripts/index_kernel_docs.py /path/to/linux`.

The script writes `kernel-doc-routes.md` and `kernel-doc-index.jsonl` to a per-tree directory under `~/.cache/kernel-development-skills/` by default. If you set `XDG_CACHE_HOME`, the script uses that cache root. Use `--out DIR` to select a different output directory. The default output stays outside the skill directory.

### Versioning and conventions

The upstream `AGENTS.md` lists the eight places that hold the version. In Claude Code, `/bump-version <x.y.z>` updates all eight.

The upstream repository records research provenance in `research/sources.tsv`. The agent never loads this file at runtime.
