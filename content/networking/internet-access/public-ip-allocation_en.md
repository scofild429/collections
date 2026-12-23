---
title: "IV-H-01 Public IP Allocation"
permalink: network/public_ip_allocation_en
---

[[public-ip-allocation_zh|IV-H-01 中文版]] · [[networking/internet-access/index|IV-H Internet access]] · [[network-overview_en|IV-A-01 Networking Overview]]

You can't just pick a public IPv4 address for yourself. They're handed out through a worldwide system of registries, a bit like phone numbers. This page shows that chain, and why owning an address isn't the same as being reachable at it. What a public address is, compared with private and special-purpose ones, is in [[ipv4-addresses_en|IV-B-01 IPv4 Addresses]]; how internal (private) addresses are planned is in [[site-network-design_en|IV-G-01 Site Network Design]].

## 1. The allocation hierarchy

Simplified:

```mermaid
flowchart TD
    IANA["IANA: coordinates top-level number resources worldwide"] --> RIR["RIR: regional registry"]
    RIR --> ISP["ISP / LIR / large organization"]
    ISP --> END["Enterprises, data centers, end users"]
```

- IANA (Internet Assigned Numbers Authority) looks after the Internet's numbers at the top level, worldwide, including IP addresses. See [IANA number resources](https://www.iana.org/numbers).
- An RIR (Regional Internet Registry) registers and hands out addresses for one region of the world (section 2).
- An LIR (Local Internet Registry) is a local registry below an RIR, often an Internet provider.

Real chains may have extra layers in between, such as national registries; most users never deal with an RIR directly.

## 2. The five RIRs

| RIR | Main service region |
|---|---|
| RIPE NCC | Europe, the Middle East and parts of Central Asia |
| ARIN | The United States, Canada and parts of the Caribbean |
| APNIC | Asia-Pacific |
| LACNIC | Latin America and parts of the Caribbean |
| AFRINIC | Africa |

For example, Internet providers, universities and large organizations in Europe usually get their addresses through the RIPE NCC. Deutsche Telekom, Vodafone and O2 are examples of Internet providers (ISPs). A provider can pass parts of its blocks on to customers; using the example addresses, that means giving a customer `203.0.113.27` out of `203.0.113.0/24`.

## 3. Holding an address does not make it reachable

Having the right to use an address and other people being able to reach it are two different things, just as owning a phone number doesn't help if the line isn't connected. Traffic to the address also needs:

| Requirement | Where it is explained |
|---|---|
| A connection to an Internet provider | [[internet-routing-isps-as-and-bgp_en#1. Inside the ISP\|IV-H-03 Internet Routing, section 1]] |
| An announcement to the rest of the Internet that this block can be reached here | [[internet-routing-isps-as-and-bgp_en#3. BGP exchanges reachability\|IV-H-03 Internet Routing, section 3]] |
| Every router along the way passing traffic on correctly | [[ip-forwarding-hop-by-hop_en\|IV-C-05 IP Forwarding Hop by Hop]] |

## 4. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "Once we own a public block, others can reach it" | It also needs a provider connection, route announcements and correct forwarding along the way |
| "Every organization gets its addresses directly from an RIR" | Most get them from an Internet provider or LIR; some chains include national registries |
