---
title: "IV-C-06 Multi-Homed Routing"
permalink: vlan/multi_homed_route_selection_en
---

[[multi-homed-route-selection_zh|IV-C-06 中文版]] · [[networking/packet-delivery/index|IV-C Packet delivery]] · [[networking/vlans/index|IV-E VLAN 3032 Notes]]

When a computer is connected to more than one network (here, the main connection `enp1s0f0np0` plus the VLAN connection `vlan3032`), Linux has to decide, for every packet, which connection it goes out of. A computer like this is called **multi-homed**.

This page explains the route Linux adds by itself, the "most specific match wins" rule, how to ask Linux which way it would choose, and why the extra network mustn't bring a second default route.

How the VLAN interface is configured is in [[netplan-vlan-interface_en|IV-E-04 Netplan VLAN Interface]]; how the frame then crosses the switches is in [[vlan-tagging-and-switch-ports_en|IV-E-02 VLAN Tagging and Switch Ports]]. The general rules for any computer (connected and default routes, the most-specific-match rule and policy routing) are in [[routing-tables-and-route-selection_en|IV-C-01 Routing Tables and Route Selection]].

## 1. The connected route appears by itself

When `vlan3032` gets `10.107.32.57/24` (an example), Linux **automatically** adds a route for that subnet, a **connected route**. `use-routes: false` in netplan (see [[netplan-vlan-interface_en#3. The vlans block|IV-E-04 Netplan, section 3]]) only throws away the *extra* routes that DHCP offers (the gateway); this one stays:

```text
$ ip route                                         (example values)
default via 10.107.30.1 dev enp1s0f0np0                  ← main interface's DHCP
10.107.30.0/24 dev enp1s0f0np0 src 10.107.30.20          ← main network, automatic
10.107.32.0/24 dev vlan3032    src 10.107.32.57          ← VLAN network, automatic
```

## 2. Longest prefix match

For every packet, Linux picks the **most specific route that fits** (the *longest prefix match*, explained in [[routing-tables-and-route-selection_en#5. Longest prefix match|IV-C-01 Routing Tables, section 5]]). A destination inside a connected subnet is **on-link**: it's reached directly, without a gateway, and its hardware (MAC) address comes from ARP.

| Destination | Matching routes | Chosen | What happens |
|---|---|---|---|
| `10.107.32.10` (in VLAN 3032) | `/24` and `default` | `10.107.32.0/24` | Out of `vlan3032`, labelled 3032, sender `10.107.32.57`, ARP for the MAC, **no router** |
| `8.8.8.8` | only `default` | `default` | Out of the main connection to the gateway, as before |

```mermaid
flowchart TD
    P["Packet to destination D"] --> Q{"Is D inside<br/>10.107.32.0/24?"}
    Q -- "Yes (/24 beats /0)" --> V["dev vlan3032, no via:<br/>ARP for D, send directly"]
    Q -- "No" --> G["default via gateway,<br/>dev enp1s0f0np0"]
```

## 3. Ask the kernel with ip route get

You can ask Linux which way it would go, without sending anything:

```bash
ip route get 10.107.32.10    # 10.107.32.10 dev vlan3032 src 10.107.32.57          ← direct
ip route get 8.8.8.8         # 8.8.8.8 via 10.107.30.1 dev enp1s0f0np0 src …       ← via gateway
```

`dev vlan3032` with no `via` means: direct, on the local network, no router and so no firewall in between. To test the choice for a particular sender address, add it: `ip route get IP from SRC_IP`.

## 4. From DHCP lease to switch, automatically

The whole chain, with nothing done by hand:

```mermaid
flowchart LR
    A["DHCP gives vlan3032<br/>an IP"] --> B["Kernel adds<br/>network A on-link<br/>on vlan3032"]
    B --> C["Traffic to any<br/>network-A address<br/>uses vlan3032"]
    C --> D["Kernel adds<br/>tag 3032"]
    D --> E["Switches deliver it<br/>inside VLAN 3032"]
```

## 5. Keep exactly one default route

**Why there must be only one default route:** if the VLAN's DHCP also added a default route, Linux would have two candidates for "everything else". Traffic, including replies to SSH logins, could leave through the wrong connection. Then requests go out one way and replies come back another (**asymmetric paths**), packets get dropped by `rp_filter` ([[#6. Reverse-path filtering|IV-C-06 section 6]]) and connections break. The extra network should only be reached through its connected route.

**For an extra network, take the address but not the gateway** (`use-routes: false`). Check with `ip route`: there must be exactly one `default via` line.

## 6. Reverse-path filtering

Reverse-path filtering is a safety check against faked sender addresses. With `net.ipv4.conf.all.rp_filter=1` (strict), Linux silently throws away packets that arrive on a different connection from the one it would use to reply. That's exactly what happens with asymmetric paths on multi-homed computers. `2` (loose) is the usual fix.

## 7. Address the peer inside the shared subnet

Only destinations inside the shared subnet use the direct route. Any other IP address of the other machine (for example its address in another network) only fits the default route, so traffic to it goes through the gateway, and its firewall, again. So hostnames, `/etc/hosts` entries and program settings must point at the other machine's address **in the shared subnet**; the case's version of this is in [[vlan3032-case-report_en#7. Loose ends|IV-E-06 the case report, section 7]].
