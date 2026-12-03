---
title: "IPv4 Addressing, Subnetting and Broadcast"
---

# IPv4 Addressing, Subnetting and Broadcast

中文版：[[IPv4_Addressing_and_Subnetting_ZH]] · Overview: [[Network_Overview_EN|Networking Overview]]

This note covers the structure of IPv4 addresses, public and private addresses, CIDR prefixes and subnet masks, how to calculate network and broadcast addresses, and how far a broadcast reaches. How addresses are allocated and planned is in [[IP_Allocation_and_Network_Design_EN|IP Allocation and Network Design]]; how routing tables use these prefixes is in [[Routing_ARP_and_Switching_EN|Packet Delivery]]. IPv6 uses 128-bit addresses with different rules and has no broadcast; this note covers IPv4 only.

## 1. What an IP address is

IP (Internet Protocol) carries packets between networks. An IP address identifies a network interface; a computer can have several interfaces, and one interface can have several addresses.

An IPv4 address has **32 bits**, usually written as four decimal numbers of 8 bits each, ranging from `0` to `255`:

```text
192.168.1.100
 │   │  │  │
 8 + 8 + 8 + 8 = 32 bits
```

A bit is either `0` or `1`. Decimal `192`, for example, is `11000000` in 8-bit binary. The subnet calculations below use this notation.

## 2. Public, private and special-purpose addresses

### 2.1 Public addresses

A **public IP** is globally addressable on the Internet. It must be properly allocated and routed; you cannot simply pick one. You cannot, for example, configure `8.8.8.8` or `1.1.1.1` as your own server's public address just because you like them. Public addresses are allocated down the chain IANA → RIR → ISP; see [[IP_Allocation_and_Network_Design_EN|IP Allocation and Network Design]].

### 2.2 Private addresses

**Private IPv4** addresses are for internal networks. [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918) reserves three ranges:

| CIDR block | Full range | Typical use |
|---|---|---|
| `10.0.0.0/8` | `10.0.0.0–10.255.255.255` | Enterprises, data centers, compute clusters |
| `172.16.0.0/12` | `172.16.0.0–172.31.255.255` | Enterprises, containers (e.g. Docker), virtual networks |
| `192.168.0.0/16` | `192.168.0.0–192.168.255.255` | Homes, small LANs |

The number after the slash gives the block size; see section 3. Only `172.16` through `172.31` is private: **not every `172.*` address is private.**

Your home, your neighbor's home and a company can each have a `192.168.1.10`, because these addresses only need to be coordinated within each network and are not routed as globally reachable addresses on the public Internet. If two networks using the same addresses are connected later, the overlap has to be dealt with.

Private addresses can be routed between subnets inside an organization; "not routed on the public Internet" does not mean "no router will forward them". Private hosts usually reach the Internet through NAT at the edge; see [[NAT_and_Internet_Routing_EN|NAT and Internet Routing]].

### 2.3 Special-purpose addresses

"Not private" does not mean "usable public address". IPv4 also reserves special-purpose blocks, for example:

| Purpose | Block |
|---|---|
| Loopback (this host) | `127.0.0.0/8` |
| Link-local | `169.254.0.0/16` |
| Multicast | `224.0.0.0/4` |
| Shared address space, used by CGNAT | `100.64.0.0/10` |
| Documentation | `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` |

> **Example convention:** these notes use `203.0.113.27` as a router's fictional public address and `198.51.100.80` as a fictional server. Both come from documentation blocks and must not be used as real public service addresses. See [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737).

## 3. Subnets and CIDR

### 3.1 Why subnets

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

A larger pool can be subdivided further; it does not have to become one LAN. Subnetting by itself does not create access control either: isolation also needs VLANs, routing and firewall configuration; see [[IP_Allocation_and_Network_Design_EN|IP Allocation and Network Design]].

### 3.2 What the number after the slash means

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

The total is `2^(32 − prefix length)`. Not every address in that total can be given to an ordinary host.

### 3.3 Network, host and broadcast addresses

In an ordinary IPv4 broadcast subnet:

- **Network address**: all host bits `0`; it names the whole subnet, not any one machine.
- **Host address**: an address assigned to a specific interface.
- **Broadcast address**: all host bits `1`; used to broadcast to the subnet.

For example:

```text
Subnet:           192.168.1.0/24
Network address:  192.168.1.0
Usable hosts:     192.168.1.1–192.168.1.254
Broadcast:        192.168.1.255
```

An ordinary `/24` therefore has 256 addresses, of which usually `256 − 2 = 254` can be assigned to interfaces, and the gateway interface takes one of those. Gateways are often `.1`, but that is a convention, not a protocol rule.

Keep "host address/prefix" and "network address/prefix" apart: `192.168.1.100/24` describes an interface's configuration, `192.168.1.0/24` the network it belongs to. Routers and Linux routing tables use the latter to describe whole blocks of destinations: `192.168.8.0/21 dev eth0` means "every destination in `192.168.8.0/21` is reached directly through `eth0`". Internet routing is likewise organized by prefix rather than by individual address.

### 3.4 Working through a prefix that is not a whole octet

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

### 3.5 Two exceptions: /31 and /32

