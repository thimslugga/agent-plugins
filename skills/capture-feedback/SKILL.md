---
name: capture-feedback
description: Records a user's feedback about an agent response, skill, or workflow. Use when someone asks to save a comment, log a correction or praise, or collect feedback after a task.
compatibility: Requires Python 3.11+ and a writable local data directory.
---

# Capture feedback

1. If the user already supplied the comment, use it. If they asked to give
   feedback without saying what it is, ask “What would you like me to record?”
   If they decline, finish without writing a record. A request to fix an answer
   calls for the fix. Save a comment when the user also asks to record it.
2. Preserve the user's wording. Keep the agent's interpretation in a separate,
   one-sentence context field describing the task or output. Include the
   relevant skill name if known. Omit credentials, unrelated personal details,
   and chat history. Mark any necessary omission from the comment with
   `[redacted]`.
3. Choose the category that best fits the main point. Use `accuracy` for a
   wrong result, `interpretation` for a misunderstood request, and
   `search-quality` for irrelevant or missing search results. Other choices are
   `clarity`, `complexity`, `performance`, `repetition`, `positive`, and
   `other`. The user can give feedback in their own words.
4. Run the [local recorder](scripts/record.py) with the comment on standard
   input. Supply context and skill when known. On success, tell the user the
   category and the file path printed by the helper. If it fails, report the
   error before claiming the comment was saved.

## Recording a comment

From this skill's directory, the following example records feedback on a search
result. Pass user text as data. When using a shell here-document, quote its
delimiter and choose a delimiter that does not occur as a line in the comment.

```sh
python3 scripts/record.py --skill find-code-examples --category search-quality \
  --context 'The user asked for Go examples and received mostly TypeScript.' <<'FEEDBACK'
Only one result was Go. The others used TypeScript.
FEEDBACK
```

Each comment gets a separate UTF-8 JSON file containing the UTC timestamp,
category, skill, feedback, and context. Files are stored under
`$XDG_DATA_HOME/capture-feedback/`, defaulting to
`$HOME/.local/share/capture-feedback/`. Use `--directory PATH` when the user
requests a different destination. To review an entry later, open the file at
the returned path.

Adapted from the [Red Hat feedback capture workflow](https://github.com/redhat-et/rhdp-rca-plugin/tree/04f720ddc7eb3f001c5a04169f327af28fd40364/skills/feedback-capture).
