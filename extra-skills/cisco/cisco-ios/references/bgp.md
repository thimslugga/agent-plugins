# BGP diagnostics

Identify the exact peer and local source address, device and peer ASNs, VRF, and address family before collecting evidence. A BGP session can be established while a specific address family is inactive or exchanging no prefixes. Capture both peers when possible and compare like-for-like views.

## Session and transport

These examples use global IPv4 unicast on IOS or IOS XE. Select the documented form for the target release and table. Examples include `show ip bgp ipv6 unicast` for IPv6 routes and `show ip bgp vpnv4 vrf <vrf> summary` for a VPNv4 peer summary. Use the appropriate VRF and address family for neighbor, route, and EVPN inspection.

```text
show ip bgp summary
show ip bgp neighbors <peer>
show ip bgp neighbors <peer> | include BGP state|Last reset|Local host|Foreign host
show ip route <peer>
show tcp brief numeric | include <peer>|\.179( |$)
show logging | include BGP|<peer>
show running-config | section ^router bgp
```

Use the summary for a quick view and the neighbor details for the actual FSM state, update source, timers, negotiated capabilities, and recorded reset or notification reason. Correlate flaps with logs and interface events. Check the active route and return path between the **configured source addresses**, especially loopbacks. Check TCP port 179, ACL and control-plane counters, the peer listener on its intended address, and the eBGP hop or TTL settings where relevant. Use `show tcp brief all` when checking local listeners. Inspect both sides before assigning fault.

If active probes are in scope, use `ping <peer> source <local-source>` and `traceroute <peer> source <local-source>` where supported, or the platform's extended and VRF-aware forms. ICMP success gives reachability evidence. Evaluate TCP and BGP separately.

| Summary state or indication | First checks                                                                                                                                                           |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Idle                        | Check administrative shutdown, neighbor and address-family config, backoff, and logs.                                                                                  |
| Connect                     | TCP connection is in progress. Check forwarding, filters, and the remote listener.                                                                                     |
| Active                      | The local process is retrying TCP. Check both paths, update source, ACLs, authentication, and reachability.                                                            |
| OpenSent                    | TCP came up. Check OPEN parameters, remote ASN, capabilities, and notifications.                                                                                       |
| OpenConfirm                 | The session awaits a keepalive. Check notifications, timers, and transport stability.                                                                                  |
| Numeric `State/PfxRcd`      | The peer is established for that table. For zero or unexpected counts, check address-family activation, max-prefix status, and advertisements and policy at both ends. |

## Route exchange and filtering

For a missing or unexpected prefix, follow it across the sender's BGP table, outbound policy and advertisement, receiver's inbound policy, BGP best path, and forwarding RIB. Confirm the prefix length and address family at each step.

```text
show ip bgp neighbors <peer> advertised-routes
show ip bgp neighbors <peer> routes
show ip bgp neighbors <peer> received-routes
show ip prefix-list <name>
show route-map <name>
show ip bgp <prefix>
show ip route <destination>
show ip bgp regexp _65001_
show ip bgp regexp ^65001$
```

- `advertised-routes` is the local outbound view. Inspect it on the sending peer when diagnosing an inbound gap. `routes` lists routes received and accepted from the named neighbor. `received-routes` is the pre-policy view when supported and available. Availability can depend on inbound soft reconfiguration or stored updates. If unavailable, use the sender's view, effective policy and local counters to narrow the gap.
- Compare effective route-maps, prefix-list sequence and `ge`/`le` bounds, AS-path and community filters, and maximum-prefix settings, including inherited peer-group or template policy. A BGP path may be present without installation because of next-hop resolution, best-path selection, or a more preferred RIB route.
- In Cisco AS-path regex, `_65001_` matches the whole AS token, and `^65001$` matches a path consisting solely of that ASN in **asplain** notation. Match the router's AS display format. Inspect the full prefix detail for ambiguous or wrapped results. A text filter such as `| include Network|Path|<prefix>` can omit continuation lines.

Keep resets, policy edits, authentication or timer changes, update-source changes, additional received-route storage, and changes to ACL or control-plane policy within the reviewed change process. Before any approved reset, capture the last reset reason, logs and prefix state. Use the least disruptive supported option for the specific peer, address family, and direction. For inbound refresh, verify negotiated route-refresh capability or the required stored data first. Compare neighbor and route state afterward.

## Parse classic IPv4 summaries

Prefer a supported TextFSM or Genie template for the exact command and release and retain the raw capture. This fallback expects a single classic IPv4 table, one line per peer, and asplain ASNs. Reject other layouts, including multiple tables, wrapped rows, and asdot values, so they can be handled separately. An unrecognized response is an evidence gap.

```python
from ipaddress import IPv4Address
from typing import NamedTuple


class Peer(NamedTuple):
    neighbor: IPv4Address
    remote_as: int
    uptime: str
    state: str
    prefixes_received: int | None


def parse_ipv4_summary(raw: str) -> list[Peer]:
    """Parse one classic IPv4 summary with asplain ASNs."""
    header = [
        "Neighbor",
        "V",
        "AS",
        "MsgRcvd",
        "MsgSent",
        "TblVer",
        "InQ",
        "OutQ",
        "Up/Down",
        "State/PfxRcd",
    ]
    lines = raw.splitlines()
    headers = [index for index, line in enumerate(lines) if line.split() == header]
    if len(headers) != 1:
        message = "Expected one classic IOS BGP summary header"
        raise ValueError(message)

    peers = []
    for line in lines[headers[0] + 1 :]:
        if not line.strip():
            continue
        fields = line.split(maxsplit=9)
        if len(fields) != 10 or not all(field.isdecimal() for field in fields[1:8]):
            message = "Unexpected BGP summary row format"
            raise ValueError(message)
        state_or_count = fields[9].strip()
        count = int(state_or_count) if state_or_count.isdecimal() else None
        peers.append(
            Peer(
                neighbor=IPv4Address(fields[0]),
                remote_as=int(fields[2]),
                uptime=fields[8],
                state=state_or_count if count is None else "Established",
                prefixes_received=count,
            )
        )
    return peers
```

## Sources

- [Cisco IOS BGP command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_bgp/command/irg-cr-book/bgp-s1.html)
- [Cisco IOS XE basic BGP configuration](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-basic-net-0.html)
