---
title: "Networking Overview: From Address Planning to Internet Communication"
aliases:
  - Network
---

# Networking Overview: From Address Planning to Internet Communication

中文版：[[Network_Overview_ZH]]

This page is the entry point to the networking notes in this folder. It shows which note answers which question, introduces the basics every note relies on (devices, layers, encapsulation, ports), and ties everything together by following one website request from start to finish. Each topic note can be read on its own and links to the others where it needs them.

## 1. Scope and example conventions

- The notes mainly cover **IPv4 on ordinary Ethernet LANs**. Wi-Fi uses a different frame format, but addresses, subnets, gateways and routing work the same way.
- IPv6 has different address rules, replaces ARP with the Neighbor Discovery Protocol (NDP), and uses multicast instead of broadcast. Do not carry every detail here over to IPv6.
- Linux examples use iproute2 (`ip`); the DNS note distinguishes systems with and without systemd-resolved.

All notes share one set of example addresses:

| Role | Example address |
|---|---|
| Home computer | `192.168.1.100/24` |
| Peer on the same LAN | `192.168.1.20/24` |
| Default gateway (the home router's LAN interface) | `192.168.1.1` |
| Home router's public address (fictional) | `203.0.113.27` |
| Remote web server (fictional) | `198.51.100.80` |

`203.0.113.0/24`, `198.51.100.0/24` and `192.0.2.0/24` are reserved for documentation and must not be used as real public service addresses; see [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737). `8.8.8.8` only stands for "some public destination".

## 2. Map of the notes and reading order

| Order | Note | Questions it answers |
|---|---|---|
| 1 | This page | What is a network made of? How is data layered and encapsulated? What happens during one request, end to end? |
| 2 | [[IPv4_Addressing_and_Subnetting_EN\|IPv4 Addressing, Subnetting and Broadcast]] | What does `192.168.10.25/21` mean? How are network and broadcast addresses calculated? Which addresses are private? |
| 3 | [[IP_Allocation_and_Network_Design_EN\|IP Allocation and Network Design]] | Where do public addresses come from? How does an administrator plan subnets, VLANs, DHCP, gateways and firewalls? |
| 4 | [[Routing_ARP_and_Switching_EN\|Packet Delivery: Routing Tables, ARP and Switching]] | How does a host decide where to send a packet? How do ARP, switches and routers deliver it hop by hop? |
| 5 | [[NAT_and_Internet_Routing_EN\|NAT and Internet Routing]] | How do private addresses reach the Internet? How do ISPs, autonomous systems and BGP carry packets worldwide? |
| 6 | [[DNS_and_Name_Resolution_EN\|DNS and Name Resolution]] | How does a name become an address? How does Linux choose name sources and DNS servers? |
| 7 | [[Linux_Network_Troubleshooting_EN\|Linux Network Inspection and Troubleshooting]] | Which command shows each layer? In what order should a fault be narrowed down? |

On a first read, go in order: understand what problem each concept solves, then study the examples. There is no need to memorize abbreviations first; they are listed in section 7.

## 3. What a network is made of

Networks let devices exchange data. A computer loading a website, a phone reaching a storage device at home, a compute node reading from a storage server: each has to deliver data to another device and get a reply back.

A home network:

```text
Laptop ──┐
         ├── Switch / Wi-Fi access point ── Home router ── ISP ── Internet ── Server
Phone  ──┘       local network (LAN)             │
                                     side facing outside (WAN)
```

| Term | Think of it as |
|---|---|
| Host | A device that sends or receives data: a computer, phone or server |
| Interface | A device's connection to a network: a wired NIC, a wireless NIC, a virtual interface |
| NIC (Network Interface Card) | The hardware that provides the network connection |
| LAN (Local Area Network) | The network within a home, office or similar local area |
| WAN (Wide Area Network) | A network spanning a larger area; a home router's WAN port usually faces the provider |
| Switch | Forwards frames by MAC address within one Layer 2 network (L2) |
| Router | Forwards packets between IP networks by destination IP and routing table (L3) |
| AP (Access Point) | Lets Wi-Fi devices join the local network |
| ISP (Internet Service Provider) | The provider that connects your network to the Internet |
| Internet | The global network formed by many independently run networks connected to each other |

A home "wireless router" usually packs a router, a switch, an access point, DHCP, NAT and a firewall into one box. **Being in the same box does not make them the same concept**; each function is explained in its own note.

## 4. Layers, encapsulation and ports

### 4.1 Layers

Layering lets each protocol handle one part of the problem. These layers are enough; there is no need to memorize the full seven-layer OSI model:

| Layer | Main information | Data unit / purpose |
|---|---|---|
| Application | Web requests, DNS queries, ... | What the application wants to say |
| Transport, L4 | TCP / UDP, source and destination ports | TCP segment or UDP datagram |
| Network, L3 | Source and destination IP | IP packet, addressed across networks |
| Data link, L2 | Source and destination MAC | Ethernet frame, delivered within the current Layer 2 network |
| Physical, L1 | Electrical, optical or radio signals | Carries bits to the next device |

A MAC (Media Access Control) address is the address used by Ethernet and other Layer 2 networks, written as six hexadecimal groups such as `02:00:00:00:00:20`. IP addresses are covered in [[IPv4_Addressing_and_Subnetting_EN|IPv4 Addressing, Subnetting and Broadcast]].

### 4.2 Encapsulation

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

In these notes, "packet" usually means an IP packet and "frame" an Ethernet frame; they belong to different layers. **The IP address names the end-to-end destination; the MAC address names only the next hop on the current Layer 2 link.** That is why routers re-encapsulate at every hop; see [[Routing_ARP_and_Switching_EN|Packet Delivery]].

### 4.3 IP addresses and ports

The IP address finds the destination interface; the TCP/UDP port tells the operating system which service or communication endpoint gets the data. One machine can run many applications at once:

| Address and port | Common meaning |
|---|---|
| `192.168.1.20:22`, TCP | SSH remote login |
| `192.168.1.20:443`, TCP | HTTPS website |
| `192.168.1.1:53`, UDP or TCP | DNS |

The number after the colon is the port, not part of the IP address. TCP and UDP each have their own port space; clients use a source port too, usually picked temporarily by the system. Port assignments can be customized; the table shows common conventions.

TCP (Transmission Control Protocol) provides a reliable, ordered byte stream. UDP (User Datagram Protocol) sends individual datagrams, and the protocol itself guarantees neither delivery nor order. HTTPS can also run over QUIC, which uses UDP; the HTTPS examples in these notes assume TCP.

## 5. The big picture: from address plan to one website request

### 5.1 Before any traffic: how addresses and networks are set up

```text
IANA / RIR: allocate public address resources
    ↓
ISP / large organization: receives public IP prefixes
    ↓
Administrator: plans internal address pools, subnets and VLANs
    ↓
Administrator: configures routers / L3 switches, gateways, DHCP, DNS, firewalls, NAT
    ↓
Host: gets IP, prefix, gateway and DNS through DHCP or static configuration
```

Details: [[IP_Allocation_and_Network_Design_EN|IP Allocation and Network Design]].

### 5.2 One diagram of the whole system

```text
                  Global Internet / other ASes
                             │          ASes exchange prefix reachability via BGP
                            ISP
                             │          public IP assigned to the edge
                  ┌──────────┴──────────┐
                  │     Edge Router     │
                  │    NAT / Firewall   │
                  └──────────┬──────────┘
                             │          private network
                  ┌──────────┴──────────┐
                  │      L3 Switch      │      SVIs act as each VLAN's default gateway
                  └─────┬──────────┬────┘
                     VLAN 10    VLAN 20         usually one VLAN per subnet
                        │          │
                     Switch     Switch          forward frames by MAC
                      │   │      │   │
                     PC  Server Node Node
```

This is an enterprise or cluster layout. A home network is a reduced version of it: one box acts as edge router, NAT, firewall, switch and access point.

### 5.3 Every packet: how a host decides the first step

```text
Destination IP (obtained through DNS first if a name was given)
   ↓
Routing table lookup (longest prefix match)
   ├── on-link:     ARP for the destination's MAC → switch → destination host
   └── via gateway: ARP for the gateway's MAC → router → NAT if needed → ISP → ... → destination network
```

The full flowchart is in [[Routing_ARP_and_Switching_EN#9. Summary of how a host sends a packet|Packet Delivery, section 9]].

### 5.4 A computer opens a website

The computer is configured as `192.168.1.100/24` with gateway `192.168.1.1`, and the website resolves to the documentation address `198.51.100.80`. This is a conceptual walk-through, not a server you can actually reach:

1. **Look up the name.** The application gets the site's address from a cache or from DNS. Any DNS query needed is itself routed and delivered like other traffic. → [[DNS_and_Name_Resolution_EN|DNS and Name Resolution]]
2. **Choose a route.** The kernel looks up its routes: the server does not match the local `/24`, and no more specific remote route matches, so the default gateway is used. → [[Routing_ARP_and_Switching_EN|Packet Delivery]]
3. **Find the local next hop.** The gateway's MAC comes from the neighbor table; if there is no usable entry, the computer first sends an ARP request for the gateway.
4. **Send the first hop.** The NIC sends a frame whose destination MAC is the gateway's, while the IP packet inside is still addressed to `198.51.100.80`. The switch or access point delivers the frame to the gateway.
5. **Leave through the edge.** The router forwards the packet and, as configured, translates the source `192.168.1.100:50000` to `203.0.113.27:62001`. → [[NAT_and_Internet_Routing_EN|NAT and Internet Routing]]
6. **Cross the networks.** The ISP and other networks look up their forwarding tables hop by hop and carry the packet along previously learned paths to the destination network.
7. **Reach the server.** The last router delivers the packet on the destination link; if that link is IPv4 Ethernet, it uses ARP for the server's MAC when needed. The server's network stack hands the data to the service on the destination port.
8. **Return the response.** The server replies to `203.0.113.27:62001`. The reply crosses the Internet to the home edge, which uses its NAT mapping to restore `192.168.1.100:50000` and hands it to the application on the computer.

A real TCP exchange involves many packets: setting up the connection, sending the request and returning the content. The response direction is routed independently, and paths across the Internet are not necessarily symmetric, but in this example the reply must come back through the edge device that holds the NAT state, or it cannot be translated back. Even when every route is correct, firewall policy and whether the service is listening decide whether the request succeeds.

## 6. Key relationships

| Concept | Role |
|---|---|
| IP address | Identifies a network interface |
| Prefix / subnet mask | Defines the boundary of an IP network |
| Network address / prefix | Names a whole IP network; routing tables and Internet routing are organized by prefix |
| Broadcast address | Addresses all hosts in the subnet |
| DHCP | Configures IP, prefix, gateway and DNS automatically |
| VLAN | Divides switches into separate Layer 2 broadcast domains |
| DNS / name resolution | Answers "which address?" |
| Routing table | Answers "which interface, and which next hop?" |
| Default gateway | The next-hop router used when no more specific route matches |
| ARP | Resolves a next hop's IPv4 address to a MAC on the local link |
| MAC address | Layer 2 address, meaningful only on the current link |
| Switch | Forwards frames by MAC within one Layer 2 network |
| Router | Forwards packets between networks by destination IP, hop by hop |
| NAT / PAT | Translates between private and public addresses (and ports) |
| Firewall | Decides which traffic is allowed; a different function from NAT |
| ISP | Connects your network to the Internet |
| AS / ASN | An independently administered network on the Internet, and its number |
| BGP | Exchanges prefix reachability between ASes; not a stop that packets pass through |

In one sentence:

> The administrator plans addresses and subnets, and DHCP or static configuration hands them to hosts. A host looks up its routing table to decide whether to deliver directly or via a gateway: local delivery relies on ARP and switches, traffic to other networks goes to a router. Private IPv4 usually passes through NAT on the way out, and ISPs and other networks then forward the packet hop by hop, along prefix routes learned through BGP, to the destination network.

## 7. Glossary

| Abbreviation | Full name | Meaning |
|---|---|---|
| IP | Internet Protocol | Carries packets between networks |
| IPv4 | Internet Protocol Version 4 | IP with 32-bit addresses |
| IPv6 | Internet Protocol Version 6 | IP with 128-bit addresses |
| CIDR | Classless Inter-Domain Routing | The "address/prefix length" notation and routing by prefix |
| LPM | Longest Prefix Match | Route selection rule: the most specific matching prefix wins |
| LAN | Local Area Network | A local network: home, office |
| WAN | Wide Area Network | A network spanning a larger area |
| VLAN | Virtual Local Area Network | A logical Layer 2 network on switches |
| AP | Access Point | Connects Wi-Fi devices to the LAN |
| NIC | Network Interface Card | Network adapter hardware |
| MAC | Media Access Control | A MAC address is a Layer 2 address |
| ARP | Address Resolution Protocol | Resolves IPv4 addresses to MAC addresses on the local link |
| NDP | Neighbor Discovery Protocol | IPv6's replacement for ARP |
| CAM | Content Addressable Memory | A switch's MAC table is often called the CAM table |
| SVI | Switched Virtual Interface | A VLAN's Layer 3 interface on a switch |
| IPoIB | IP over InfiniBand | IP carried over InfiniBand; interfaces are often named `ib0` |
| DHCP | Dynamic Host Configuration Protocol | Automatic host network configuration |
| DORA | Discover, Offer, Request, Acknowledge | The typical first DHCP exchange |
| DNS | Domain Name System | Maps names to addresses |
| NSS | Name Service Switch | glibc's mechanism for choosing name sources |
| mDNS | Multicast DNS | Name resolution for `.local` names |
| NXDOMAIN | Non-Existent Domain | DNS answer: the queried name does not exist |
| NAT | Network Address Translation | Rewrites addresses in passing packets |
| PAT | Port Address Translation | NAT that also rewrites ports |
| NAPT | Network Address Port Translation | Another name for PAT |
| CGNAT | Carrier-Grade Network Address Translation | NAT run by the provider, upstream of the customer |
| ISP | Internet Service Provider | Connects customers to the Internet |
| IANA | Internet Assigned Numbers Authority | Coordinates top-level Internet number resources |
| RIR | Regional Internet Registry | Allocates number resources for a region |
| LIR | Local Internet Registry | A local registry below an RIR |
| RIPE NCC | Réseaux IP Européens Network Coordination Centre | The RIR for Europe, the Middle East and parts of Central Asia |
| APNIC | Asia Pacific Network Information Centre | The RIR for Asia-Pacific |
| ARIN | American Registry for Internet Numbers | The RIR for the US, Canada and parts of the Caribbean |
| LACNIC | Latin American and Caribbean Internet Addresses Registry | The RIR for Latin America and parts of the Caribbean |
| AFRINIC | African Network Information Centre | The RIR for Africa |
| AS | Autonomous System | Networks under one administration and routing policy |
| ASN | Autonomous System Number | The number identifying an AS |
| BGP | Border Gateway Protocol | Exchanges prefix reachability between ASes |
| RIB | Routing Information Base | Learned and selected routing information |
| FIB | Forwarding Information Base | The table used for per-packet forwarding |
| TCP | Transmission Control Protocol | Reliable, ordered byte stream |
| UDP | User Datagram Protocol | Datagrams without delivery or ordering guarantees |
| QUIC | QUIC (a name, not an abbreviation) | UDP-based transport protocol used by HTTP/3 |
| ICMP | Internet Control Message Protocol | Error and control messages, e.g. ping, Time Exceeded |
| TTL | Time To Live | Hop budget of an IP packet; decremented at each router |
| MTU | Maximum Transmission Unit | Largest packet a link can carry |
| TLS | Transport Layer Security | The encryption layer of HTTPS |
| HTTPS | Hypertext Transfer Protocol Secure | HTTP over an encrypted connection |
| SSH | Secure Shell | Secure remote login |
| DMZ | Demilitarized Zone | Isolated zone for public-facing services |
| OSI | Open Systems Interconnection | Seven-layer reference model |
| L2 | Layer 2 | Data link layer |
| L3 | Layer 3 | Network layer |
| L4 | Layer 4 | Transport layer |
| GW | Gateway | Router used to leave the local network |
| HPC | High-Performance Computing | Compute clusters for demanding workloads |
| RFC | Request for Comments | The series of Internet standards and technical documents |

---

These notes were reorganized on 2026-12-03 from four earlier notes: `networking_from_zero_to_internet.md`, `ip_allocation_to_internet_complete_guide.md`, `ipv4-broadcast-ip-route-summary.md` and `Network.md`. The content is split by topic and provided in English and Chinese.
