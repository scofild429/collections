---
title: "Packet Delivery: Routing Tables, ARP and Switching"
---

# Packet Delivery: Routing Tables, ARP and Switching

中文版：[[Routing_ARP_and_Switching_ZH]] · Overview: [[Network_Overview_EN|Networking Overview]]

To send an ordinary IPv4 unicast packet, a host or router answers three questions in turn, each from a different table:

| Question | Table | What it maps | Where it lives |
|---|---|---|---|
| Which Layer 3 path? Which interface and next hop? | Routing table | Destination IP prefix → interface / next hop | Hosts, routers |
| Which Layer 2 address should the frame go to? | ARP / neighbor table | Next-hop IP → MAC | Hosts, routers |
| Which switch port should the frame leave on? | MAC address table | VLAN + MAC → port | Switches |

This note follows that order. Examples use the computer `192.168.1.100/24`, the local peer `192.168.1.20/24` and the gateway `192.168.1.1`. Prefix and subnet calculations are in [[IPv4_Addressing_and_Subnetting_EN|IPv4 Addressing, Subnetting and Broadcast]]; how frames, packets and ports nest is in the [[Network_Overview_EN|Networking Overview]]. IPv6 replaces ARP with the Neighbor Discovery Protocol (NDP); this note describes IPv4.

## 1. Reading the Linux routing table

### 1.1 What the routing table answers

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

### 1.2 Connected routes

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

### 1.3 Default route and default gateway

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

In ordinary Ethernet/Wi-Fi setups, the default gateway has an interface in the host's local subnet that can be reached directly. A default route can carry private as well as public destinations; NAT is a separate function a router may perform, not a requirement of routing; see [[NAT_and_Internet_Routing_EN|NAT and Internet Routing]].

**Remote destinations do not always use the default gateway**: if a more specific route to a remote network exists, that route is used. The default gateway is the fallback. If no route matches at all, not even a default route, the system cannot send the packet as ordinary unicast.

### 1.4 Other route types and multiple interfaces

A route may point directly to a link, through a gateway, into a tunnel, or reject traffic. A host with several interfaces (for example a cluster node with both Ethernet and InfiniBand) has several connected routes:

```text
# Illustrative routes, not commands to install
10.0.0.0/24 dev ib0 scope link
192.168.1.0/24 dev eth0 scope link
default via 192.168.1.1 dev eth0
```

