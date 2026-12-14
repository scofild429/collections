---
title: "IV.B.04 Route Selection on a Multi-Homed Host"
permalink: vlan/multi_homed_route_selection_en
---

[[multi-homed-route-selection_zh|IV.B.04 中文版]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 Packet delivery]] · [[networking/site-networks/vlans/index|IV.F.00 VLAN 3032 Notes]]

When a host has more than one network, here the main interface `enp1s0f0np0` plus the VLAN interface `vlan3032`, the kernel decides for every packet which interface it leaves through. This note explains the automatic connected route, longest prefix match, how to ask the kernel for its decision, and why the extra network must not bring a second default route. How the VLAN interface is configured is in [[netplan-vlan-interface_en|IV.F.05 Netplan VLAN Interface]]; how the frame then crosses the switches is in [[vlan-tagging-and-switch-ports_en|IV.F.03 VLAN Tagging and Switch Ports]]. The general rules for any host, connected and default routes, longest prefix match and policy routing, are in [[routing-tables-and-route-selection_en|IV.B.03 Routing Tables and Route Selection]].

## 1. The connected route appears by itself

When `vlan3032` gets `10.107.32.57/24` (example), the kernel **automatically** adds a connected route for that subnet. `use-routes: false` in netplan (see [[netplan-vlan-interface_en#3. The vlans block|IV.F.05 Netplan, section 3]]) drops only the *extra* routes DHCP offers (the gateway); this one stays:

```text
$ ip route                                         (example values)
default via 10.107.30.1 dev enp1s0f0np0                  ← main interface's DHCP
10.107.30.0/24 dev enp1s0f0np0 src 10.107.30.20          ← main network, automatic
10.107.32.0/24 dev vlan3032    src 10.107.32.57          ← VLAN network, automatic
```

## 2. Longest prefix match

For every packet, Linux chooses the **most specific matching route** (*longest prefix match*, explained in [[routing-tables-and-route-selection_en#5. Longest prefix match|IV.B.03 Routing Tables, section 5]]). A destination inside a connected subnet is **on-link**: no gateway, its MAC is resolved by ARP.

| Destination | Matching routes | Chosen | What happens |
|---|---|---|---|
| `10.107.32.10` (in VLAN 3032) | `/24` and `default` | `10.107.32.0/24` | Out of `vlan3032`, tagged 3032, source `10.107.32.57`, ARP for the MAC, **no router** |
| `8.8.8.8` | only `default` | `default` | Out of the main interface to the gateway, as before |

```mermaid
flowchart TD
    P["Packet to destination D"] --> Q{"Is D inside<br/>10.107.32.0/24?"}
    Q -- "Yes (/24 beats /0)" --> V["dev vlan3032, no via:<br/>ARP for D, send directly"]
    Q -- "No" --> G["default via gateway,<br/>dev enp1s0f0np0"]
```

## 3. Ask the kernel with ip route get

Ask the kernel without sending anything:

```bash
ip route get 10.107.32.10    # 10.107.32.10 dev vlan3032 src 10.107.32.57          ← direct
ip route get 8.8.8.8         # 8.8.8.8 via 10.107.30.1 dev enp1s0f0np0 src …       ← via gateway
```

`dev vlan3032` without `via` means: direct, on-link, no router, no firewall. To test the decision for a specific source address, add it: `ip route get IP from SRC_IP`.

## 4. From DHCP lease to switch, automatically

The full automatic chain:

```mermaid
flowchart LR
    A["DHCP gives vlan3032<br/>an IP"] --> B["Kernel adds<br/>network A on-link<br/>on vlan3032"]
    B --> C["Traffic to any<br/>network-A address<br/>uses vlan3032"]
    C --> D["Kernel adds<br/>tag 3032"]
    D --> E["Switches deliver it<br/>inside VLAN 3032"]
```

## 5. Keep exactly one default route

**Why one default route matters:** if the VLAN's DHCP also installed a default route, Linux would have two candidates for "everything else". Traffic, including SSH replies, could leave through the wrong interface. That causes asymmetric paths, `rp_filter` drops ([[#6. Reverse-path filtering|IV.B.04 section 6]]) and broken sessions. The extra network should be reached through its connected route only.

**For an extra network, take the address, not the gateway** (`use-routes: false`). Check with `ip route`: there must be exactly one `default via` line.

## 6. Reverse-path filtering

`net.ipv4.conf.all.rp_filter=1` (strict) silently drops packets that arrive on an interface other than the one Linux would use to reply. That's typical of asymmetric paths on multi-homed hosts. `2` (loose) is the usual fix.

## 7. Address the peer inside the shared subnet

Only destinations inside the shared subnet use the direct route. Any other IP of the peer (for example its address in another network) matches only the default route and goes through the gateway, and its firewall, again. So hostnames, `/etc/hosts` entries and application configs must point at the peer's address **in the shared subnet**; the case's version of this is in [[vlan3032-case-report_en#7. Loose ends|IV.F.02 the case report, section 7]].
