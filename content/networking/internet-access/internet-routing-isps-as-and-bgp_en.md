---
title: "IV-H-03 Internet Routing"
permalink: network/internet_routing_isps_as_and_bgp_en
---

[[internet-routing-isps-as-and-bgp_zh|IV-H-03 中文版]] · [[networking/internet-access/index|IV-H Internet access]] · [[network-overview_en|IV-A-01 Networking Overview]]

No one runs the whole Internet. It's tens of thousands of separate networks, run by providers, companies and universities, that have agreed to pass each other's traffic. Once a packet leaves your home or office, it enters your provider's network and usually several others.

This page explains what happens inside the Internet provider (ISP), what autonomous systems and their numbers (ASNs) are, how BGP lets all these networks find each other, and why the Internet routes by blocks of addresses (prefixes). How each router forwards a packet is in [[ip-forwarding-hop-by-hop_en|IV-C-05 IP Forwarding Hop by Hop]]; where public addresses come from is in [[public-ip-allocation_en|IV-H-01 Public IP Allocation]].

## 1. Inside the ISP

Your router hands the packet to the provider's network:

```mermaid
flowchart LR
    H["Home router"] --> A["ISP access router"] --> B["ISP backbone"] --> O["Other networks"] --> D["Destination data center"]
```

A provider runs many routers. They too pass the packet on one step at a time, by destination address and forwarding table, and may hand it to another provider, a cloud company or a content company (such as a video service).

## 2. Autonomous systems and ASNs

No single organization controls the Internet; it's made of a huge number of separately run networks joined together.

| Term | Meaning |
|---|---|
| AS (Autonomous System) | A set of networks run by one organization with one set of routing rules. It may belong to an Internet provider, a cloud company, a university, a large company or a content company |
| ASN (Autonomous System Number) | The number that identifies an AS; BGP uses it to tell networks apart |

One organization can run several ASes; home users just use their provider's connection and don't run an AS themselves.

## 3. BGP exchanges reachability

BGP (Border Gateway Protocol) is how autonomous systems tell each other which blocks of IP addresses they can reach, and by which path. It can also share that information inside one AS.

In effect, a network tells its neighbors: "you can reach these address blocks through me." The other networks pick paths according to their own rules (often business deals as much as distance) and then build the routes used for passing packets on. BGP doesn't promise that the chosen path is the shortest in distance or the quickest. See [RFC 4271](https://www.rfc-editor.org/rfc/rfc4271).

```mermaid
flowchart LR
    X["AS of the destination network"] -->|"announces: 198.51.100.0/24 is reachable through me"| Y["Neighbor AS"]
    Y -->|"passes the route on, per its policy"| Z["ISP of the home user"]
```

BGP is for learning routes. Packets don't pass "through" BGP, and it isn't asked anything for each request. The difference between learning routes and passing packets on is in [[ip-forwarding-hop-by-hop_en#4. Learning routes vs forwarding packets: RIB and FIB|IV-C-05 IP Forwarding, section 4]]. Providers can also use other routing methods inside their own network, and not every router does the same BGP work.

## 4. Why the Internet routes by prefix

A router doesn't need a separate route for every address in a network. A single route for `8.8.8.0/24` can stand for the whole block instead of listing `8.8.8.1`, `8.8.8.2` and so on, just as a post sorter only needs to know the country, not every street. This only shows how prefixes are written; it isn't a real Internet route.

That's what network addresses and prefixes are good for ([[ipv4-subnetting-and-cidr_en#3. Network, host and broadcast addresses|IV-B-02 Subnetting, section 3]]): they group huge numbers of addresses into a manageable number of routes. Your computer's local `/24` route and the Internet's routes work on the same basic idea, with the same "most specific match wins" rule ([[routing-tables-and-route-selection_en#5. Longest prefix match|IV-C-01 Routing Tables, section 5]]).

## 5. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "BGP is a stop every packet passes through" | BGP learns routes; packets are passed on step by step using forwarding tables |
| "BGP always picks the shortest or fastest path" | BGP chooses by each network's rules and path details, with no promise about distance or speed |
| "Internet routers remember every IP address" | Routes are organized by prefix; one route stands for a whole block of addresses |
| "Someone controls the whole Internet" | It's many separately run ASes telling each other what they can reach |
