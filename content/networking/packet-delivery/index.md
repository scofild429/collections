---
title: "IV-C Packet delivery"
cssclasses: [reading-index]
---

Follow one packet from a sending application to its next hop. The route, neighbor and switch tables each answer a different question along the way.

- **[[routing-tables-and-route-selection_en|IV-C-01 Routing Tables]]** — Read `ip route`, distinguish connected and default routes and apply longest prefix matching and policy routing.
- **[[arp-and-neighbor-table_en|IV-C-02 ARP and Neighbors]]** — Find the next hop’s MAC address and check the neighbor table with `ip neigh`.
- **[[ethernet-switching-and-mac-tables_en|IV-C-03 Ethernet Switching]]** — Follow a switch as it learns MAC addresses, forwards frames or floods them.
- **[[packet-delivery_en|IV-C-04 Local Delivery]]** — Combine the route, neighbor and MAC tables for a local peer and the first hop toward a remote server.
- **[[ip-forwarding-hop-by-hop_en|IV-C-05 IP Forwarding]]** — Inspect the packet and its TTL at each hop. Distinguish the router’s forwarding decision from how it learned the route. Use [[linux-network-troubleshooting_en|IV-J-01 the Linux inspection checklist]] to trace a fault.
- **[[multi-homed-route-selection_en|IV-C-06 Multi-Homed Routing]]** — Put the tables to work on a host with several connected routes and one default route, and check its choices with `ip route get`. Examine longest prefix matching and `rp_filter`. Try the route lookup in [[vlan3032-case-report_en|IV-E-06 the VLAN 3032 case]].
