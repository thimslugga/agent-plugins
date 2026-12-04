# Writing script instructions

Use a direct command when an available tool already performs the operation with a few flags. Bundle a tested helper in `scripts/` when the workflow involves repeated parsing, tricky quoting, or an ordered sequence of checks.

When a workflow mixes data collection and judgment, give the helper a testable output. For example, a diagnostic helper can fetch the relevant configuration and return the source path, observed value, and any retrieval error. The agent can then weigh that evidence against the incident timeline. Test missing data as well as successful retrieval so the agent can distinguish a missing observation from evidence against a cause. [Red Hat’s comparison of three collection methods](https://github.com/redhat-et/rhdp-rca-plugin/tree/main/experiments/combine_rca_context)

## Make the invocation reproducible

Show one complete command and state its working directory. Resolve bundled scripts from the skill root and identify user inputs and output locations separately. For example, from the skill root:

```sh
uv run --script scripts/quick_validate.py /path/to/skill-directory
```

Use the project's existing dependency environment when available. For a standalone script, declare third-party dependencies alongside the code where the runtime supports it. Python scripts can use PEP 723 inline metadata with a compatible runner such as `uv run`. If a command downloads a tool, name the runner, mention first-run network access, and specify a tested version when reproducibility matters.

## Design the interface

- Accept inputs through arguments, environment variables, or documented stdin. Provide concise `--help` that works without credentials or optional runtime dependencies. Missing required arguments should produce a usage error without waiting for a prompt.
- Send results to stdout and diagnostics to stderr. Use JSON or a delimited format when another tool consumes records. For large results, offer an output file or pagination so the caller can retrieve the full result.
- On failure, return a nonzero exit status and identify the input or prerequisite the caller can correct. Name credential sources and keep secret values out of examples and logs.
- For operations that change state, specify what happens on a retry. If a retry could duplicate work or overwrite user edits, detect that condition. Offer a preview when the caller needs to inspect proposed changes.
- Exercise the documented command and an invalid invocation with stdin closed. For a state-changing helper, also check the outcome of running the same command twice.

See the upstream guide for examples across runtimes. [Using scripts in skills](https://agentskills.io/skill-creation/using-scripts.md)
