# Interface health

Use this workflow for loss, latency, intermittent reachability, link flaps, CRCs, resets, negotiation problems, or rising `ifInErrors`, `ifOutErrors`, or `ifOutDiscards`.

## Collect comparable samples

Identify both endpoints and any port-channel members. Record timestamps, administrative and protocol state, speed and duplex, input/output rates, queue counters, last counter clear, and recent link transitions. Sample the same counters at a known interval on both ends. Compare increments and traffic load. Treat a decrease as a possible reset, clear, wrap, or interface identity change and establish a fresh baseline. Preserve the baseline before any approved counter clear. IOS CLI and SNMP counters can have different scopes and reset behavior.

```text
show interfaces <interface>
show interfaces <interface> | include duplex|speed
show logging | include <interface>|changed state|line protocol
show interfaces <interface> status
show interfaces <interface> counters errors
```

The last two are switch commands where supported. Inspect platform-specific QoS queue counters and transceiver diagnostics when relevant. Correlate timestamps, interface aliases in logs, and recent changes.

For a connected Linux host, compare the device and driver views where available.

```text
ip -s link show <interface>
ethtool <interface>
ethtool -S <interface>
```

## Interpret the counters

Counter definitions and units vary by hardware and release. A single frame can increment an aggregate and multiple component counters.

| Counter       | What to check                                                                                                                   |
| ------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| CRC/FCS       | Bad received frame checksum. Inspect the arriving signal, cable/fiber/optic, transmitting peer and local receiver, and duplex.  |
| Input errors  | Aggregate receive errors. Inspect CRC, frame, runts, giants, overruns, no-buffer, or ignored subcounters.                       |
| Runts         | Undersized frames. Check duplex, collisions, and faulty NICs or other hardware.                                                 |
| Giants        | Oversized frames per platform limits. Check interface MTU, jumbo frames, encapsulation, and FCS.                                |
| Input drops   | Receive-side discard. Check bursts, buffers, queues, oversubscription, and the CPU or punt path.                                |
| Output drops  | Transmit-side discard. Check egress queues, congestion, shaping or QoS policy, oversubscription, and effective uplink capacity. |
| Output errors | Transmit errors counted by the platform. Review subcounters and keep these separate from egress queue drops.                    |
| Resets        | Interface reset or recovery events. Correlate with flaps, keepalives, hardware or driver events, optics, and power.             |
| Collisions    | Check half-duplex operation or a negotiation mismatch. Late collisions deserve particular attention.                            |

## Follow the symptom

- **CRC, runts, or input errors.** Confirm growth and match the timestamps to logs. Compare local RX with remote TX and the reverse direction. Inspect patch leads, fiber cleanliness, supported optics and optical levels when available, and negotiated settings. If an authorized physical intervention is needed, change one component at a time and remeasure. Keep routing and firewall policy stable during a physical-path test.
- **Drops.** Separate ingress from egress and queue discards from physical errors. Compare rates and queue increments with effective capacity, including policy limits and port-channel member load. A low average rate can hide microbursts. Confirm the cause before changing queues or QoS.
- **Speed or duplex.** Read the configured and negotiated settings on both ends. Prefer autonegotiation where both ends and the medium support it. If a fixed setup is required and supported, use compatible settings on both ends and document the reason. Avoid a fixed/auto mismatch on links that negotiate those settings.
- **Flaps.** Correlate link and line-protocol changes on both sides with errors, err-disable reason, transceiver or power events, and changes on the path. Distinguish administrative shutdown, physical down, and protocol down before deciding what to test.
- **Internet slow, LAN healthy.** Compare WAN and LAN uplink counters and utilization, check gateway CPU if the physical path is clean, and compare wired and wireless measurements before attributing the symptom to the provider.

## Parse full interface blocks

Prefer a supported template and keep the raw capture. When a regex is appropriate, slice each interface from its header to the next header. This sample matches the common English IOS format with ungrouped integer counters. It reports missing fields as `None`, including when a platform omits a counter or uses a different label. Flag an empty result or missing required fields for manual inspection before calculating a delta.

```python
import re
from typing import NamedTuple

HEADER = re.compile(
    r"^(?P<name>\S+) is (?P<status>[^,\n]+), "
    r"line protocol is (?P<protocol>\w+)",
    re.IGNORECASE | re.MULTILINE,
)
LINK = re.compile(
    r"^\s*(Full|Half|Auto)-duplex,[ \t]*([^,\n]+)",
    re.IGNORECASE | re.MULTILINE,
)
COUNTERS = {
    "input_errors": re.compile(r"(?<![\d,])(\d+) input errors\b", re.IGNORECASE),
    "crc_errors": re.compile(r"(?<![\d,])(\d+) CRC\b", re.IGNORECASE),
    "input_drops": re.compile(r"Input queue: \d+/\d+/(\d+)/\d+\b", re.IGNORECASE),
    "output_errors": re.compile(r"(?<![\d,])(\d+) output errors\b", re.IGNORECASE),
    "output_drops": re.compile(r"Total output drops: (\d+)(?![\d,])", re.IGNORECASE),
}


class InterfaceSample(NamedTuple):
    name: str
    status: str
    protocol: str
    duplex: str | None
    speed: str | None
    counters: dict[str, int | None]


def parse_interfaces(raw: str) -> list[InterfaceSample]:
    """Collect known values within each interface's own block."""
    headers = list(HEADER.finditer(raw))
    samples = []
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(raw)
        block = raw[header.end() : end]
        counters = {}
        for name, pattern in COUNTERS.items():
            match = pattern.search(block)
            counters[name] = int(match[1]) if match else None
        link = LINK.search(block)
        samples.append(
            InterfaceSample(
                name=header["name"],
                status=header["status"],
                protocol=header["protocol"],
                duplex=link[1].lower() if link else None,
                speed=link[2].strip() if link else None,
                counters=counters,
            )
        )
    return samples
```

## Sources

- [Catalyst 9300 interface commands](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-9/command_reference/b_179_9300_cr/interface_and_hardware_commands.html)
- [Cisco Catalyst 9000 port flap troubleshooting](https://www.cisco.com/c/en/us/support/docs/switches/catalyst-9500-series-switches/218397-troubleshoot-port-flaps-on-catalyst-9000.html)
