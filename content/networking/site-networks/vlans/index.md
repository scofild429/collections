---
title: "IV.F.00 VLANs"
permalink: vlan/index
cssclasses: [reading-index]
---

Connect Linux hosts to a tagged network. In this case `node01` reached server 1 in network A by joining VLAN 3032 when a firewall blocked the routed path. Follow the evidence from the switch ports and Linux route selection to DHCP and Netplan.

- **[[vlans-and-inter-vlan-routing_en|IV.F.01 VLANs and Inter-VLAN Routing]]** — Distinguish a VLAN from a subnet. See how VLANs separate Layer 2 networks and how the SVIs on a Layer 3 switch serve as gateways.
- **[[vlan3032-case-report_en|IV.F.02 Case Report: Reaching Network A over VLAN 3032]]** — Trace the fix in 13 steps, including the unexplained DHCP silence, outstanding questions and 14 lessons. Each step links to the method, with a map at the end. [[vlan3032-case-report_en#1. Case facts|IV.F.02 Section 1]] marks confirmed tests with ✅ and inferences with ⚠️. [[vlan3032-case-report_zh|IV.F.02 案例报告]] · 每篇笔记顶部都有中文版链接。
- **[[vlan-tagging-and-switch-ports_en|IV.F.03 VLAN Tagging and Switch Ports]]** — Read the 802.1Q tag and compare access and trunk ports. Follow MAC learning and forwarding within a VLAN.
- **[[connecting-two-subnets_en|IV.F.04 Connecting Two Subnets]]** — Test whether the hosts share Layer 2. Compare the options for routing or joining the VLAN and check [[networking/site-networks/firewalls/index|IV.G.00 firewall policy]]. Use [[multi-homed-route-selection_en|IV.B.04 Route Selection on a Multi-Homed Host]] to review connected routes, longest prefix match, `ip route get`, the default route and `rp_filter`.
- **[[netplan-vlan-interface_en|IV.F.05 Netplan VLAN Interface]]** — Read the `vlans:` block key by key. Choose DHCP or a static address, apply without rebooting and verify the result. [[dhcp-exchange-relay-and-scopes_en|IV.E.02 DHCP: Exchange, Relay and Scope Selection]] covers DORA, renewals, relays, `giaddr`, scopes, reservations and the lease file.
- **[[vlan-interface-dhcp-troubleshooting_en|IV.F.06 Troubleshooting a VLAN Interface That Gets No DHCP Address]]** — Examine tagged frames, decode a Discover, check the server and try a static address. Save the evidence before rebooting. Use [[networking/site-networks/dhcp/index|IV.E.00 DHCP]] to interpret lease traffic.
- **[[vlan-networking-cheat-sheet_en|IV.F.07 VLAN and DHCP Cheat Sheet]]** — Look up every command and term on one page and follow its link for an explanation.
