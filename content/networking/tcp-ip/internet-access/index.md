---
title: "Internet access"
---

Reaching the Internet from a private IPv4 network usually involves address translation. Trace a connection to a public server to see who allocates addresses, how a gateway translates them and how providers exchange routes.

1. [[public-ip-allocation_en|Public IP Allocation]] — IANA, RIRs and ISPs, and why holding an address does not make it reachable.
2. [[nat-and-pat_en|NAT and PAT]] — how many private hosts share one public address, how replies find their way back, and CGNAT.
3. [[internet-routing-isps-as-and-bgp_en|Internet Routing: ISPs, AS and BGP]] — autonomous systems, how BGP spreads reachability, and why the Internet routes by prefix.

## Related

See [[firewalls-and-dmz_en|firewall policy]] for the checks a connection must pass and [[network-overview_en#3. One request, end to end|one website request]] for the return path.
