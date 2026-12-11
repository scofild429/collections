---
title: "Firewalls and DMZs: Deciding Which Traffic Is Allowed"
---

# Firewalls and DMZs: Deciding Which Traffic Is Allowed

中文版：[[Firewalls_and_DMZ_ZH]] · Overview: [[Network_Overview_EN|Networking Overview]]

Routing decides where a packet can go; a firewall decides whether it may. This note covers firewall policy, why a working route is not permission, why NAT is not access control, what a DMZ is, and why subnets and VLANs alone do not isolate anything. Where these functions sit in a site is in [[Site_Network_Design_EN#3. Topology|Site Network Design, section 3]].

## 1. What a firewall decides

A firewall decides which traffic is allowed through and which is blocked. Policies can combine source and destination addresses, protocol, port, connection state and other conditions.

| Traffic | Example policy |
|---|---|
| Management → Compute | Allow SSH (TCP 22) from authorized admin hosts |
| Internet → Compute | Deny direct access |
| Internet → DMZ web server | Allow HTTPS (TCP 443) |

The same decisions can also be made on each Linux host; opening and closing ports there with UFW or firewalld is in [[Linux_Firewall_UFW_and_firewalld_EN|Firewall: UFW or firewalld]].

## 2. A route is not permission

Communication usually needs all of these at once:

| Condition | Explained in |
|---|---|
| Working forward and return routes | [[Routing_Tables_and_Route_Selection_EN\|Routing Tables]], [[VLANs_and_Inter_VLAN_Routing_EN#4. Routes beyond the SVI\|VLANs §4]] |
| A next hop that can deliver | [[ARP_and_Neighbor_Table_EN\|ARP]], [[Packet_Delivery_EN\|Packet Delivery]] |
| A policy that allows it | Section 1 |
| A service that is listening | [[Network_Building_Blocks_EN#4. Ports, TCP and UDP\|Building Blocks §4]] |

Correct routing does not guarantee a working application.

## 3. NAT is not access control

NAT rewrites addresses and ports; a firewall enforces access policy. **They are different functions**, even when one box performs both. Address translation alone is not complete access control: an inbound connection needs both a NAT mapping (such as port forwarding) and a firewall rule that allows it; see [[NAT_and_PAT_EN#5. Inbound connections and port forwarding|NAT and PAT, section 5]].

## 4. The DMZ

A DMZ (Demilitarized Zone) is a separate network zone for public-facing services, such as a public web server or login node, with policy restricting its communication with the internal network.

It does not mean "every machine uses a public IP directly"; services can also be exposed through NAT.

## 5. Subnets and VLANs do not isolate by themselves

Creating subnets or VLANs does not produce access rules. Subnets divide address space ([[IPv4_Subnetting_and_CIDR_EN#1. Why subnets|Subnetting, section 1]]) and VLANs divide Layer 2 broadcast domains ([[VLANs_and_Inter_VLAN_Routing_EN#1. What a VLAN is|VLANs, section 1]]); isolation also needs routing and firewall configuration. For example, "management may reach the compute nodes, but compute nodes may not freely reach management services" is a firewall policy (the first row of the table in section 1, plus a deny rule in the other direction), not something a VLAN does.

## 6. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "NAT is a firewall" | NAT rewrites addresses / ports; a firewall enforces access policy |
| "Creating subnets or VLANs isolates them" | Access control needs routing and firewall policy, configured separately |
| "Machines in a DMZ all use public IPs directly" | A DMZ is a policy-isolated zone; its services can also be exposed through NAT |
| "If the route is right, the application works" | Policy, return routes, next-hop delivery and a listening service are needed too |
