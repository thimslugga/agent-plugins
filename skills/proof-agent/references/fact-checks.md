# Public-source fact checks

The coordinating session can collect fact checks before sending the packet to a fresh reviewer. Run these commands from the target repository. The first command uses `uv` to provide PyYAML and packaging to the optional checker. You can run it with Python directly if both packages are already installed.

```bash
: "${skill_dir:?Set the skill directory}" "${review_dir:?Set the private review directory}"
uv run --script "${skill_dir}/scripts/fact_check.py" --request "${review_dir}/request.md" >"${review_dir}/facts.json"
python3 "${skill_dir}/scripts/proof.py" --request "${review_dir}/request.md" --facts "${review_dir}/facts.json" >"${review_dir}/packet.md"
```

Pass the same `--base`, `--head`, and `--path` options to each command. After the independent reviewer returns `verdict.json`, validate it against the same facts file.

```bash
: "${skill_dir:?Set the skill directory}" "${review_dir:?Set the private review directory}"
python3 "${skill_dir}/scripts/proof.py" --request "${review_dir}/request.md" --facts "${review_dir}/facts.json" --report "${review_dir}/verdict.json"
```

A scoped edit or request change requires fresh facts and a new reviewer. Verdict validation reads the saved results offline. The JSON records the declarations, source locations, queried URLs, and lookup time.

The checker sends selected names and references to the public npm, PyPI, and GitHub APIs. Scope the lookup to public dependencies. It checks declarations that are new relative to the baseline for the selected commit or the working tree and index.

- npm dependency maps in `package.json` with literal exact versions.
- Python `requirements*.txt` with exact `==` pins. A file declaring its own package sources is marked unverified.
- Literal remote `uses:` refs in `.github/workflows/` YAML files. The checker resolves the tag, branch, or commit and looks for the action metadata or reusable workflow at that commit.

A confirmed missing version, ref, or file contributes a failure to the verdict. A private or inaccessible source, a rate limit, or an unavailable API leaves the check unverified. Treat unresolved facts as `PARTIAL` when they are required by the request. A positive check confirms existence at lookup time. Compatibility and behavior still need their own evidence.
