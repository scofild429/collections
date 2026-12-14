---
title: "IV.D.01 Designing a Site Network: Address Plan, Topology and Deployment Order"
permalink: network/site_network_design_en
---

[[site-network-design_zh|IV.D.01 中文版]] · [[networking/site-networks/design/index|IV.D.00 Site network design]] · [[network-overview_en|IV.B.01 Networking Overview]]

This note takes the administrator's view of a whole site, such as an enterprise or an HPC/AI (high-performance computing / artificial intelligence) cluster: how internal addresses are planned, how the pieces are arranged into one topology, and in what order a site is brought online. Each building block it uses has its own note: [[vlans-and-inter-vlan-routing_en|IV.F.01 VLANs]], [[host-network-configuration-and-dhcp_en|IV.E.01 host configuration and DHCP]], [[firewalls-and-dmz_en|IV.G.01 firewalls and DMZs]], [[nat-and-pat_en|IV.C.02 NAT]] and [[public-ip-allocation_en|IV.C.01 public IP allocation]]. Subnet arithmetic is in [[ipv4-subnetting-and-cidr_en|IV.A.02 IPv4 Subnetting and CIDR]].

## 1. Four planning questions

IP allocation (address planning and assignment) for an internal network starts with four questions:

1. Which networks are there?
2. How many addresses does each one need?
3. Which networks or devices must be isolated from each other?
4. Which devices need Internet access?

## 2. An address plan for an HPC and AI cluster

A cluster might reserve these pools within the private `10.0.0.0/8`:

| Purpose | Reserved block | Example subnets used from it |
|---|---|---|
| Management | `10.10.0.0/16` | `10.10.0.0/24` |
| Compute | `10.20.0.0/16` | `10.20.0.0/24`, `10.20.1.0/24`, `10.20.2.0/24` |
| Storage | `10.30.0.0/16` | `10.30.0.0/24` |
| Login / service | `10.40.0.0/24` | `10.40.0.0/24` |

A `/16` can serve as the planning pool for many `/24` subnets; it does not have to become one huge broadcast domain.

The plan should also record:

- gateway addresses,
- fixed server addresses,
- DHCP ranges,
- DNS servers.

Coordinate static addresses with DHCP pools so that no address is handed to two devices; see [[host-network-configuration-and-dhcp_en|IV.E.01 Host Configuration and DHCP]]. Public-facing services can sit in a separate DMZ and be exposed through public addresses or address translation; see [[firewalls-and-dmz_en#4. The DMZ|IV.G.01 Firewalls, section 4]].

## 3. Topology

Putting the address plan into an enterprise or cluster network gives:

```mermaid
flowchart TD
    INET["Global Internet / other ASes"] -->|"ASes exchange prefix reachability via BGP"| ISP["ISP"]
    ISP -->|"public IP assigned to the edge"| EDGE["Edge router"]
    EDGE --> FW["Firewall / NAT"]
    FW --> DMZ["DMZ: public web / login"]
    FW -->|"Internal, private network"| L3["L3 switch: SVIs act as each VLAN's default gateway"]
    L3 --> V10["VLAN 10 Management 10.10.0.0/24"]
    L3 --> V20["VLAN 20 Compute 10.20.0.0/24"]
    L3 --> V30["VLAN 30 Storage 10.30.0.0/24"]
    V10 --> A["Admin Nodes"]
    V20 --> G["GPU Nodes"]
    V30 --> S["Storage"]
```

| Element | Role in this design | Detail |
|---|---|---|
| ISP and other ASes | Carry traffic between this site and the rest of the Internet | [[internet-routing-isps-as-and-bgp_en\|IV.C.03 Internet Routing]] |
| Edge router | Connects the site to external networks | [[ip-forwarding-hop-by-hop_en\|IV.B.08 IP Forwarding]] |
| Firewall / NAT | Marks where those functions sit; they can live in one device or be spread over several | [[firewalls-and-dmz_en\|IV.G.01 Firewalls]], [[nat-and-pat_en\|IV.C.02 NAT]] |
| DMZ | Separate zone for public-facing services | [[firewalls-and-dmz_en#4. The DMZ\|IV.G.01 Firewalls, section 4]] |
| L3 switch with SVIs | Routes between the VLANs and gives each VLAN its gateway | [[vlans-and-inter-vlan-routing_en#3. Routing between VLANs: L3 switches and SVIs\|IV.F.01 VLANs, section 3]] |
| VLANs 10 / 20 / 30 | One VLAN per subnet, as is usual | [[vlans-and-inter-vlan-routing_en#2. VLAN and subnet are different concepts\|IV.F.01 VLANs, section 2]] |
| Access switches below each VLAN | Forward frames by MAC | [[ethernet-switching-and-mac-tables_en\|IV.B.06 Ethernet Switching]] |

The compute `/16` pool reserved in section 2 can be split into more compute VLANs; the diagram shows only one `/24`, and the management and storage pools work the same way.

The compute and storage networks of a large HPC or AI cluster are usually built as a leaf-spine fabric; how that fabric spreads traffic over its parallel paths, and where congestion comes from, is in [[data-center-fabric_en|IV.J.02 Data Center Fabric]].

A home network is a reduced version of this design: one box acts as edge router, NAT, firewall, switch and access point.

## 4. Deployment order

In a real deployment, the pieces fit together in this order:

```mermaid
flowchart TD
    D0["IANA / RIR: allocate public address resources"] --> D1
    D1["ISP / large organization: receives public IP prefixes"] --> D2
    D2["Confirm legitimate public resources / choose internal private ranges"] --> D3
    D3["Plan address pools and subnets"] --> D4
    D4["Create VLANs, configure switches / routers / L3 switches"] --> D5
    D5["Configure gateways, forward and return routes"] --> D6
    D6["Configure DHCP or static addresses, and DNS"] --> D7
    D7["Configure firewalls, NAT and upstream connectivity as needed"] --> D8
    D8["Hosts obtain IP / prefix / gateway / DNS"]
```

| Step | Who is responsible | Detail |
|---|---|---|
| Public address resources | The IANA / RIR / ISP system | [[public-ip-allocation_en\|IV.C.01 Public IP Allocation]] |
| Internal address plan, VLANs, routes, DHCP, DNS, firewall, NAT | The administrator | Sections 1–3, and the notes linked there |
| Using the configuration | Hosts, which start communicating by these rules only after they receive it | [[packet-delivery_en\|IV.B.07 Packet Delivery]] |
