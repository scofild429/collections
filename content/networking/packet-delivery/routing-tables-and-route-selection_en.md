---
title: "IV-C-01 Routing Tables"
permalink: network/routing_tables_and_route_selection_en
---

[[routing-tables-and-route-selection_zh|IV-C-01 中文版]] · [[networking/packet-delivery/index|IV-C Packet delivery]] · [[network-overview_en|IV-A-01 Networking Overview]]

A computer's **routing table** is its list of directions: for each destination, which way to send the data. It's the first of the three tables a computer checks to send a packet (see [[packet-delivery_en#1. Three questions, three tables|IV-C-04 Packet Delivery, section 1]]).

This page shows how to read a Linux routing table, how Linux chooses when several routes fit (most specific match, metric, policy routing), and why looking up the route comes before deciding whether to deliver directly or through a gateway. Examples use the [[network-overview_en#1. Scope and example conventions|IV-A-01 shared example addresses]]; prefix arithmetic is in [[ipv4-subnetting-and-cidr_en|IV-B-02 IPv4 Subnetting and CIDR]].

## 1. What the routing table answers

The routing table tells the computer: **for this destination IP, which connection should the packet leave from, and does it have to go to a router first?**

To see the main IPv4 routing table on Linux:

```bash
ip route
# Explicitly IPv4: ip -4 route; for IPv6: ip -6 route
```

A home computer might show something like this (simplified):

```text
default via 192.168.1.1 dev wlan0
192.168.1.0/24 dev wlan0 scope link src 192.168.1.100
```

`wlan0` is an example name for a Wi-Fi connection; wired ones may be called `eth0` or `enp3s0`, and Wi-Fi ones `wlp2s0`. Go by what your own machine shows.

## 2. Connected routes

```text
192.168.1.0/24 dev wlan0 scope link src 192.168.1.100
```

| Field | Meaning |
|---|---|
| `192.168.1.0/24` | The range of destinations this route covers |
| `dev wlan0` | Send through the connection `wlan0` |
| `scope link` | Destinations in this range can be reached directly on this network (on-link) |
| `src 192.168.1.100` | The sender address this computer prefers to use for such traffic |

`src` isn't the other machine's address, and it isn't a filter that only lets this sender through. Program settings can also affect which sender address is actually used.

When the computer is given `192.168.1.100/24`, Linux normally adds this **connected route** by itself. The destination `192.168.1.20` fits it, so the packet normally goes straight out of `wlan0` to the neighbor without passing through a router. The route only says this is the way; it doesn't prove the link or the neighbor actually works.

## 3. Default route and default gateway

```text
default via 192.168.1.1 dev wlan0
```

This means: when no more specific route fits, send the packet through `wlan0` to the next hop `192.168.1.1`. Think of it as "for everything else, ask at the front desk".

- `default` is the same as `0.0.0.0/0` and fits every IPv4 destination; the IPv6 default route is `::/0`. The default route is a **range of destinations** (all of them), not "the gateway address `0.0.0.0`".
- The address after `via` is the router to send to next.
- The next hop of the default route is called the **default gateway**. It's usually a router's connection in the computer's own subnet.

In this example, traffic to `8.8.8.8` uses the default route:

```text
Computer → 192.168.1.1 (default gateway) → ISP → Internet → 8.8.8.8
```

In ordinary wired or Wi-Fi setups, the default gateway has a connection in the computer's own subnet that it can reach directly. A default route can carry traffic to private as well as public destinations; NAT (swapping addresses) is a separate job a router may do, not something routing needs; see [[nat-and-pat_en#2. When NAT is not needed|IV-H-02 NAT and PAT, section 2]].

**Faraway destinations don't always use the default gateway**: if there's a more specific route to that network, that route is used (section 5). The default gateway is only the fallback. If no route fits at all, not even a default route, the computer can't send the packet.

## 4. Other route types and multiple interfaces

A route can point straight at a network, through a gateway or into a tunnel, or it can refuse traffic. A computer with several connections (for example a cluster machine with both Ethernet and InfiniBand) has several connected routes:

```text
# Illustrative routes, not commands to install
10.0.0.0/24 dev ib0 scope link
192.168.1.0/24 dev eth0 scope link
default via 192.168.1.1 dev eth0
```

Here, `10.0.0.5` uses `ib0` (an IP-over-InfiniBand connection) unless a more specific route or a policy rule says otherwise. **The connection's name alone doesn't prove you can reach anything**: delivery on that network also needs its address lookup (ARP or the like) to work. Every field is documented in `man ip-route` or [ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html).

A worked example of a computer on two networks, with a VLAN connection next to the main one, is in [[multi-homed-route-selection_en|IV-C-06 Route Selection on a Multi-Homed Host]]: why the second network mustn't bring a second default route, and how reverse-path filtering drops traffic that comes back a different way.

## 5. Longest prefix match

When several routes fit, Linux prefers the one with the longest prefix, that is, the narrowest, most specific range. This is the **longest prefix match**. It's like sorting post: "Berlin, Main Street" beats "Berlin", which beats "Germany".

```text
Candidate routes: 192.168.1.0/24 and 0.0.0.0/0
Destination:      192.168.1.20
Result:           both match; /24 wins because it is more specific than /0
```

With nested address blocks:

```text
Candidate routes: 10.0.0.0/8
                  10.20.0.0/16
                  10.20.5.0/24

Destination:      10.20.5.10
Result:           all three match; 10.20.5.0/24 wins
```

A few more points:

- The order the table is printed in doesn't mean "the first match from the top wins".
- Between equally specific routes, settings such as `metric` (a cost; lower usually wins) can decide, but a low-metric `/0` never beats a matching `/24`.
- Multipath settings can also spread traffic over equally good routes.

Routers, and routing across the Internet, use the same longest prefix match; see [[internet-routing-isps-as-and-bgp_en#4. Why the Internet routes by prefix|IV-H-03 Internet Routing, section 4]].

## 6. Policy routing: ip rule

Linux can have several routing tables. With **policy routing**, rules in [`ip rule`](https://man7.org/linux/man-pages/man8/ip-rule.8.html) first pick which table to use (for example, depending on the sender address), and the longest prefix match then runs inside that table.

```mermaid
flowchart LR
    P["Packet"] --> R["ip rule: pick a routing table"] --> T["Longest prefix match in that table"] --> D["Interface and next hop"]
```

Most computers only use the main table, but when you're fixing problems with VPNs, several Internet connections or container networking, check `ip rule show`.

## 7. Route first, then deliver directly or via a gateway

"If the network part matches, the destination is local" is a fine way to think about a simple setup with one connection. What Linux really does is: **look up the route first, following the routing rules; the route it picks decides whether to deliver directly or through a gateway.** A connected subnet route is just one kind of route.

```mermaid
flowchart TD
    A["Destination IP"] --> B["Route lookup: choose interface and next hop"]
    B -->|"on-link"| C["Next, find the destination device itself"]
    B -->|"via gateway"| D["Next, find the gateway"]
```

To see which route Linux picks for a particular destination:

```bash
ip route get 192.168.1.20
ip route get 8.8.8.8
```

These commands only ask Linux what it would do; they send nothing to the destination. Example output and how to read it are in [[linux-network-troubleshooting_en#2. A read-only observation exercise|IV-J-01 Troubleshooting, section 2]]. Finding the next hop's MAC is the next step: [[arp-and-neighbor-table_en|IV-C-02 ARP and the Neighbor Table]].

## 8. Check yourself

### 8.1 Exercises

1. The destination `10.20.5.10` fits three ordinary routes, a `/8`, a `/16` and a `/24`. Which one wins?
2. The routing table has a `default` route with a very low metric and a `10.20.0.0/16` route with a higher metric. Which route does `10.20.1.5` use?

Answers:

1. The most specific one, the `/24`.
2. `10.20.0.0/16`. Prefix length is compared first; the metric only decides between equally specific routes.

### 8.2 Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "Every outside address goes to the default gateway" | More specific routes win; the default route is only the fallback |
| "The default route is gateway 0.0.0.0" | The default route is the destination range `0.0.0.0/0` (`::/0` in IPv6); the gateway is the address after `via` |
| "The routing table is read from the top, and the first match wins" | The longest prefix match decides; metric and the like only compare equally specific routes |
| "A route and the right connection name mean it'll work" | The link must also work, the address lookup (ARP) must succeed and the rules must allow the traffic |
