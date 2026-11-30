# Migration checklist

```yaml
# plans/requests-to-httpx.yaml (written in the planning phase)
goal: Replace requests with httpx in a Python project, with no behavior change

done:                       # definition of done, written FIRST; must fail before work starts
  - "! grep -rnE '^[[:space:]]*(import requests|from requests)' src tests"
  - "! grep -qE '^[[:space:]]*\"requests([<>=~! \\[]|\")' pyproject.toml"
  - uv run pytest -q
  - uv run ruff check . && uv run mypy src

out_of_scope:
  - Switching any code to async
  - Changing public function signatures
  - Upgrading other dependencies

stop_if:
  - a test that passed on the baseline now fails and the step's gate cannot fix it
  - a module cannot be migrated without going async

steps:
  - id: baseline
    do: git switch -c migrate-httpx
    verify: git rev-parse --abbrev-ref HEAD | grep -qx migrate-httpx && uv run pytest -q
    rollback: git switch - && git branch -D migrate-httpx
  - id: add-httpx
    do: uv add httpx
    verify: uv run python -c "import httpx"
    rollback: uv remove httpx
  - id: migrate-client
    do: >-
      In src/app/client.py replace requests with httpx: requests.Session -> httpx.Client,
      requests.get/post -> client.get/post, pass timeout=10 explicitly, and pass
      follow_redirects=True on every call (httpx does not follow redirects by default).
    verify: "! grep -qE '\\brequests\\b' src/app/client.py && uv run pytest tests/test_client.py -q"
    rollback: git checkout -- src/app/client.py
  # ...one step per module that imports requests
  - id: remove-requests
    do: uv remove requests
    verify: "! grep -qE '^[[:space:]]*\"requests([<>=~! \\[]|\")' pyproject.toml && uv run pytest -q"
    rollback: uv add requests
```

The `migrate-client` directive spells out the one behavior difference that would otherwise need judgment (redirects). A cheap model doesn't have to know httpx's defaults, because the plan already decided.
