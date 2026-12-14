---
title: "IV.A.03 IPv4 Broadcast and Broadcast Domains"
permalink: network/ipv4_broadcast_en
---

[[ipv4-broadcast_zh|IV.A.03 中文版]] · [[networking/tcp-ip/ipv4/index|IV.A.00 IPv4 addressing]] · [[network-overview_en|IV.B.01 Networking Overview]]

This note explains what broadcast is for, the difference between a Layer 2 broadcast and an IPv4 broadcast, how far a broadcast reaches, and which protocols depend on it. How to calculate a subnet's broadcast address is in [[ipv4-subnetting-and-cidr_en#5. More network and broadcast addresses|IV.A.02 Subnetting, section 5]]. IPv6 has no broadcast and uses multicast instead.

## 1. What broadcast is for

| Delivery | Sent to |
|---|---|
| Unicast | One destination address |
| Multicast | A group of receivers |
| Broadcast | Every receiver in a broadcast domain |

Broadcast is typically used for "I don't know whom to ask yet, so I ask everyone locally".

A broadcast is sent to the whole domain, but **there is no guarantee that every device receives, processes or answers it**. Protocols, device state, isolation policies and firewalls all affect the outcome.

## 2. Layer 2 broadcast and IPv4 broadcast

| Type | Example destination | Meaning |
|---|---|---|
| Ethernet broadcast, L2 | `ff:ff:ff:ff:ff:ff` | Frame to the whole Layer 2 broadcast domain, normally limited to one VLAN |
| IPv4 directed (subnet) broadcast, L3 | `192.168.1.255` for a `/24` | Broadcast to a specific IPv4 subnet |
| IPv4 limited broadcast, L3 | `255.255.255.255` | Broadcast on the local link; routers never forward it |

On Linux, `ip -4 addr` shows an interface's directed broadcast address after `brd`; see [[linux-network-troubleshooting_en#2. A read-only observation exercise|IV.I.01 Troubleshooting, section 2]].

## 3. How far a broadcast reaches

```mermaid
flowchart LR
    subgraph V10["VLAN 10: one broadcast domain"]
        H1["Host"] --- S1["Switch"] --- H2["Host"]
    end
    subgraph V20["VLAN 20: another broadcast domain"]
        H3["Host"] --- S2["Switch"] --- H4["Host"]
    end
    S1 --- R["Router / L3 switch"] --- S2
    R -.->|broadcasts stop here| X["Other networks, Internet"]
```

- An Ethernet broadcast is flooded only within its own VLAN; see [[vlans-and-inter-vlan-routing_en#1. What a VLAN is|IV.F.01 VLANs, section 1]] and [[ethernet-switching-and-mac-tables_en#3. Forwarding and flooding|IV.B.06 Switching, section 3]].
- Ordinary IP routing does not forward one VLAN's Ethernet broadcast into another VLAN.
- Routers should not forward IPv4 directed broadcasts by default, unless explicitly configured to, and never forward the limited broadcast.

A broadcast is therefore never "sent to the whole Internet". See [RFC 919](https://www.rfc-editor.org/rfc/rfc919) and [RFC 2644](https://www.rfc-editor.org/rfc/rfc2644).

## 4. Protocols that rely on broadcast

| Protocol | Why it broadcasts | Kind of broadcast | Detail |
|---|---|---|---|
| ARP | The host knows the next hop's IPv4 address but not its MAC | Ethernet broadcast; not an IPv4 packet | [[arp-and-neighbor-table_en#3. How far ARP reaches\|IV.B.05 ARP, section 3]] |
| DHCP discovery | A host that has just joined a network has no address yet and must find a DHCP server locally | Initial discovery as broadcast | [[host-network-configuration-and-dhcp_en#3. DHCP: automatic configuration\|IV.E.01 Host Configuration, section 3]] |

Because broadcasts stay local, a DHCP server in another subnet needs a relay; see [[host-network-configuration-and-dhcp_en#4. DHCP relay|IV.E.01 DHCP relay]].

## 5. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "A broadcast reaches the whole network, even the Internet" | A broadcast stays within the local broadcast domain; routers do not forward broadcasts by default |
| "Every device that receives a broadcast answers it" | Only devices for which the protocol applies answer; policy and firewalls can also suppress it |
