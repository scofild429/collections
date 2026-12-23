---
title: "IV-C-05 IP Forwarding"
permalink: network/ip_forwarding_hop_by_hop_en
---

[[ip-forwarding-hop-by-hop_zh|IV-C-05 中文版]] · [[networking/packet-delivery/index|IV-C Packet delivery]] · [[network-overview_en|IV-A-01 Networking Overview]]

A **router** joins different networks together and passes packets from one to the next, like a sorting office passing letters along. Routers work at Layer 3 (the network layer, where IP addresses live).

This page explains what a router does with each packet, which parts of the packet's label (**header**) change at each step (**hop**), what TTL is for and how learning routes differs from actually passing packets on. How a host sends the packet to its first router is in [[packet-delivery_en|IV-C-04 Packet Delivery]]; how routes between networks on the Internet are learned is in [[internet-routing-isps-as-and-bgp_en|IV-H-03 Internet Routing: ISPs, AS and BGP]].

## 1. What a router does with a packet

When a router receives a frame addressed to one of its connections, it takes out the IP packet, looks up the destination IP address and picks the next hop and which connection to send it out of:

```mermaid
flowchart TD
    A["Receive the frame and extract the IP packet"] --> B["Check the destination IP, look up the routing / forwarding table (longest prefix match)"]
    B --> C["Choose the egress interface and next hop"]
    C --> D["Update TTL and other required fields, apply any policy"]
    D --> E["Re-encapsulate for the outgoing link and send"]
```

The lookup uses the same "most specific match wins" rule (longest prefix match) as an ordinary computer; see [[routing-tables-and-route-selection_en#5. Longest prefix match|IV-C-01 Routing Tables, section 5]].

A router doesn't need to know the whole route, only who gets the packet next, just as a sorting office only needs to know which van to put a letter on. The next hop toward `8.8.8.8`, for example, might be a connection `10.200.1.1` inside the provider's network. That private next-hop address only has to be reachable on that internal link; the final destination doesn't become a private address.

```text
Router A → Router B → Router C → destination network → server
```

Each router decides the next hop for itself; packets don't carry a list of all the devices on the way.

## 2. What changes at each router

| Information | During ordinary routed forwarding |
|---|---|
| Sender and destination IP | Normally unchanged: they identify the two ends of the conversation; NAT and similar features may change them ([[nat-and-pat_en\|IV-H-02 NAT and PAT]]) |
| TCP / UDP ports | Normally unchanged; PAT and similar features may change them |
| Ethernet sender / destination MAC | Rewritten for each new Ethernet link the packet enters after a router (a fresh envelope at each sorting office) |
| IPv4 TTL | Each router takes one off; when it reaches zero, the packet is thrown away, so packets can't go round in circles forever |
| IPv4 header checksum | Recalculated, because the TTL and other header fields change |

Not every Internet link is Ethernet; other kinds of link wrap the data in their own way. IPv4 forwarding and TTL rules are in [RFC 1812](https://www.rfc-editor.org/rfc/rfc1812).

## 3. TTL and ICMP Time Exceeded

Think of TTL (Time To Live) as how many more routers the packet is allowed to pass. When it runs out, the router usually sends back an ICMP (Internet Control Message Protocol) "Time Exceeded" message. Tools like `traceroute` use those messages to map out the path (see [[linux-network-troubleshooting_en#4. Reading the results correctly|IV-J-01 Troubleshooting, section 4]]).

## 4. Learning routes vs forwarding packets: RIB and FIB

You'll see two terms in more advanced material:

- **RIB (Routing Information Base)**: all the routes the router has learned and chosen, like a road atlas.
- **FIB (Forwarding Information Base)**: the quick-lookup table actually used for each packet, like a cheat sheet taped to the sorting desk.

Keep the two jobs apart:

```text
Learning paths: BGP and other routing protocols exchange information → routes are selected → forwarding tables are installed
Sending data:   an ordinary IP packet arrives → the existing forwarding table is consulted → it goes to the next hop
```

Routes are learned in advance (through routing protocols) or set by hand, and packets are then passed on according to them; the routing protocol doesn't run again for every packet.

## 5. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "Routers always change the sender IP" | Ordinary routing keeps sender and destination IPs; NAT is a separate feature that swaps addresses |
| "A router knows the whole path to the destination" | It only picks the next hop; each router decides for itself |
| "A routing protocol runs for every packet" | Routes are learned beforehand; each packet only needs a lookup in the forwarding table |
