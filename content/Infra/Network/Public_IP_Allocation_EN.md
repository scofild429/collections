---
title: "Public IP Address Allocation: IANA, RIRs and ISPs"
---

# Public IP Address Allocation: IANA, RIRs and ISPs

中文版：[[Public_IP_Allocation_ZH]] · Overview: [[Network_Overview_EN|Networking Overview]]

Public IPv4 addresses cannot be chosen freely; they are allocated through the global Internet number registry system. This note shows that chain and why holding an address is not the same as being reachable. What a public address is, compared with private and special-purpose ones, is in [[IPv4_Addresses_EN|IPv4 Addresses]]; how internal (private) addresses are planned is in [[Site_Network_Design_EN|Site Network Design]].

## 1. The allocation hierarchy

Simplified:

```mermaid
flowchart TD
    IANA["IANA: coordinates top-level number resources worldwide"] --> RIR["RIR: regional registry"]
    RIR --> ISP["ISP / LIR / large organization"]
    ISP --> END["Enterprises, data centers, end users"]
```

- IANA (Internet Assigned Numbers Authority) coordinates the top-level Internet number resources worldwide, including IP address space. See [IANA number resources](https://www.iana.org/numbers).
- An RIR (Regional Internet Registry) runs registration and allocation for a region (section 2).
- An LIR (Local Internet Registry) is a local registry below an RIR.

Real allocation chains may include intermediate layers such as national registries; not every user applies to an RIR directly.

## 2. The five RIRs

| RIR | Main service region |
|---|---|
| RIPE NCC | Europe, the Middle East and parts of Central Asia |
| ARIN | The United States, Canada and parts of the Caribbean |
| APNIC | Asia-Pacific |
| LACNIC | Latin America and parts of the Caribbean |
| AFRINIC | Africa |

For example, ISPs, universities and large organizations in Europe usually obtain resources through the RIPE NCC system. Deutsche Telekom, Vodafone and O2 are examples of ISPs (Internet Service Providers). An ISP can sub-allocate its blocks to customers; with documentation addresses, that means assigning a customer `203.0.113.27` out of `203.0.113.0/24`.

## 3. Holding an address does not make it reachable

Having the right to use an address and others being able to reach it are two different things. Traffic to the address also needs:

| Requirement | Where it is explained |
|---|---|
| Upstream connectivity to a provider | [[Internet_Routing_ISPs_AS_and_BGP_EN#1. Inside the ISP\|Internet Routing, section 1]] |
| Route announcements for the prefix | [[Internet_Routing_ISPs_AS_and_BGP_EN#3. BGP exchanges reachability\|Internet Routing, section 3]] |
| Correct forwarding along the path | [[IP_Forwarding_Hop_by_Hop_EN\|IP Forwarding Hop by Hop]] |

## 4. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "Once we hold a public block, others can reach it" | It also needs upstream connectivity, route announcements and correct forwarding |
| "Every organization gets its addresses directly from an RIR" | Most receive them from an ISP or LIR; some chains include national registries |
