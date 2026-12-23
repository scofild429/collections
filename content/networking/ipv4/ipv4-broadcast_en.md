---
title: "IV-B-03 IPv4 Broadcast"
permalink: network/ipv4_broadcast_en
---

[[ipv4-broadcast_zh|IV-B-03 中文版]] · [[networking/ipv4/index|IV-B IPv4 addressing]] · [[network-overview_en|IV-A-01 Networking Overview]]

A **broadcast** is a message sent to every device on the local network at once, like an announcement over an office loudspeaker. This page explains what broadcasts are for, the difference between a hardware-level (Layer 2) broadcast and an IPv4 broadcast, how far a broadcast reaches and which protocols depend on it. How to calculate a subnet's broadcast address is in [[ipv4-subnetting-and-cidr_en#5. More network and broadcast addresses|IV-B-02 Subnetting, section 5]]. IPv6 has no broadcast; it uses multicast (messages to a group) instead.

## 1. What broadcast is for

| Delivery | Sent to |
|---|---|
| Unicast | One destination, like a phone call |
| Multicast | A group of receivers who signed up, like a mailing list |
| Broadcast | Everyone in the **broadcast domain** (the area a broadcast reaches), like a loudspeaker announcement |

Broadcast is usually for "I don't know who to ask yet, so I'll ask everyone nearby".

A broadcast goes to the whole domain, but **there's no guarantee every device receives it, reads it or answers**. The protocol, the device's state, isolation settings and firewalls all play a part.

## 2. Layer 2 broadcast and IPv4 broadcast

| Type | Example destination | Meaning |
|---|---|---|
| Ethernet broadcast, L2 | `ff:ff:ff:ff:ff:ff` | A frame to the whole local network, normally only within one VLAN |
| IPv4 directed (subnet) broadcast, L3 | `192.168.1.255` for a `/24` | A broadcast to one particular IPv4 subnet |
| IPv4 limited broadcast, L3 | `255.255.255.255` | A broadcast on the local network only; routers never pass it on |

On Linux, `ip -4 addr` shows a connection's subnet broadcast address after `brd`; see [[linux-network-troubleshooting_en#2. A read-only observation exercise|IV-J-01 Troubleshooting, section 2]].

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

- An Ethernet broadcast is copied to every port, but only within its own VLAN; see [[vlans-and-inter-vlan-routing_en#1. What a VLAN is|IV-E-01 VLANs, section 1]] and [[ethernet-switching-and-mac-tables_en#3. Forwarding and flooding|IV-C-03 Switching, section 3]].
- Normal IP routing doesn't carry one VLAN's Ethernet broadcast into another VLAN.
- By default, routers shouldn't pass on IPv4 subnet broadcasts unless someone has set them up to, and they never pass on the limited broadcast.

So a broadcast is never "sent to the whole Internet". See [RFC 919](https://www.rfc-editor.org/rfc/rfc919) and [RFC 2644](https://www.rfc-editor.org/rfc/rfc2644).

## 4. Protocols that rely on broadcast

| Protocol | Why it broadcasts | Kind of broadcast | Detail |
|---|---|---|---|
| ARP | The computer knows the next device's IPv4 address but not its hardware (MAC) address | Ethernet broadcast; not an IPv4 packet | [[arp-and-neighbor-table_en#3. How far ARP reaches\|IV-C-02 ARP, section 3]] |
| DHCP discovery | A computer that's just joined a network has no address yet and has to find a DHCP server nearby | The first "is anyone there?" goes out as a broadcast | [[host-network-configuration-and-dhcp_en#3. DHCP: automatic configuration\|IV-D-01 Host Configuration, section 3]] |

Because broadcasts stay local, a DHCP server in another subnet needs a go-between (a **relay**); see [[host-network-configuration-and-dhcp_en#4. DHCP relay|IV-D-01 DHCP relay]].

## 5. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "A broadcast reaches the whole network, even the Internet" | A broadcast stays inside the local broadcast domain; routers don't pass broadcasts on by default |
| "Every device that receives a broadcast answers it" | Only the devices the message is meant for answer; settings and firewalls can also block it |