`2^(host bits) − 2` applies to the ordinary broadcast subnets above, not to every prefix:

- A `/31` can be used on point-to-point links that support it: both addresses serve as endpoint addresses, and neither is reserved as network or directed-broadcast address. See [RFC 3021](https://www.rfc-editor.org/rfc/rfc3021).
- A `/32` denotes a single IPv4 address, often used for a host route.

Get comfortable with `/24` and `/21` first, then come back to these.

## 4. Broadcast

### 4.1 What broadcast is for

A broadcast sends data to every receiver in a broadcast domain, typically for "I don't know whom to ask yet, so I ask everyone locally". By contrast, unicast goes to one destination address and multicast to a group of receivers.

A broadcast is sent to the whole domain, but **there is no guarantee that every device receives, processes or answers it**. Protocols, device state, isolation policies and firewalls all affect the outcome.

### 4.2 The broadcast address does not always end in .255

The rule: **keep the network bits, set every host bit to `1`.** So the prefix must be taken into account; the last octet alone says nothing.

| Subnet | Network address | Broadcast address |
|---|---|---|
| `192.168.1.0/24` | `192.168.1.0` | `192.168.1.255` |
| `192.168.8.0/21` | `192.168.8.0` | `192.168.15.255` |
| `192.168.1.64/26` | `192.168.1.64` | `192.168.1.127` |

The last subnet has 64 addresses; its usable host addresses are `192.168.1.65–192.168.1.126`.

### 4.3 Layer 2 broadcast vs IPv4 broadcast

| Type | Example destination | Meaning |
|---|---|---|
| Ethernet broadcast, L2 | `ff:ff:ff:ff:ff:ff` | Frame to the whole Layer 2 broadcast domain, normally limited to one VLAN |
| IPv4 directed (subnet) broadcast, L3 | `192.168.1.255` for a `/24` | Broadcast to a specific IPv4 subnet |
| IPv4 limited broadcast, L3 | `255.255.255.255` | Broadcast on the local link; routers never forward it |

Ordinary IP routing does not forward one VLAN's Ethernet broadcast into another VLAN. Routers should also not forward IPv4 directed broadcasts by default, unless explicitly configured to. A broadcast is therefore never "sent to the whole Internet". See [RFC 919](https://www.rfc-editor.org/rfc/rfc919) and [RFC 2644](https://www.rfc-editor.org/rfc/rfc2644).

### 4.4 Two typical uses: ARP and DHCP

**ARP** (Address Resolution Protocol) finds the MAC address that belongs to a local next hop's IPv4 address, and is the classic use of broadcast:

```text
ARP Request: Who has 192.168.1.20?
Ethernet destination MAC: ff:ff:ff:ff:ff:ff
```

Every device in the VLAN receives the request. Normally only the owner of `192.168.1.20` replies with its MAC, though with special configurations such as proxy ARP another device may answer for it. **An ARP request is carried directly in an Ethernet frame; it is not an IPv4 packet sent to `192.168.1.255`.** The full ARP process is in [[Routing_ARP_and_Switching_EN#4. ARP and the neighbor table|ARP and the neighbor table]].

**DHCP** discovery is the other common broadcast: a host that has just joined a network and has no address yet must find a DHCP server locally; see [[IP_Allocation_and_Network_Design_EN|IP Allocation and Network Design]].

## 5. Check yourself

### 5.1 Exercises

Work them out first, then check the answers:

1. What are the network address, broadcast address and usable host range of `192.168.10.25/21`?
2. Are `192.168.8.20/21` and `192.168.10.25/21` in the same subnet?
3. Is the broadcast address of `192.168.1.64/26` equal to `192.168.1.255`?
4. Are `172.20.1.5` and `172.40.1.5` both private addresses?

Answers:

1. Network prefix `192.168.8.0/21`, broadcast `192.168.15.255`, usable hosts `192.168.8.1–192.168.15.254`.
2. Yes. The `/21` block size in the third octet is 8, and both `8` and `10` fall in the `8–15` block.
3. No, it is `192.168.1.127`.
4. Only `172.20.1.5`. The private range is `172.16.0.0/12`, i.e. `172.16` to `172.31`.

### 5.2 Common misconceptions

| Misconception | Better understanding |
|---|---|
| "The network address is the gateway address" | The network address names the whole subnet; the gateway is a reachable router interface address |
| "Addresses ending in .0 or .255 can't be hosts" | Look at all host bits under the prefix; in a `/21`, `192.168.9.0` and `192.168.9.255` are ordinary host addresses |
| "A different third octet means a different subnet" | It depends on the prefix; under `/21`, `192.168.8.x` and `192.168.10.x` can share a subnet |
| "Every 172.* address is private" | Only `172.16.0.0/12` is private |
| "Not private means a usable public address" | Loopback, link-local, multicast, documentation and other special-purpose blocks exist too |
| "A broadcast reaches the whole network, even the Internet" | A broadcast stays within the local broadcast domain; routers do not forward broadcasts by default |
| "An ARP broadcast is an IP packet sent to the subnet broadcast address" | ARP uses a Layer 2 broadcast frame and is not encapsulated in IPv4 |
