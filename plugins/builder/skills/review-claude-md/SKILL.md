---
name: review-claude-md
description: Review recent conversations to find improvements for CLAUDE.md files. Use when the user asks to audit or improve CLAUDE.md, asks why Claude ignores or violates their instructions, or wants to find rules to add, reword, or remove.
disable-model-invocation: true
---

# Review conversation history to improve CLAUDE.md

Analyze recent conversations to improve both global (~/.claude/CLAUDE.md) and local (project) CLAUDE.md files.

## Step 1: Find conversation history

The project's conversation history is in `~/.claude/projects/`. The folder name is the project path with every non-alphanumeric character replaced by a dash.

```bash
CONVO_DIR="${HOME}/.claude/projects/$(pwd | sed 's/[^a-zA-Z0-9]/-/g')"
ls -t "$CONVO_DIR"/*.jsonl | head -5
```

If the directory does not exist, stop and tell the user.

## Step 2: Extract recent conversations

Extract the 20 most recent conversations, skipping the newest file (the current session). Fewer is fine. Transcripts can contain secrets, so use a private temp directory and delete it at the end.

```bash
SCRATCH_DIR=$(mktemp -d /tmp/review-claude-md.XXXXXX)
chmod 700 "$SCRATCH_DIR"

ls -t "$CONVO_DIR"/*.jsonl | sed 1d | head -20 | while IFS= read -r f; do
  jq -r '
    def text: if type == "string" then . else map(select(.type == "text") | .text) | join("\n") end;
    if .type == "user" and (.isMeta | not) then "USER: " + (.message.content | text)
    elif .type == "assistant" then "ASSISTANT: " + (.message.content | text)
    else empty end
  ' "$f" | grep -vE '^(USER|ASSISTANT): $' > "$SCRATCH_DIR/$(basename "$f" .jsonl).txt"
done

ls -lhS "$SCRATCH_DIR"
```

If a file comes out empty, skip it.

## Step 3: Spin up subagents

Resolve the instruction files first. Read `~/.claude/CLAUDE.md` and `./CLAUDE.md`, and note every `@path` import in them. Also include `./.claude/CLAUDE.md`, `./CLAUDE.local.md`, and `./.claude/rules/*` if they exist. The imported files hold the real rules.

Launch parallel subagents (one message, multiple Agent calls). Batch by the size of the extracted `.txt` files:
- Large (>100KB): 1-2 per agent
- Medium (10-100KB): 3-5 per agent
- Small (<10KB): 5-10 per agent

Give each agent this prompt, with the placeholders filled in:

```
Read these instruction files (full paths): [resolved list, including @imports]
Then read these conversations: [list of .txt files]

Find:
1. Instructions that exist but were violated (need reinforcement or rewording)
2. Patterns that should be added to LOCAL CLAUDE.md (project-specific)
3. Patterns that should be added to GLOBAL CLAUDE.md (applies everywhere)
4. Anything in the files that seems outdated or unnecessary

Rules:
- Cite the conversation file and quote the user turn or assistant turn that shows each finding.
- Only report patterns that repeat or clearly cost the user time. Skip one-offs and anything Claude can learn from reading the code.
- Output bullet points only.
```

## Step 4: Aggregate findings

Combine results from all agents into a summary with these sections:

1. **Instructions violated** - existing rules that weren't followed (need stronger wording)
2. **Suggested additions - LOCAL** - project-specific patterns
3. **Suggested additions - GLOBAL** - patterns that apply everywhere
4. **Potentially outdated** - items that may no longer be relevant

Merge duplicates across agents and keep the supporting quotes. Present as tables or bullet points. Delete the scratch directory (`rm -rf "$SCRATCH_DIR"`), then ask the user if they want edits drafted. Do not edit any CLAUDE.md without approval.
