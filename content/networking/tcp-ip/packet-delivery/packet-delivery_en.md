---
title: "IV.B.07 Packet Delivery on the Local Network: Direct Delivery and the First Hop"
permalink: network/packet_delivery_en
---

[[packet-delivery_zh|IV.B.07 中文版]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 Packet delivery]] · [[network-overview_en|IV.B.01 Networking Overview]]

This note puts the routing table, the neighbor table and the switch's MAC table together and follows one packet from the application to the wire: once to a host on the same subnet, once to the first hop toward a remote destination. Each table has its own note; what happens after the first router is in [[ip-forwarding-hop-by-hop_en|IV.B.08 IP Forwarding Hop by Hop]]. Examples use the computer `192.168.1.100/24`, the local peer `192.168.1.20/24` and the gateway `192.168.1.1`.

## 1. Three questions, three tables

To send an ordinary IPv4 unicast packet, a host or router answers three questions in turn, each from a different table:

| Question | Table | What it maps | Where it lives | Detail |
|---|---|---|---|---|
| Which Layer 3 path? Which interface and next hop? | Routing table | Destination IP prefix → interface / next hop | Hosts, routers | [[routing-tables-and-route-selection_en\|IV.B.03 Routing Tables]] |
| Which Layer 2 address should the frame go to? | ARP / neighbor table | Next-hop IP → MAC | Hosts, routers | [[arp-and-neighbor-table_en\|IV.B.05 ARP]] |
| Which switch port should the frame leave on? | MAC address table | VLAN + MAC → port | Switches | [[ethernet-switching-and-mac-tables_en\|IV.B.06 Ethernet Switching]] |

## 2. Delivering to a host on the same subnet

Suppose the computer `192.168.1.100/24` and the peer `192.168.1.20/24` are in the same working VLAN, with ordinary connected routes:

1. An application wants to reach `192.168.1.20`.
2. The route lookup matches `192.168.1.0/24` and decides on direct delivery.
3. The computer checks its neighbor table; without a usable entry, it uses ARP to get the MAC of `.20`.
4. It builds the frame: destination IP `192.168.1.20`, destination MAC the peer's MAC.
5. The switch forwards by destination MAC; the peer receives the frame and passes the data up its stack to the application.

No router is normally involved. Even if the frame passes through a LAN port of the home "router box", only the box's built-in switch may take part.

## 3. The first hop to a remote destination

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

**The IP address names the end-to-end destination; the MAC address names only the next hop on the current Layer 2 link.** Sending via the gateway does not change the destination IP to `192.168.1.1`. In short:

```text
MAC → who receives it on this hop
IP  → where it is finally going
```

## 4. Summary flowchart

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

The chart leaves out error branches such as no matching route, failed ARP or a policy drop. It shows the normal order: **choose the route, then find the local next hop's MAC, then send the frame.** If the destination is a name rather than an IP, DNS comes first; see [[dns-and-name-resolution_en#1. Name resolution and routing are separate|IV.H.01 DNS, section 1]].

## 5. Check yourself

### 5.1 Exercises

1. `192.168.1.100/24` talks to `192.168.1.20` in the same VLAN with ordinary connected routing. Whose MAC does it look up?
2. The same computer reaches `8.8.8.8` through its default gateway. Whose MAC does it look up? Does the destination IP change?

Answers:

1. The MAC of `192.168.1.20`; the packet is delivered to it directly.
2. The MAC of the gateway `192.168.1.1`; the destination IP stays `8.8.8.8`.

### 5.2 Common misconceptions

| Misconception | Better understanding |
|---|---|
| "Hosts in the same IP subnet can always talk directly" | They also need a connected Layer 2 network, a working link and a policy that allows it |
| "Sending via the gateway changes the destination IP to the gateway" | Only the destination MAC is the gateway's; the destination IP stays the final server |
