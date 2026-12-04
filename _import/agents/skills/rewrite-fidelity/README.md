# Rewrite Fidelity

Compare an original text with its rewrite to find lost or altered meaning. Use this as an agent skill or a standalone Python script. It checks English text.

The script checks numbers, code, conditions, negations, bounds, comparison direction, claim strength, and requirement strength. The skill adds a claim-by-claim review because matching markers cannot prove matching meaning.

## Install and use the skill

```bash
npx skills add meiluosi/rewrite-fidelity-skill
```

Or install into Claude Code's skills directory:

```bash
git clone https://github.com/meiluosi/rewrite-fidelity-skill ~/.claude/skills/rewrite-fidelity
```

Provide both texts to the agent:

```text
Use rewrite-fidelity to check whether this rewrite changed the meaning.

Original: Retry at most 3 times.
Rewrite: Retry 3 times.
```

The rewrite keeps the number but drops the upper bound. The script reports `ERROR scope.limit` and exits with code 1.

## Run the script

The script needs only Python 3.8+ and its standard library. To reproduce the example:

```bash
git clone https://github.com/meiluosi/rewrite-fidelity-skill
cd rewrite-fidelity-skill
printf '%s\n' 'Retry at most 3 times.' > original.txt
printf '%s\n' 'Retry 3 times.' > rewrite.txt
python3 scripts/rewrite-fidelity.py original.txt rewrite.txt
```

Other commands:

```bash
python3 scripts/rewrite-fidelity.py --json original.txt rewrite.txt
python3 scripts/rewrite-fidelity.py --strict original.txt rewrite.txt
python3 scripts/rewrite-fidelity.py --ignore scope,negation original.txt rewrite.txt
python3 scripts/rewrite-fidelity.py --selftest
sh assets/run-examples.sh
```

Errors cause exit code 1. `--strict` also fails on warnings. Text output ends with `RESULT: FAIL`, `RESULT: PASS WITH WARNINGS`, or `RESULT: PASS`. JSON output includes the same verdict in `result`.

## What the checks catch

Small edits can change the meaning even when they make a sentence easier to read:

| Original | Rewrite | Meaning change |
|---|---|---|
| The request **may have** failed. | The request failed. | A possibility becomes a fact. |
| **Unless** migration is complete, using `--skip-migrate` is **not recommended**. | Do not use --skip-migrate. | The exception and code formatting disappear; advice becomes a prohibition. |
| The timeout is **about** 5 seconds. | The timeout is 5 seconds. | The rewrite claims precision the source did not give. |
| Retry **at most** 3 times. | Retry 3 times. | An upper bound becomes an exact count. |
| Callers **must** obtain a token first. | Callers should obtain a token first. | A requirement becomes a recommendation. |

The mechanical checks cover:

- Exact literals: code, URLs, paths, flags, identifiers, error codes, and versions.
- Numbers, normalized across digits and English number words.
- Requirements, prohibitions, recommendations, permissions, abilities, hedges, and approximations.
- Conditions, exceptions, negations, quantifiers, and bounds.
- Threshold direction, including equivalent words and symbols. Changing `at least` to `at most` or `p < 0.05` to `p > 0.05` is an error.
- Comparison direction between two objects. Reversing "A is better than B" is an error.
- Claim strength. Adding "proves" or "definitely" is an error; ambiguous words such as "always" produce warnings.

See [the check reference](references/checks.md) for categories, severities, and checker limitations.

## Why both passes are required

Style linters check one text. Rewrite Fidelity compares two texts, but its script still checks markers rather than meaning.

Every marker can survive while a condition moves to a different action. The [detached-condition example](assets/en-detached-condition) contains such a bad rewrite and produces no script errors. [SKILL.md](SKILL.md) therefore requires a second pass that matches each atomic claim to its source.

The script uses regular expressions and can produce false positives. English "may" needs contextual interpretation. Numeric checks compare values without comparing units. Both texts must be in English. This is not a translation checker.

## Use with other skills and CI

Use this after [asd-ste100](https://github.com/danyuchn/asd-ste100-skill) or another English rewrite workflow.

See the [integration guide](references/integration.md) for optional skill integration, CI, and library use. The [example guide](assets/README.md) explains the original/rewrite pairs and their expected results.

## License

MIT
