# Netmiko SSH automation

Use Python and Netmiko for authorized IOS or IOS XE collection, audits, and reviewed changes. Use the `cisco_ios` SSH driver for these examples. Verify the driver for each platform in a mixed inventory. Keep target devices explicit and reviewed. Use one SSH session per worker and keep concurrency low enough for the devices and AAA service. Start with one device, then increase within known limits.

## Read-only collection

Use per-device context managers and timeouts for TCP connection, banner, authentication, and command reads. Verify SSH host keys from an independently trusted inventory or known-hosts file. Load credentials from a vault, environment, or an interactive `getpass()` prompt before starting workers. For unattended work, fail early if required secrets are unavailable. Use least-privilege accounts. Call `enable()` only when the requested commands need privileged EXEC and the account is authorized. Keep real inventory and any session transcripts in access-controlled storage and redact sensitive artifacts before sharing.

This example collects one fixed command. Populate `hosts` from the reviewed inventory and pass that list to `collect_versions`. Results arrive in completion order. Store output with the command, device, and capture time. Treat an empty response or recognized CLI rejection as failed evidence and adapt the error pattern to the target release.

```python
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import NamedTuple, cast

from netmiko import ConnectHandler
from netmiko.exceptions import (
    NetmikoAuthenticationException,
    NetmikoTimeoutException,
    ReadTimeout,
)
from paramiko import SSHException

IOS_CLI_ERROR = (
    r"(?im)^[ \t]*(?:%[ \t]*(?:invalid input|incomplete command|ambiguous command|"
    r"authorization failed)|(?:%[ \t]*)?command authorization failed)"
)


class Result(NamedTuple):
    host: str
    output: str | None
    error: str | None


def collect_version(host: str, username: str, password: str) -> Result:
    """Collect show version from one authorized device."""
    try:
        with ConnectHandler(
            device_type="cisco_ios",
            host=host,
            username=username,
            password=password,
            ssh_strict=True,
            system_host_keys=True,
            conn_timeout=10,
            banner_timeout=15,
            auth_timeout=20,
        ) as connection:
            raw = cast(str, connection.send_command("show version", read_timeout=30))
    except (
        NetmikoAuthenticationException,
        NetmikoTimeoutException,
        ReadTimeout,
        SSHException,
        OSError,
        EOFError,
    ) as error:
        return Result(host, None, type(error).__name__)
    if not raw.strip() or re.search(IOS_CLI_ERROR, raw):
        return Result(host, raw, "Unusable CLI response")
    return Result(host, raw, None)


def collect_versions(
    hosts: list[str], username: str, password: str, *, max_workers: int = 4
) -> list[Result]:
    """Collect by inventory with a bounded pool and per-device results."""
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        tasks = [
            pool.submit(collect_version, host, username, password) for host in hosts
        ]
        return [task.result() for task in as_completed(tasks)]
```

Inspect authentication, TCP/SSH connection, and command-read failures separately. Correct authentication and host-key problems before retrying. Bound any retries for transient read-only failures. Session logs and exception messages can contain sensitive CLI output. The example returns exception types so routine summaries can omit those messages.

## Structured parsing

For a quick read, `send_command(..., use_textfsm=True, raise_parsing_error=False)` can return parsed rows or a raw string. For checks that drive decisions, capture raw output once, validate the CLI response, then parse that same capture. Keep the raw output, parser status, and parsed result together. A raw string indicates fallback and requires review. Inspect empty or unexpected results and validate the required fields before interpreting them. TTP and Genie are alternatives when their dependencies, templates or platform parsers are available.

```python
from netmiko.utilities import structured_data_converter


def parse_interface_brief(raw: str) -> object:
    """Parse the captured IOS output, preserving raw fallback."""
    return structured_data_converter(
        raw_data=raw,
        command="show ip interface brief",
        platform="cisco_ios",
        use_textfsm=True,
        raise_parsing_error=False,
    )
```

## Guarded configuration changes

1. Run [configuration validation](config-validation.md) on the candidate, produce a device-specific diff, and default to a dry run. Show the sanitized candidate and targets without sending config commands.
2. Require an explicit apply flag as well as authorization for the reviewed scope and window. Recheck the baseline immediately before pushing and stop for drift. Check enable mode only as needed. Use one device first and review the result before expanding.
3. Pass `error_pattern` and an appropriate `read_timeout` to `send_config_set()`. Match the target platform's rejection messages. A command can fail after earlier commands have succeeded. On a timeout, disconnect, or `ConfigInvalidException`, stop the rollout, inspect running state through an available management path, and use the approved recovery plan. Avoid automatically replaying the change.
4. Capture before/after evidence and verify the intended behavior. Keep `save_config()` as a separate operator action after verification and approval, including a check for unrelated pending changes.

This example takes an already authorized session in privileged EXEC. Pass the target's CLI error pattern, such as `IOS_CLI_ERROR` from the collection example. Bind the validated baseline to the same device and command, wire `apply` to the explicit operator flag, and surface the candidate from the dry run. Verify the returned post-change configuration and behavior before saving.

```python
import re
from typing import cast

from netmiko.base_connection import BaseConnection


def update_uplink_description(
    connection: BaseConnection,
    *,
    expected_before: str,
    error_pattern: str,
    apply: bool = False,
) -> str:
    """Preview the fixed delta or apply it after verifying its baseline."""
    commands = [
        "interface GigabitEthernet0/1",
        "description CHANGE-1234 UPLINK-TO-CORE",
    ]
    if not apply:
        return "\n".join(commands)

    show = "show running-config interface GigabitEthernet0/1"
    before = cast(str, connection.send_command(show, read_timeout=30))
    if not before.strip() or re.search(error_pattern, before):
        message = "Unable to verify the interface baseline"
        raise RuntimeError(message)
    if before != expected_before:
        message = "Interface configuration changed since review"
        raise RuntimeError(message)
    connection.send_config_set(
        commands,
        read_timeout=30,
        error_pattern=error_pattern,
    )
    after = cast(str, connection.send_command(show, read_timeout=30))
    if not after.strip() or re.search(error_pattern, after):
        message = "Configuration sent but post-change evidence is unavailable"
        raise RuntimeError(message)
    return after
```

## Sources

- [Netmiko connection and command API](https://ktbyers.github.io/netmiko/docs/netmiko/base_connection.html)
- [Netmiko structured parsing API](https://ktbyers.github.io/netmiko/docs/netmiko/utilities.html)
