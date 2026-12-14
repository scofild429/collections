---
title: "IV.B.03 Routing Tables and Route Selection on Linux"
permalink: network/routing_tables_and_route_selection_en
---

[[routing-tables-and-route-selection_zh|IV.B.03 中文版]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 Packet delivery]] · [[network-overview_en|IV.B.01 Networking Overview]]

The routing table is the first of the three tables a host consults to send a packet (see [[packet-delivery_en#1. Three questions, three tables|IV.B.07 Packet Delivery, section 1]]). This note shows how to read a Linux routing table, how the kernel chooses among matching routes (longest prefix match, metric, policy routing), and why the route lookup comes before deciding whether to deliver directly or via a gateway. Examples use the [[network-overview_en#1. Scope and example conventions|IV.B.01 shared example addresses]]; prefix arithmetic is in [[ipv4-subnetting-and-cidr_en|IV.A.02 IPv4 Subnetting and CIDR]].

## 1. What the routing table answers

The routing table tells the system: **for this destination IP, which interface should the packet leave on, and does it have to go to a next-hop router?**

To view the main IPv4 routing table on Linux:

```bash
ip route
# Explicitly IPv4: ip -4 route; for IPv6: ip -6 route
```

A home computer might show this simplified output:

```text
default via 192.168.1.1 dev wlan0
192.168.1.0/24 dev wlan0 scope link src 192.168.1.100
```

`wlan0` is an assumed wireless interface name; wired interfaces may be called `eth0` or `enp3s0`, and wireless ones `wlp2s0`. Go by your machine's actual output.

## 2. Connected routes

```text
192.168.1.0/24 dev wlan0 scope link src 192.168.1.100
```

| Field | Meaning |
|---|---|
| `192.168.1.0/24` | The destination range this route matches |
| `dev wlan0` | Send through interface `wlan0` |
| `scope link` | Destinations in this range are directly reachable on this link (on-link) |
| `src 192.168.1.100` | The preferred source IP when this host sends such traffic |

`src` is not the peer's address, nor a filter that only lets this source through. Application bindings and similar settings can also influence which source address is actually used.

When the host is configured with `192.168.1.100/24`, the system normally adds this connected route automatically. The destination `192.168.1.20` matches it, so the packet normally goes straight out of `wlan0` to the local peer without passing through a router. A route declaring this does not prove that the link or the peer actually works.

## 3. Default route and default gateway

```text
default via 192.168.1.1 dev wlan0
```

This means: when no more specific route matches, send the packet through `wlan0` to the next hop `192.168.1.1`.

- `default` is the same as `0.0.0.0/0` and matches every IPv4 destination; the IPv6 default route is `::/0`. The default route is a **destination prefix**, not "the gateway address `0.0.0.0`".
- The address after `via` is the next-hop router.
- The next hop of the default route is called the default gateway, usually a router interface in the host's own subnet.

In this example, traffic to `8.8.8.8` uses the default route:

```text
Computer → 192.168.1.1 (default gateway) → ISP → Internet → 8.8.8.8
```

In ordinary Ethernet/Wi-Fi setups, the default gateway has an interface in the host's local subnet that can be reached directly. A default route can carry private as well as public destinations; NAT is a separate function a router may perform, not a requirement of routing; see [[nat-and-pat_en#2. When NAT is not needed|IV.C.02 NAT and PAT, section 2]].

**Remote destinations do not always use the default gateway**: if a more specific route to a remote network exists, that route is used (section 5). The default gateway is the fallback. If no route matches at all, not even a default route, the system cannot send the packet as ordinary unicast.

## 4. Other route types and multiple interfaces

A route may point directly to a link, through a gateway, into a tunnel, or reject traffic. A host with several interfaces (for example a cluster node with both Ethernet and InfiniBand) has several connected routes:

```text
# Illustrative routes, not commands to install
10.0.0.0/24 dev ib0 scope link
192.168.1.0/24 dev eth0 scope link
default via 192.168.1.1 dev eth0
```

Here, `10.0.0.5` uses `ib0` (an IP over InfiniBand interface) unless a more specific route or a policy rule overrides it. **The interface name alone does not prove reachability**: link delivery also needs the appropriate neighbor / link-layer mechanism to work. Every field is documented in `man ip-route` or [ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html).

A worked case of a host on two networks, with a VLAN interface next to the main interface, is in [[multi-homed-route-selection_en|IV.B.04 Route Selection on a Multi-Homed Host]]: why the second network must not bring a second default route, and how reverse-path filtering drops asymmetric traffic.

## 5. Longest prefix match

In ordinary destination-based lookup, when several routes match, the system prefers the one with the longest prefix, that is, the most specific range: the longest prefix match.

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

- The order in which the table is printed does not mean "the first match from the top wins".
- Among equally specific routes, attributes such as `metric` can decide; a lower metric is usually preferred, but a low-metric `/0` never beats a matching `/24`.
- Multipath settings can also spread traffic over equivalent routes.

Routers and Internet prefix routing use the same longest prefix match; see [[internet-routing-isps-as-and-bgp_en#4. Why the Internet routes by prefix|IV.C.03 Internet Routing, section 4]].

## 6. Policy routing: ip rule

Linux supports policy routing: rules in [`ip rule`](https://man7.org/linux/man-pages/man8/ip-rule.8.html) first select which routing table to consult, and the longest prefix match then runs within that table.

```mermaid
flowchart LR
    P["Packet"] --> R["ip rule: pick a routing table"] --> T["Longest prefix match in that table"] --> D["Interface and next hop"]
```

Ordinary hosts usually use only the main table, but when debugging VPNs, multiple uplinks or container networking, check `ip rule show`.

## 7. Route first, then deliver directly or via a gateway

"If the network bits match under the mask, the destination is local" is a good way to understand a simple single-interface setup. The more accurate Linux sequence is: **look up the route first, following the routing rules; the chosen route decides whether to deliver directly or via a gateway.** A connected subnet route is just one kind of route.

```mermaid
flowchart TD
    A["Destination IP"] --> B["Route lookup: choose interface and next hop"]
    B -->|"on-link"| C["Next, find the destination device itself"]
    B -->|"via gateway"| D["Next, find the gateway"]
```

To see what the kernel chooses for a specific destination:

```bash
ip route get 192.168.1.20
ip route get 8.8.8.8
```

These commands query the kernel's routing decision; they send nothing to the destination. Sample output and how to read it are in [[linux-network-troubleshooting_en#2. A read-only observation exercise|IV.I.01 Troubleshooting, section 2]]. Finding the next hop's MAC is the next step: [[arp-and-neighbor-table_en|IV.B.05 ARP and the Neighbor Table]].

## 8. Check yourself

### 8.1 Exercises

1. The destination `10.20.5.10` matches three ordinary routes that contain it, a `/8`, a `/16` and a `/24`. Which one wins?
2. The routing table has a `default` route with a very low metric and a `10.20.0.0/16` route with a higher metric. Which route does `10.20.1.5` use?

Answers:

1. The most specific one, the `/24`.
2. `10.20.0.0/16`. Prefix length is compared first; metric only decides between equally specific routes.

### 8.2 Common misconceptions

| Misconception | Better understanding |
|---|---|
| "Every external address goes to the default gateway" | More specific matching routes win; the default route is only the fallback |
| "The default route is gateway 0.0.0.0" | The default route is the destination prefix `0.0.0.0/0` (`::/0` in IPv6); the gateway is the address after `via` |
| "The routing table is searched top-down for the first match" | The longest prefix match decides; metric and similar attributes only compare equally specific routes |
| "A route and the right interface name guarantee reachability" | The link must also work, neighbor resolution must succeed and policy must allow the traffic |
