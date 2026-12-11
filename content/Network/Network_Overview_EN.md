---
title: "Networking Overview: From Address Planning to Internet Communication"
aliases:
  - Network
---

# Networking Overview: From Address Planning to Internet Communication

中文版：[[Network_Overview_ZH]]

This page is the entry point to the networking notes in this folder. It fixes the scope and the example addresses every note uses, shows which note answers which question, follows one website request from start to finish, and indexes every concept and abbreviation with a link to the note that explains it. Each topic note can be read on its own; it explains its topic once and links to the others for everything else.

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

`203.0.113.0/24`, `198.51.100.0/24` and `192.0.2.0/24` are reserved for documentation and must not be used as real public service addresses; see [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737). `8.8.8.8` only stands for "some public destination". The cluster examples use the private `10.0.0.0/8` plan from [[Site_Network_Design_EN#2. An address plan for an HPC and AI cluster|Site Network Design, section 2]].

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
| 1 | [[Network_Building_Blocks_EN\|Network Building Blocks]] | What is a network made of? How is data layered and encapsulated? What are ports for? |
| 2 | [[IPv4_Addresses_EN\|IPv4 Addresses]] | What is an IPv4 address? Which addresses are public, private or special-purpose? |
| 3 | [[IPv4_Subnetting_and_CIDR_EN\|IPv4 Subnetting and CIDR]] | What does `192.168.10.25/21` mean? How are network and broadcast addresses calculated? |
| 4 | [[IPv4_Broadcast_EN\|IPv4 Broadcast]] | What is broadcast for, and how far does it reach? |
| 5 | [[Routing_Tables_and_Route_Selection_EN\|Routing Tables and Route Selection]] | How does a host read its routing table and choose a route? |
| 6 | [[ARP_and_Neighbor_Table_EN\|ARP and the Neighbor Table]] | How does a host find the MAC address of the next hop? |
| 7 | [[Ethernet_Switching_and_MAC_Tables_EN\|Ethernet Switching]] | How does a switch decide which port a frame leaves on? |
| 8 | [[Packet_Delivery_EN\|Packet Delivery on the Local Network]] | How do routes, ARP and switching combine to send one packet? |
| 9 | [[IP_Forwarding_Hop_by_Hop_EN\|IP Forwarding Hop by Hop]] | What does a router do with a packet, and what changes at each hop? |
| 10 | [[Host_Network_Configuration_and_DHCP_EN\|Host Configuration and DHCP]] | Which settings does a host need, and how does DHCP hand them out? |
| 11 | [[VLANs_and_Inter_VLAN_Routing_EN\|VLANs and Inter-VLAN Routing]] | How are switches divided into Layer 2 networks, and where does a VLAN's gateway live? |
| 12 | [[Firewalls_and_DMZ_EN\|Firewalls and DMZs]] | Which traffic is allowed? Why is a route not permission? |
| 13 | [[Site_Network_Design_EN\|Site Network Design]] | How does an administrator plan addresses and topology, and in what order is a site built? |
| 14 | [[Public_IP_Allocation_EN\|Public IP Allocation]] | Where do public addresses come from? |
| 15 | [[NAT_and_PAT_EN\|NAT and PAT]] | How do private addresses reach the Internet, and how does the reply find its way back? |
| 16 | [[Internet_Routing_ISPs_AS_and_BGP_EN\|Internet Routing: ISPs, AS and BGP]] | How do independently run networks make the whole Internet reachable? |
| 17 | [[DNS_and_Name_Resolution_EN\|DNS and Name Resolution]] | How does a name become an address on Linux? |
| 18 | [[Linux_Network_Troubleshooting_EN\|Linux Network Troubleshooting]] | Which command shows each layer, and in what order should a fault be narrowed down? |

On a first read, go in order: understand what problem each concept solves, then study the examples. There is no need to memorize abbreviations first; they are listed in section 5.

If you came with one specific question, these notes answer it directly:

| If you want to… | Read |
|---|---|
| Work out the range and broadcast address of a subnet | [[IPv4_Subnetting_and_CIDR_EN#4. Worked example: a prefix that is not a whole octet\|Subnetting, worked example]] |
| Understand why a host reaches its neighbors but not the Internet | [[Packet_Delivery_EN\|Packet Delivery]], then [[Linux_Network_Troubleshooting_EN#3. Narrowing down a fault\|Troubleshooting, section 3]] |
| Know what a home router actually does | [[Network_Building_Blocks_EN#1. What a network is made of\|Building Blocks]], [[Host_Network_Configuration_and_DHCP_EN\|DHCP]], [[NAT_and_PAT_EN\|NAT and PAT]] |
| Plan addresses and VLANs for a cluster | [[Site_Network_Design_EN\|Site Network Design]], then the notes it links to |
| Find out why a name does not resolve | [[DNS_and_Name_Resolution_EN#6. Checking name resolution\|DNS, section 6]] |

Notes in other folders build on these:

- [[VLAN3032_Case_Report_EN|VLAN 3032 case report]]: applies VLANs, 802.1Q tagging, multi-homed routing, DHCP relays and troubleshooting to one real problem.
- [[Ethernet_Switch_Internals_EN|Inside an Ethernet Switch]]: goes past the MAC table into the switch pipeline, QoS, buffers and scheduling.
- [[Data_Center_Fabric_EN|Data Center Fabric]]: leaf-spine topologies, ECMP, oversubscription and incast.
- [[RDMA_RoCE_Overview_EN|RDMA and RoCE Overview]]: the data-center fabric for RDMA, built on the Ethernet and IP basics here.
- [[FreeIPA_DNS_Records_EN|FreeIPA DNS Records]]: the DNS records an IdM domain needs.
- [[Ubuntu_DNS_Resolver_Configuration_EN|DNS Resolver Configuration on Ubuntu]]: file-by-file reference for Ubuntu's resolver setup.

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

1. **Look up the name.** The application gets the site's address from a cache or from DNS. Any DNS query needed is itself routed and delivered like other traffic. → [[DNS_and_Name_Resolution_EN#1. Name resolution and routing are separate|DNS, section 1]]
2. **Choose a route.** The server does not match the local `/24`, and no more specific remote route matches, so the default route is used. → [[Routing_Tables_and_Route_Selection_EN#3. Default route and default gateway|Routing Tables, section 3]]
3. **Find the local next hop.** The gateway's MAC comes from the neighbor table; if there is no usable entry, the computer first sends an ARP request for the gateway. → [[ARP_and_Neighbor_Table_EN#2. The ARP exchange|ARP, section 2]]
4. **Send the first hop.** The frame is addressed to the gateway's MAC, while the IP packet inside is still addressed to `198.51.100.80`. → [[Packet_Delivery_EN#3. The first hop to a remote destination|Packet Delivery, section 3]]
5. **Leave through the edge.** The router forwards the packet and, as configured, translates the source `192.168.1.100:50000` to `203.0.113.27:62001`. → [[NAT_and_PAT_EN#1. Why home networks use NAT|NAT and PAT, section 1]]
6. **Cross the networks.** The ISP access router, the ISP backbone and other ASes look up their forwarding tables hop by hop and carry the packet along paths learned beforehand through BGP to the destination ISP or data center. → [[IP_Forwarding_Hop_by_Hop_EN#1. What a router does with a packet|IP Forwarding, section 1]] and [[Internet_Routing_ISPs_AS_and_BGP_EN#3. BGP exchanges reachability|Internet Routing, section 3]]
7. **Reach the server.** The destination network's last router delivers the packet into the server's subnet, using ARP for the server's MAC when that link is IPv4 Ethernet. The server's network stack hands the data to the service on the destination port. → [[Network_Building_Blocks_EN#4. Ports, TCP and UDP|Building Blocks, section 4]]
8. **Return the response.** The server replies to `203.0.113.27:62001`. The reply crosses the Internet to the home edge, which uses its NAT mapping to restore `192.168.1.100:50000` and delivers it to the computer. → [[NAT_and_PAT_EN#4. The NAT table and return traffic|NAT and PAT, section 4]]

A real TCP exchange involves many packets: setting up the connection, sending the request and returning the content. The response direction is routed independently, and paths across the Internet are not necessarily symmetric, but the reply must come back through the edge that holds the NAT state (step 8). Even when every route is correct, firewall policy and whether the service is listening decide whether the request succeeds; see [[Firewalls_and_DMZ_EN#2. A route is not permission|Firewalls, section 2]].

## 4. Concept index

| Concept | Role | Explained in |
|---|---|---|
| IP address | Identifies a network interface | [[IPv4_Addresses_EN#1. What an IP address is\|IPv4 Addresses §1]] |
| Prefix / subnet mask | Defines the boundary of an IP network | [[IPv4_Subnetting_and_CIDR_EN#2. CIDR notation and prefix length\|Subnetting §2]] |
| Network address / prefix | Names a whole IP network; routing tables and Internet routing are organized by prefix | [[IPv4_Subnetting_and_CIDR_EN#3. Network, host and broadcast addresses\|Subnetting §3]] |
| Broadcast address | Addresses all hosts in the subnet | [[IPv4_Subnetting_and_CIDR_EN#5. More network and broadcast addresses\|Subnetting §5]], [[IPv4_Broadcast_EN#2. Layer 2 broadcast and IPv4 broadcast\|Broadcast §2]] |
| Port | Selects the service or endpoint on a host | [[Network_Building_Blocks_EN#4. Ports, TCP and UDP\|Building Blocks §4]] |
| DHCP | Configures IP, prefix, gateway and DNS automatically | [[Host_Network_Configuration_and_DHCP_EN#3. DHCP: automatic configuration\|Host Configuration §3]] |
| VLAN | Divides switches into separate Layer 2 broadcast domains | [[VLANs_and_Inter_VLAN_Routing_EN#1. What a VLAN is\|VLANs §1]] |
| DNS / name resolution | Answers "which address?" | [[DNS_and_Name_Resolution_EN\|DNS and Name Resolution]] |
| Routing table | Answers "which interface, and which next hop?" | [[Routing_Tables_and_Route_Selection_EN\|Routing Tables]] |
| Default gateway | The next-hop router used when no more specific route matches | [[Routing_Tables_and_Route_Selection_EN#3. Default route and default gateway\|Routing Tables §3]] |
| ARP | Resolves a next hop's IPv4 address to a MAC on the local link | [[ARP_and_Neighbor_Table_EN\|ARP]] |
| MAC address | Layer 2 address, meaningful only on the current link | [[Network_Building_Blocks_EN#2. Layers\|Building Blocks §2]] |
| Switch | Forwards frames by MAC within one Layer 2 network | [[Ethernet_Switching_and_MAC_Tables_EN\|Ethernet Switching]] |
| Router | Forwards packets between networks by destination IP, hop by hop | [[IP_Forwarding_Hop_by_Hop_EN\|IP Forwarding]] |
| NAT / PAT | Translates between private and public addresses (and ports) | [[NAT_and_PAT_EN\|NAT and PAT]] |
| Firewall | Decides which traffic is allowed; a different function from NAT | [[Firewalls_and_DMZ_EN\|Firewalls and DMZs]] |
| ISP | Connects your network to the Internet | [[Internet_Routing_ISPs_AS_and_BGP_EN#1. Inside the ISP\|Internet Routing §1]] |
| AS / ASN | An independently administered network on the Internet, and its number | [[Internet_Routing_ISPs_AS_and_BGP_EN#2. Autonomous systems and ASNs\|Internet Routing §2]] |
| BGP | Exchanges prefix reachability between ASes; not a stop that packets pass through | [[Internet_Routing_ISPs_AS_and_BGP_EN#3. BGP exchanges reachability\|Internet Routing §3]] |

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
