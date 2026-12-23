---
title: "IV-B-02 Subnetting and CIDR"
permalink: network/ipv4_subnetting_and_cidr_en
---

[[ipv4-subnetting-and-cidr_zh|IV-B-02 中文版]] · [[networking/ipv4/index|IV-B IPv4 addressing]] · [[network-overview_en|IV-A-01 Networking Overview]]

An IPv4 address has two parts: the first part says which network, and the rest says which device on that network, much as a phone number has an area code and a local number. The **prefix** (the `/24` in `192.168.1.100/24`) says where the split falls.

This page explains the split and shows how to work out any subnet's network address, broadcast address and the range of addresses you can hand out. The address kinds (public, private, special-purpose) are in [[ipv4-addresses_en|IV-B-01 IPv4 Addresses]]; what broadcast is used for and how far it reaches is in [[ipv4-broadcast_en|IV-B-03 IPv4 Broadcast]]; how routing tables use prefixes is in [[routing-tables-and-route-selection_en|IV-C-01 Routing Tables and Route Selection]].

## 1. Why subnets

A **subnet** (short for subnetwork) splits a big block of addresses into smaller networks. That makes it easier to hand out addresses, group devices and set up routes. For example:

```text
10.0.0.0/8
├── 10.10.0.0/16   management pool
├── 10.20.0.0/16   compute pool
│   ├── 10.20.0.0/24
│   ├── 10.20.1.0/24
│   └── 10.20.2.0/24
└── 10.30.0.0/16   storage pool
```

