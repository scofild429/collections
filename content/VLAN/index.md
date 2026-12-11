---
title: "VLAN 3032 Notes"
---

# VLAN 3032 Notes

How `node01` reached server 1 in network A by joining VLAN 3032 instead of routing through a blocked firewall, and everything learned along the way: how VLANs and switch ports work, how a Linux host picks the interface, how DHCP finds its server, how to configure a VLAN interface with netplan, and how to troubleshoot one that gets no address. Each topic is explained in exactly one note, and other notes link to the section that holds the detail. Every note below links to its Chinese version at the top.

中文：从 [[VLAN3032_Case_Report_ZH|案例报告]] 开始；每篇笔记顶部都有中文版链接。

Start with the case report: it tells the story, links every step to the note that explains the method, and ends with a map of the notes. The ✅ / ⚠️ marks used in all notes are defined in [[VLAN3032_Case_Report_EN#1. Case facts|its section 1]].

## The case

The story of the fix, from the blocked route to a working VLAN interface.

1. [[VLAN3032_Case_Report_EN|Case Report: Reaching Network A over VLAN 3032]]: the problem, a timeline of 13 steps, the unexplained DHCP silence, loose ends and 14 lessons; what we saw, what we concluded and what is still unknown.

## Concepts

The background the case relies on, from the Ethernet frame up to DHCP.

1. [[VLAN_Tagging_and_Switch_Ports_EN|VLAN Tagging and Switch Ports]]: the 802.1Q tag, per-VLAN forwarding, access and trunk ports, MAC learning.
2. [[Multi_Homed_Route_Selection_EN|Route Selection on a Multi-Homed Host]]: connected routes, longest prefix match, `ip route get`, one default route, `rp_filter`.
3. [[DHCP_Exchange_Relay_and_Scopes_EN|DHCP: Exchange, Relay and Scope Selection]]: DORA, renewals, relays and `giaddr`, scopes and reservations, the lease file.

## Doing it

Deciding how to connect two subnets, then configuring the chosen way.

1. [[Connecting_Two_Subnets_EN|Connecting Two Subnets]]: testing whether two hosts share Layer 2, every option, routing versus joining the VLAN.
2. [[Netplan_VLAN_Interface_EN|Netplan VLAN Interface]]: the `vlans:` block key by key, applying without a reboot, verifying, DHCP versus static.

## Troubleshooting and reference

What to check when the VLAN interface gets no address, and every command on one page.

1. [[VLAN_Interface_DHCP_Troubleshooting_EN|Troubleshooting a VLAN Interface That Gets No DHCP Address]]: the bottom-up method: tagged frames, decoding a Discover, server checks, a static test, evidence before rebooting.
2. [[VLAN_Networking_Cheat_Sheet_EN|VLAN and DHCP Cheat Sheet]]: every command and term on one page, each linked to its explanation.
