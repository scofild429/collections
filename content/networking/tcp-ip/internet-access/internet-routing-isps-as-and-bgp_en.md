---
title: "IV.C.03 Internet Routing: ISPs, Autonomous Systems and BGP"
permalink: network/internet_routing_isps_as_and_bgp_en
---

[[internet-routing-isps-as-and-bgp_zh|IV.C.03 中文版]] · [[networking/tcp-ip/internet-access/index|IV.C.00 Internet access]] · [[network-overview_en|IV.B.01 Networking Overview]]

Once a packet leaves the home or company edge, it enters a provider's network and, usually, several other independently run networks. This note explains what happens inside the ISP, what autonomous systems and ASNs are, how BGP makes the world's networks reachable from each other, and why the Internet routes by prefix. How each router forwards a packet is in [[ip-forwarding-hop-by-hop_en|IV.B.08 IP Forwarding Hop by Hop]]; where public addresses come from is in [[public-ip-allocation_en|IV.C.01 Public IP Allocation]].

## 1. Inside the ISP

The edge router hands the packet to the provider's network:

```mermaid
flowchart LR
    H["Home router"] --> A["ISP access router"] --> B["ISP backbone"] --> O["Other networks"] --> D["Destination data center"]
```

An ISP runs many routers. They too forward hop by hop by destination address and forwarding table, and may eventually hand the packet to another provider, a cloud provider or a content provider.

## 2. Autonomous systems and ASNs

No single organization controls the Internet; it is made of a large number of independently run networks connected to each other.

| Term | Meaning |
|---|---|
| AS (Autonomous System) | A set of networks under one administration with one routing policy. It may belong to an ISP, a cloud provider, a university, a large enterprise or a content provider |
| ASN (Autonomous System Number) | Identifies an AS; BGP uses it to tell networks apart |

One organization can run several ASes; home users normally use their ISP's connection and do not run an AS themselves.

## 3. BGP exchanges reachability

BGP (Border Gateway Protocol) exchanges the reachability and path attributes of IP prefixes between autonomous systems; it can also distribute such routing information within an AS.

Conceptually, a network tells its neighbors: "these IP prefixes can be reached through me." The other networks choose paths according to their own policy and then build the routes used for forwarding. BGP does not guarantee that the chosen path is the shortest in geographic distance or latency. See [RFC 4271](https://www.rfc-editor.org/rfc/rfc4271).

```mermaid
flowchart LR
    X["AS of the destination network"] -->|"announces: 198.51.100.0/24 is reachable through me"| Y["Neighbor AS"]
    Y -->|"passes the route on, per its policy"| Z["ISP of the home user"]
```

BGP learns routes; it is not a stop that packets pass through, and it is not consulted on the fly for each request. The difference between learning routes and forwarding packets is in [[ip-forwarding-hop-by-hop_en#4. Learning routes vs forwarding packets: RIB and FIB|IV.B.08 IP Forwarding, section 4]]. ISPs can also use other routing mechanisms internally, and not every router does the same BGP work.

## 4. Why the Internet routes by prefix

A router does not need a separate route for every address in a network. A single route for `8.8.8.0/24` can stand for the whole block instead of listing `8.8.8.1`, `8.8.8.2` and so on. This only illustrates prefix notation; it does not show live Internet routes.

That is the value of network addresses and prefixes ([[ipv4-subnetting-and-cidr_en#3. Network, host and broadcast addresses|IV.A.02 Subnetting, section 3]]): they organize huge numbers of destination addresses into manageable routing ranges. A host's connected `/24` route and the prefix routes of the Internet share the same basic idea and the same longest prefix match ([[routing-tables-and-route-selection_en#5. Longest prefix match|IV.B.03 Routing Tables, section 5]]).

## 5. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "BGP is a stop every packet passes through" | BGP learns routes; packets are forwarded hop by hop using forwarding tables |
| "BGP always picks the shortest or fastest path" | BGP chooses by policy and path attributes, with no guarantee on distance or latency |
| "Internet routers remember every IP address" | Routes are organized by prefix; one route stands for a whole block of addresses |
| "Someone controls the whole Internet" | It is many independently run ASes that exchange reachability with each other |
