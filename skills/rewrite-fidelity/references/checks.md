# Mechanical Check Reference

Read this reference to interpret findings and review checker limitations. The script compares English markers; the claim check in [SKILL.md](../SKILL.md) determines whether meaning changed.

## Categories and severities

| Check | What it compares | Severity |
|---|---|---|
| `literal.*` | Code spans and blocks, URLs, paths, file names, flags, identifiers, error codes, and versions, verbatim. | Error when lost or added; lost code formatting produces a warning if the value survives. |
| `number` | Numbers normalized across digits and English number words: `three` = `3`. | Error when lost or added. |
| `modal.require` / `modal.prohibit` | Requirements such as "must" and "shall"; prohibitions such as "must not" and "Do not". | Error when lost or added. |
| `modal.possibility` | Hedges such as "may have", "might", "could", and "likely". | Error when lost; warning when added. |
| `modal.approx` | Approximation markers such as "about", "approximately", and `~`. | Error when lost; warning when added. |
| `modal.not-recommend` / `modal.not-required` | "Should not", "not recommended", "need not", and "not required". | Error when lost; warning when added. |
| `modal.not-recommend.soft` | "Had better not", kept separate from "should not". | Warning; review the intended default action. |
| `condition` | "If", "unless", "until", "otherwise", "before", and other conditions or sequence markers. | Error when lost; warning when added. |
| `scope.limit` | Bounds such as "at most", "at least", "only", "more than", and comparison symbols. | Error when lost; warning when added. |
| `negation` | "Not", "never", "without", and other negations. | Warning. |
| `scope` | Quantifiers such as "all", "every", "some", and "both". | Warning. |
| `modal.recommend` / `modal.permit` / `modal.may` | "Should", "can", "allowed to", "optional", and "may". The script groups "can" with permission; the claim check must also consider ability. | Warning. |
| `literal.quoted` | Quoted UI labels, error text, and other quoted prose. | Warning. |
| `compare.op` | Threshold direction. Words and symbols share four buckets: `≥` (at least), `≤` (at most), `>` (exceeds), and `<` (less than). | Error when a bound flips while the total threshold count stays the same; warning when a threshold disappears. Added thresholds are left to `scope.limit`. |
| `compare.dir` | Each comparison between two objects becomes a winner/loser pair. "A is better than B" and "A > B" express the same direction. Numeric thresholds belong to `compare.op`. | Error when a pair reverses; warning when a comparison is lost or added. |
| `strength` | Unambiguous strengthening words such as "proves", "definitely", and "guarantees"; ambiguous words such as "always", "clearly", and "completely". | Error when unambiguous strengthening words increase; warning for other count changes. |

Operands in comparisons are matched approximately. Trailing labels such as "method A" and "method B" must match exactly.

## Interpreting counts

A higher count often comes from a split sentence that repeats "if" or a negation. Read each finding before deciding whether the change is harmless. A new requirement or prohibition remains an error because it adds an instruction.

For example, "at least 3" and "at most 3" contain the same number and one bound each. Their different threshold buckets reveal the reversal. Replacing "at least 3" with "≥ 3" preserves the threshold direction.

## Known limits

- The script uses regular expressions rather than a parser. Read each context snippet before acting on a finding.
- "May" can express permission or possibility. The script counts it separately and leaves interpretation to the claim check.
- Units are not normalized or compared: "30 seconds" and "30 minutes" match on the number 30. Check units in Pass 2.
- Threshold matching uses word lists. Unlisted phrases such as "no greater than" are not counted, so reversals expressed only with such phrases can be missed.
- Comparison matching reads short spans around explicit markers. Long or nested operands, or comparisons without a recognized marker, can be missed. A heavily reworded comparison can appear as a lost/added warning pair.
- Claim strength is a word-count heuristic. It cannot distinguish a stronger claim from a different intensifier.
- "One" and "once" use context-sensitive rules to reduce false positives. Number-word handling is limited to the script's word list; it does not parse arbitrary written-out numbers.
