---
title: "Packet delivery"
---

Follow one packet from a sending application to its next hop. The route, neighbor and switch tables each answer a different question along the way.

## Basics

1. [[network-overview_en|Networking Overview]] — shared example addresses, a map by question, one website request from start to finish and an index of concepts and abbreviations.
2. [[network-building-blocks_en|Network Building Blocks]] — hosts, switches and routers, the layers, how each layer wraps the one above it, and what ports are for.

## Moving packets

1. [[routing-tables-and-route-selection_en|Routing Tables and Route Selection]] — reading `ip route`; connected and default routes, longest prefix match, policy routing.
2. [[multi-homed-route-selection_en|Route Selection on a Multi-Homed Host]] — connected routes, longest prefix match, `ip route get`, one default route, `rp_filter`.
3. [[arp-and-neighbor-table_en|ARP and the Neighbor Table]] — finding the next hop's MAC address, and reading `ip neigh`.
4. [[ethernet-switching-and-mac-tables_en|Ethernet Switching and the MAC Address Table]] — how a switch learns, forwards and floods frames.
5. [[packet-delivery_en|Packet Delivery on the Local Network]] — the three tables together, for a local peer and for the first hop toward a remote server.
6. [[ip-forwarding-hop-by-hop_en|IP Forwarding Hop by Hop]] — what a router does with each packet, what changes at every hop, TTL, and learning routes versus forwarding.

## Related

Try the route lookup in [[vlan3032-case-report_en|the VLAN 3032 case]] or use [[linux-network-troubleshooting_en|the Linux inspection checklist]] to trace a fault.
