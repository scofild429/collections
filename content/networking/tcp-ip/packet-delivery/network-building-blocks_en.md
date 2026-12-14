---
title: "Network Building Blocks: Devices, Layers, Encapsulation and Ports"
permalink: network/network_building_blocks_en
---

[[network-building-blocks_zh|中文版]] · [[networking/tcp-ip/packet-delivery/index|Packet delivery]] · [[network-overview_en|Networking Overview]]

Each note in [[networking/index|Networking]] relies on a few basics: which devices make up a network, how data is split into layers, how each layer wraps the one above it, and how ports pick the application on a host. This note introduces those basics once. Example addresses follow the [[network-overview_en#1. Scope and example conventions|shared conventions]].

## 1. What a network is made of

Networks let devices exchange data. A computer loading a website, a phone reaching a storage device at home, a compute node reading from a storage server: each has to deliver data to another device and get a reply back.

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

The router's side facing the provider is the WAN side.

| Term | Think of it as | Detail |
|---|---|---|
| Host | A device that sends or receives data: a computer, phone or server | |
| Interface | A device's connection to a network: a wired NIC, a wireless NIC, a virtual interface | |
| NIC (Network Interface Card) | The hardware that provides the network connection | |
| LAN (Local Area Network) | The network within a home, office or similar local area | |
| WAN (Wide Area Network) | A network spanning a larger area; a home router's WAN port usually faces the provider | |
| Switch | Forwards frames by MAC address within one Layer 2 network (L2) | [[ethernet-switching-and-mac-tables_en\|Ethernet Switching]] |
| Router | Forwards packets between IP networks by destination IP and routing table (L3) | [[ip-forwarding-hop-by-hop_en\|IP Forwarding]] |
| AP (Access Point) | Lets Wi-Fi devices join the local network | |
| ISP (Internet Service Provider) | The provider that connects your network to the Internet | [[internet-routing-isps-as-and-bgp_en\|Internet Routing]] |
| Internet | The global network formed by many independently run networks connected to each other | [[internet-routing-isps-as-and-bgp_en#2. Autonomous systems and ASNs\|Autonomous systems]] |

A home "wireless router" usually packs a router, a switch, an access point, DHCP, NAT and a firewall into one box. **Being in the same box does not make them the same concept**; each function has its own note: [[host-network-configuration-and-dhcp_en|DHCP]], [[nat-and-pat_en|NAT]], [[firewalls-and-dmz_en|firewalls]].

## 2. Layers

Layering lets each protocol handle one part of the problem. These layers are enough; there is no need to memorize the full seven-layer OSI model:

| Layer | Main information | Data unit / purpose |
|---|---|---|
| Application | Web requests, DNS queries, ... | What the application wants to say |
| Transport, L4 | TCP / UDP, source and destination ports | TCP segment or UDP datagram |
| Network, L3 | Source and destination IP | IP packet, addressed across networks |
| Data link, L2 | Source and destination MAC | Ethernet frame, delivered within the current Layer 2 network |
| Physical, L1 | Electrical, optical or radio signals | Carries bits to the next device |

A MAC (Media Access Control) address is the address used by Ethernet and other Layer 2 networks, written as six hexadecimal groups such as `02:00:00:00:00:20`. IP addresses are covered in [[ipv4-addresses_en|IPv4 Addresses]].

## 3. Encapsulation

On the way down, each layer wraps the data in its own header; the receiver unwraps it layer by layer and hands the data to the application. For TCP:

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

In these notes, "packet" usually means an IP packet and "frame" an Ethernet frame; they belong to different layers. The IP header and the Ethernet header carry different kinds of destination, which is why a router builds a new frame at every hop: the rule is in [[packet-delivery_en#3. The first hop to a remote destination|Packet Delivery, section 3]], what a router rewrites in [[ip-forwarding-hop-by-hop_en#2. What changes at each router|IP Forwarding, section 2]].

## 4. Ports, TCP and UDP

The IP address finds the destination interface; the TCP/UDP port tells the operating system which service or communication endpoint gets the data. One machine can run many applications at once:

| Address and port | Common meaning |
|---|---|
| `192.168.1.20:22`, TCP | SSH remote login |
| `192.168.1.20:443`, TCP | HTTPS website |
| `192.168.1.1:53`, UDP or TCP | DNS |

- The number after the colon is the port, not part of the IP address.
- TCP and UDP each have their own port space.
- Clients use a source port too, usually picked temporarily by the system. Ports are what let NAT share one public address among many hosts; see [[nat-and-pat_en#3. PAT: many hosts sharing one address|PAT]].
- Port assignments can be customized; the table shows common conventions.

| Protocol | What it provides |
|---|---|
| TCP (Transmission Control Protocol) | A reliable, ordered byte stream |
| UDP (User Datagram Protocol) | Individual datagrams; the protocol itself guarantees neither delivery nor order |

HTTPS can also run over QUIC, which uses UDP; the HTTPS examples in these notes assume TCP. To see which process listens on which port, use `ss`; see [[linux-network-troubleshooting_en#1. Commands by layer|Troubleshooting, section 1]]. Finding and stopping the process behind a port is in [[linux-processes-and-ports_en#2. Which process uses a port|Processes and Ports, section 2]].
