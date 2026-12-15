---
title: "IV-H-01 Firewalls and DMZs"
permalink: network/firewalls_and_dmz_en
---

[[firewalls-and-dmz_zh|IV-H-01 中文版]] · [[networking/firewalls/index|IV-H Firewalls]] · [[network-overview_en|IV-A-01 Networking Overview]]

Routing decides where a packet *can* go; a **firewall** decides whether it *may*. Think of roads and a security guard: a road to the building doesn't mean the guard will let you in. This page covers firewall rules, why a working route isn't permission, why NAT isn't access control, what a DMZ is and why subnets and VLANs on their own don't keep anything apart. Where these functions sit in a site is in [[site-network-design_en#3. Topology|IV-E-01 Site Network Design, section 3]].

## 1. What a firewall decides

A firewall decides which traffic is let through and which is blocked. Its rules (its **policy**) can combine sender and destination addresses, protocol, port, whether the traffic belongs to an existing connection and other conditions.

| Traffic | Example policy |
|---|---|
| Management → Compute | Allow remote login (SSH, TCP 22) from approved admin machines |
| Internet → Compute | Block direct access |
| Internet → DMZ web server | Allow secure web traffic (HTTPS, TCP 443) |

The same decisions can also be made on each Linux machine; opening and closing ports there with UFW or firewalld is in [[linux-firewall-ufw-and-firewalld_en|IV-H-02 Firewall: UFW or firewalld]].

## 2. A route is not permission

For two machines to talk, you usually need all of these at once:

| Condition | Explained in |
|---|---|
| Working routes there and back | [[routing-tables-and-route-selection_en\|IV-C-01 Routing Tables]], [[vlans-and-inter-vlan-routing_en#4. Routes beyond the SVI\|IV-G-01 VLANs §4]] |
| A next device on the way that can deliver | [[arp-and-neighbor-table_en\|IV-C-03 ARP]], [[packet-delivery_en\|IV-C-05 Packet Delivery]] |
| Rules that allow it | Section 1 |
| A service that's running and listening | [[network-building-blocks_en#4. Ports, TCP and UDP\|IV-A-02 Building Blocks §4]] |

So correct routing alone doesn't mean the program will work.

## 3. NAT is not access control

NAT swaps addresses and ports; a firewall enforces access rules. **They're different jobs**, even when one box does both. Swapping addresses on its own isn't proper access control: a connection coming in from outside needs both a NAT entry (such as port forwarding) and a firewall rule that allows it; see [[nat-and-pat_en#5. Inbound connections and port forwarding|IV-D-02 NAT and PAT, section 5]].

## 4. The DMZ

A **DMZ** (Demilitarized Zone) is a separate part of the network for services the public can reach, such as a public web server or a login machine. Rules limit what it can do with the internal network, like a shop's front counter that customers can reach but that has no door into the back office.

It doesn't mean "every machine uses a public IP directly"; services can also be made reachable through NAT.

## 5. Subnets and VLANs do not isolate by themselves

Creating subnets or VLANs doesn't create any access rules. Subnets split up the addresses ([[ipv4-subnetting-and-cidr_en#1. Why subnets|IV-B-02 Subnetting, section 1]]) and VLANs split the local network into separate parts ([[vlans-and-inter-vlan-routing_en#1. What a VLAN is|IV-G-01 VLANs, section 1]]); keeping them apart also needs routing and firewall settings. For example, "management may reach the compute machines, but compute machines may not freely reach management services" is a firewall rule (the first row of the table in section 1, plus a block rule the other way), not something a VLAN does.

## 6. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "NAT is a firewall" | NAT swaps addresses / ports; a firewall enforces access rules |
| "Creating subnets or VLANs keeps them apart" | Access control needs routing and firewall rules, set up separately |
| "Machines in a DMZ all use public IPs directly" | A DMZ is a zone kept apart by rules; its services can also be reached through NAT |
| "If the route is right, the program works" | You also need rules that allow it, a route back, delivery to the next device and a running service |
