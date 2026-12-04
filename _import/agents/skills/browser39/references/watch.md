# Watch mode: persistent agent IPC

Use watch when an agent needs one browser session across repeated operations
without an MCP client. Browser39 runs as a subprocess; the agent appends JSONL
commands and reads matching JSONL results. Cookies, localStorage, and navigation
state remain available within that process.

## Start, append, and stop

Run these commands in one shell. The temporary directory belongs to this run;
the example queues a heartbeat and shutdown without fetching external pages.

```bash
run_dir="$(mktemp -d "${TMPDIR:-/tmp}/browser39-watch.XXXXXXXX")"
printf '%s\n' '[session]' 'persistence = "memory"' \
  > "${run_dir}/config.toml"
: > "${run_dir}/commands.jsonl"
: > "${run_dir}/results.jsonl"
browser39 --config "${run_dir}/config.toml" --no-persist \
  watch "${run_dir}/commands.jsonl" \
  --output "${run_dir}/results.jsonl" \
  > "${run_dir}/stdout.log" 2> "${run_dir}/stderr.log" &
watch_pid=$!
printf '%s\n' '{"id":"ready","action":"info","v":1,"seq":1}' \
  >> "${run_dir}/commands.jsonl"
printf '%s\n' '{"id":"stop","action":"quit","v":1,"seq":2}' \
  >> "${run_dir}/commands.jsonl"
wait "${watch_pid}"
cat "${run_dir}/results.jsonl"
```

Keep the files while diagnosing a failure; inspect `stderr.log` when startup or
processing fails. After the process exits and results are consumed, remove only
this run's files. Automated clients need a bounded result wait and exit check.

For a running agent, send `info` and wait for its successful matching response
before accepting work. There is no JSONL initialization handshake. A fixed sleep
does not establish readiness. Keep one process alive across related tool calls.

By default, watch uses configured disk persistence. `--no-persist` forces memory
state. Select configuration with `--config PATH` or `BROWSER39_CONFIG`; see
[Configuration](configuration.md) for credentials, session files, and redaction.
JSONL redaction is off upstream; the bundled configuration template enables it.

## File behavior

The input file must exist before watch starts. The watcher processes existing
complete lines, then observes its parent directory and reads appended bytes.
Partial lines wait for their terminating newline. A complete JSON object without
that newline is not yet a command.

Use fresh, distinct input/output files for each new process. Existing input is
replayed on restart, and output is appended. Do not truncate or replace files
that an active watcher uses. Serialize writers so their JSON lines do not mix.

Output rotates near 10 MiB to numbered files such as `results.1.jsonl` and
`results.2.jsonl`. Retain unread results across rotation. Read incrementally and
accept only complete newline-terminated records; reading only the final two
lines can lose a response when several commands complete.

## Command and result envelopes

Every command has a string `id`, `v: 1`, an integer `seq`, and an `action`.
Use one increasing sequence counter for the process, including after errors.
Match both `id` and `seq` when reading results.

```jsonl
{"id":"page","action":"fetch","v":1,"seq":1,"url":"https://example.com"}
{"id":"section","action":"fetch","v":1,"seq":2,"url":"https://example.com","options":{"selector":"main","max_tokens":2000,"strip_nav":true,"show_selectors_first":false}}
{"id":"heading","action":"dom_query","v":1,"seq":3,"selector":"h1","attr":"textContent"}
{"id":"done","action":"quit","v":1,"seq":4}
```

These lines illustrate a fresh sequence; do not append them after the startup
example's `quit`. In an existing process, allocate larger sequence numbers.
Use selectors discovered on the page rather than assuming every site has `main`.
MCP options are top-level fields; JSONL fetch options belong inside `options`.

Successful results flatten action data alongside the envelope:

```json
{"id":"ready","seq":1,"ok":true,"alive":true,"current_url":null}
```

Failures include an error code, message, and retry hint:

```json
{"id":"heading","seq":3,"ok":false,"code":"NO_PAGE","error":"no page loaded","retryable":false}
```

