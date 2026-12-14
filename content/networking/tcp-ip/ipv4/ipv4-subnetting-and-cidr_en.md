---
title: "IV.A.02 IPv4 Subnetting and CIDR: Prefixes, Masks, Network and Broadcast Addresses"
permalink: network/ipv4_subnetting_and_cidr_en
---

[[ipv4-subnetting-and-cidr_zh|IV.A.02 中文版]] · [[networking/tcp-ip/ipv4/index|IV.A.00 IPv4 addressing]] · [[network-overview_en|IV.B.01 Networking Overview]]

This note explains how a prefix divides an IPv4 address into a network part and a host part, and how to calculate the network address, the broadcast address and the usable host range of any subnet. The address kinds (public, private, special-purpose) are in [[ipv4-addresses_en|IV.A.01 IPv4 Addresses]]; what broadcast is used for and how far it reaches is in [[ipv4-broadcast_en|IV.A.03 IPv4 Broadcast]]; how routing tables use prefixes is in [[routing-tables-and-route-selection_en|IV.B.03 Routing Tables and Route Selection]].

## 1. Why subnets

A subnet (subnetwork) divides an address space into smaller networks, which makes it easier to assign addresses, organize devices and configure routes. For example:

```text
10.0.0.0/8
├── 10.10.0.0/16   management pool
├── 10.20.0.0/16   compute pool
│   ├── 10.20.0.0/24
│   ├── 10.20.1.0/24
│   └── 10.20.2.0/24
└── 10.30.0.0/16   storage pool
```

