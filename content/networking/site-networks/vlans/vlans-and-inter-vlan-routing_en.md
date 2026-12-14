---
title: "IV.F.01 VLANs and Inter-VLAN Routing: L3 Switches and SVIs"
permalink: network/vlans_and_inter_vlan_routing_en
---

[[vlans-and-inter-vlan-routing_zh|IV.F.01 中文版]] · [[networking/site-networks/vlans/index|IV.F.00 VLANs]] · [[network-overview_en|IV.B.01 Networking Overview]]

This note explains how VLANs divide switches into separate Layer 2 networks, how a VLAN differs from an IP subnet, and how a Layer 3 switch with SVIs routes between VLANs and acts as each VLAN's default gateway. Where VLANs sit in a whole site is in [[site-network-design_en#3. Topology|IV.D.01 Site Network Design, section 3]]; how a switch forwards frames inside one VLAN is in [[ethernet-switching-and-mac-tables_en|IV.B.06 Ethernet Switching]].

## 1. What a VLAN is

A VLAN (Virtual Local Area Network) divides one or more physical switches into logical Layer 2 networks. Each VLAN is a separate broadcast domain (see [[ipv4-broadcast_en#3. How far a broadcast reaches|IV.A.03 IPv4 Broadcast, section 3]]): devices plugged into the same switch do not talk to each other directly just because they are physically close.

```text
Switch
├── VLAN 10 → Management → 10.10.0.0/24
├── VLAN 20 → Compute    → 10.20.0.0/24
└── VLAN 30 → Storage    → 10.30.0.0/24
```

How a frame carries its VLAN from switch to switch (the 802.1Q tag), and how access and trunk ports are configured, is in [[vlan-tagging-and-switch-ports_en|IV.F.03 VLAN Tagging and Switch Ports]].

## 2. VLAN and subnet are different concepts

| Concept | Layer | Boundary it defines |
|---|---|---|
| VLAN | L2, data link | The extent of Ethernet switching and broadcast |
| Subnet | L3, network | The extent of an IP address prefix |

Designs often use **one VLAN per IP subnet**, but they are different concepts, and no protocol forces a one-to-one mapping. Two hosts talk directly only when both match, the same VLAN *and* the same subnet; what fails when only one matches is in [[vlan-tagging-and-switch-ports_en#3. Direct traffic needs the same VLAN and the same subnet|IV.F.03 VLAN Tagging, section 3]].

## 3. Routing between VLANs: L3 switches and SVIs

IP traffic between VLANs normally needs a router or a Layer 3 switch.

An L3 switch (Layer 3 switch) can both switch at Layer 2 and route IP, for example forwarding IP packets between VLAN 10 and VLAN 20.

An SVI (Switched Virtual Interface) is the Layer 3 logical interface belonging to a VLAN. A Layer 3 switch might be configured with:

```text
SVI for VLAN 10: 10.10.0.1/24
SVI for VLAN 20: 10.20.0.1/24
SVI for VLAN 30: 10.30.0.1/24
```

The compute nodes in VLAN 20 can then use `10.20.0.1` as their default gateway. A gateway address can belong to an ordinary router interface or to an SVI on a Layer 3 switch; it is not necessarily the address of a separate small box. What a default gateway is for a host is in [[routing-tables-and-route-selection_en#3. Default route and default gateway|IV.B.03 Routing Tables, section 3]].

## 4. Routes beyond the SVI

The Layer 3 switch also needs suitable routes to other networks, such as a default route toward the edge, and the upstream devices need to know how to route back to these internal subnets. Setting a gateway on the hosts does not by itself make the whole path work.

```mermaid
flowchart LR
    N["Compute node 10.20.0.10"] -->|"default gateway"| SVI["SVI 10.20.0.1 on the L3 switch"]
    SVI -->|"default route toward the edge"| E["Edge router"]
    E -->|"return route to 10.20.0.0/24"| SVI
```

## 5. VLANs are not access control

Separate VLANs keep Layer 2 traffic apart, but creating them does not produce any rule about which hosts may talk once an L3 switch routes between them. That is firewall policy; see [[firewalls-and-dmz_en#5. Subnets and VLANs do not isolate by themselves|IV.G.01 Firewalls, section 5]].

## 6. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "A VLAN is a subnet" | A VLAN is a Layer 2 broadcast domain and a subnet a Layer 3 address range; designs often pair them one-to-one, but they are different concepts |
| "If the hosts have a gateway, the whole path works" | The gateway needs routes onward, and upstream devices need return routes |
| "A gateway is always a separate router box" | It can be an SVI on a Layer 3 switch |
