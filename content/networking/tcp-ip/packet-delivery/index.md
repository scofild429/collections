---
title: "IV.B.00 Packet delivery"
cssclasses: [reading-index]
---

Follow one packet from a sending application to its next hop. The route, neighbor and switch tables each answer a different question along the way.

- **[[network-overview_en|IV.B.01 Networking Overview]]** — Trace one website request using the shared example addresses. Look up a question, concept or abbreviation in the overview.
- **[[network-building-blocks_en|IV.B.02 Network Building Blocks]]** — Locate hosts, switches and routers, follow encapsulation through the layers and identify the role of ports.
- **[[routing-tables-and-route-selection_en|IV.B.03 Routing Tables and Route Selection]]** — Read `ip route`, distinguish connected and default routes and apply longest prefix matching and policy routing.
- **[[multi-homed-route-selection_en|IV.B.04 Route Selection on a Multi-Homed Host]]** — Check route selection with `ip route get` on a host with several connected routes and one default route. Examine longest prefix matching and `rp_filter`. Try the route lookup in [[vlan3032-case-report_en|IV.F.02 the VLAN 3032 case]].
- **[[arp-and-neighbor-table_en|IV.B.05 ARP and the Neighbor Table]]** — Find the next hop’s MAC address and check the neighbor table with `ip neigh`.
- **[[ethernet-switching-and-mac-tables_en|IV.B.06 Ethernet Switching and the MAC Address Table]]** — Follow a switch as it learns MAC addresses, forwards frames or floods them.
- **[[packet-delivery_en|IV.B.07 Packet Delivery on the Local Network]]** — Combine the route, neighbor and MAC tables for a local peer and the first hop toward a remote server.
- **[[ip-forwarding-hop-by-hop_en|IV.B.08 IP Forwarding Hop by Hop]]** — Inspect the packet and its TTL at each hop. Distinguish the router’s forwarding decision from how it learned the route. Use [[linux-network-troubleshooting_en|IV.I.01 the Linux inspection checklist]] to trace a fault.
