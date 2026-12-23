---
title: "IV-C-03 Ethernet Switching"
permalink: network/ethernet_switching_and_mac_tables_en
---

[[ethernet-switching-and-mac-tables_zh|IV-C-03 中文版]] · [[networking/packet-delivery/index|IV-C Packet delivery]] · [[network-overview_en|IV-A-01 Networking Overview]]

A **switch** is the box with many sockets that joins the devices of a local network together. An ordinary Ethernet switch works at Layer 2 (the local-network layer) and passes on data by hardware (MAC) address.

This page explains how a switch learns which device is behind which socket (**port**), how it passes on or copies (**floods**) frames, and how it differs from a router. How VLANs divide a switch is in [[vlans-and-inter-vlan-routing_en|IV-E-01 VLANs and Inter-VLAN Routing]]; how a host finds the MAC to put in a frame is in [[arp-and-neighbor-table_en|IV-C-02 ARP and the Neighbor Table]].

## 1. Learning: source MAC to port

A switch learns "which address is behind which port" by noting the **sender's MAC** on each frame that comes in, like a receptionist remembering which office each person walks out of. The result is the MAC address table, often called the CAM table (CAM = Content Addressable Memory):

```text
VLAN 10, MAC 02:00:00:00:00:10 → Port 1
VLAN 10, MAC 02:00:00:00:00:20 → Port 5
```

A frame's VLAN comes from the port it arrived on, or from its 802.1Q label (tag) on a link that carries several VLANs (a **trunk**); see [[vlan-tagging-and-switch-ports_en#2. How a switch forwards inside a VLAN|IV-E-02 VLAN Tagging, section 2]].

## 2. Forwarding by destination MAC

To pass a frame on, the switch looks at the **destination MAC**:

```mermaid
flowchart LR
    F["Destination MAC"] --> L["Look up that VLAN's MAC table"]
    L --> P["Choose the egress port"] --> O["Forward the frame"]
```

This lookup is one of two decisions a switch makes for every packet. The other is QoS classification (deciding its priority). Both, and the processing steps, buffers and queues behind them, are in [[ethernet-switch-internals_en#3. Parsing and the two decisions|IV-K-01 Inside an Ethernet Switch, section 3]].

## 3. Forwarding and flooding

| Destination MAC | What the switch does |
|---|---|
| Known in the VLAN's MAC table | Usually sends the frame out of that one port only |
| Broadcast (`ff:ff:ff:ff:ff:ff`) | Copies it to all the VLAN's other ports (floods it) |
| A single address it hasn't learned yet | Copies it to all the VLAN's other ports (floods it) |

Flooding stays inside the VLAN; that's what makes a VLAN one broadcast domain ([[ipv4-broadcast_en#3. How far a broadcast reaches|IV-B-03 IPv4 Broadcast, section 3]]).

## 4. MAC table and ARP table

The MAC table isn't built by running ARP for every IP address. The ARP table lives on computers and routers and pairs IP → MAC; the MAC table lives on switches and pairs VLAN + MAC → port. They solve different problems. All three tables used to send a packet are compared in [[packet-delivery_en#1. Three questions, three tables|IV-C-04 Packet Delivery, section 1]].

Going through an ordinary switch doesn't change the sender and destination MACs; routers do change them (see [[ip-forwarding-hop-by-hop_en#2. What changes at each router|IV-C-05 IP Forwarding, section 2]]).

## 5. Switch and router

```text
Switch → MAC → L2 → forwards Ethernet frames within one LAN / VLAN
Router → IP  → L3 → forwards packets between IP networks
```

## 6. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "A switch uses an ARP table to pass frames on" | An ordinary switch uses the MAC table; the ARP table pairs IP addresses with MACs |
| "A switch rewrites MAC addresses like a router" | An ordinary switch passes the frame on unchanged |
