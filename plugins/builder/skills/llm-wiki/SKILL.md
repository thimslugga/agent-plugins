---
name: llm-wiki
description: >-
  Build and maintain a persistent, LLM-written Markdown wiki (personal knowledge base) from raw sources: ingest a source into summary, entity and concept pages, answer questions from the wiki and file good answers back, and lint it for contradictions, stale claims and orphan pages.
  Use when the user wants to start a knowledge base or second brain, ingest an article, paper or transcript into one, query or health-check an existing wiki, or structure one with the Open Knowledge Format (OKF).
  Do not use for one-off RAG over documents the user does not want kept.
---

# LLM Wiki

The LLM writes and maintains a wiki of interlinked Markdown files that sits between the user and their raw sources. Knowledge is compiled once at ingest and kept current, not re-derived from raw documents on every question. The user curates sources and asks questions; the agent does the summarizing, cross-referencing, filing and bookkeeping.

Read `references/llm-wiki.md` for the full pattern and its rationale. Read `references/SPEC.md` when the user wants a portable, tool-neutral format: it specifies the Open Knowledge Format (OKF) v0.3 for bundles, concept frontmatter, provenance, trust, lifecycle, links, `index.md` and `log.md`.

## Layout

Agree on this with the user before the first ingest, then record it in the wiki's schema file.

| Layer | Owner | Rule |
|---|---|---|
| Raw sources (for example `raw/`) | User | Immutable. Read them, never edit them. |
| Wiki pages | Agent | Summaries, entity, concept, comparison and synthesis pages. |
| Schema (`AGENTS.md` or `CLAUDE.md` in the wiki) | Both | Page types, naming, frontmatter, link style and the workflows below. Update it when a convention changes. |
| `index.md` | Agent | Catalog of every page: link, one-line summary, grouped by category. |
| `log.md` | Agent | Append-only. One entry per operation, headed `## [YYYY-MM-DD] <ingest\|query\|lint> \| <title>`. |

## Workflows

### Ingest

1. Read the source in full. For clipped articles, read the text first, then view local images if they matter.
2. Tell the user the key takeaways and ask what to emphasize, unless they asked for batch ingest.
3. Write a summary page for the source with a link back to the raw file.
4. Update or create every entity and concept page the source touches. Where the source contradicts an existing claim, record both and the sources behind each; do not overwrite silently.
5. Update `index.md` and append to `log.md`.

### Query

1. Read `index.md` first, then the relevant pages. Go to raw sources only to check a claim.
2. Answer with citations to wiki pages and sources.
3. Offer to file a useful answer (a comparison, an analysis, a new connection) back into the wiki as a page, then update the index and log.

### Lint

Check for contradictions between pages, claims a newer source supersedes, orphan pages with no inbound links, concepts mentioned without their own page, and missing cross-references. Report the findings, fix what the user approves, suggest sources or questions that would fill the gaps, and log the pass.

## Rules

- Never modify raw sources.
- Every claim on a wiki page traces to a source page or raw file.
- Keep links relative so the wiki works in Obsidian, on GitHub, and with plain tools.
- The wiki is a git repository: make small, reviewable changes, one ingest at a time.
- At moderate scale (about 100 sources) `index.md` is enough. Suggest a local search tool such as qmd only when the index stops being enough.
