---
title: "IV.B.08 IP Forwarding Hop by Hop: What Routers Do"
permalink: network/ip_forwarding_hop_by_hop_en
---

[[ip-forwarding-hop-by-hop_zh|IV.B.08 中文版]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 Packet delivery]] · [[network-overview_en|IV.B.01 Networking Overview]]

Routers work mainly at L3 (the network layer). This note explains what a router does with each packet, which header fields change at every hop, what TTL is for, and how learning routes differs from forwarding packets. How a host sends the packet to its first router is in [[packet-delivery_en|IV.B.07 Packet Delivery]]; how routes between networks on the Internet are learned is in [[internet-routing-isps-as-and-bgp_en|IV.C.03 Internet Routing: ISPs, AS and BGP]].

## 1. What a router does with a packet

When a router receives a frame addressed to one of its interfaces, it extracts the IP packet, looks up the destination IP and picks the next hop and egress interface:

```mermaid
flowchart TD
    A["Receive the frame and extract the IP packet"] --> B["Check the destination IP, look up the routing / forwarding table (longest prefix match)"]
    B --> C["Choose the egress interface and next hop"]
    C --> D["Update TTL and other required fields, apply any policy"]
    D --> E["Re-encapsulate for the outgoing link and send"]
```

The lookup uses the same longest prefix match as a host; see [[routing-tables-and-route-selection_en#5. Longest prefix match|IV.B.03 Routing Tables, section 5]].

A router does not need to know the complete path, only who gets the packet next. The next hop toward `8.8.8.8`, for example, might be an interface `10.200.1.1` inside the provider's network. That private next-hop address only needs to be reachable on that internal link; the final destination does not become a private address.

```text
Router A → Router B → Router C → destination network → server
```

Each router makes its own next-hop decision; packets do not carry the complete path of devices.

## 2. What changes at each router

| Information | During ordinary routed forwarding |
|---|---|
| Source and destination IP | Normally unchanged, identifying the end-to-end communication; NAT and similar functions may change them ([[nat-and-pat_en\|IV.C.02 NAT and PAT]]) |
| TCP / UDP ports | Normally unchanged; PAT and similar functions may change them |
| Ethernet source / destination MAC | Rewritten for each new Ethernet link the packet enters after a router |
| IPv4 TTL | Decremented at each router; when it runs out, the packet is dropped, which prevents endless loops |
| IPv4 header checksum | Updated, because TTL and other header fields change |

Not every Internet link is Ethernet; other links use their own encapsulation. IPv4 forwarding and TTL rules are in [RFC 1812](https://www.rfc-editor.org/rfc/rfc1812).

## 3. TTL and ICMP Time Exceeded

Think of TTL (Time To Live) as the packet's remaining hop budget. When it runs out, an ICMP (Internet Control Message Protocol) Time Exceeded message is usually sent back; tools like `traceroute` use that feedback to discover the path (see [[linux-network-troubleshooting_en#4. Reading the results correctly|IV.I.01 Troubleshooting, section 4]]).

## 4. Learning routes vs forwarding packets: RIB and FIB

More advanced material uses two terms:

- **RIB (Routing Information Base)**: the routing information that has been learned and selected.
- **FIB (Forwarding Information Base)**: the information the actual forwarding lookups use.

Keep the two processes apart:

```text
Learning paths: BGP and other routing protocols exchange information → routes are selected → forwarding tables are installed
Sending data:   an ordinary IP packet arrives → the existing forwarding table is consulted → it goes to the next hop
```

Usable paths are learned through routing protocols or configured, and packets are then forwarded according to them; a routing protocol does not run again for every packet.

## 5. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "Routers always change the source IP" | Ordinary routing keeps source and destination IPs; NAT is a separate translation function |
| "A router knows the whole path to the destination" | It only chooses the next hop; each router decides for itself |
| "A routing protocol runs for every packet" | Routes are learned beforehand; each packet only consults the forwarding table |
