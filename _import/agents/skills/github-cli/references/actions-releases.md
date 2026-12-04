# Actions and releases

## Diagnose a failed run

```sh
gh run list -R OWNER/REPO --workflow ci.yml --branch main --limit 10 --json databaseId,headSha,status,conclusion,url
gh run view RUN_ID -R OWNER/REPO --json jobs,url
gh run view RUN_ID -R OWNER/REPO --log-failed
```

Match the run's head SHA to the commit in question. Report the failing job, step, and first relevant error. If a completed run produced an artifact, download it with `gh run download RUN_ID -R OWNER/REPO --name ARTIFACT --dir downloads`.

## Start or retry a workflow

Use `gh workflow list` to identify the workflow. Dispatch requires a workflow configured for `workflow_dispatch`. Pass its declared inputs with `-f key=value`.

```sh
gh workflow run ci.yml -R OWNER/REPO --ref main
gh run rerun RUN_ID -R OWNER/REPO --failed
gh run watch RUN_ID -R OWNER/REPO --exit-status
```

Dispatch and rerun are separate operations. After dispatch, use the returned run identifier when available, or match the event, branch, head SHA, and start time before watching. A successful dispatch means GitHub accepted the request.

## Work with releases

```sh
gh release view v1.0.0 -R OWNER/REPO --json tagName,isDraft,assets,url
gh release download v1.0.0 -R OWNER/REPO --pattern '*.tar.gz' --dir downloads
gh release create v1.0.0 -R OWNER/REPO --verify-tag --draft --notes-file notes.md
```

Choose the command for the requested operation. For creating a release from an existing tag, `--verify-tag` stops if the remote tag is missing. Upload requested assets with `gh release upload`, verify filenames in the draft, and use `gh release edit TAG --draft=false` when publication is requested. Use `gh release verify-asset` for an asset covered by an immutable release.
