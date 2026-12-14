---
title: "VLANs"
permalink: vlan/index
---

Connect Linux hosts to a tagged network. The VLAN 3032 case links port configuration, routing decisions and DHCP evidence to one incident.

Begin with [[vlans-and-inter-vlan-routing_en|VLANs and Inter-VLAN Routing]] — separate Layer 2 networks, VLAN versus subnet, and L3 switches whose SVIs act as gateways.

## VLAN 3032 Notes

This case study shows how `node01` reached server 1 in network A by joining VLAN 3032 instead of routing through a blocked firewall. The supporting notes cover switch ports, Linux interface selection, DHCP discovery, netplan configuration and troubleshooting. Each step links to the note that explains it.

中文：从 [[vlan3032-case-report_zh|案例报告]] 开始；每篇笔记顶部都有中文版链接。

Start with the case report: it tells the story, links every step to the note that explains the method, and ends with a map of the notes. The ✅ / ⚠️ marks used in all notes are defined in [[vlan3032-case-report_en#1. Case facts|its section 1]].

### The case

The story of the fix, from the blocked route to a working VLAN interface.

1. [[vlan3032-case-report_en|Case Report: Reaching Network A over VLAN 3032]] — the problem, a timeline of 13 steps, the unexplained DHCP silence, loose ends and 14 lessons; what we saw, what we concluded and what is still unknown.

### Concepts

The background the case relies on, from the Ethernet frame up to DHCP.

1. [[vlan-tagging-and-switch-ports_en|VLAN Tagging and Switch Ports]] — the 802.1Q tag, per-VLAN forwarding, access and trunk ports, MAC learning.
2. [[multi-homed-route-selection_en|Route Selection on a Multi-Homed Host]] — connected routes, longest prefix match, `ip route get`, one default route, `rp_filter`.
3. [[dhcp-exchange-relay-and-scopes_en|DHCP: Exchange, Relay and Scope Selection]] — DORA, renewals, relays and `giaddr`, scopes and reservations, the lease file.

### Doing it

Deciding how to connect two subnets, then configuring the chosen way.

1. [[connecting-two-subnets_en|Connecting Two Subnets]] — testing whether two hosts share Layer 2, every option, routing versus joining the VLAN.
2. [[netplan-vlan-interface_en|Netplan VLAN Interface]] — the `vlans:` block key by key, applying without a reboot, verifying, DHCP versus static.

### Troubleshooting and reference

What to check when the VLAN interface gets no address, and every command on one page.

1. [[vlan-interface-dhcp-troubleshooting_en|Troubleshooting a VLAN Interface That Gets No DHCP Address]] — the bottom-up method: tagged frames, decoding a Discover, server checks, a static test, evidence before rebooting.
2. [[vlan-networking-cheat-sheet_en|VLAN and DHCP Cheat Sheet]] — every command and term on one page, each linked to its explanation.

## Related

Use [[networking/site-networks/dhcp/index|DHCP]] to interpret lease traffic or [[networking/site-networks/firewalls/index|firewall policy]] to check the routed path.
