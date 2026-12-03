---
title: "NAT and Internet Routing"
---

# NAT and Internet Routing: From a Private Network to the Global Internet

中文版：[[NAT_and_Internet_Routing_ZH]] · Overview: [[Network_Overview_EN|Networking Overview]]

This note explains how private IPv4 hosts reach the Internet through NAT / PAT, how return traffic finds its way back to the original host, and how, once traffic enters an ISP, autonomous systems, ASNs and BGP make the world's networks reachable from each other. How hosts and routers forward hop by hop is in [[Routing_ARP_and_Switching_EN|Packet Delivery]]; where public addresses come from is in [[IP_Allocation_and_Network_Design_EN|IP Allocation and Network Design]].

Examples use the computer `192.168.1.100`, the home router's public address `203.0.113.27` and the server `198.51.100.80` (the last two are documentation addresses).

## 1. NAT: how private addresses reach the Internet

### 1.1 Why home networks use NAT

Home hosts usually have private IPv4 addresses, which cannot be routed on the public Internet. When they access public IPv4 services, the edge device typically translates the internal source address into an address that is routable upstream.

NAT (Network Address Translation) is the umbrella term for address translation, which can be used in different directions and scenarios. The most common case is **outbound source address translation**. Suppose the computer connects to the server on TCP port 443:

```text
Before: 192.168.1.100:50000 → 198.51.100.80:443
After:  203.0.113.27:62001  → 198.51.100.80:443
```

The server, and the Internet in general, see the source address `203.0.113.27`, not `192.168.1.100`. This source NAT does not change the destination server address.

NAT is not a step every router must perform. Two private subnets with correct routes between them communicate directly, and networks with globally routable addresses can be routed directly. The home default gateway, edge router and NAT device are often the same box.

### 1.2 PAT: many hosts sharing one address

When TCP/UDP ports are translated as well, this is usually called PAT (Port Address Translation), also known as NAPT. What most home routers actually do is PAT.

| Internal endpoint | Translated endpoint |
|---|---|
| Laptop `192.168.1.10:50000` | `203.0.113.27:61001` |
| Phone `192.168.1.20:50000` | `203.0.113.27:61002` |
| Mac `192.168.1.30:50000` | `203.0.113.27:61003` |

Even though the three devices happen to use the same source port, different external ports keep them apart. That is how many devices can share one public IPv4 address. Ports are not necessarily changed every time; whether they are kept depends on the device's mapping policy and on conflicts.

### 1.3 How return traffic finds the original computer

The edge device keeps NAT mappings and connection state: the NAT table. For the connection in section 1.1, simplified:

```text
TCP: 192.168.1.100:50000 ↔ 203.0.113.27:62001
```

When the server replies:

```text
198.51.100.80:443 → 203.0.113.27:62001
                         ↓ look up the mapping, translate back
198.51.100.80:443 → 192.168.1.100:50000
                         ↓ internal routing / ARP / switching
                      the original computer
```

Real implementations take the transport protocol, addresses, ports and other connection details into account; a destination port number alone does not identify every connection.

### 1.4 Inbound connections, firewalls and CGNAT

When an outside host opens a new connection, there is no existing mapping. It usually needs port forwarding or another inbound mapping, plus firewall rules that allow the traffic. **NAT and firewalls are different functions**: address translation is not complete access control (firewall policy is covered in [[IP_Allocation_and_Network_Design_EN|IP Allocation and Network Design]]).

Providers sometimes add another layer of shared address translation upstream of the home router: CGNAT (carrier-grade NAT). The IPv4 address on a router's WAN port is therefore not necessarily a dedicated public address; the main example in these notes assumes the home edge uses one public address directly.

## 2. ISPs and the global Internet

### 2.1 What happens inside the ISP

The edge router hands the packet to the provider's network:

```text
Home router → ISP access router → ISP backbone → other networks → destination data center
```

An ISP runs many routers. They too forward hop by hop by destination address and forwarding table, and may eventually hand the packet to another provider, a cloud provider or a content provider.

### 2.2 AS and ASN

No single organization controls the Internet; it is made of a large number of independently run networks connected to each other.

An AS (Autonomous System) is a set of networks under one administration with one routing policy. It may belong to an ISP, a cloud provider, a university, a large enterprise or a content provider.

An ASN (Autonomous System Number) identifies an AS, and BGP uses it to tell networks apart. One organization can run several ASes; home users normally use their ISP's connection and do not run an AS themselves.

### 2.3 BGP exchanges reachability

BGP (Border Gateway Protocol) exchanges the reachability and path attributes of IP prefixes between autonomous systems; it can also distribute such routing information within an AS.

Conceptually, a network tells its neighbors: "these IP prefixes can be reached through me." The other networks choose paths according to their own policy and then build the routes used for forwarding. BGP does not guarantee that the chosen path is the shortest in geographic distance or latency. See [RFC 4271](https://www.rfc-editor.org/rfc/rfc4271).

Keep two processes apart:

```text
Learning paths: BGP and other routing protocols exchange information → routes are selected → forwarding tables are installed
Sending data:   an ordinary IP packet arrives → the existing forwarding table is consulted → it goes to the next hop
```

So packets do not first pass through some device called "BGP", and BGP is not consulted on the fly for each request. ISPs can also use other routing mechanisms internally, and not every router does the same BGP work.

### 2.4 Why the Internet routes by prefix

A router does not need a separate route for every address in a network. A single route for `8.8.8.0/24` can stand for the whole block instead of listing `8.8.8.1`, `8.8.8.2` and so on. This only illustrates prefix notation; it does not show live Internet routes.

That is the value of network addresses and prefixes: they organize huge numbers of destination addresses into manageable routing ranges. A host's connected `/24` route and the prefix routes of the Internet share the same basic idea and the same longest prefix match.

## 3. A packet's full trip across the Internet

Putting the pieces together:

```text
Computer 192.168.1.100
 │  route lookup: destination not in the local subnet → default gateway
 ↓
Home router (default gateway)
 │  NAT: source address becomes 203.0.113.27
 ↓
ISP access router → ISP backbone
 │  hop-by-hop forwarding table lookups; inter-AS paths were learned beforehand via BGP
 ↓
Other ASes
 ↓
Destination ISP / data center
 ↓
Destination network's router → destination subnet → server 198.51.100.80
```

On the way back, the server sends its response to `203.0.113.27`. It crosses the Internet to the home router, which uses its NAT mapping to tell which internal host the traffic belongs to, translates it back to `192.168.1.100` and delivers it. The forward and return paths across the Internet need not be the same, but the reply must come back to the edge device that holds the NAT state. The complete steps of one request, from DNS lookup to response, are in the [[Network_Overview_EN|Networking Overview]].

## 4. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "Reaching the Internet always requires NAT" | NAT is used only where translation is needed; networks with globally routable addresses can be routed directly |
| "NAT is a firewall" | NAT rewrites addresses / ports; a firewall enforces access policy |
| "NAT tells connections apart by port number alone" | Implementations combine protocol, addresses, ports and other connection details |
| "The address on a router's WAN port is always a dedicated public IP" | The provider may run another layer of CGNAT |
| "BGP is a stop every packet passes through" | BGP learns routes; packets are forwarded hop by hop using forwarding tables |
| "BGP always picks the shortest or fastest path" | BGP chooses by policy and path attributes, with no guarantee on distance or latency |
| "Internet routers remember every IP address" | Routes are organized by prefix; one route stands for a whole block of addresses |
