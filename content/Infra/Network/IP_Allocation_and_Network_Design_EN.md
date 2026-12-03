---
title: "IP Allocation and Network Design"
---

# IP Allocation and Network Design

中文版：[[IP_Allocation_and_Network_Design_ZH]] · Overview: [[Network_Overview_EN|Networking Overview]]

This note takes the administrator's view: where public addresses come from, how internal addresses are planned, how VLANs, static configuration and DHCP connect hosts to the network, and how enterprise and cluster networks are organized with Layer 3 switches, a DMZ and firewalls. Prefixes, masks and subnet calculations are in [[IPv4_Addressing_and_Subnetting_EN|IPv4 Addressing, Subnetting and Broadcast]].

## 1. Where public addresses come from

### 1.1 The allocation hierarchy

Public IPv4 addresses cannot be chosen freely; they are allocated through the global Internet number registry system. Simplified:

```text
IANA
  ↓
RIR (Regional Internet Registry)
  ↓
ISP / LIR / large organization
  ↓
Enterprises, data centers, end users
```

IANA (Internet Assigned Numbers Authority) coordinates the top-level Internet number resources worldwide, including IP address space. An RIR (Regional Internet Registry) runs registration and allocation for a region, and an LIR (Local Internet Registry) is a local registry. Real allocation chains may include intermediate layers such as national registries; not every user applies to an RIR directly. See [IANA number resources](https://www.iana.org/numbers).

| RIR | Main service region |
|---|---|
| RIPE NCC | Europe, the Middle East and parts of Central Asia |
| ARIN | The United States, Canada and parts of the Caribbean |
| APNIC | Asia-Pacific |
| LACNIC | Latin America and parts of the Caribbean |
| AFRINIC | Africa |

For example, ISPs, universities and large organizations in Europe usually obtain resources through the RIPE NCC system. Deutsche Telekom, Vodafone and O2 are examples of ISPs (Internet Service Providers). An ISP can sub-allocate its blocks to customers; with documentation addresses, that means assigning a customer `203.0.113.27` out of `203.0.113.0/24`.

### 1.2 Holding an address does not make it reachable

Having the right to use an address and others being able to reach it are two different things: traffic also needs upstream connectivity, route announcements and correct forwarding. How global routes are announced and chosen is in [[NAT_and_Internet_Routing_EN|NAT and Internet Routing]].

## 2. Planning internal addresses

IP allocation (address planning and assignment) for an internal network starts with four questions:

- Which networks are there?
- How many addresses does each one need?
- Which networks or devices must be isolated from each other?
- Which devices need Internet access?

An HPC/AI cluster (high-performance computing / artificial intelligence), for example, might reserve these pools within the private `10.0.0.0/8`:

| Purpose | Reserved block | Example subnets used from it |
|---|---|---|
| Management | `10.10.0.0/16` | `10.10.0.0/24` |
| Compute | `10.20.0.0/16` | `10.20.0.0/24`, `10.20.1.0/24`, `10.20.2.0/24` |
| Storage | `10.30.0.0/16` | `10.30.0.0/24` |
| Login / service | `10.40.0.0/24` | `10.40.0.0/24` |

A `/16` can serve as the planning pool for many `/24` subnets; it does not have to become one huge broadcast domain.

The plan should also record gateway addresses, fixed server addresses, DHCP ranges and DNS servers. Coordinate static addresses with DHCP pools so that no address is handed to two devices. Public-facing services can sit in a separate DMZ (section 5.1) and be exposed through public addresses or address translation.

## 3. VLANs: dividing switches into Layer 2 networks

A VLAN (Virtual Local Area Network) divides one or more physical switches into logical Layer 2 networks. Each VLAN is a separate broadcast domain: devices plugged into the same switch do not talk to each other directly just because they are physically close.

```text
Switch
├── VLAN 10 → Management → 10.10.0.0/24
├── VLAN 20 → Compute    → 10.20.0.0/24
└── VLAN 30 → Storage    → 10.30.0.0/24
```

| Concept | Layer | Boundary it defines |
|---|---|---|
| VLAN | L2, data link | The extent of Ethernet switching and broadcast |
| Subnet | L3, network | The extent of an IP address prefix |

Designs often use **one VLAN per IP subnet**, but they are different concepts, and no protocol forces a one-to-one mapping.

IP traffic between VLANs normally needs a router or a Layer 3 switch (section 5.2). If the goal is "management may reach the compute nodes, but compute nodes may not freely reach management services", access control has to be configured too; creating VLANs does not produce such rules.

## 4. How hosts get their network configuration

### 4.1 The four basic parameters

| Parameter | Example | Question it answers |
|---|---|---|
| IP address | `192.168.1.100` | Which address does this interface use? |
| Prefix / subnet mask | `/24` or `255.255.255.0` | Which addresses are in the directly connected subnet? |
| Default gateway | `192.168.1.1` | Which router gets traffic when no more specific route matches? |
| DNS server | `192.168.1.1` | Whom to ask for the address behind a name? |

DNS server and gateway can be the same address, because a home router may double as a DNS forwarder, or they can be completely different. The DNS server can even sit in another subnet, as long as there is a usable route and access is allowed. How these parameters are used when sending is covered in [[Routing_ARP_and_Switching_EN|Packet Delivery]] and [[DNS_and_Name_Resolution_EN|DNS and Name Resolution]].

### 4.2 Static IP: manual configuration

With static configuration, the administrator sets each parameter explicitly. For a compute node:

```text
IP Address:       10.20.0.10
Prefix:           /24
Default Gateway:  10.20.0.1
DNS Server:       10.10.0.53
```

Servers, router interfaces and switch management interfaces often need stable addresses. Here the DNS server is in the management subnet, so the compute node also needs a route to that subnet and a policy that allows DNS queries.

### 4.3 DHCP: automatic configuration

DHCP (Dynamic Host Configuration Protocol) lets hosts obtain their IP address, mask, gateway, DNS and other parameters automatically. The typical first exchange is called **DORA**:

```text
Client                          DHCP Server
  │── Discover: looking for a server ────→│
  │←─ Offer: an address and settings ─────│
  │── Request: asks to use the offer ────→│
  │←─ Acknowledge (ACK): lease confirmed ─│
```

A client that has just joined the network and has no address yet normally sends the initial discovery as a broadcast. What it receives is a time-limited **lease**, which it must renew later; renewal does not necessarily repeat all four steps, and not every DHCP message is a broadcast.

If the DHCP server is in another subnet, a DHCP relay usually forwards the requests to it. Routers do not simply spread local broadcasts to every network.

Obtaining an address only means the configuration step succeeded; the gateway, DNS, routing and firewalls can still affect later traffic.

## 5. Enterprise and cluster networks

### 5.1 A complete topology

Putting the address plan from section 2 and the VLANs from section 3 into an enterprise or HPC/AI cluster gives:

```text
                         Internet / other ASes
                                   │
                                  ISP
                                   │
                              Edge Router
                                   │
                            Firewall / NAT
                          ┌────────┴────────┐
                          │                 │
                         DMZ             Internal
                 public web / login         │
                                        L3 Switch
                           ┌────────────────┼────────────────┐
                           │                │                │
                        VLAN 10          VLAN 20          VLAN 30
                      Management         Compute          Storage
                     10.10.0.0/24     10.20.0.0/24     10.30.0.0/24
                           │                │                │
                      Admin Nodes       GPU Nodes         Storage
```

The edge router connects the site to external networks. "Firewall / NAT" in the diagram marks where those functions sit; they can live in one device or be spread over several.

A DMZ (Demilitarized Zone) is a separate network zone for public-facing services, with policy restricting its communication with the internal network. It does not mean "every machine uses a public IP directly"; services can also be exposed through NAT.

The compute `/16` pool reserved in section 2 can be split into more compute VLANs; the diagram shows only one `/24`, and the management and storage pools work the same way.

### 5.2 L3 switches and SVIs: where a VLAN's default gateway lives

An L3 switch (Layer 3 switch) can both switch at Layer 2 and route IP, for example forwarding IP packets between VLAN 10 and VLAN 20.

An SVI (Switched Virtual Interface) is the Layer 3 logical interface belonging to a VLAN. A Layer 3 switch might be configured with:

```text
SVI for VLAN 10: 10.10.0.1/24
SVI for VLAN 20: 10.20.0.1/24
SVI for VLAN 30: 10.30.0.1/24
```

The compute nodes in VLAN 20 can then use `10.20.0.1` as their default gateway. A gateway address can belong to an ordinary router interface or to an SVI on a Layer 3 switch; it is not necessarily the address of a separate small box.

The Layer 3 switch also needs suitable routes to other networks, such as a default route toward the edge, and the upstream devices need to know how to route back to these internal subnets. Setting a gateway on the hosts does not by itself make the whole path work.

### 5.3 Firewalls: a route is not permission

A firewall decides which traffic is allowed through and which is blocked. Policies can combine source and destination addresses, protocol, port, connection state and other conditions.

| Traffic | Example policy |
|---|---|
| Management → Compute | Allow SSH (TCP 22) from authorized admin hosts |
| Internet → Compute | Deny direct access |
| Internet → DMZ web server | Allow HTTPS (TCP 443) |

So communication usually needs all of these at once: working forward and return routes, a next hop that can deliver, a policy that allows it, and a service that is listening. Correct routing does not guarantee a working application. NAT only rewrites addresses and is not access control; see [[NAT_and_Internet_Routing_EN|NAT and Internet Routing]].

## 6. Deployment order: from address resources to hosts online

In a real deployment, the pieces above fit together in this order:

```text
Confirm legitimate public resources / choose internal private ranges
        ↓
Plan address pools and subnets
        ↓
Create VLANs; configure switches / routers / L3 switches
        ↓
Configure gateways, forward and return routes
        ↓
Configure DHCP or static addresses, and DNS
        ↓
Configure firewalls, NAT and upstream connectivity as needed
        ↓
Hosts obtain IP / prefix / gateway / DNS
```

Public address resources are managed by the IANA / RIR / ISP system; internal address planning is the administrator's job; hosts start communicating by these rules only after they receive their configuration.

## 7. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "A VLAN is a subnet" | A VLAN is a Layer 2 broadcast domain and a subnet a Layer 3 address range; designs often pair them one-to-one, but they are different concepts |
| "Creating subnets or VLANs isolates them" | Access control needs routing and firewall policy, configured separately |
| "If the hosts have a gateway, the whole path works" | The gateway needs routes onward, and upstream devices need return routes |
| "A DHCP lease means the Internet works" | Gateway, DNS, routing and firewalls can still fail |
| "Machines in a DMZ all use public IPs directly" | A DMZ is a policy-isolated zone; its services can also be exposed through NAT |
| "Once we hold a public block, others can reach it" | It also needs upstream connectivity, route announcements and correct forwarding |
