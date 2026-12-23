---
title: "IV-E-01 VLANs and Routing"
permalink: network/vlans_and_inter_vlan_routing_en
---

[[vlans-and-inter-vlan-routing_zh|IV-E-01 中文版]] · [[networking/vlans/index|IV-E VLANs]] · [[network-overview_en|IV-A-01 Networking Overview]]

A **VLAN** lets one set of switches act as several separate local networks, like putting partitions in an open-plan office.

This page explains how VLANs split switches up, how a VLAN differs from an IP subnet, and how a routing switch (Layer 3 switch) with SVIs passes traffic between VLANs and serves as each VLAN's default gateway. Where VLANs sit in a whole site is in [[site-network-design_en#3. Topology|IV-G-01 Site Network Design, section 3]]; how a switch forwards frames inside one VLAN is in [[ethernet-switching-and-mac-tables_en|IV-C-03 Ethernet Switching]].

## 1. What a VLAN is

A VLAN (Virtual Local Area Network) divides one or more physical switches into separate local networks set up in software. Each VLAN is its own broadcast domain: a broadcast in one VLAN never reaches another (see [[ipv4-broadcast_en#3. How far a broadcast reaches|IV-B-03 IPv4 Broadcast, section 3]]): devices plugged into the same switch don't talk to each other directly just because they're physically close.

```text
Switch
├── VLAN 10 → Management → 10.10.0.0/24
├── VLAN 20 → Compute    → 10.20.0.0/24
└── VLAN 30 → Storage    → 10.30.0.0/24
```

How a frame carries its VLAN number from switch to switch (the 802.1Q tag), and how access and trunk ports are set up, is in [[vlan-tagging-and-switch-ports_en|IV-E-02 VLAN Tagging and Switch Ports]].

## 2. VLAN and subnet are different concepts

| Concept | Layer | Boundary it defines |
|---|---|---|
| VLAN | L2, the local network | How far frames are switched and broadcasts reach |
| Subnet | L3, the IP network | Which addresses belong to one IP range (prefix) |

Networks are often designed with **one VLAN per IP subnet**, but they're different things, and nothing forces them to match one-to-one. Two computers only talk directly when both match: the same VLAN *and* the same subnet; what fails when only one matches is in [[vlan-tagging-and-switch-ports_en#3. Direct traffic needs the same VLAN and the same subnet|IV-E-02 VLAN Tagging, section 3]].

## 3. Routing between VLANs: L3 switches and SVIs

IP traffic between VLANs normally needs a router or a Layer 3 switch.

An L3 switch (Layer 3 switch) is a switch that can also route IP, for example passing IP packets between VLAN 10 and VLAN 20.

An **SVI** (Switched Virtual Interface) is a VLAN's virtual routing connection on such a switch: the switch's "door" into that VLAN, with its own IP address. A Layer 3 switch might be set up with:

```text
SVI for VLAN 10: 10.10.0.1/24
SVI for VLAN 20: 10.20.0.1/24
SVI for VLAN 30: 10.30.0.1/24
```

The compute machines in VLAN 20 can then use `10.20.0.1` as their default gateway. A gateway address can belong to an ordinary router or to an SVI on a Layer 3 switch; it doesn't have to be a separate box. What a default gateway is for a host is in [[routing-tables-and-route-selection_en#3. Default route and default gateway|IV-C-01 Routing Tables, section 3]].

## 4. Routes beyond the SVI

The Layer 3 switch also needs routes to other networks, such as a default route toward the edge router, and the devices further up need to know the way back to these internal subnets. Setting a gateway on the computers doesn't by itself make the whole path work.

```mermaid
flowchart LR
    N["Compute node 10.20.0.10"] -->|"default gateway"| SVI["SVI 10.20.0.1 on the L3 switch"]
    SVI -->|"default route toward the edge"| E["Edge router"]
    E -->|"return route to 10.20.0.0/24"| SVI
```

## 5. VLANs are not access control

Separate VLANs keep local traffic apart, but creating them doesn't make any rule about which computers may talk once an L3 switch routes between them. That's the firewall's job; see [[firewalls-and-dmz_en#5. Subnets and VLANs do not isolate by themselves|IV-F-01 Firewalls, section 5]].

## 6. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "A VLAN is a subnet" | A VLAN is a separate local network (Layer 2) and a subnet is a range of IP addresses (Layer 3); they're often paired one-to-one, but they're different things |
| "If the computers have a gateway, the whole path works" | The gateway needs routes onward, and the devices further up need routes back |
| "A gateway is always a separate router box" | It can be an SVI on a Layer 3 switch |
