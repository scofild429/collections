---
title: "IV-C-02 ARP and Neighbors"
permalink: network/arp_and_neighbor_table_en
---

[[arp-and-neighbor-table_zh|IV-C-02 中文版]] · [[networking/packet-delivery/index|IV-C Packet delivery]] · [[network-overview_en|IV-A-01 Networking Overview]]

Once a computer has picked the next device to send to (the **next hop**), it still needs that device's hardware address, its **MAC address**, before it can put the data on the wire. It's like knowing a colleague's name but not which desk they sit at. **ARP** is how a computer asks.

This page explains how ARP finds the address, how far ARP reaches and how to read the list of known neighbors (the **neighbor table**) on Linux. Choosing the next hop is in [[routing-tables-and-route-selection_en|IV-C-01 Routing Tables and Route Selection]]; the whole sending sequence is in [[packet-delivery_en|IV-C-04 Packet Delivery]]. IPv6 uses the Neighbor Discovery Protocol (NDP) instead of ARP; this page describes IPv4.

## 1. After choosing the next hop, find its MAC

Ethernet needs a destination MAC address to send a frame; knowing the IP address isn't enough. On a typical IPv4 network, the computer first looks up the route, then checks its neighbor table (for IPv4 often called the ARP table) for **the next hop's IP → MAC pairing**.

| Route chosen | Next hop whose MAC is needed |
|---|---|
| Destination is on the local network (connected route) | The destination computer itself |
| Through a gateway | The gateway, not the faraway destination |

## 2. The ARP exchange

If the computer doesn't already have a usable entry saved, it sends an ARP (Address Resolution Protocol) request: "who has this IP address?". Once it has an entry, it doesn't ask again for every packet.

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

- An ARP request is normally a broadcast to the whole local network (destination MAC `ff:ff:ff:ff:ff:ff`), which switches copy to every other port in the same VLAN.
- Normally only the device that owns the IP address replies, though with special setups such as proxy ARP another device may answer for it.
- The ARP reply usually goes straight back to the one who asked.
- **An ARP request travels directly inside an Ethernet frame; it's not an IPv4 packet sent to the subnet broadcast address** such as `192.168.1.255`. The two kinds of broadcast are compared in [[ipv4-broadcast_en#2. Layer 2 broadcast and IPv4 broadcast|IV-B-03 IPv4 Broadcast, section 2]].
- ARP only works within the local network: **it never looks up a faraway server's MAC across the Internet.**

## 4. Reading the neighbor table

```bash
ip neigh
```

A typical entry:

```text
192.168.1.1 dev wlan0 lladdr 02:00:00:00:00:01 REACHABLE
```

The value after `lladdr` is the hardware (MAC) address.

| State | Meaning |
|---|---|
| `REACHABLE` | The pairing was confirmed recently |
| `STALE` | The entry should be checked again next time it's used; it doesn't mean the network is down |
| `INCOMPLETE` or `FAILED` | The ARP question hasn't been answered yet, or got no answer |

If there's been no recent traffic, the entry you expect may simply not be in the table.

## 5. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "ARP looks up a faraway website's MAC" | ARP finds the next hop on the local network; for faraway destinations that's usually the gateway |
| "An ARP broadcast is an IP packet sent to the subnet broadcast address" | ARP uses a local-network broadcast frame and isn't wrapped in IPv4 |
| "STALE means the neighbor can't be reached" | It only means the entry should be checked again |
| "The computer sends an ARP broadcast before every packet" | A saved entry is reused while it's still good |
