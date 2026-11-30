---
name: cisco-ios
description: Configure, review, automate, and troubleshoot Cisco IOS and IOS XE routers and switches. Use for IOS CLI and ACLs, change-window preflight and verification, Netmiko SSH collection and guarded changes, BGP neighbor and route-policy diagnostics, and interface errors, drops, flaps, or speed and duplex issues.
---

# Cisco IOS

## Choose the relevant reference

- Review or generate a candidate configuration, validate ACLs and references, or check management access. See [configuration validation](references/config-validation.md).
- Collect device state with Python, parse CLI output, or automate a reviewed change. See [Netmiko SSH automation](references/netmiko.md).
- Investigate CRCs, errors, drops, flaps, or link negotiation on IOS or a connected Linux host. See [interface health](references/interfaces.md).
- Investigate a BGP session, missing or unexpected routes, prefix policy, or AS paths. See [BGP diagnostics](references/bgp.md).

## Work from evidence

1. Identify the exact device, model and software release, interface or neighbor, and VRF or address family when relevant. Confirm syntax against that platform and release. IOS, IOS XE, IOS XR, and NX-OS have different command sets.
2. Start with read-only collection. Capture the time, device, command, and comparable baseline for the affected path. Prefer targeted sections. Keep raw evidence in an access-controlled location and redact secrets, customer data, and sensitive topology before sharing.
3. For a planned change, review the exact device-specific diff and resulting configuration, including command mode, references, and dependencies. Confirm authorized scope, maintenance window, rollback trigger and commands, and a working console or out-of-band path for changes that can interrupt management.
4. Apply the smallest reviewed delta. If a command fails or the connection drops during a write, assume earlier commands may have taken effect. Re-establish the actual state before deciding whether to continue or roll back. Use counters, logs, and routing state to investigate filtering or authentication while keeping existing protections in place.
5. Repeat the baseline checks and verify behavior from the intended source. For management changes, test a fresh authorized session while retaining console or out-of-band access. For ACLs, test intended permits and denies and compare matching rule counters. For routing, compare neighbor state and route installation. Save only when the checks pass and persistence is authorized. Verify the relevant startup configuration after saving.

## IOS command modes and persistence

Use prompts to identify user EXEC (`>`), privileged EXEC (`#`), global configuration (`(config)#`), and submodes such as `(config-if)#`, `(config-router)#`, and `(config-line)#`. These prompts are illustrative.

```text
Router> enable
Router# show running-config
Router# configure terminal
Router(config)# interface GigabitEthernet0/1
Router(config-if)# description UPLINK-TO-CORE
Router(config-if)# exit
Router(config)# end
Router# show running-config interface GigabitEthernet0/1
```

`running-config` is active and changes as commands are accepted. `startup-config` is the saved configuration normally loaded on reload. After validation, `copy running-config startup-config` saves the entire running configuration, so check for unrelated pending changes first. Use a platform-supported rollback procedure and an appropriate baseline. Copying a saved configuration into running-config merges it and can leave unwanted commands in place.

## Read-only command selection

Use the subset relevant to the device and symptom. Some commands require privileged EXEC or platform-specific syntax.

```text
show version
show inventory
show processes cpu sorted
show memory statistics
show logging
show running-config | section ^line vty
show running-config | section ^interface
show running-config | section ^router bgp
show running-config interface <interface>
show archive config differences
show ip interface brief
show interfaces <interface>
show interfaces status
show vlan brief
show mac address-table
show spanning-tree
show ip route <destination>
show ip protocols
show ip access-lists <name>
show route-map <name>
show ip prefix-list <name>
```

