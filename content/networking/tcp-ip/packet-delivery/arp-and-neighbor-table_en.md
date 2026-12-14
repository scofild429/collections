---
title: "IV.B.05 ARP and the Neighbor Table"
permalink: network/arp_and_neighbor_table_en
---

[[arp-and-neighbor-table_zh|IV.B.05 中文版]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 Packet delivery]] · [[network-overview_en|IV.B.01 Networking Overview]]

Once the routing table has chosen a next hop, the host still needs that next hop's MAC address before it can send an Ethernet frame. This note explains how ARP finds it, how far ARP reaches, and how to read the neighbor table on Linux. Choosing the next hop is in [[routing-tables-and-route-selection_en|IV.B.03 Routing Tables and Route Selection]]; the whole sending sequence is in [[packet-delivery_en|IV.B.07 Packet Delivery]]. IPv6 replaces ARP with the Neighbor Discovery Protocol (NDP); this note describes IPv4.

## 1. After choosing the next hop, find its MAC

Ethernet needs a destination MAC address to send a frame; knowing the IP is not enough. On a typical IPv4 Ethernet network, the system looks up the route first and then consults the neighbor table (for IPv4 often called the ARP table) for the **local next hop's IP → MAC mapping**.

| Route chosen | Next hop whose MAC is needed |
|---|---|
| On-link (connected route) | The destination host itself |
| Via a gateway | The gateway, not the remote destination |

## 2. The ARP exchange

If there is no usable cached entry, the host sends an ARP (Address Resolution Protocol) request; with a usable entry, it does not need to broadcast again for every packet.

```mermaid
sequenceDiagram
    participant PC as Computer 192.168.1.100
    participant ALL as Every device in the VLAN
    participant PEER as Peer 192.168.1.20
    PC->>ALL: Who has 192.168.1.20? (to ff:ff:ff:ff:ff:ff)
    PEER-->>PC: 192.168.1.20 is at 02:00:00:00:00:20 (unicast)
    Note over PC: Entry cached in the neighbor table
```

## 3. How far ARP reaches

- An ARP request is normally a Layer 2 broadcast (destination MAC `ff:ff:ff:ff:ff:ff`), which switches flood to the other forwarding ports of the same VLAN.
- Normally only the device that owns the IP replies, though with special configurations such as proxy ARP another device may answer for it.
- The ARP reply is usually unicast back to the requester.
- **An ARP request is carried directly in an Ethernet frame; it is not an IPv4 packet sent to the subnet broadcast address** such as `192.168.1.255`. The two kinds of broadcast are compared in [[ipv4-broadcast_en#2. Layer 2 broadcast and IPv4 broadcast|IV.A.03 IPv4 Broadcast, section 2]].
- ARP works only within the local Layer 2 network: **it never looks up a remote server's MAC across the Internet.**

## 4. Reading the neighbor table

```bash
ip neigh
```

A typical entry:

```text
192.168.1.1 dev wlan0 lladdr 02:00:00:00:00:01 REACHABLE
```

The value after `lladdr` is the Layer 2 address.

| State | Meaning |
|---|---|
| `REACHABLE` | The mapping was confirmed recently |
| `STALE` | The entry needs to be reconfirmed; it does not mean the network is down |
| `INCOMPLETE` or `FAILED` | Neighbor resolution has not finished or has failed |

Without recent traffic, the table may simply not contain the entry you expect.

## 5. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "ARP looks up a remote website's MAC" | ARP resolves the local next hop; for remote destinations that is usually the gateway |
| "An ARP broadcast is an IP packet sent to the subnet broadcast address" | ARP uses a Layer 2 broadcast frame and is not encapsulated in IPv4 |
| "STALE means the neighbor is unreachable" | It only means the entry should be reconfirmed |
| "The host broadcasts ARP before every packet" | A usable cached entry is reused |
