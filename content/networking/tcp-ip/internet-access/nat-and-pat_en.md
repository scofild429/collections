---
title: "IV.C.02 NAT and PAT: How Private Addresses Reach the Internet"
permalink: network/nat_and_pat_en
---

[[nat-and-pat_zh|IV.C.02 中文版]] · [[networking/tcp-ip/internet-access/index|IV.C.00 Internet access]] · [[network-overview_en|IV.B.01 Networking Overview]]

This note explains how private IPv4 hosts reach the Internet through NAT / PAT, how return traffic finds its way back to the original host, why inbound connections need extra configuration, and what CGNAT is. Private addresses are defined in [[ipv4-addresses_en#3. Private addresses|IV.A.01 IPv4 Addresses, section 3]]; why NAT is not a firewall is in [[firewalls-and-dmz_en#3. NAT is not access control|IV.G.01 Firewalls, section 3]]; what happens to the packet after it leaves the edge is in [[internet-routing-isps-as-and-bgp_en|IV.C.03 Internet Routing]].

Examples use the computer `192.168.1.100`, the home router's public address `203.0.113.27` and the server `198.51.100.80` (the last two are documentation addresses).

## 1. Why home networks use NAT

Home hosts usually have private IPv4 addresses, which cannot be routed on the public Internet. When they access public IPv4 services, the edge device typically translates the internal source address into an address that is routable upstream.

NAT (Network Address Translation) is the umbrella term for address translation, which can be used in different directions and scenarios. The most common case is **outbound source address translation**. Suppose the computer connects to the server on TCP port 443:

```text
Before: 192.168.1.100:50000 → 198.51.100.80:443
After:  203.0.113.27:62001  → 198.51.100.80:443
```

The server, and the Internet in general, see the source address `203.0.113.27`, not `192.168.1.100`. This source NAT does not change the destination server address.

## 2. When NAT is not needed

NAT is not a step every router must perform:

- Two private subnets with correct routes between them communicate directly.
- Networks with globally routable addresses can be routed directly.

The home default gateway, edge router and NAT device are often the same box, but they are different functions.

## 3. PAT: many hosts sharing one address

When TCP/UDP ports are translated as well, this is usually called PAT (Port Address Translation), also known as NAPT. What most home routers actually do is PAT.

| Internal endpoint | Translated endpoint |
|---|---|
| Laptop `192.168.1.10:50000` | `203.0.113.27:61001` |
| Phone `192.168.1.20:50000` | `203.0.113.27:61002` |
| Mac `192.168.1.30:50000` | `203.0.113.27:61003` |

Even though the three devices happen to use the same source port, different external ports keep them apart. That is how many devices can share one public IPv4 address. Ports are not necessarily changed every time; whether they are kept depends on the device's mapping policy and on conflicts.

## 4. The NAT table and return traffic

The edge device keeps NAT mappings and connection state: the NAT table. For the connection in section 1, simplified:

```text
TCP: 192.168.1.100:50000 ↔ 203.0.113.27:62001
```

When the server replies:

```mermaid
sequenceDiagram
    participant SRV as Server 198.51.100.80
    participant GW as Edge router (NAT)
    participant PC as Computer 192.168.1.100
    SRV->>GW: 198.51.100.80:443 → 203.0.113.27:62001
    Note over GW: Look up the mapping, translate back
    GW->>PC: 198.51.100.80:443 → 192.168.1.100:50000
    Note over GW,PC: Internal routing / ARP / switching deliver it to the original computer
```

Real implementations take the transport protocol, addresses, ports and other connection details into account; a destination port number alone does not identify every connection.

The reply must come back through the device that holds this state; on the way out and back the Internet path may differ, but the edge cannot be skipped. The whole round trip is in the [[network-overview_en#3. One request, end to end|IV.B.01 Overview, section 3]].

## 5. Inbound connections and port forwarding

When an outside host opens a new connection, there is no existing mapping. It usually needs port forwarding or another inbound mapping, plus firewall rules that allow the traffic; see [[firewalls-and-dmz_en#3. NAT is not access control|IV.G.01 Firewalls, section 3]].

## 6. CGNAT: NAT at the provider

Providers sometimes add another layer of shared address translation upstream of the home router: CGNAT (carrier-grade NAT), often using the shared address space `100.64.0.0/10` ([[ipv4-addresses_en#4. Special-purpose addresses|IV.A.01 IPv4 Addresses, section 4]]).

```text
Computer 192.168.1.100 → home router NAT → provider CGNAT → Internet
```

The IPv4 address on a router's WAN port is therefore not necessarily a dedicated public address; the main example in these notes assumes the home edge uses one public address directly.

## 7. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "Reaching the Internet always requires NAT" | NAT is used only where translation is needed; networks with globally routable addresses can be routed directly |
| "NAT tells connections apart by port number alone" | Implementations combine protocol, addresses, ports and other connection details |
| "The address on a router's WAN port is always a dedicated public IP" | The provider may run another layer of CGNAT |
| "PAT always changes the source port" | Ports are kept when the mapping policy allows and no conflict arises |