Check `ok` before consuming action data. JSON serialization must escape user
input; do not build command JSON by interpolating a URL or query into a string.

## Actions and run configuration

| Actions | Purpose |
| --- | --- |
| `fetch` | Fetch by `url`, or follow a current-page link by `index`/`text`; supports method, headers, body, auth profile, and options |
| `links`, `dom_query` | Inspect current-page links or use a CSS selector/supplied DOM script |
| `fill`, `submit` | Fill fields and submit a selected form |
| `cookies`, `set_cookie`, `delete_cookie` | Read and change session cookies |
| `storage_get`, `storage_set`, `storage_delete`, `storage_list`, `storage_clear` | Read and change localStorage |
| `history`, `back`, `forward` | Inspect or navigate session history |
| `info` | Session state and readiness heartbeat |
| `config` | Change run-level pacing |
| `quit` | Finish processing and exit |

There is no JSONL `search` action. Fetch a search engine's URL with an encoded
query and `show_selectors_first: false`, or use CLI/MCP search. The bundled
wrappers hard-code DuckDuckGo; see [Integrations](integrations.md).

An optional first `config` command can use `seq: 0`:

```jsonl
{"id":"pace","action":"config","v":1,"seq":0,"step_delay":[0.5,2.0]}
```

`step_delay` is nonnegative seconds, either a number or `[min, max]` with
`min <= max`. This controls pacing for the run; it does not edit TOML. If sent
after other commands, its sequence must exceed the previous command's sequence.

For detailed action fields, use the upstream protocol specification linked below.
For selectors and DOM behavior, read [Browsing](browsing.md).

## Errors, retries, and shutdown

Reject out-of-order responses and do not reuse sequence numbers. The server
enforces increasing `seq` even after failed actions; it does not deduplicate `id`.
Use a new, greater sequence for a justified retry.

Inspect `retryable` and the operation before retrying. Fix malformed commands,
missing pages, selectors, and auth profiles first. A timeout does not prove that
a form submission or another remote write failed; examine application state
before repeating it. Startup failures and result-write errors can stop the process.

Send `quit`, wait for its matching result, and wait for process exit. If a bounded
shutdown wait expires, preserve diagnostics and terminate only the owned child.
Do not restart with old command files to recover a timed-out remote write.

## Watch versus batch and MCP

| Mode | Lifetime | State |
| --- | --- | --- |
| Watch | Existing input, then appended commands until `quit` or termination | Configured persistence; default disk |
| Batch | Existing file until EOF or `quit` | In-memory store |
| MCP stdio | Client-managed process and MCP messages | Configured persistence; default disk |
| MCP HTTP | Network listener and MCP sessions | Separate in-memory store per session |

Batch accepts the same action envelopes:

```bash
browser39 batch commands.jsonl --output results.jsonl
```

The full language wrappers are [bundled locally](integrations.md). For direct
Rust embedding without file IPC, read [Rust library](rust-library.md).

## Sources and documentation conflicts

Checked against commit `a0182503031a1bee83c99af8ff531cdabc670bb5` and CLI 2.0.0.
The protocol prose claims startup truncation and harmless duplicates. Source
instead replays input, appends output, and provides no operation deduplication.
Follow the source behavior and inspect the installed release when versions differ.

- [README: agent integration/watch mode](https://github.com/alejandroqh/browser39/tree/main#cli-agent-integration-watch-mode)
- [Watch feature guide](https://github.com/alejandroqh/browser39/blob/main/docs/watch.skill.md)
- [JSONL protocol and action fields](https://github.com/alejandroqh/browser39/blob/main/docs/jsonl-protocol.md)
- [Watch file reader](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/cli/watch.rs)
- [Dispatch and result writer](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/cli/dispatch.rs)
- [Action schemas](https://github.com/alejandroqh/browser39/blob/a0182503031a1bee83c99af8ff531cdabc670bb5/src/cli/protocol.rs)
