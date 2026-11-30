# Configuration validation

Review the **exact commands** to be sent for operational risk and the **resulting full configuration** for state, scope, and references. For a generated delta, use the current device config as a baseline and account for deletions, defaults, and command hierarchy. Confirm syntax on the target release or a matching lab image when practical. Lightweight checks surface findings for review.

## Preflight order

1. **Destructive and high-impact commands.** Flag `reload`, `write erase`, `erase startup-config` or storage targets such as `nvram:` and `flash:`, `format`, removal of BGP/OSPF/EIGRP processes, and `no interface`. Review configuration replacements, shutdowns, `aaa new-model` and its removal, and `crypto key generate` or `crypto key zeroize` for impact and recovery. Report the line, mode, and reason. Match the command at the start of a parsed CLI line so that comments, descriptions, and banner bodies do not trigger command checks. Review abbreviations, negated forms, and commands issued via `do` in their proper modes.
2. **Credentials and management access.** Review AAA method lists, their VTY/console bindings, server reachability and fallback, and the source interface or VRF for management services as applicable. Review every VTY range separately for effective SSH-only access, inbound `access-class` restrictions, and a finite `exec-timeout`. Treat `exec-timeout 0 0` as disabled. Verify that the intended jump host or management subnet is permitted and that console or out-of-band recovery works. Report plaintext or reversibly encoded credentials, default SNMP communities, enabled SNMP community access, SSHv1 or compatibility modes that allow it, legacy `enable password`, and local accounts using `username … password`, including forms with intervening options such as `privilege`. Prefer supported secrets, SSHv2, and SNMPv3 authPriv where required. Redact values in findings and diffs.
3. **Duplicate addresses and overlaps.** Resolve static primary and secondary addresses in the candidate, preserving the interface and VRF. Compare distinct assignments on the same device in the same VRF and address family. Review same-subnet endpoints on a shared segment or intentional designs according to topology. Keep IPv4 and IPv6 separate. Exclude DHCP, unnumbered, and other dynamic or inherited values from static extraction and report coverage gaps. Treat malformed static addresses or masks as findings with line context.
4. **References.** Resolve interface and VTY ACLs, routes to interfaces, BGP route-maps and filter lists, and prefix-list or ACL matches inside route-maps. Check name or number, address family, direction, and scope against effective definitions, including objects already on the device. Review rule order and the consequences of a missing, deleted, or empty policy on the target release.
5. **Operational hygiene.** Check NTP servers, timestamps for logs, remote logging destinations, approved login or MOTD banners, and where applicable SNMPv3 authPriv configuration. A local logging buffer is separate from a remote destination. A `v3 priv` group alone leaves user and authentication/privacy settings to verify. Inspect effective behavior and policy requirements before reporting gaps.

For Netmiko, NAPALM, Ansible, or a vendor API, make this a pre-push gate. Hold on an unreviewed destructive action, credential exposure, or unresolved blocking parse or management finding. Report unrelated hygiene gaps without adding them to the change. For high-impact changes, share the reviewed diff, expected impact, verification plan, and rollback with the responsible network reviewer under the existing change process.

## Static IPv4 overlap check

Feed this lightweight check from parsed interface sections of the resulting IOS configuration, one record per active static assignment. Preserve source line numbers and resolve the final VRF and active commands per interface before comparing. `IPv4Interface` accepts dotted host masks too, so validate that a supplied dotted mask is a contiguous subnet mask before passing it in. Compare IPv6 only with IPv6 and account for link-local scope in a separate check.

```python
from collections.abc import Iterator
from ipaddress import IPv4Interface
from itertools import combinations


def ipv4_conflicts(
    assignments: list[tuple[str, str, IPv4Interface]],
) -> Iterator[tuple[str, str, str, str, str, str]]:
    """Yield reason, VRF, and the two interfaces and addresses."""
    for (left_vrf, left_name, left), (right_vrf, right_name, right) in combinations(
        assignments, 2
    ):
        if left_vrf != right_vrf:
            continue
        if left.ip == right.ip:
            reason = "duplicate address"
        elif left.network.overlaps(right.network):
            reason = "overlapping subnets"
        else:
            continue
        yield reason, left_vrf, left_name, str(left), right_name, str(right)
```

## ACLs and wildcard masks

In an IPv4 wildcard mask, a zero bit must match and a one bit is ignored. Invert a contiguous subnet mask to get the wildcard for that subnet. Review noncontiguous wildcard masks explicitly. IOS ACLs and some routing commands take wildcard masks. Commands such as IPv4 BGP `network … mask …` and interface `ip address` take subnet masks.

| Prefix | Subnet mask     | Wildcard mask |
| ------ | --------------- | ------------- |
| /32    | 255.255.255.255 | 0.0.0.0       |
| /30    | 255.255.255.252 | 0.0.0.3       |
| /24    | 255.255.255.0   | 0.0.0.255     |
| /16    | 255.255.0.0     | 0.0.255.255   |

```text
ip access-list extended WEB-IN
 10 permit tcp 192.0.2.0 0.0.0.255 any eq 443
 999 deny ip any any log
```

This example permits TCP destination port 443 from `192.0.2.0/24`. IPv4 ACL entries are evaluated in sequence and the list ends in an implicit deny. An explicit logged deny makes misses observable. Confirm the platform's logging volume and performance impact. Review `ip access-group` attachment and direction from the device's perspective, required management, routing, DNS, NTP, monitoring, application and return traffic, and a rollback with console or out-of-band access. Test from an approved source and compare `show ip access-lists <name>` counters for the intended entries.

## Interface configuration review

For switched ports, give the link a clear description and check access or trunk mode, allowed VLANs, and the intended native VLAN on both ends. A command replacing the trunk allowed list can remove existing VLANs. For routed ports, check addresses, masks, VRF, peer reachability, MTU, and the routing process. Treat `no shutdown` as a deliberate change to administrative state and confirm the peer and topology first.

```text
interface GigabitEthernet0/1
 description UPLINK-TO-CORE
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30
 switchport trunk native vlan 999
 no shutdown
```

Capture `show running-config interface <interface>`, `show interfaces <interface>`, and relevant logs before and after. For a trunk, verify actual VLAN forwarding and spanning-tree state as applicable. For a routed link, check neighbor state and `show ip route <destination>` in the correct VRF.

## Sources

- [Cisco IOS XE configuration replacement and rollback](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/syst-mgmt/b-system-management/m_cm-config-rollback-0.html)
