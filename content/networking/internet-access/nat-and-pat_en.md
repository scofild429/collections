---
title: "IV-H-02 NAT and PAT"
permalink: network/nat_and_pat_en
---

[[nat-and-pat_zh|IV-H-02 中文版]] · [[networking/internet-access/index|IV-H Internet access]] · [[network-overview_en|IV-A-01 Networking Overview]]

Your home devices have private addresses that the Internet can't route to. So your router swaps them for its own public address on the way out, and swaps back on the way in. This is **NAT**. It's like an office with one public phone number: the receptionist knows which desk each call belongs to.

This page explains how private IPv4 devices reach the Internet through NAT and PAT, how replies find their way back to the right device, why connections coming in from outside need extra setup, and what CGNAT is. Private addresses are defined in [[ipv4-addresses_en#3. Private addresses|IV-B-01 IPv4 Addresses, section 3]]; why NAT is not a firewall is in [[firewalls-and-dmz_en#3. NAT is not access control|IV-F-01 Firewalls, section 3]]; what happens to the packet after it leaves your network is in [[internet-routing-isps-as-and-bgp_en|IV-H-03 Internet Routing]].

Examples use the computer `192.168.1.100`, the home router's public address `203.0.113.27` and the server `198.51.100.80` (the last two are documentation addresses).

## 1. Why home networks use NAT

Home devices usually have private IPv4 addresses, which the public Internet doesn't route. When they use public services, the router at the edge of the home network usually swaps the private sender address for one that works on the Internet.

NAT (Network Address Translation) is the general name for swapping addresses, which can happen in different directions and situations. The most common is **swapping the sender address on the way out**. Say the computer connects to the server on TCP port 443:

```text
Before: 192.168.1.100:50000 → 198.51.100.80:443
After:  203.0.113.27:62001  → 198.51.100.80:443
```

The server, and the Internet in general, see the sender address `203.0.113.27`, not `192.168.1.100`. This kind of NAT doesn't change the server's address.

## 2. When NAT is not needed

NAT isn't a step every router has to do:

- Two private subnets with correct routes between them talk directly.
- Networks with public addresses can be routed directly.

The home default gateway, the edge router and the NAT device are often the same box, but they're different jobs.

## 3. PAT: many hosts sharing one address

When the TCP/UDP port numbers are swapped as well, it's usually called PAT (Port Address Translation), also known as NAPT. What most home routers actually do is PAT.

| Internal endpoint | Translated endpoint |
|---|---|
| Laptop `192.168.1.10:50000` | `203.0.113.27:61001` |
| Phone `192.168.1.20:50000` | `203.0.113.27:61002` |
| Mac `192.168.1.30:50000` | `203.0.113.27:61003` |

The three devices happen to use the same port, but the different outside ports keep them apart. That's how many devices can share one public IPv4 address. Ports aren't always changed; whether they're kept depends on the router's settings and on whether two would clash.

## 4. The NAT table and return traffic

The router keeps a list of these swaps and the connections they belong to: the **NAT table**. For the connection in section 1, simplified:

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

Real routers look at the protocol, addresses, ports and other connection details; the destination port alone isn't enough to tell every connection apart.

The reply has to come back through the router that holds this table. The path across the Internet may differ out and back, but this router can't be skipped. The whole round trip is in the [[network-overview_en#3. One request, end to end|IV-A-01 Overview, section 3]].

## 5. Inbound connections and port forwarding

When a machine outside starts a new connection, there's no entry in the table yet, so the router doesn't know which device it's for. It usually needs **port forwarding** (a fixed rule like "anything on port 443 goes to this machine") plus firewall rules that allow the traffic; see [[firewalls-and-dmz_en#3. NAT is not access control|IV-F-01 Firewalls, section 3]].

## 6. CGNAT: NAT at the provider

Internet providers sometimes add another layer of shared address swapping above your home router: CGNAT (carrier-grade NAT), often using the shared address block `100.64.0.0/10` ([[ipv4-addresses_en#4. Special-purpose addresses|IV-B-01 IPv4 Addresses, section 4]]).

```text
Computer 192.168.1.100 → home router NAT → provider CGNAT → Internet
```

So the IPv4 address on a router's Internet (WAN) side isn't always a public address of its own; the main example in these notes assumes the home router has one public address directly.

## 7. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "Reaching the Internet always needs NAT" | NAT is only used where swapping is needed; networks with public addresses are routed directly |
| "NAT tells connections apart by port number alone" | Routers combine protocol, addresses, ports and other connection details |
| "The address on a router's WAN side is always its own public IP" | The provider may run another layer of NAT (CGNAT) |
| "PAT always changes the sender's port" | Ports are kept when the settings allow and no clash arises |
