# Linux Kernel Oops Analysis

This skill helps an agent analyze x86 Linux kernel crash reports from logs, `dmesg`, bug trackers, screenshots, and panic QR codes. It classifies the crash, extracts registers and call traces, and maps stack frames to source lines with matching debug symbols. The report explains the likely cause and cites the evidence.

The installed files come from the `linux-kernel-oops/` directory of Intel's repository. See the [upstream README](https://github.com/intel/linux-kernel-oops#readme).

## What the agent gets

| Path | Contents |
| --- | --- |
| [`SKILL.md`](SKILL.md) | Entry point, crash types, and guidance for choosing a diagnostic flow. |
| [`references/`](references/) | 21 guides that the agent opens as needed. |
| [`agents/`](agents/) | Six role definitions for fetching, collecting, analyzing, drafting a fix, checking facts, and reviewing a patch. |
| [`scripts/`](scripts/) | Tools to parse logs, resolve stack frames, and decode panic QR data. |
| [`templates/`](templates/) | Templates for the crash report, analysis reply, and patch email. |
| [`assets/`](assets/) | Sample crash reports and logs used by the evals. |
| [`evals/evals.json`](evals/evals.json) | Five eval cases with prompts, input files, and expected results. |

## Reference guides

| Reference | Open it for |
| --- | --- |
| [`flows.md`](references/flows.md) | Triage and workflows for paging faults, warnings, assertions, and panics. |
| [`collection-flow.md`](references/collection-flow.md) | Collecting the evidence for the crash report. |
| [`analysis-flow.md`](references/analysis-flow.md) | Explaining what failed, how it failed, and where the cause lies. |
| [`primitives.md`](references/primitives.md) | Classifying crashes, extracting registers, locating symbols, and saving reports. |
| [`fundamentals.md`](references/fundamentals.md) | Extracting the kernel version, process, modules, taint flags, hardware details, and email message ID. |
| [`backtrace.md`](references/backtrace.md) | Formatting stack frames with their task or interrupt context. |
| [`mapping.md`](references/mapping.md) | Resolving offsets to source lines with `addr2line` or `gdb`. |
| [`reporting.md`](references/reporting.md) | Formatting source excerpts and marking crash and call sites. |
| [`lockdep.md`](references/lockdep.md) | Interpreting the locks-held section of a report. |
| [`bugtracker.md`](references/bugtracker.md) | Retrieving reports from Launchpad, Debian BTS, kernel Bugzilla, or Red Hat Bugzilla. |
| [`image.md`](references/image.md) | Reading a screenshot or decoding a `drm_panic` QR code. |
| [`debian.md`](references/debian.md) | Locating Debian kernel source and debug symbols. |
| [`fetch-debian.md`](references/fetch-debian.md) | Fetching Debian debug packages before analysis. |
| [`fedora.md`](references/fedora.md) | Locating Fedora kernel source and debug symbols. |
| [`fetch-fedora.md`](references/fetch-fedora.md) | Fetching Koji packages and Fedora CKI source before analysis. |
| [`ubuntu.md`](references/ubuntu.md) | Locating Ubuntu kernel source and debug symbols. |
| [`fetch-ubuntu.md`](references/fetch-ubuntu.md) | Fetching Launchpad source and `.ddeb` packages before analysis. |
| [`security.md`](references/security.md) | Checking for a published CVE and assessing the crash's security impact. |
| [`semcode.md`](references/semcode.md) | Using the optional semcode MCP server for kernel source and mailing-list searches. |
| [`decode-email.md`](references/decode-email.md) | Drafting an analysis reply to the original mailing-list thread. |
| [`patch.md`](references/patch.md) | Preparing a patch email for a proposed fix. |

## Use the skill

Give the agent a crash report and ask it to analyze the oops. For example, say “Analyze the kernel oops in `crash.txt` and explain the likely cause.”

For source mapping, provide access to the kernel source and matching debug symbols. If you need a local kernel tree, follow the [upstream setup instructions](https://github.com/intel/linux-kernel-oops#local-preparation).

## Scripts and evals

| Script | Purpose |
| --- | --- |
| [`parse_oops.py`](scripts/parse_oops.py) | Reads a text log and prints extracted fields as JSON. |
| [`backtrace_resolve.py`](scripts/backtrace_resolve.py) | Resolves stack frames from JSON input using `vmlinux`, kernel source, and optional module symbols. |
| [`decode_panic_qr.py`](scripts/decode_panic_qr.py) | Decodes the URL from a `drm_panic` QR code into kernel log text. |

From this skill directory, run the parser on a bundled report.

```bash
python3 scripts/parse_oops.py assets/examples/paging_request.txt
```

The [eval file](evals/evals.json) covers Debian, Fedora, Ubuntu, a test warning, and an LKML crash report. The paths in the eval file are relative to this skill directory.