A bigger block can be split again; it doesn't have to become one single local network. How an admin chooses such blocks is in [[site-network-design_en#2. An address plan for an HPC and AI cluster|IV-G-01 Site Network Design, section 2]]. Splitting into subnets doesn't by itself control who can reach what; see [[firewalls-and-dmz_en#5. Subnets and VLANs do not isolate by themselves|IV-F-01 Firewalls, section 5]].

## 2. CIDR notation and prefix length

CIDR (Classless Inter-Domain Routing) is the "address/prefix length" way of writing it, for example:

```text
192.168.1.100/24
```

The address is `192.168.1.100`. Of its 32 bits, the first 24 are the network part and the last 8 are the device (host) part.

```text
NNNNNNNN.NNNNNNNN.NNNNNNNN.HHHHHHHH
N = network bit
H = host bit
```

**The longer the prefix, the longer the network part, and the fewer addresses are left over.** A `/24` holds fewer addresses than a `/16`, but describes a more precise range.

A **subnet mask** is another way of writing the same split: the network bits are `1` and the host bits are `0`.

| Prefix length | Subnet mask | Host bits | Total addresses |
|---|---|---:|---:|
| `/8` | `255.0.0.0` | 24 | 16,777,216 |
| `/12` | `255.240.0.0` | 20 | 1,048,576 |
| `/16` | `255.255.0.0` | 16 | 65,536 |
| `/21` | `255.255.248.0` | 11 | 2,048 |
| `/24` | `255.255.255.0` | 8 | 256 |
| `/26` | `255.255.255.192` | 6 | 64 |

The total is `2^(32 − prefix length)`. Not every one of those addresses can be given to a device (section 3).

## 3. Network, host and broadcast addresses

In an ordinary IPv4 subnet:

| Address | Host bits | Meaning |
|---|---|---|
| Network address | All `0` | The name of the whole subnet, not of any one machine |
| Host address | Anything else | Given to one particular network connection |
| Broadcast address | All `1` | Reaches every device in the subnet at once |

For example:

```text
Subnet:           192.168.1.0/24
Network address:  192.168.1.0
Usable hosts:     192.168.1.1–192.168.1.254
Broadcast:        192.168.1.255
```

So an ordinary `/24` has 256 addresses, of which usually `256 − 2 = 254` can be given to devices, and the gateway (the router) takes one of those. Gateways are often `.1`, but that's just a habit, not a rule.

Don't mix up "device address/prefix" and "network address/prefix": `192.168.1.100/24` describes one connection's settings, while `192.168.1.0/24` is the network it belongs to. Routers and Linux route lists use the second form to describe whole blocks of destinations: `192.168.8.0/21 dev eth0` means "every destination in `192.168.8.0/21` can be reached directly through `eth0`" (see [[routing-tables-and-route-selection_en#2. Connected routes|IV-C-01 connected routes]]). The Internet's routing works the same way, by whole blocks rather than single addresses; see [[internet-routing-isps-as-and-bgp_en#4. Why the Internet routes by prefix|IV-H-03 Internet Routing, section 4]].

## 4. Worked example: a prefix that is not a whole octet

Take the address `192.168.10.25/21`. Here the split falls in the middle of the third number, which is where people usually get stuck:

```text
Network / host bits:  NNNNNNNN.NNNNNNNN.NNNNNHHH.HHHHHHHH
Mask in binary:       11111111.11111111.11111000.00000000
Mask in decimal:      255.255.248.0
```

The network address is **IP AND mask**. "AND" works bit by bit: a result bit is `1` only if both bits are `1`.

The third number (octet) is the one that matters:

```text
10  = 00001010
248 = 11111000
AND = 00001000 = 8
```

The mask's fourth number is `0`, so the result's fourth number is `0` too. The result:

```text
Network prefix:   192.168.8.0/21
Address range:    192.168.8.0–192.168.15.255
Usable hosts:     192.168.8.1–192.168.15.254
Broadcast:        192.168.15.255
Usable count:     2^11 − 2 = 2046
```

A quicker way, using the block size: in the third number it's `256 − 248 = 8`, so networks start at `0, 8, 16, 24, …`, and `10` falls in the `8–15` block.

This also shows that **a different third number doesn't have to mean a different subnet**: `192.168.8.20/21` and `192.168.10.25/21` are in the same subnet.

## 5. More network and broadcast addresses

The broadcast address doesn't always end in `.255`. The rule: **keep the network bits, and set every host bit to `1`.** So you always have to look at the prefix; the last number on its own tells you nothing.

| Subnet | Network address | Broadcast address |
|---|---|---|
| `192.168.1.0/24` | `192.168.1.0` | `192.168.1.255` |
| `192.168.8.0/21` | `192.168.8.0` | `192.168.15.255` |
| `192.168.1.64/26` | `192.168.1.64` | `192.168.1.127` |

The last subnet has 64 addresses; the ones you can give to devices are `192.168.1.65–192.168.1.126`.

## 6. Two exceptions: /31 and /32

The "minus 2" rule, `2^(host bits) − 2`, applies to the ordinary subnets above, not to every prefix:

- A `/31` can be used on a direct link between exactly two devices, if they support it: both addresses are used by the two ends, and neither is reserved as the network or broadcast address. See [RFC 3021](https://www.rfc-editor.org/rfc/rfc3021).
- A `/32` means one single IPv4 address, often used for a route to just one machine.

Get comfortable with `/24` and `/21` first, then come back to these.

## 7. Check yourself

### 7.1 Exercises

Try them yourself first, then check the answers:

1. What are the network address, broadcast address and usable host range of `192.168.10.25/21`?
2. Are `192.168.8.20/21` and `192.168.10.25/21` in the same subnet?
3. Is the broadcast address of `192.168.1.64/26` `192.168.1.255`?

Answers:

1. Network prefix `192.168.8.0/21`, broadcast `192.168.15.255`, usable hosts `192.168.8.1–192.168.15.254`.
2. Yes. The `/21` block size in the third number is 8, and both `8` and `10` fall in the `8–15` block.
3. No, it's `192.168.1.127`.

### 7.2 Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "The network address is the gateway address" | The network address is the name of the whole subnet; the gateway is a router's address you can actually reach |
| "Addresses ending in .0 or .255 can't be given to devices" | Look at all the host bits under the prefix; in a `/21`, `192.168.9.0` and `192.168.9.255` are ordinary device addresses |
| "A different third number means a different subnet" | It depends on the prefix; under `/21`, `192.168.8.x` and `192.168.10.x` can be in the same subnet |
| "The broadcast address always ends in .255" | Set every host bit to `1` under the real prefix; a `/26` can end in `.127` |
