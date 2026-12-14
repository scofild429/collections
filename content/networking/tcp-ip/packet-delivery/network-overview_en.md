---
title: "IV.B.01 Networking Overview: From Address Planning to Internet Communication"
aliases:
  - Network
permalink: network/network_overview_en
---

[[network-overview_zh|IV.B.01 中文版]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 Packet delivery]]

This page is the entry point to the [[networking/index|IV.–.– networking notes]]. It fixes the scope and the example addresses every note uses, shows which note answers which question, follows one website request from start to finish, and indexes every concept and abbreviation with a link to the note that explains it. Each topic note can be read on its own; it explains its topic once and links to the others for everything else.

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
| Wireless interface of the home computer | `wlan0` |

`203.0.113.0/24`, `198.51.100.0/24` and `192.0.2.0/24` are reserved for documentation and must not be used as real public service addresses; see [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737). `8.8.8.8` only stands for "some public destination". The cluster examples use the private `10.0.0.0/8` plan from [[site-network-design_en#2. An address plan for an HPC and AI cluster|IV.D.01 Site Network Design, section 2]].

## 2. Map of the notes and reading order

```mermaid
flowchart LR
    BB["Building blocks"]
    subgraph ADDR["Addresses"]
        A1["IPv4 addresses"] --> A2["Subnetting and CIDR"] --> A3["Broadcast"]
    end
    subgraph MOVE["Moving packets"]
        M1["Routing tables"] --> M2["ARP"] --> M3["Switching"] --> M4["Packet delivery"] --> M5["IP forwarding"]
    end
    subgraph SITE["Building a site network"]
        S1["Host config and DHCP"] --> S2["VLANs"] --> S3["Firewalls and DMZ"] --> S4["Site design"]
    end
    subgraph NET["Reaching the Internet"]
        N1["Public IP allocation"] --> N2["NAT and PAT"] --> N3["ISPs, AS and BGP"]
    end
    DNS["DNS"]
    TS["Troubleshooting"]
    BB --> ADDR --> MOVE --> SITE --> NET --> DNS --> TS
```

| Order | Note | Questions it answers |
|---|---|---|
| 1 | [[network-building-blocks_en\|IV.B.02 Network Building Blocks]] | What is a network made of? How is data layered and encapsulated? What are ports for? |
| 2 | [[ipv4-addresses_en\|IV.A.01 IPv4 Addresses]] | What is an IPv4 address? Which addresses are public, private or special-purpose? |
| 3 | [[ipv4-subnetting-and-cidr_en\|IV.A.02 IPv4 Subnetting and CIDR]] | What does `192.168.10.25/21` mean? How are network and broadcast addresses calculated? |
| 4 | [[ipv4-broadcast_en\|IV.A.03 IPv4 Broadcast]] | What is broadcast for, and how far does it reach? |
| 5 | [[routing-tables-and-route-selection_en\|IV.B.03 Routing Tables and Route Selection]] | How does a host read its routing table and choose a route? |
| 6 | [[arp-and-neighbor-table_en\|IV.B.05 ARP and the Neighbor Table]] | How does a host find the MAC address of the next hop? |
| 7 | [[ethernet-switching-and-mac-tables_en\|IV.B.06 Ethernet Switching]] | How does a switch decide which port a frame leaves on? |
| 8 | [[packet-delivery_en\|IV.B.07 Packet Delivery on the Local Network]] | How do routes, ARP and switching combine to send one packet? |
| 9 | [[ip-forwarding-hop-by-hop_en\|IV.B.08 IP Forwarding Hop by Hop]] | What does a router do with a packet, and what changes at each hop? |
| 10 | [[host-network-configuration-and-dhcp_en\|IV.E.01 Host Configuration and DHCP]] | Which settings does a host need, and how does DHCP hand them out? |
| 11 | [[vlans-and-inter-vlan-routing_en\|IV.F.01 VLANs and Inter-VLAN Routing]] | How are switches divided into Layer 2 networks, and where does a VLAN's gateway live? |
| 12 | [[firewalls-and-dmz_en\|IV.G.01 Firewalls and DMZs]] | Which traffic is allowed? Why is a route not permission? |
| 13 | [[site-network-design_en\|IV.D.01 Site Network Design]] | How does an administrator plan addresses and topology, and in what order is a site built? |
| 14 | [[public-ip-allocation_en\|IV.C.01 Public IP Allocation]] | Where do public addresses come from? |
| 15 | [[nat-and-pat_en\|IV.C.02 NAT and PAT]] | How do private addresses reach the Internet, and how does the reply find its way back? |
| 16 | [[internet-routing-isps-as-and-bgp_en\|IV.C.03 Internet Routing: ISPs, AS and BGP]] | How do independently run networks make the whole Internet reachable? |
| 17 | [[dns-and-name-resolution_en\|IV.H.01 DNS and Name Resolution]] | How does a name become an address on Linux? |
| 18 | [[linux-network-troubleshooting_en\|IV.I.01 Linux Network Troubleshooting]] | Which command shows each layer, and in what order should a fault be narrowed down? |

On a first read, go in order: understand what problem each concept solves, then study the examples. There is no need to memorize abbreviations first; they are listed in section 5.

If you came with one specific question, these notes answer it directly:

| If you want to… | Read |
|---|---|
| Work out the range and broadcast address of a subnet | [[ipv4-subnetting-and-cidr_en#4. Worked example: a prefix that is not a whole octet\|IV.A.02 Subnetting, worked example]] |
| Understand why a host reaches its neighbors but not the Internet | [[packet-delivery_en\|IV.B.07 Packet Delivery]], then [[linux-network-troubleshooting_en#3. Narrowing down a fault\|IV.I.01 Troubleshooting, section 3]] |
| Know what a home router actually does | [[network-building-blocks_en#1. What a network is made of\|IV.B.02 Building Blocks]], [[host-network-configuration-and-dhcp_en\|IV.E.01 DHCP]], [[nat-and-pat_en\|IV.C.02 NAT and PAT]] |
| Plan addresses and VLANs for a cluster | [[site-network-design_en\|IV.D.01 Site Network Design]], then the notes it links to |
| Find out why a name does not resolve | [[dns-and-name-resolution_en#6. Checking name resolution\|IV.H.01 DNS, section 6]] |

Notes in other folders build on these:

- [[vlan3032-case-report_en|IV.F.02 VLAN 3032 case report]]: applies VLANs, 802.1Q tagging, multi-homed routing, DHCP relays and troubleshooting to one real problem.
- [[ethernet-switch-internals_en|IV.J.01 Inside an Ethernet Switch]]: goes past the MAC table into the switch pipeline, QoS, buffers and scheduling.
- [[data-center-fabric_en|IV.J.02 Data Center Fabric]]: leaf-spine topologies, ECMP, oversubscription and incast.
- [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]]: the data-center fabric for RDMA, built on the Ethernet and IP basics here.
- [[freeipa-dns-records_en|VI.E.02 FreeIPA DNS Records]]: the DNS records an IdM domain needs.
- [[ubuntu-dns-resolver-configuration_en|IV.H.02 DNS Resolver Configuration on Ubuntu]]: file-by-file reference for Ubuntu's resolver setup.

## 3. One request, end to end

The computer `192.168.1.100/24` (gateway `192.168.1.1`) opens a website that resolves to `198.51.100.80`. This is a conceptual walk-through, not a server you can actually reach; every step links to the note that explains it.

```mermaid
sequenceDiagram
    participant PC as Computer 192.168.1.100
    participant DNS as DNS resolver
    participant GW as Home router (gateway, NAT)
    participant NET as ISP and other ASes
    participant SRV as Server 198.51.100.80
    PC->>DNS: Which address has the site's name?
    DNS-->>PC: 198.51.100.80
    Note over PC: Route lookup picks the default gateway, ARP finds its MAC
    PC->>GW: Frame to the gateway's MAC, IP packet to 198.51.100.80
    Note over GW: Source 192.168.1.100:50000 becomes 203.0.113.27:62001
    GW->>NET: Packet from 203.0.113.27:62001
    NET->>SRV: Forwarded hop by hop
    SRV-->>NET: Reply to 203.0.113.27:62001
    NET-->>GW: Reply arrives at the edge
    Note over GW: NAT table restores 192.168.1.100:50000
    GW-->>PC: Reply delivered on the LAN
```

1. **Look up the name.** The application gets the site's address from a cache or from DNS. Any DNS query needed is itself routed and delivered like other traffic. → [[dns-and-name-resolution_en#1. Name resolution and routing are separate|IV.H.01 DNS, section 1]]
2. **Choose a route.** The server does not match the local `/24`, and no more specific remote route matches, so the default route is used. → [[routing-tables-and-route-selection_en#3. Default route and default gateway|IV.B.03 Routing Tables, section 3]]
3. **Find the local next hop.** The gateway's MAC comes from the neighbor table; if there is no usable entry, the computer first sends an ARP request for the gateway. → [[arp-and-neighbor-table_en#2. The ARP exchange|IV.B.05 ARP, section 2]]
4. **Send the first hop.** The frame is addressed to the gateway's MAC, while the IP packet inside is still addressed to `198.51.100.80`. → [[packet-delivery_en#3. The first hop to a remote destination|IV.B.07 Packet Delivery, section 3]]
5. **Leave through the edge.** The router forwards the packet and, as configured, translates the source `192.168.1.100:50000` to `203.0.113.27:62001`. → [[nat-and-pat_en#1. Why home networks use NAT|IV.C.02 NAT and PAT, section 1]]
6. **Cross the networks.** The ISP access router, the ISP backbone and other ASes look up their forwarding tables hop by hop and carry the packet along paths learned beforehand through BGP to the destination ISP or data center. → [[ip-forwarding-hop-by-hop_en#1. What a router does with a packet|IV.B.08 IP Forwarding, section 1]] and [[internet-routing-isps-as-and-bgp_en#3. BGP exchanges reachability|IV.C.03 Internet Routing, section 3]]
7. **Reach the server.** The destination network's last router delivers the packet into the server's subnet, using ARP for the server's MAC when that link is IPv4 Ethernet. The server's network stack hands the data to the service on the destination port. → [[network-building-blocks_en#4. Ports, TCP and UDP|IV.B.02 Building Blocks, section 4]]
8. **Return the response.** The server replies to `203.0.113.27:62001`. The reply crosses the Internet to the home edge, which uses its NAT mapping to restore `192.168.1.100:50000` and delivers it to the computer. → [[nat-and-pat_en#4. The NAT table and return traffic|IV.C.02 NAT and PAT, section 4]]

A real TCP exchange involves many packets: setting up the connection, sending the request and returning the content. The response direction is routed independently, and paths across the Internet are not necessarily symmetric, but the reply must come back through the edge that holds the NAT state (step 8). Even when every route is correct, firewall policy and whether the service is listening decide whether the request succeeds; see [[firewalls-and-dmz_en#2. A route is not permission|IV.G.01 Firewalls, section 2]].

## 4. Concept index

| Concept | Role | Explained in |
|---|---|---|
| IP address | Identifies a network interface | [[ipv4-addresses_en#1. What an IP address is\|IV.A.01 IPv4 Addresses §1]] |
| Prefix / subnet mask | Defines the boundary of an IP network | [[ipv4-subnetting-and-cidr_en#2. CIDR notation and prefix length\|IV.A.02 Subnetting §2]] |
| Network address / prefix | Names a whole IP network; routing tables and Internet routing are organized by prefix | [[ipv4-subnetting-and-cidr_en#3. Network, host and broadcast addresses\|IV.A.02 Subnetting §3]] |
| Broadcast address | Addresses all hosts in the subnet | [[ipv4-subnetting-and-cidr_en#5. More network and broadcast addresses\|IV.A.02 Subnetting §5]], [[ipv4-broadcast_en#2. Layer 2 broadcast and IPv4 broadcast\|IV.A.03 Broadcast §2]] |
| Port | Selects the service or endpoint on a host | [[network-building-blocks_en#4. Ports, TCP and UDP\|IV.B.02 Building Blocks §4]] |
| DHCP | Configures IP, prefix, gateway and DNS automatically | [[host-network-configuration-and-dhcp_en#3. DHCP: automatic configuration\|IV.E.01 Host Configuration §3]] |
| VLAN | Divides switches into separate Layer 2 broadcast domains | [[vlans-and-inter-vlan-routing_en#1. What a VLAN is\|IV.F.01 VLANs §1]] |
| DNS / name resolution | Answers "which address?" | [[dns-and-name-resolution_en\|IV.H.01 DNS and Name Resolution]] |
| Routing table | Answers "which interface, and which next hop?" | [[routing-tables-and-route-selection_en\|IV.B.03 Routing Tables]] |
| Default gateway | The next-hop router used when no more specific route matches | [[routing-tables-and-route-selection_en#3. Default route and default gateway\|IV.B.03 Routing Tables §3]] |
| ARP | Resolves a next hop's IPv4 address to a MAC on the local link | [[arp-and-neighbor-table_en\|IV.B.05 ARP]] |
| MAC address | Layer 2 address, meaningful only on the current link | [[network-building-blocks_en#2. Layers\|IV.B.02 Building Blocks §2]] |
| Switch | Forwards frames by MAC within one Layer 2 network | [[ethernet-switching-and-mac-tables_en\|IV.B.06 Ethernet Switching]] |
| Router | Forwards packets between networks by destination IP, hop by hop | [[ip-forwarding-hop-by-hop_en\|IV.B.08 IP Forwarding]] |
| NAT / PAT | Translates between private and public addresses (and ports) | [[nat-and-pat_en\|IV.C.02 NAT and PAT]] |
| Firewall | Decides which traffic is allowed; a different function from NAT | [[firewalls-and-dmz_en\|IV.G.01 Firewalls and DMZs]] |
| ISP | Connects your network to the Internet | [[internet-routing-isps-as-and-bgp_en#1. Inside the ISP\|IV.C.03 Internet Routing §1]] |
| AS / ASN | An independently administered network on the Internet, and its number | [[internet-routing-isps-as-and-bgp_en#2. Autonomous systems and ASNs\|IV.C.03 Internet Routing §2]] |
| BGP | Exchanges prefix reachability between ASes; not a stop that packets pass through | [[internet-routing-isps-as-and-bgp_en#3. BGP exchanges reachability\|IV.C.03 Internet Routing §3]] |

In one sentence:

> The administrator plans addresses and subnets, and DHCP or static configuration hands them to hosts. A host looks up its routing table to decide whether to deliver directly or via a gateway: local delivery relies on ARP and switches, traffic to other networks goes to a router. Private IPv4 usually passes through NAT on the way out, and ISPs and other networks then forward the packet hop by hop, along prefix routes learned through BGP, to the destination network.

## 5. Glossary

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
