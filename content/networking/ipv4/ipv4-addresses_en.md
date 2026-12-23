---
title: "IV-B-01 IPv4 Addresses"
permalink: network/ipv4_addresses_en
---

[[ipv4-addresses_zh|IV-B-01 中文版]] · [[networking/ipv4/index|IV-B IPv4 addressing]] · [[network-overview_en|IV-A-01 Networking Overview]]

Every device on a network needs an address so data can find it, just as every house needs a street address for the post.

This page explains what an IPv4 address (the familiar kind, like `192.168.1.100`) is, and the kinds that exist: public, private and set aside for special uses. Prefixes, masks and subnet calculations are in [[ipv4-subnetting-and-cidr_en|IV-B-02 IPv4 Subnetting and CIDR]]; where public addresses come from is in [[public-ip-allocation_en|IV-H-01 Public IP Allocation]]. IPv6, the newer kind, uses much longer 128-bit addresses with different rules; this page covers IPv4 only.

## 1. What an IP address is

IP (Internet Protocol) is the set of rules for carrying data, in chunks called **packets**, between networks. An IP address belongs to one network connection (an **interface**) rather than to the whole computer. A computer can have several connections, such as cable and Wi-Fi, and one connection can have several addresses.

An IPv4 address is made of **32 bits** (32 ones and zeros). It's usually written as four ordinary numbers of 8 bits each, from `0` to `255`:

```text
192.168.1.100
 │   │  │  │
 8 + 8 + 8 + 8 = 32 bits
```

A bit is either `0` or `1`. The everyday number `192`, for example, is `11000000` written as 8 binary digits. Working out subnets uses this binary form; see [[ipv4-subnetting-and-cidr_en#4. Worked example: a prefix that is not a whole octet|IV-B-02 the /21 worked example]].

| Kind | Reachable from | Section |
|---|---|---|
| Public | The whole Internet, once it's been given out and routed | 2 |
| Private | Only inside the networks that use it | 3 |
| Special-purpose | Depends on the purpose: this machine, this local network, a group, documentation, ... | 4 |

## 2. Public addresses

A **public IP** can be reached from anywhere on the Internet. It has to be officially given to you and routed to you; you can't just pick one. For example, you can't set `8.8.8.8` or `1.1.1.1` as your own server's public address because you like the look of them. Public addresses are handed down a chain, IANA → regional registry (RIR) → Internet provider (ISP); see [[public-ip-allocation_en#1. The allocation hierarchy|IV-H-01 Public IP Allocation, section 1]].

## 3. Private addresses

**Private IPv4** addresses are for use inside a network, like internal phone extensions in an office. [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918) sets aside three ranges:

| CIDR block | Full range | Typical use |
|---|---|---|
| `10.0.0.0/8` | `10.0.0.0–10.255.255.255` | Companies, data centers, computing clusters |
| `172.16.0.0/12` | `172.16.0.0–172.31.255.255` | Companies, containers (for example Docker), virtual networks |
| `192.168.0.0/16` | `192.168.0.0–192.168.255.255` | Homes, small local networks |

The number after the slash says how big the block is; see [[ipv4-subnetting-and-cidr_en#2. CIDR notation and prefix length|IV-B-02 Subnetting, section 2]]. Only `172.16` through `172.31` is private: **not every `172.*` address is private.**

Your home, your neighbor's home and a company can each have a `192.168.1.10`. That's fine, because private addresses only have to be unique within each network, and the public Internet doesn't route them. It's like two offices both having an extension 101. If two networks using the same addresses are joined later, the clash has to be sorted out.

Inside an organization, routers can carry private addresses between subnets. "Not routed on the public Internet" doesn't mean "no router will pass them on". Devices with private addresses usually reach the Internet through NAT at the network's edge, which swaps in a public address; see [[nat-and-pat_en|IV-H-02 NAT and PAT]].

## 4. Special-purpose addresses

"Not private" doesn't mean "a public address you can use". IPv4 also sets aside blocks for special purposes, for example:

| Purpose | Block |
|---|---|
| Loopback (the machine talking to itself) | `127.0.0.0/8` |
| Link-local (self-assigned, only valid on the local network; often a sign DHCP failed) | `169.254.0.0/16` |
| Multicast (sending to a group) | `224.0.0.0/4` |
| Shared space for Internet providers' NAT (CGNAT) | `100.64.0.0/10` |
| Documentation (examples only) | `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` |

The documentation blocks provide the made-up public addresses in these notes; see the [[network-overview_en#1. Scope and example conventions|IV-A-01 example conventions]]. What CGNAT does is in [[nat-and-pat_en#6. CGNAT: NAT at the provider|IV-H-02 NAT and PAT, section 6]].

## 5. Check yourself

**Exercise.** Are `172.20.1.5` and `172.40.1.5` both private addresses?

**Answer.** Only `172.20.1.5`. The private range is `172.16.0.0/12`, that is, `172.16` to `172.31`.

| Common mistake | What's actually true |
|---|---|
| "Every 172.* address is private" | Only `172.16.0.0/12` is private |
| "Not private means a public address I can use" | There are also loopback, link-local, multicast, documentation and other special blocks |
| "Any address I like can be my public address" | Public addresses have to be given to you and routed to you |
