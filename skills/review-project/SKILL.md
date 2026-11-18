---
name: review-project
description: >-
  Review a whole project, fix what is certain, and list the rest for approval. Use when the user asks to review, audit, or clean up a project or repository, or says "review-project". Takes an optional project directory and defaults to the current working directory. Do NOT use to review only a diff or PR.
---

# Review project skill

Target: the project directory the user names. If none is given, use the current working directory.

Read the entire target project and find everything that is broken, inconsistent, inefficient, or no longer needed. Fix what you are sure about. List the rest for the user to review.

## Setup

1. Work in this one project only. Do not edit files outside it.
2. Read its `AGENTS.md`, `CLAUDE.md` and `README.md` first. They override your defaults.
3. Check for `.git`. If the project is not a git repo, nothing can be undone. Back up any file to a temporary directory outside the project before you change or delete it.
4. Do not commit or push. Never write secrets into any file.
5. If the project is a clone of a third-party repo, keep changes small and easy to separate from upstream.

## Review

Read every source, config, doc and script file. Use the project's own linters and tests where configured (`ruff`, `pyrefly`, `pytest`, `shellcheck`, `shfmt`, `rumdl`). Look for:

- **Broken**: errors, failing tests, dead links, wrong paths, bad syntax, missing files or imports.
- **Inconsistent**: naming, style, docs that disagree with code, duplicated config that has drifted.
- **Inefficient**: needless work, repeated code, slow patterns with a clear better option.
- **No longer needed**: unused files, dead code, stale dependencies, obsolete docs.

## Act

- **Fix** only what you are sure about: the problem is clear, the fix is small, and it cannot change intended behavior. Run the checks again after the fixes.
- **Do not fix** anything that needs a judgment call. Deletions of whole files, behavior changes, API changes and anything you cannot verify all go on the list.

## Report

1. **Fixed**: each change with `file:line` and a one-line reason.
2. **For your review**: each item with `file:line`, what is wrong, why you did not fix it, and your recommended action.
3. **Checks run**: which tools you ran and their results. Say plainly if any failed or were skipped.