Here, `10.0.0.5` uses `ib0` (an IP over InfiniBand interface) unless a more specific route or a policy rule overrides it. **The interface name alone does not prove reachability**: link delivery also needs the appropriate neighbor / link-layer mechanism to work. Every field is documented in `man ip-route` or [ip-route(8)](https://man7.org/linux/man-pages/man8/ip-route.8.html).

## 2. Longest prefix match and route selection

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
- Among equally specific routes, attributes such as `metric` can decide; a lower metric is usually preferred, but a low-metric `/0` never beats a matching `/24`. Multipath settings can also spread traffic over equivalent routes.
- Linux supports policy routing: rules in [`ip rule`](https://man7.org/linux/man-pages/man8/ip-rule.8.html) first select which routing table to consult, and the longest prefix match then runs within that table. Ordinary hosts usually use only the main table, but when debugging VPNs, multiple uplinks or container networking, check `ip rule show`.

Routers and Internet prefix routing use the same longest prefix match.

## 3. Route first, then deliver directly or via a gateway

"If the network bits match under the mask, the destination is local" is a good way to understand a simple single-interface setup. The more accurate Linux sequence is: **look up the route first, following the routing rules; the chosen route decides whether to deliver directly or via a gateway.** A connected subnet route is just one kind of route.

```text
Destination IP
   ↓
Route lookup: choose interface and next hop
   ├── on-link     → next, find the destination device itself
   └── via gateway → next, find the gateway
```

To see what the kernel chooses for a specific destination:

```bash
ip route get 192.168.1.20
ip route get 8.8.8.8
```

These commands query the kernel's routing decision; they send nothing to the destination. Sample output and how to read it are in [[Linux_Network_Troubleshooting_EN|Linux Network Inspection and Troubleshooting]].

## 4. ARP and the neighbor table

### 4.1 After choosing the next hop, find its MAC

Ethernet needs a destination MAC address to send a frame; knowing the IP is not enough. On a typical IPv4 Ethernet network, the system looks up the route first and then consults the neighbor table (for IPv4 often called the ARP table) for the **local next hop's IP → MAC mapping**.

If there is no usable cached entry, it sends an ARP (Address Resolution Protocol) request; with a usable entry, it does not need to broadcast again for every packet.

```text
Computer: Who has 192.168.1.20?
Peer:     192.168.1.20 is at 02:00:00:00:00:20.
```

### 4.2 The reach of ARP

An ARP request is normally a Layer 2 broadcast (destination MAC `ff:ff:ff:ff:ff:ff`), which switches flood to the other forwarding ports of the same VLAN. Normally only the device that owns the IP replies, though with special configurations such as proxy ARP another device may answer for it. The ARP reply is usually unicast back to the requester.

An ARP request is carried directly in an Ethernet frame; it is not an IPv4 packet sent to the subnet broadcast address (the two kinds of broadcast are compared in [[IPv4_Addressing_and_Subnetting_EN|IPv4 Addressing, Subnetting and Broadcast]]). ARP works only within the local Layer 2 network: **it never looks up a remote server's MAC across the Internet.**

## 5. Switches and the MAC address table

An ordinary Ethernet switch works mainly at L2 (the data link layer) and forwards frames by MAC address.

It learns "which address sits behind which ingress port" from each frame's **source MAC**, building the MAC address table, often called the CAM table (CAM = Content Addressable Memory):

```text
VLAN 10, MAC 02:00:00:00:00:10 → Port 1
VLAN 10, MAC 02:00:00:00:00:20 → Port 5
```

To forward, it looks at the **destination MAC**:

```text
Destination MAC → look up that VLAN's MAC table → choose the egress port → forward the frame
```

If the destination MAC is known, the frame usually goes out only on that port; broadcasts and unknown unicast are usually flooded to the VLAN's other forwarding ports. The MAC table is not built by running ARP for every IP: the ARP table lives on hosts and routers, the MAC table on switches, and they solve different problems (see the table at the top of this note).

Switches and routers in two lines:

```text
Switch → MAC → L2 → forwards Ethernet frames within one LAN / VLAN
Router → IP  → L3 → forwards packets between IP networks
```

## 6. A complete local delivery

Suppose the computer `192.168.1.100/24` and the peer `192.168.1.20/24` are in the same working VLAN, with ordinary connected routes:

1. An application wants to reach `192.168.1.20`.
2. The route lookup matches `192.168.1.0/24` and decides on direct delivery.
3. The computer checks its neighbor table; without a usable entry, it uses ARP to get the MAC of `.20`.
4. It builds the frame: destination IP `192.168.1.20`, destination MAC the peer's MAC.
5. The switch forwards by destination MAC; the peer receives the frame and passes the data up its stack to the application.

No router is normally involved. Even if the frame passes through a LAN port of the home "router box", only the box's built-in switch may take part.

## 7. The first hop to a remote destination

The same computer wants to reach `8.8.8.8`, which matches the default route:

1. The routing table selects `via 192.168.1.1`.
2. The computer looks up the MAC of the gateway `192.168.1.1`, sending an ARP request if needed.
3. It puts the packet into a frame addressed to the gateway's MAC.
4. The switch or wireless access point delivers the frame to the gateway, which routes the packet onward.

The addresses on the first hop:

```text
IP Source:             192.168.1.100
IP Destination:        8.8.8.8
Ethernet Source MAC:   the computer's interface MAC
Ethernet Dest MAC:     the default gateway's interface MAC
```

**The destination IP is still the final server; the destination MAC is the next hop on the current link.** Sending via the gateway does not change the destination IP to `192.168.1.1`. In short:

```text
MAC → who receives it on this hop
IP  → where it is finally going
```

## 8. How routers forward hop by hop

### 8.1 Routers and next hops

Routers work mainly at L3 (the network layer). When a router receives a frame addressed to one of its interfaces, it extracts the IP packet, looks up the destination IP and picks the next hop and egress interface:

```text
Receive the frame and extract the IP packet
        ↓
Check the destination IP; look up the routing / forwarding table (longest prefix match)
        ↓
Choose the egress interface and next hop
        ↓
Update TTL and other required fields; apply any policy
        ↓
Re-encapsulate for the outgoing link and send
```

A router does not need to know the complete path, only who gets the packet next. The next hop toward `8.8.8.8`, for example, might be an interface `10.200.1.1` inside the provider's network. That private next-hop address only needs to be reachable on that internal link; the final destination does not become a private address.

```text
Router A → Router B → Router C → destination network → server
```

Each router makes its own next-hop decision; packets do not carry the complete path of devices.

### 8.2 What changes at each router

| Information | During ordinary routed forwarding |
|---|---|
| Source and destination IP | Normally unchanged, identifying the end-to-end communication; NAT and similar functions may change them |
| TCP / UDP ports | Normally unchanged; PAT and similar functions may change them |
| Ethernet source / destination MAC | Rewritten for each new Ethernet link the packet enters after a router |
| IPv4 TTL | Decremented at each router; when it runs out, the packet is dropped, which prevents endless loops |
| IPv4 header checksum | Updated, because TTL and other header fields change |

Passing through an ordinary Layer 2 switch does not rewrite the source and destination MACs the way a router does. Not every Internet link is Ethernet either; other links use their own encapsulation. IPv4 forwarding and TTL rules are in [RFC 1812](https://www.rfc-editor.org/rfc/rfc1812).

Think of TTL (Time To Live) as the packet's remaining hop budget. When it runs out, an ICMP (Internet Control Message Protocol) Time Exceeded message is usually sent back; tools like `traceroute` use that feedback to discover the path.

### 8.3 Routing information vs forwarding: RIB and FIB

More advanced material uses two terms:

- **RIB (Routing Information Base)**: the routing information that has been learned and selected.
- **FIB (Forwarding Information Base)**: the information the actual forwarding lookups use.

For now it is enough to know that usable paths are learned through routing protocols or configured, and packets are then forwarded according to them; a routing protocol does not run again for every packet. How Internet routes are learned (BGP) is in [[NAT_and_Internet_Routing_EN|NAT and Internet Routing]].

## 9. Summary of how a host sends a packet

```mermaid
flowchart TD
    A[Application has the destination IP] --> B[Kernel looks up the route and picks the egress interface]
    B --> C{Is the chosen route on-link?}
    C -->|Yes| D[Next hop is the destination itself]
    C -->|No| E[Next hop is the gateway named by the route]
    D --> F[On IPv4 Ethernet, check the neighbor table]
    E --> F
    F --> G{Usable MAC mapping?}
    G -->|Yes| H[Build the Ethernet frame]
    G -->|No| I[ARP for the next hop MAC]
    I -->|Resolved| H
    H --> J[NIC transmits and the local network delivers]
```

The chart leaves out error branches such as no matching route, failed ARP or a policy drop. It shows the normal order: **choose the route, then find the local next hop's MAC, then send the frame.**

## 10. Check yourself

### 10.1 Exercises

1. `192.168.1.100/24` talks to `192.168.1.20` in the same VLAN with ordinary connected routing. Whose MAC does it look up?
2. The same computer reaches `8.8.8.8` through its default gateway. Whose MAC does it look up? Does the destination IP change?
3. The destination `10.20.5.10` matches three ordinary routes that contain it, a `/8`, a `/16` and a `/24`. Which one wins?
4. The routing table has a `default` route with a very low metric and a `10.20.0.0/16` route with a higher metric. Which route does `10.20.1.5` use?

Answers:

1. The MAC of `192.168.1.20`; the packet is delivered to it directly.
2. The MAC of the gateway `192.168.1.1`; the destination IP stays `8.8.8.8`.
3. The most specific one, the `/24`.
4. `10.20.0.0/16`. Prefix length is compared first; metric only decides between equally specific routes.

### 10.2 Common misconceptions

| Misconception | Better understanding |
|---|---|
| "Hosts in the same IP subnet can always talk directly" | They also need a connected Layer 2 network, a working link and a policy that allows it |
| "ARP looks up a remote website's MAC" | ARP resolves the local next hop; for remote destinations that is usually the gateway |
| "Every external address goes to the default gateway" | More specific matching routes win; the default route is only the fallback |
| "The default route is gateway 0.0.0.0" | The default route is the destination prefix `0.0.0.0/0` (`::/0` in IPv6); the gateway is the address after `via` |
| "The routing table is searched top-down for the first match" | The longest prefix match decides; metric and similar attributes only compare equally specific routes |
| "A switch's ARP table drives Layer 2 forwarding" | Ordinary Layer 2 forwarding uses the MAC table; the ARP table maps IPs to MACs |
| "Routers always change the source IP" | Ordinary routing keeps source and destination IPs; NAT is a separate translation function |
| "A route and the right interface name guarantee reachability" | The link must also work, neighbor resolution must succeed and policy must allow the traffic |
