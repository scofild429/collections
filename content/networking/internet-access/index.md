---
title: "IV-H Internet access"
cssclasses: [reading-index]
---

Reaching the Internet from a private IPv4 network usually involves address translation. Trace a connection to a public server to see who allocates addresses, how a gateway translates them and how providers exchange routes.

- **[[public-ip-allocation_en|IV-H-01 Public IP Allocation]]** — Follow an allocation from IANA through a regional registry (RIR) to an ISP. See what else makes the address reachable.
- **[[nat-and-pat_en|IV-H-02 NAT and PAT]]** — Trace how private hosts share a public address and receive replies, including with CGNAT. Check [[firewalls-and-dmz_en|IV-F-01 firewall policy]] to see which connections can pass.
- **[[internet-routing-isps-as-and-bgp_en|IV-H-03 Internet Routing]]** — Follow a prefix between autonomous systems and see how BGP advertises reachability across the Internet. Trace the return path of [[network-overview_en#3. One request, end to end|IV-A-01 one website request]].
