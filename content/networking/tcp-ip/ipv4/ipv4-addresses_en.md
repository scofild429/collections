---
title: "IV.A.01 IPv4 Addresses: Structure, Public, Private and Special-Purpose Ranges"
permalink: network/ipv4_addresses_en
---

[[ipv4-addresses_zh|IV.A.01 中文版]] · [[networking/tcp-ip/ipv4/index|IV.A.00 IPv4 addressing]] · [[network-overview_en|IV.B.01 Networking Overview]]

This note covers what an IPv4 address is and which kinds of addresses exist: public, private and special-purpose. Prefixes, masks and subnet calculations are in [[ipv4-subnetting-and-cidr_en|IV.A.02 IPv4 Subnetting and CIDR]]; where public addresses come from is in [[public-ip-allocation_en|IV.C.01 Public IP Allocation]]. IPv6 uses 128-bit addresses with different rules; this note covers IPv4 only.

## 1. What an IP address is

IP (Internet Protocol) carries packets between networks. An IP address identifies a network interface; a computer can have several interfaces, and one interface can have several addresses.

An IPv4 address has **32 bits**, usually written as four decimal numbers of 8 bits each, ranging from `0` to `255`:

```text
192.168.1.100
 │   │  │  │
 8 + 8 + 8 + 8 = 32 bits
```

A bit is either `0` or `1`. Decimal `192`, for example, is `11000000` in 8-bit binary. Subnet calculations use this notation; see [[ipv4-subnetting-and-cidr_en#4. Worked example: a prefix that is not a whole octet|IV.A.02 the /21 worked example]].

| Kind | Reachable from | Section |
|---|---|---|
| Public | The whole Internet, once allocated and routed | 2 |
| Private | Only inside the networks that use it | 3 |
| Special-purpose | Depends on the purpose: this host, this link, a group, documentation, ... | 4 |

## 2. Public addresses

A **public IP** is globally addressable on the Internet. It must be properly allocated and routed; you cannot simply pick one. You cannot, for example, configure `8.8.8.8` or `1.1.1.1` as your own server's public address just because you like them. Public addresses are allocated down the chain IANA → RIR → ISP; see [[public-ip-allocation_en#1. The allocation hierarchy|IV.C.01 Public IP Allocation, section 1]].

## 3. Private addresses

**Private IPv4** addresses are for internal networks. [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918) reserves three ranges:

| CIDR block | Full range | Typical use |
|---|---|---|
| `10.0.0.0/8` | `10.0.0.0–10.255.255.255` | Enterprises, data centers, compute clusters |
| `172.16.0.0/12` | `172.16.0.0–172.31.255.255` | Enterprises, containers (e.g. Docker), virtual networks |
| `192.168.0.0/16` | `192.168.0.0–192.168.255.255` | Homes, small LANs |

The number after the slash gives the block size; see [[ipv4-subnetting-and-cidr_en#2. CIDR notation and prefix length|IV.A.02 Subnetting, section 2]]. Only `172.16` through `172.31` is private: **not every `172.*` address is private.**

Your home, your neighbor's home and a company can each have a `192.168.1.10`, because these addresses only need to be coordinated within each network and are not routed as globally reachable addresses on the public Internet. If two networks using the same addresses are connected later, the overlap has to be dealt with.

Private addresses can be routed between subnets inside an organization; "not routed on the public Internet" does not mean "no router will forward them". Private hosts usually reach the Internet through NAT at the edge; see [[nat-and-pat_en|IV.C.02 NAT and PAT]].

## 4. Special-purpose addresses

"Not private" does not mean "usable public address". IPv4 also reserves special-purpose blocks, for example:

| Purpose | Block |
|---|---|
| Loopback (this host) | `127.0.0.0/8` |
| Link-local | `169.254.0.0/16` |
| Multicast | `224.0.0.0/4` |
| Shared address space, used by CGNAT | `100.64.0.0/10` |
| Documentation | `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` |

The documentation blocks supply the fictional public addresses in these notes; see the [[network-overview_en#1. Scope and example conventions|IV.B.01 example conventions]]. What CGNAT does is in [[nat-and-pat_en#6. CGNAT: NAT at the provider|IV.C.02 NAT and PAT, section 6]].

## 5. Check yourself

**Exercise.** Are `172.20.1.5` and `172.40.1.5` both private addresses?

**Answer.** Only `172.20.1.5`. The private range is `172.16.0.0/12`, i.e. `172.16` to `172.31`.

| Misconception | Better understanding |
|---|---|
| "Every 172.* address is private" | Only `172.16.0.0/12` is private |
| "Not private means a usable public address" | Loopback, link-local, multicast, documentation and other special-purpose blocks exist too |
| "Any address I like can be my public address" | Public addresses must be allocated to you and routed to you |
