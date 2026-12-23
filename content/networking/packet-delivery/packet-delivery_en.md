---
title: "IV-C-04 Local Delivery"
permalink: network/packet_delivery_en
---

[[packet-delivery_zh|IV-C-04 中文版]] · [[networking/packet-delivery/index|IV-C Packet delivery]] · [[network-overview_en|IV-A-01 Networking Overview]]

Sending one packet takes three lookups, in three different tables: the computer's route list (**routing table**), its list of neighbors' hardware addresses (**neighbor table**) and the switch's list of which device is behind which socket (**MAC table**).

This page puts them together and follows one packet from the program to the wire: once to a computer on the same local network, and once to the first step toward a faraway destination. Each table has its own note; what happens after the first router is in [[ip-forwarding-hop-by-hop_en|IV-C-05 IP Forwarding Hop by Hop]]. Examples use the computer `192.168.1.100/24`, the local peer `192.168.1.20/24` and the gateway `192.168.1.1`.

## 1. Three questions, three tables

To send an ordinary IPv4 packet to one destination, a computer or router answers three questions in turn, each from a different table:

| Question | Table | What it maps | Where it lives | Detail |
|---|---|---|---|---|
| Which way (Layer 3)? Which connection and which next device? | Routing table | Destination IP range → connection / next hop | Computers, routers | [[routing-tables-and-route-selection_en\|IV-C-01 Routing Tables]] |
| Which hardware address (Layer 2) should the frame go to? | ARP / neighbor table | Next-hop IP → MAC | Computers, routers | [[arp-and-neighbor-table_en\|IV-C-02 ARP]] |
| Which switch socket (port) should the frame leave from? | MAC address table | VLAN + MAC → port | Switches | [[ethernet-switching-and-mac-tables_en\|IV-C-03 Ethernet Switching]] |

## 2. Delivering to a host on the same subnet

Say the computer `192.168.1.100/24` and its neighbor `192.168.1.20/24` are in the same working VLAN, with the usual connected routes:

1. A program wants to reach `192.168.1.20`.
2. The route lookup fits `192.168.1.0/24`, so the computer delivers directly.
3. The computer checks its neighbor table; if there's no usable entry, it uses ARP to get the MAC of `.20`.
4. It builds the frame: destination IP `192.168.1.20`, destination MAC the neighbor's MAC.
5. The switch passes the frame on by destination MAC; the neighbor receives it and hands the data up to the program.

Normally no router is involved. Even if the frame goes through a socket of the home "router box", only the switch built into the box takes part.

## 3. The first hop to a remote destination

The same computer wants to reach `8.8.8.8`, which only fits the default route:

1. The routing table picks `via 192.168.1.1`.
2. The computer looks up the MAC of the gateway `192.168.1.1`, sending an ARP request if it needs to.
3. It puts the packet into a frame addressed to the gateway's MAC.
4. The switch or Wi-Fi access point delivers the frame to the gateway, which sends the packet on its way.

The addresses on the first hop:

```text
IP Source:             192.168.1.100
IP Destination:        8.8.8.8
Ethernet Source MAC:   the computer's interface MAC
Ethernet Dest MAC:     the default gateway's interface MAC
```

**The IP address names the final destination; the MAC address names only the next device on the current local network.** It's like a letter: the address on the letter stays the same all the way, while each van only knows its next depot. Sending through the gateway doesn't change the destination IP to `192.168.1.1`. In short:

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

The chart leaves out what happens when things go wrong, such as no route fitting, ARP getting no answer or a firewall dropping the packet. It shows the normal order: **choose the route, then find the next hop's MAC, then send the frame.** If the destination is a name rather than an IP address, the DNS lookup comes first; see [[dns-and-name-resolution_en#1. Name resolution and routing are separate|IV-I-01 DNS, section 1]].

## 5. Check yourself

### 5.1 Exercises

1. `192.168.1.100/24` talks to `192.168.1.20` in the same VLAN with ordinary connected routing. Whose MAC does it look up?
2. The same computer reaches `8.8.8.8` through its default gateway. Whose MAC does it look up? Does the destination IP change?

Answers:

1. The MAC of `192.168.1.20`; the packet goes to it directly.
2. The MAC of the gateway `192.168.1.1`; the destination IP stays `8.8.8.8`.

### 5.2 Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "Computers in the same IP subnet can always talk directly" | They also need to be on the same connected local network, with a working link and rules that allow it |
| "Sending through the gateway changes the destination IP to the gateway" | Only the destination MAC is the gateway's; the destination IP stays the final server |
