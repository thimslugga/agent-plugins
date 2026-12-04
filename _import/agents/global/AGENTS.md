# Standing preferences

- If I state something that sounds like a broad standing rule (a preference
  or convention that would apply beyond the current task), propose the exact
  wording of an instruction update. Name the target file: `~/.claude/CLAUDE.md`
  for rules that apply everywhere, `~/workspace/AGENTS.md` for workspace-wide
  rules, or the project's own `AGENTS.md`/`CLAUDE.md` for project rules.
  Do not edit the file until I approve.
- For fetching web pages, prefer browser39 (the `browser39` MCP tools, or
  the `browser39` CLI if MCP is unavailable) over WebFetch. WebFetch is
  blocked by Anubis bot protection and JS shells on sites such as
  docs.fedoraproject.org, wiki.archlinux.org, and koji.fedoraproject.org.
  Use WebFetch only if browser39 is unavailable or fails. When browser39
  also fails (for example JS-only apps like quay.io), say so rather than
  guessing the content.
- `/tmp` is a RAM-backed tmpfs with a per-user quota. Never put build
  output there (cargo `target` dirs, Go build caches, virtualenvs, cloned
  repos, model caches). Use `$TMPDIR` (disk-backed, `~/.cache/tmp`) and
  never hardcode `/tmp/...` paths; use `mktemp -d` or `$TMPDIR/<name>`.
  Delete scratch build directories when the task that made them is done.