A larger pool can be subdivided further; it does not have to become one LAN. How an administrator chooses such pools is in [[site-network-design_en#2. An address plan for an HPC and AI cluster|IV.D.01 Site Network Design, section 2]]. Subnetting by itself does not create access control; see [[firewalls-and-dmz_en#5. Subnets and VLANs do not isolate by themselves|IV.G.01 Firewalls, section 5]].

## 2. CIDR notation and prefix length

CIDR (Classless Inter-Domain Routing) writes "address/prefix length", for example:

```text
192.168.1.100/24
```

The address is `192.168.1.100`; of its 32 bits, the first 24 are the network part and the last 8 the host part.

```text
NNNNNNNN.NNNNNNNN.NNNNNNNN.HHHHHHHH
N = network bit
H = host bit
```

**The longer the prefix, the longer the network part and the smaller the remaining address space.** A `/24` contains fewer addresses than a `/16`, but describes a more specific range.

A subnet mask is another way to write the same boundary: network bits are `1`, host bits are `0`.

| Prefix length | Subnet mask | Host bits | Total addresses |
|---|---|---:|---:|
| `/8` | `255.0.0.0` | 24 | 16,777,216 |
| `/12` | `255.240.0.0` | 20 | 1,048,576 |
| `/16` | `255.255.0.0` | 16 | 65,536 |
| `/21` | `255.255.248.0` | 11 | 2,048 |
| `/24` | `255.255.255.0` | 8 | 256 |
| `/26` | `255.255.255.192` | 6 | 64 |

The total is `2^(32 − prefix length)`. Not every address in that total can be given to an ordinary host (section 3).

## 3. Network, host and broadcast addresses

In an ordinary IPv4 broadcast subnet:

| Address | Host bits | Meaning |
|---|---|---|
| Network address | All `0` | Names the whole subnet, not any one machine |
| Host address | Anything else | Assigned to a specific interface |
| Broadcast address | All `1` | Used to broadcast to the subnet |

For example:

```text
Subnet:           192.168.1.0/24
Network address:  192.168.1.0
Usable hosts:     192.168.1.1–192.168.1.254
Broadcast:        192.168.1.255
```

An ordinary `/24` therefore has 256 addresses, of which usually `256 − 2 = 254` can be assigned to interfaces, and the gateway interface takes one of those. Gateways are often `.1`, but that is a convention, not a protocol rule.

Keep "host address/prefix" and "network address/prefix" apart: `192.168.1.100/24` describes an interface's configuration, `192.168.1.0/24` the network it belongs to. Routers and Linux routing tables use the latter to describe whole blocks of destinations: `192.168.8.0/21 dev eth0` means "every destination in `192.168.8.0/21` is reached directly through `eth0`" (see [[routing-tables-and-route-selection_en#2. Connected routes|IV.B.03 connected routes]]). Internet routing is likewise organized by prefix rather than by individual address; see [[internet-routing-isps-as-and-bgp_en#4. Why the Internet routes by prefix|IV.C.03 Internet Routing, section 4]].

## 4. Worked example: a prefix that is not a whole octet

Take the interface address `192.168.10.25/21`:

```text
Network / host bits:  NNNNNNNN.NNNNNNNN.NNNNNHHH.HHHHHHHH
Mask in binary:       11111111.11111111.11111000.00000000
Mask in decimal:      255.255.248.0
```

The network address is **IP AND mask**, a bitwise AND: a result bit is `1` only if both bits are `1`.

The third octet is the one that matters:

```text
10  = 00001010
248 = 11111000
AND = 00001000 = 8
```

The mask's fourth octet is `0`, so the result's fourth octet is `0` too. The result:

```text
Network prefix:   192.168.8.0/21
Address range:    192.168.8.0–192.168.15.255
Usable hosts:     192.168.8.1–192.168.15.254
Broadcast:        192.168.15.255
Usable count:     2^11 − 2 = 2046
```

A quick check with the block size: in the third octet it is `256 − 248 = 8`, so networks start at `0, 8, 16, 24, …`, and `10` falls in the `8–15` block.

This also shows that **a different third octet does not necessarily mean a different subnet**: `192.168.8.20/21` and `192.168.10.25/21` are in the same subnet.

## 5. More network and broadcast addresses

The broadcast address does not always end in `.255`. The rule: **keep the network bits, set every host bit to `1`.** So the prefix must be taken into account; the last octet alone says nothing.

| Subnet | Network address | Broadcast address |
|---|---|---|
| `192.168.1.0/24` | `192.168.1.0` | `192.168.1.255` |
| `192.168.8.0/21` | `192.168.8.0` | `192.168.15.255` |
| `192.168.1.64/26` | `192.168.1.64` | `192.168.1.127` |

The last subnet has 64 addresses; its usable host addresses are `192.168.1.65–192.168.1.126`.

## 6. Two exceptions: /31 and /32

`2^(host bits) − 2` applies to the ordinary broadcast subnets above, not to every prefix:

- A `/31` can be used on point-to-point links that support it: both addresses serve as endpoint addresses, and neither is reserved as network or directed-broadcast address. See [RFC 3021](https://www.rfc-editor.org/rfc/rfc3021).
- A `/32` denotes a single IPv4 address, often used for a host route.

Get comfortable with `/24` and `/21` first, then come back to these.

## 7. Check yourself

### 7.1 Exercises

Work them out first, then check the answers:

1. What are the network address, broadcast address and usable host range of `192.168.10.25/21`?
2. Are `192.168.8.20/21` and `192.168.10.25/21` in the same subnet?
3. Is the broadcast address of `192.168.1.64/26` equal to `192.168.1.255`?

Answers:

1. Network prefix `192.168.8.0/21`, broadcast `192.168.15.255`, usable hosts `192.168.8.1–192.168.15.254`.
2. Yes. The `/21` block size in the third octet is 8, and both `8` and `10` fall in the `8–15` block.
3. No, it is `192.168.1.127`.

### 7.2 Common misconceptions

| Misconception | Better understanding |
|---|---|
| "The network address is the gateway address" | The network address names the whole subnet; the gateway is a reachable router interface address |
| "Addresses ending in .0 or .255 can't be hosts" | Look at all host bits under the prefix; in a `/21`, `192.168.9.0` and `192.168.9.255` are ordinary host addresses |
| "A different third octet means a different subnet" | It depends on the prefix; under `/21`, `192.168.8.x` and `192.168.10.x` can share a subnet |
| "The broadcast address always ends in .255" | Set every host bit to `1` under the actual prefix; a `/26` can end in `.127` |
