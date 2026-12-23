---
title: "IV-D-01 Host Network Setup"
permalink: network/host_network_configuration_and_dhcp_en
---

[[host-network-configuration-and-dhcp_zh|IV-D-01 中文版]] · [[networking/dhcp/index|IV-D DHCP]] · [[network-overview_en|IV-A-01 Networking Overview]]

Before a computer can talk on a network, it needs four settings: an address, a prefix, a default gateway and a DNS server. This page explains what each one is for and the two ways a computer gets them: typed in by hand (**static**), or handed out automatically by **DHCP**. How the host then uses them when sending is in [[packet-delivery_en|IV-C-04 Packet Delivery]] and [[dns-and-name-resolution_en|IV-I-01 DNS and Name Resolution]]; how to view them on Linux is in [[linux-network-troubleshooting_en#2. A read-only observation exercise|IV-J-01 Troubleshooting, section 2]].

## 1. The four basic parameters

| Parameter | Example | Question it answers | Detail |
|---|---|---|---|
| IP address | `192.168.1.100` | What's my address on this connection? | [[ipv4-addresses_en\|IV-B-01 IPv4 Addresses]] |
| Prefix / subnet mask | `/24` or `255.255.255.0` | Which addresses are on my own local network? | [[ipv4-subnetting-and-cidr_en#2. CIDR notation and prefix length\|IV-B-02 Subnetting §2]] |
| Default gateway | `192.168.1.1` | Which router do I send things to when no more specific route fits (the way out)? | [[routing-tables-and-route-selection_en#3. Default route and default gateway\|IV-C-01 Routing Tables §3]] |
| DNS server | `192.168.1.1` | Who do I ask to turn a name into an address? | [[dns-and-name-resolution_en#4. Choosing DNS servers: resolv.conf and search domains\|IV-I-01 DNS §4]] |

The DNS server and the gateway can be the same address, because a home router often passes DNS questions on as well, or they can be completely different. The DNS server can even be in another subnet, as long as there's a route to it and access is allowed.

## 2. Static configuration

With static configuration, the admin types in every setting by hand. For a cluster computer:

```text
IP Address:       10.20.0.10
Prefix:           /24
Default Gateway:  10.20.0.1
DNS Server:       10.10.0.53
```

Servers, routers and switches' management connections often need addresses that never change. Here the DNS server is in the management subnet, so the cluster computer also needs a route to that subnet, and the rules must allow DNS questions. How fixed addresses and DHCP ranges are kept apart is part of the [[site-network-design_en#2. An address plan for an HPC and AI cluster|IV-G-01 address plan]].

## 3. DHCP: automatic configuration

DHCP (Dynamic Host Configuration Protocol) lets computers get their IP address, mask, gateway, DNS and other settings automatically, like a hotel front desk handing out room keys. The usual first conversation is called **DORA**, after its four steps:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as DHCP Server
    C->>S: Discover: looking for a server
    S-->>C: Offer: an address and settings
    C->>S: Request: asks to use the offer
    S-->>C: Acknowledge (ACK): lease confirmed
```

- A computer that's just joined the network has no address yet, so it normally sends its first "is anyone there?" as a broadcast to everyone; see [[ipv4-broadcast_en#4. Protocols that rely on broadcast|IV-B-03 IPv4 Broadcast, section 4]].
- What it gets is a **lease**: the address is lent for a limited time and has to be renewed later.
- Renewing doesn't always repeat all four steps, and not every DHCP message is a broadcast.

Each message with its addresses and ports, the renewal timers T1 and T2, and why a computer renewing its lease doesn't prove that newcomers get answers, are in [[dhcp-exchange-relay-and-scopes_en#2. The DORA exchange|IV-D-02 DHCP: Exchange, Relay and Scope Selection, sections 2 and 3]].

## 4. DHCP relay

If the DHCP server is in another subnet, a go-between called a **DHCP relay** usually passes the requests on to it. Routers don't simply copy local broadcasts into every network.

```mermaid
flowchart LR
    C["Client in VLAN 20"] -->|"broadcast Discover"| R["DHCP relay"]
    R -->|"unicast to the server"| S["DHCP server in another subnet"]
```

The relay writes its own address in the computer's VLAN into the `giaddr` field, and the server uses that to pick the right set of addresses (the **scope**); see [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool|IV-D-02 DHCP, section 4]].

## 5. A lease is not connectivity

Getting an address only means the setup step worked; the gateway, DNS, routing and firewalls can still get in the way afterwards. The order to check them in is in [[linux-network-troubleshooting_en#3. Narrowing down a fault|IV-J-01 Troubleshooting, section 3]].

| Common mistake | What's actually true |
|---|---|
| "A DHCP lease means the Internet works" | The gateway, DNS, routing and firewalls can still fail |
| "The DNS server must be the gateway" | They can be the same address or different ones, even in different subnets |
