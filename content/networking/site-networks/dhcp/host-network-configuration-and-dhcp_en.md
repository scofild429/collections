---
title: "IV.E.01 Host Network Configuration: Static Addresses and DHCP"
permalink: network/host_network_configuration_and_dhcp_en
---

[[host-network-configuration-and-dhcp_zh|IV.E.01 中文版]] · [[networking/site-networks/dhcp/index|IV.E.00 DHCP]] · [[network-overview_en|IV.B.01 Networking Overview]]

Before a host can communicate, it needs four settings: an address, a prefix, a default gateway and a DNS server. This note explains what each one is for and the two ways a host gets them: static configuration and DHCP. How the host then uses them when sending is in [[packet-delivery_en|IV.B.07 Packet Delivery]] and [[dns-and-name-resolution_en|IV.H.01 DNS and Name Resolution]]; how to view them on Linux is in [[linux-network-troubleshooting_en#2. A read-only observation exercise|IV.I.01 Troubleshooting, section 2]].

## 1. The four basic parameters

| Parameter | Example | Question it answers | Detail |
|---|---|---|---|
| IP address | `192.168.1.100` | Which address does this interface use? | [[ipv4-addresses_en\|IV.A.01 IPv4 Addresses]] |
| Prefix / subnet mask | `/24` or `255.255.255.0` | Which addresses are in the directly connected subnet? | [[ipv4-subnetting-and-cidr_en#2. CIDR notation and prefix length\|IV.A.02 Subnetting §2]] |
| Default gateway | `192.168.1.1` | Which router gets traffic when no more specific route matches? | [[routing-tables-and-route-selection_en#3. Default route and default gateway\|IV.B.03 Routing Tables §3]] |
| DNS server | `192.168.1.1` | Whom to ask for the address behind a name? | [[dns-and-name-resolution_en#4. Choosing DNS servers: resolv.conf and search domains\|IV.H.01 DNS §4]] |

DNS server and gateway can be the same address, because a home router may double as a DNS forwarder, or they can be completely different. The DNS server can even sit in another subnet, as long as there is a usable route and access is allowed.

## 2. Static configuration

With static configuration, the administrator sets each parameter explicitly. For a compute node:

```text
IP Address:       10.20.0.10
Prefix:           /24
Default Gateway:  10.20.0.1
DNS Server:       10.10.0.53
```

Servers, router interfaces and switch management interfaces often need stable addresses. Here the DNS server is in the management subnet, so the compute node also needs a route to that subnet and a policy that allows DNS queries. How static addresses and DHCP ranges are kept apart is part of the [[site-network-design_en#2. An address plan for an HPC and AI cluster|IV.D.01 address plan]].

## 3. DHCP: automatic configuration

DHCP (Dynamic Host Configuration Protocol) lets hosts obtain their IP address, mask, gateway, DNS and other parameters automatically. The typical first exchange is called **DORA**:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as DHCP Server
    C->>S: Discover: looking for a server
    S-->>C: Offer: an address and settings
    C->>S: Request: asks to use the offer
    S-->>C: Acknowledge (ACK): lease confirmed
```

- A client that has just joined the network and has no address yet normally sends the initial discovery as a broadcast; see [[ipv4-broadcast_en#4. Protocols that rely on broadcast|IV.A.03 IPv4 Broadcast, section 4]].
- What it receives is a time-limited **lease**, which it must renew later.
- Renewal does not necessarily repeat all four steps, and not every DHCP message is a broadcast.

Each message with its addresses and ports, the renewal timers T1 and T2, and why a host that renews its lease does not prove that new clients are served are in [[dhcp-exchange-relay-and-scopes_en#2. The DORA exchange|IV.E.02 DHCP: Exchange, Relay and Scope Selection, sections 2 and 3]].

## 4. DHCP relay

If the DHCP server is in another subnet, a DHCP relay usually forwards the requests to it. Routers do not simply spread local broadcasts to every network.

```mermaid
flowchart LR
    C["Client in VLAN 20"] -->|"broadcast Discover"| R["DHCP relay"]
    R -->|"unicast to the server"| S["DHCP server in another subnet"]
```

The relay writes its own address in the client's VLAN into the `giaddr` field, and the server uses it to pick the scope; see [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool|IV.E.02 DHCP, section 4]].

## 5. A lease is not connectivity

Obtaining an address only means the configuration step succeeded; the gateway, DNS, routing and firewalls can still affect later traffic. The order for checking them is in [[linux-network-troubleshooting_en#3. Narrowing down a fault|IV.I.01 Troubleshooting, section 3]].

| Misconception | Better understanding |
|---|---|
| "A DHCP lease means the Internet works" | Gateway, DNS, routing and firewalls can still fail |
| "The DNS server must be the gateway" | They can be the same address or different ones, even in different subnets |
