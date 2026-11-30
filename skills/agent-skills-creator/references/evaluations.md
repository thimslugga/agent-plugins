# Evaluating skill outputs

Use a structured evaluation when a change should improve an observable result or when a single successful run leaves reliability in doubt.

## Design cases

Start with two or three realistic requests, including one edge case. Record the expected deliverable before running them. Turn a recurring user correction into a fixture small enough to reproduce the mistake. For diagnostic tasks, include a plausible distraction and record the evidence that rules it out. Store reusable cases in `evals/evals.json` and fixtures in `evals/files/`. This example is a self-contained case from a table extraction skill.

```json
{
  "skill_name": "extract-tables",
  "evals": [
    {
      "id": 1,
      "prompt": "Convert this invoice row to a JSON array with account and total fields: Account | Total\n0017 | 42",
      "expected_output": "One invoice record preserving the account identifier and amount.",
      "files": [],
      "assertions": [
        "The array contains one record.",
        "The account field is the string 0017, including both leading zeros.",
        "The total field represents 42."
      ]
    }
  ]
}
```

## Run and grade

Check which skill file each session loads. If the host installs a copy, compare its contents with the intended version before scoring the run. Record the loaded path and revision or content hash so a stale installation is easy to identify.

1. Run each prompt in fresh sessions with identical inputs, model, and tools. Enable the candidate skill in one session. For a revision, use a saved copy of the previous version in the baseline session. For a new skill, ensure the baseline session cannot discover it. Give the runner only the prompt, fixtures, and output destination. Keep expected outputs and grading criteria for the reviewer.
2. Save each run’s outputs separately in a sibling workspace, for example `extract-tables-workspace/iteration-1/case-1/with_skill/` and `old_skill/` under the same case. Record the version used and any duration or token counts the harness exposes.
3. Inspect the first outputs and refine ambiguous assertions against the intended result. Apply the same checks to both versions. Use code for mechanical checks, such as parsing the JSON and comparing the account field. Record pass or fail with evidence from the artifact. For example, a numeric account value of 17 fails the identifier check even if the JSON parses.
4. Summarize raw pass counts for each version and name the specific gains and regressions. For small samples, report the cases directly. Repeat variable cases before drawing conclusions about reliability. For qualities such as readability, ask a reviewer to compare the actual outputs with version labels hidden.
5. Use failed checks, reviewer feedback, and the execution trace to locate the cause. Revise the skill and rerun the full case set in a new iteration directory so earlier results remain available.

Report three things separately. For **task success**, inspect the deliverable. For **required behavior**, use the artifact or trace to check an explicit constraint, such as leaving a source invoice unchanged. Score a particular tool choice only if the task requires it. For **efficiency**, compare observed tokens, time, or tool calls on successful runs with equivalent inputs. Mark a missing measurement as unavailable. [Shuva Jyoti Kar’s evaluation guide](https://medium.com/google-cloud/agent-skills-evals-stop-vibe-testing-your-skills-edd9eaaa6a1a)

## Evaluate a revision

- **Removing an instruction.** Compare two versions that differ only by that instruction. Include a case that exercises the failure it was written to prevent. For example, deleting the guidance about leading zeros calls for an account like `0017`. A passing case with account `42` tells you nothing about that change. Keep explicit user and project requirements in force.
- **Tuning across several rounds.** Reserve some representative cases before editing. Use the other cases for diagnosis. Once the candidate is ready, run it and the baseline on the reserved cases and report those results separately. If only the tuning cases improve, the evidence supports a fix for those cases. Once a reserved case guides an edit, use a fresh case to test whether the fix generalizes.
- **Shortening a skill.** Keep the original available and review edits to commands, schema fields, and fallback conditions. Run both versions on the ordinary path and on a case that needs the fallback. Compare actual outputs, resources loaded, and token usage. SkillOpt’s judge reads candidate instructions and predicts whether they support each assertion. Use that score to choose candidates for execution. [SkillOpt evaluator](https://github.com/AIMikav/skillopt/blob/0399ab25111a15f79c72ab5439c6a8a1f0284410/scripts/optimize_skill_with_evals.py#L222-L265)
- **Changing models or hosts.** Rerun a case that originally needed a workaround with the skill disabled. For a team convention, grade against the team’s documented decision even if the model produces a plausible alternative. [Red Hat’s RCA experience](https://next.redhat.com/2026/07/28/building-skills-for-ai-agents-pitfalls-and-best-practices/)

The upstream guide includes example grading and benchmark files. [Evaluating skill output quality](https://agentskills.io/skill-creation/evaluating-skills)
