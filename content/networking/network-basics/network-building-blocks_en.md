---
title: "IV-A-02 Building Blocks"
permalink: network/network_building_blocks_en
---

[[network-building-blocks_zh|IV-A-02 中文版]] · [[networking/network-basics/index|IV-A Network basics]] · [[network-overview_en|IV-A-01 Networking Overview]]

Every note in [[networking/index|IV Networking]] relies on a few basics: which devices make up a network, how data is split into layers, how each layer wraps the one above it like envelopes inside envelopes, and how ports pick the right program on a machine. This page explains those basics once. Example addresses follow the [[network-overview_en#1. Scope and example conventions|IV-A-01 shared conventions]].

## 1. What a network is made of

Networks let devices swap data. A computer loading a website, a phone reaching a storage box at home, a cluster computer reading from a storage server: each one has to get data to another device and get a reply back.

A home network:

```mermaid
flowchart LR
    L["Laptop"] --- SW["Switch / Wi-Fi access point"]
    P["Phone"] --- SW
    SW --- R["Home router"]
    R --- ISP["ISP"] --- I["Internet"] --- S["Server"]
    subgraph LAN["Local network (LAN)"]
        L
        P
        SW
    end
```

The side of the router facing your Internet provider is called the WAN side.

| Term | Think of it as | Detail |
|---|---|---|
| Host | A device that sends or receives data: a computer, phone or server | |
| Interface | One of a device's connections to a network: a cable socket, a Wi-Fi adapter, or a virtual one made in software | |
| NIC (Network Interface Card) | The hardware that provides the network connection | |
| LAN (Local Area Network) | The network inside a home, office or similar small area | |
| WAN (Wide Area Network) | A network covering a larger area; a home router's WAN socket usually connects to the provider | |
| Switch | Passes data along by hardware (MAC) address within one local network (Layer 2, L2) | [[ethernet-switching-and-mac-tables_en\|IV-C-04 Ethernet Switching]] |
| Router | Passes data between different IP networks, using the destination IP address and its list of routes (Layer 3, L3) | [[ip-forwarding-hop-by-hop_en\|IV-C-06 IP Forwarding]] |
| AP (Access Point) | Lets Wi-Fi devices join the local network | |
| ISP (Internet Service Provider) | The provider that connects your network to the Internet | [[internet-routing-isps-as-and-bgp_en\|IV-D-03 Internet Routing]] |
| Internet | The worldwide network made of many separately run networks joined together | [[internet-routing-isps-as-and-bgp_en#2. Autonomous systems and ASNs\|IV-D-03 Autonomous systems]] |

A home "wireless router" usually packs a router, a switch, a Wi-Fi access point, DHCP, NAT and a firewall into one box. **Sharing a box doesn't make them the same thing**: they're separate jobs, and each has its own note: [[host-network-configuration-and-dhcp_en|IV-F-01 DHCP]], [[nat-and-pat_en|IV-D-02 NAT]], [[firewalls-and-dmz_en|IV-H-01 firewalls]].

## 2. Layers

Networking is split into layers so that each set of rules (each **protocol**) only has to handle one part of the problem. Think of the postal system: the letter's content, the envelope's address and the delivery truck are separate concerns. These five layers are all you need; you don't have to learn the full seven-layer OSI model:

| Layer | Main information | Data unit / purpose |
|---|---|---|
| Application | Web requests, DNS questions, ... | What the program wants to say |
| Transport, L4 | TCP / UDP, sender and receiver ports | TCP segment or UDP datagram |
| Network, L3 | Sender and receiver IP addresses | IP packet, addressed to anywhere across networks |
| Data link, L2 | Sender and receiver MAC addresses | Ethernet frame, delivered only within the current local network |
| Physical, L1 | Electrical, light or radio signals | Carries the raw bits to the next device |

A MAC (Media Access Control) address is the hardware address used by Ethernet and similar local networks. It's written as six pairs of hexadecimal digits, such as `02:00:00:00:00:20`. IP addresses are covered in [[ipv4-addresses_en|IV-B-01 IPv4 Addresses]].

## 3. Encapsulation

**Encapsulation** means wrapping. On the way out, each layer puts the data inside its own envelope by adding a **header** (a label with its addresses and instructions). The receiver opens the envelopes one by one and hands the data to the program. For TCP:

```text
Ethernet Frame
┌──────────────────────────────────────────────┐
│ Source MAC / Destination MAC                 │
│  ┌────────────────────────────────────────┐  │
│  │ IP Packet: Source IP / Destination IP  │  │
│  │  ┌──────────────────────────────────┐  │  │
│  │  │ TCP: Source Port / Dest Port     │  │  │
│  │  │ Application Data                 │  │  │
│  │  └──────────────────────────────────┘  │  │
│  └────────────────────────────────────────┘  │
└──────────────────────────────────────────────┘
```

In these notes, "packet" usually means an IP packet and "frame" an Ethernet frame; they belong to different layers. The IP header holds the final destination, while the Ethernet header holds only the next device on the way. That's why a router builds a new frame at every step (**hop**), like putting a letter into a fresh envelope at each sorting office. The rule is in [[packet-delivery_en#3. The first hop to a remote destination|IV-C-05 Packet Delivery, section 3]], what a router rewrites in [[ip-forwarding-hop-by-hop_en#2. What changes at each router|IV-C-06 IP Forwarding, section 2]].

## 4. Ports, TCP and UDP

The IP address finds the right machine (or, strictly, the right network connection on it). The TCP/UDP **port** tells the operating system which program on that machine gets the data. If the IP address is a building's street address, the port is the apartment number. One machine can run many programs at once:

| Address and port | Common meaning |
|---|---|
| `192.168.1.20:22`, TCP | SSH remote login |
| `192.168.1.20:443`, TCP | Secure website (HTTPS) |
| `192.168.1.1:53`, UDP or TCP | DNS (looking up names) |

- The number after the colon is the port, not part of the IP address.
- TCP and UDP each have their own separate set of port numbers.
- The machine starting a conversation uses a port too, usually a temporary one picked by the system. Ports are what let NAT share one public address among many devices; see [[nat-and-pat_en#3. PAT: many hosts sharing one address|IV-D-02 PAT]].
- Ports can be changed; the table shows the usual choices.

| Protocol | What it provides |
|---|---|
| TCP (Transmission Control Protocol) | A reliable connection: everything arrives, in order, like a phone call |
| UDP (User Datagram Protocol) | Separate messages, like postcards: UDP itself promises neither that they arrive nor that they arrive in order |

HTTPS can also run over QUIC, which uses UDP; the HTTPS examples in these notes assume TCP. To see which program is listening on which port, use `ss`; see [[linux-network-troubleshooting_en#1. Commands by layer|IV-J-01 Troubleshooting, section 1]]. Finding and stopping the program behind a port is in [[linux-processes-and-ports_en#2. Which process uses a port|VII-E-04 Processes and Ports, section 2]].
