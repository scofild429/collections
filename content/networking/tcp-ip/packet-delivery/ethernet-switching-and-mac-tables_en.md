---
title: "IV.B.06 Ethernet Switching and the MAC Address Table"
permalink: network/ethernet_switching_and_mac_tables_en
---

[[ethernet-switching-and-mac-tables_zh|IV.B.06 中文版]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 Packet delivery]] · [[network-overview_en|IV.B.01 Networking Overview]]

An ordinary Ethernet switch works mainly at L2 (the data link layer) and forwards frames by MAC address. This note explains how a switch learns where each MAC lives, how it forwards and floods frames, and how it differs from a router. How VLANs divide a switch is in [[vlans-and-inter-vlan-routing_en|IV.F.01 VLANs and Inter-VLAN Routing]]; how a host finds the MAC to put in a frame is in [[arp-and-neighbor-table_en|IV.B.05 ARP and the Neighbor Table]].

## 1. Learning: source MAC to port

A switch learns "which address sits behind which ingress port" from each frame's **source MAC**, building the MAC address table, often called the CAM table (CAM = Content Addressable Memory):

```text
VLAN 10, MAC 02:00:00:00:00:10 → Port 1
VLAN 10, MAC 02:00:00:00:00:20 → Port 5
```

The VLAN of a frame comes from the port it arrived on, or from its 802.1Q tag on a trunk; see [[vlan-tagging-and-switch-ports_en#2. How a switch forwards inside a VLAN|IV.F.03 VLAN Tagging, section 2]].

## 2. Forwarding by destination MAC

To forward, the switch looks at the **destination MAC**:

```mermaid
flowchart LR
    F["Destination MAC"] --> L["Look up that VLAN's MAC table"]
    L --> P["Choose the egress port"] --> O["Forward the frame"]
```

This lookup is one of two decisions a switch makes for every packet. The other, QoS classification, and the pipeline, buffers and queues behind both are in [[ethernet-switch-internals_en#3. Parsing and the two decisions|IV.J.01 Inside an Ethernet Switch, section 3]].

## 3. Forwarding and flooding

| Destination MAC | What the switch does |
|---|---|
| Known in the VLAN's MAC table | Usually sends the frame out only on that port |
| Broadcast (`ff:ff:ff:ff:ff:ff`) | Floods it to the VLAN's other forwarding ports |
| Unknown unicast | Floods it to the VLAN's other forwarding ports |

Flooding stays inside the VLAN; that is what makes a VLAN a broadcast domain ([[ipv4-broadcast_en#3. How far a broadcast reaches|IV.A.03 IPv4 Broadcast, section 3]]).

## 4. MAC table and ARP table

The MAC table is not built by running ARP for every IP. The ARP table lives on hosts and routers and maps IP → MAC; the MAC table lives on switches and maps VLAN + MAC → port. They solve different problems; all three tables used to send a packet are compared in [[packet-delivery_en#1. Three questions, three tables|IV.B.07 Packet Delivery, section 1]].

Passing through an ordinary Layer 2 switch does not rewrite the source and destination MACs; routers do (see [[ip-forwarding-hop-by-hop_en#2. What changes at each router|IV.B.08 IP Forwarding, section 2]]).

## 5. Switch and router

```text
Switch → MAC → L2 → forwards Ethernet frames within one LAN / VLAN
Router → IP  → L3 → forwards packets between IP networks
```

## 6. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "A switch's ARP table drives Layer 2 forwarding" | Ordinary Layer 2 forwarding uses the MAC table; the ARP table maps IPs to MACs |
| "A switch rewrites MAC addresses like a router" | An ordinary Layer 2 switch forwards the frame unchanged |
