---
title: "IV-A-01 Networking Overview"
aliases:
  - Network
permalink: network/network_overview_en
---

[[network-overview_zh|IV-A-01 中文版]] · [[networking/network-basics/index|IV-A Network basics]]

Start here if you want to understand how computers talk to each other, from your laptop to a website on the other side of the world.

This page is the way into the [[networking/index|IV networking notes]]. It sets out what the notes cover and the example addresses they all use, shows which note answers which question, follows one website visit from start to finish, and lists every idea and abbreviation with a link to the note that explains it. You can read each note on its own: it explains its own subject once and links to the others for everything else.

## 1. Scope and example conventions

- The notes mainly cover **IPv4 on ordinary wired local networks (Ethernet LANs)**. IPv4 is the familiar kind of address, such as `192.168.1.100`. Wi-Fi packages data a little differently, but addresses, subnets, gateways and routing work the same way.
- IPv6, the newer kind of address, has different rules: it replaces ARP with the Neighbor Discovery Protocol (NDP) and uses multicast instead of broadcast. Don't assume every detail here also applies to IPv6.
- Linux examples use the `ip` command (from the iproute2 package); the DNS note treats systems with and without systemd-resolved separately.

All the notes use the same example addresses:

| Role | Example address |
|---|---|
| Home computer | `192.168.1.100/24` |
| Peer on the same LAN | `192.168.1.20/24` |
| Default gateway (the home router's LAN interface) | `192.168.1.1` |
| Home router's public address (fictional) | `203.0.113.27` |
| Remote web server (fictional) | `198.51.100.80` |
| Wireless interface of the home computer | `wlan0` |

`203.0.113.0/24`, `198.51.100.0/24` and `192.0.2.0/24` are set aside for examples in documentation, so they never belong to a real server; see [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737). `8.8.8.8` just stands for "somewhere on the Internet". The examples for computing clusters use the private `10.0.0.0/8` plan from [[site-network-design_en#2. An address plan for an HPC and AI cluster|IV-G-01 Site Network Design, section 2]].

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
| 1 | [[network-building-blocks_en\|IV-A-02 Network Building Blocks]] | What is a network made of? How is data wrapped in layers? What are ports for? |
| 2 | [[ipv4-addresses_en\|IV-B-01 IPv4 Addresses]] | What is an IPv4 address? Which addresses are public, private or set aside for special uses? |
| 3 | [[ipv4-subnetting-and-cidr_en\|IV-B-02 IPv4 Subnetting and CIDR]] | What does `192.168.10.25/21` mean? How do you work out a network's first and last address? |
| 4 | [[ipv4-broadcast_en\|IV-B-03 IPv4 Broadcast]] | What is a message to everyone (broadcast) for, and how far does it reach? |
| 5 | [[routing-tables-and-route-selection_en\|IV-C-01 Routing Tables and Route Selection]] | How does a computer read its list of routes and pick one? |
| 6 | [[arp-and-neighbor-table_en\|IV-C-02 ARP and the Neighbor Table]] | How does a computer find the hardware address of the next device on the way? |
| 7 | [[ethernet-switching-and-mac-tables_en\|IV-C-03 Ethernet Switching]] | How does a switch decide which socket to send data out of? |
| 8 | [[packet-delivery_en\|IV-C-04 Packet Delivery on the Local Network]] | How do routes, ARP and switches work together to send one packet? |
| 9 | [[ip-forwarding-hop-by-hop_en\|IV-C-05 IP Forwarding Hop by Hop]] | What does a router do with a packet, and what changes at each step? |
| 10 | [[host-network-configuration-and-dhcp_en\|IV-D-01 Host Configuration and DHCP]] | Which settings does a computer need, and how does DHCP hand them out? |
| 11 | [[vlans-and-inter-vlan-routing_en\|IV-E-01 VLANs and Inter-VLAN Routing]] | How do you split switches into separate local networks, and where does each one's gateway live? |
| 12 | [[firewalls-and-dmz_en\|IV-F-01 Firewalls and DMZs]] | Which traffic is allowed? Why does having a route not mean you're allowed through? |
| 13 | [[site-network-design_en\|IV-G-01 Site Network Design]] | How does an admin plan addresses and layout, and in what order is a site built? |
| 14 | [[public-ip-allocation_en\|IV-H-01 Public IP Allocation]] | Where do public addresses come from? |
| 15 | [[nat-and-pat_en\|IV-H-02 NAT and PAT]] | How do private addresses reach the Internet, and how does the reply find its way back? |
| 16 | [[internet-routing-isps-as-and-bgp_en\|IV-H-03 Internet Routing: ISPs, AS and BGP]] | How do thousands of separately run networks join up into one Internet? |
| 17 | [[dns-and-name-resolution_en\|IV-I-01 DNS and Name Resolution]] | How does a name like a website's become an address on Linux? |
| 18 | [[linux-network-troubleshooting_en\|IV-J-01 Linux Network Troubleshooting]] | Which command checks each layer, and in what order do you hunt down a fault? |

The first time through, read them in order: first understand what problem each idea solves, then look at the examples. You don't need to learn the abbreviations first; they're all listed in section 5.

If you came with one particular question, these notes answer it directly:

| If you want to… | Read |
|---|---|
| Work out the address range and broadcast address of a subnet | [[ipv4-subnetting-and-cidr_en#4. Worked example: a prefix that is not a whole octet\|IV-B-02 Subnetting, worked example]] |
| Understand why a computer reaches its neighbors but not the Internet | [[packet-delivery_en\|IV-C-04 Packet Delivery]], then [[linux-network-troubleshooting_en#3. Narrowing down a fault\|IV-J-01 Troubleshooting, section 3]] |
| Know what a home router actually does | [[network-building-blocks_en#1. What a network is made of\|IV-A-02 Building Blocks]], [[host-network-configuration-and-dhcp_en\|IV-D-01 DHCP]], [[nat-and-pat_en\|IV-H-02 NAT and PAT]] |
| Plan addresses and VLANs for a cluster | [[site-network-design_en\|IV-G-01 Site Network Design]], then the notes it links to |
| Find out why a name doesn't turn into an address | [[dns-and-name-resolution_en#6. Checking name resolution\|IV-I-01 DNS, section 6]] |

Notes in other folders build on these:

- [[vlan3032-case-report_en|IV-E-06 VLAN 3032 case report]]: puts VLANs, 802.1Q tagging, routing with several network connections, DHCP relays and troubleshooting to work on one real problem.
- [[ethernet-switch-internals_en|IV-K-01 Inside an Ethernet Switch]]: goes beyond the MAC table, into how a switch processes, queues and prioritizes traffic (QoS, buffers, scheduling).
- [[data-center-fabric_en|IV-K-02 Data Center Fabric]]: how big data centers wire up their switches (leaf-spine), spread traffic over several paths (ECMP), and why traffic jams happen (oversubscription, incast).
- [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE Overview]]: the very fast network used between computers in AI and supercomputing clusters, built on the Ethernet and IP basics here.
- [[freeipa-dns-records_en|VI-E-02 FreeIPA DNS Records]]: the DNS records an IdM domain needs.
- [[ubuntu-dns-resolver-configuration_en|IV-I-02 DNS Resolver Configuration on Ubuntu]]: file-by-file reference for Ubuntu's resolver setup.

## 3. One request, end to end

The computer `192.168.1.100/24` (gateway `192.168.1.1`) opens a website whose address is `198.51.100.80`. This is a walk-through of the idea, not a server you can actually reach. Each step links to the note that explains it.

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

1. **Look up the name.** The program (say, your browser) gets the site's address from memory (a cache) or by asking DNS, the Internet's phone book. That DNS question is itself sent across the network like any other traffic. → [[dns-and-name-resolution_en#1. Name resolution and routing are separate|IV-I-01 DNS, section 1]]
2. **Choose a route.** The server isn't on the local network (`/24`), and no more specific route fits, so the computer uses its default route: "anything else goes to the gateway". → [[routing-tables-and-route-selection_en#3. Default route and default gateway|IV-C-01 Routing Tables, section 3]]
3. **Find the next device on the way.** The computer needs the gateway's hardware address (its **MAC address**). It looks in its neighbor table; if the address isn't there, it first asks the local network with an ARP request ("who has `192.168.1.1`?"). → [[arp-and-neighbor-table_en#2. The ARP exchange|IV-C-02 ARP, section 2]]
4. **Take the first step.** The outer envelope (the **frame**) is addressed to the gateway's MAC, while the letter inside (the **IP packet**) is still addressed to `198.51.100.80`. → [[packet-delivery_en#3. The first hop to a remote destination|IV-C-04 Packet Delivery, section 3]]
5. **Leave the home network.** The home router passes the packet on and, as it's set up to do, swaps the private sender address `192.168.1.100:50000` for its own public one, `203.0.113.27:62001`. → [[nat-and-pat_en#1. Why home networks use NAT|IV-H-02 NAT and PAT, section 1]]
6. **Cross the Internet.** Your Internet provider's routers, and then other independently run networks (**ASes**), each look up where to send the packet next. Step by step, they carry it along paths they learned in advance through BGP, until it reaches the provider or data center where the server lives. → [[ip-forwarding-hop-by-hop_en#1. What a router does with a packet|IV-C-05 IP Forwarding, section 1]] and [[internet-routing-isps-as-and-bgp_en#3. BGP exchanges reachability|IV-H-03 Internet Routing, section 3]]
7. **Reach the server.** The last router delivers the packet into the server's own network, using ARP to find the server's MAC when that network is IPv4 Ethernet. The server's operating system hands the data to the program listening on the destination **port** (the "room number" of a service on a machine). → [[network-building-blocks_en#4. Ports, TCP and UDP|IV-A-02 Building Blocks, section 4]]
8. **Send the answer back.** The server replies to `203.0.113.27:62001`. The reply crosses the Internet to your home router, which looks up its notes (its NAT table), puts back `192.168.1.100:50000` and delivers it to your computer. → [[nat-and-pat_en#4. The NAT table and return traffic|IV-H-02 NAT and PAT, section 4]]

A real exchange takes many packets: setting up the connection, sending the request and sending back the page. The reply finds its own way back, and it doesn't have to take the same path across the Internet, but it does have to come back through the router that holds the NAT notes (step 8). Even when every route is right, the request can still fail: a firewall has to allow it and the service has to be running. See [[firewalls-and-dmz_en#2. A route is not permission|IV-F-01 Firewalls, section 2]].

## 4. Concept index

| Concept | Role | Explained in |
|---|---|---|
| IP address | The address of one network connection on a device, like a street address | [[ipv4-addresses_en#1. What an IP address is\|IV-B-01 IPv4 Addresses §1]] |
| Prefix / subnet mask | Marks where one IP network ends | [[ipv4-subnetting-and-cidr_en#2. CIDR notation and prefix length\|IV-B-02 Subnetting §2]] |
| Network address / prefix | The name of a whole IP network; route lists, including the Internet's, are organized by these | [[ipv4-subnetting-and-cidr_en#3. Network, host and broadcast addresses\|IV-B-02 Subnetting §3]] |
| Broadcast address | Reaches every device in the subnet at once | [[ipv4-subnetting-and-cidr_en#5. More network and broadcast addresses\|IV-B-02 Subnetting §5]], [[ipv4-broadcast_en#2. Layer 2 broadcast and IPv4 broadcast\|IV-B-03 Broadcast §2]] |
| Port | Picks out one service on a machine, like a room number | [[network-building-blocks_en#4. Ports, TCP and UDP\|IV-A-02 Building Blocks §4]] |
| DHCP | Hands out the IP address, prefix, gateway and DNS settings automatically | [[host-network-configuration-and-dhcp_en#3. DHCP: automatic configuration\|IV-D-01 Host Configuration §3]] |
| VLAN | Splits switches into separate local networks | [[vlans-and-inter-vlan-routing_en#1. What a VLAN is\|IV-E-01 VLANs §1]] |
| DNS / name resolution | Answers "what's the address for this name?" | [[dns-and-name-resolution_en\|IV-I-01 DNS and Name Resolution]] |
| Routing table | Answers "which connection, and which device next?" | [[routing-tables-and-route-selection_en\|IV-C-01 Routing Tables]] |
| Default gateway | The router used when no more specific route fits: the way out | [[routing-tables-and-route-selection_en#3. Default route and default gateway\|IV-C-01 Routing Tables §3]] |
| ARP | Finds the hardware (MAC) address for an IPv4 address on the local network | [[arp-and-neighbor-table_en\|IV-C-02 ARP]] |
| MAC address | The hardware address; it only means something on the local network | [[network-building-blocks_en#2. Layers\|IV-A-02 Building Blocks §2]] |
| Switch | Passes frames along by MAC address within one local network | [[ethernet-switching-and-mac-tables_en\|IV-C-03 Ethernet Switching]] |
| Router | Passes packets between networks by destination IP, one step at a time | [[ip-forwarding-hop-by-hop_en\|IV-C-05 IP Forwarding]] |
| NAT / PAT | Swaps between private and public addresses (and ports) | [[nat-and-pat_en\|IV-H-02 NAT and PAT]] |
| Firewall | Decides which traffic is allowed; a different job from NAT | [[firewalls-and-dmz_en\|IV-F-01 Firewalls and DMZs]] |
| ISP | Your Internet provider, which connects your network to the Internet | [[internet-routing-isps-as-and-bgp_en#1. Inside the ISP\|IV-H-03 Internet Routing §1]] |
| AS / ASN | A network on the Internet run by one organization, and its number | [[internet-routing-isps-as-and-bgp_en#2. Autonomous systems and ASNs\|IV-H-03 Internet Routing §2]] |
| BGP | How those networks tell each other which addresses they can reach; packets don't pass "through" BGP | [[internet-routing-isps-as-and-bgp_en#3. BGP exchanges reachability\|IV-H-03 Internet Routing §3]] |

In a nutshell:

> The admin plans addresses and subnets, and DHCP (or manual settings) gives them to each computer. A computer checks its routing table to decide whether to deliver directly or through a gateway: delivery on the local network relies on ARP and switches, and traffic for other networks goes to a router. Private IPv4 addresses are usually swapped for a public one (NAT) on the way out. Internet providers and other networks then pass the packet along, one step at a time, following routes they learned through BGP, until it reaches the destination network.

## 5. Glossary

| Abbreviation | Full name | Meaning |
|---|---|---|
| IP | Internet Protocol | Carries packets between networks |
| IPv4 | Internet Protocol Version 4 | IP with 32-bit addresses, such as `192.168.1.100` |
| IPv6 | Internet Protocol Version 6 | IP with 128-bit addresses |
| CIDR | Classless Inter-Domain Routing | The "address/prefix length" way of writing networks, and routing by prefix |
| LPM | Longest Prefix Match | How routes are chosen: the most specific match wins |
| LAN | Local Area Network | A local network: home, office |
| WAN | Wide Area Network | A network covering a larger area |
| VLAN | Virtual Local Area Network | A separate local network made in the switch settings |
| AP | Access Point | Connects Wi-Fi devices to the wired network |
| NIC | Network Interface Card | The network adapter hardware |
| MAC | Media Access Control | A MAC address is the hardware address (Layer 2) |
| ARP | Address Resolution Protocol | Finds the MAC address for an IPv4 address on the local network |
| NDP | Neighbor Discovery Protocol | What IPv6 uses instead of ARP |
| CAM | Content Addressable Memory | A switch's MAC table is often called the CAM table |
| SVI | Switched Virtual Interface | A VLAN's routing interface (Layer 3) on a switch |
| IPoIB | IP over InfiniBand | IP carried over InfiniBand; the connections are often named `ib0` |
| DHCP | Dynamic Host Configuration Protocol | Sets up a computer's network settings automatically |
| DORA | Discover, Offer, Request, Acknowledge | The usual first DHCP conversation |
| DNS | Domain Name System | Turns names into addresses |
| NSS | Name Service Switch | How Linux (glibc) decides where to look names up |
| mDNS | Multicast DNS | Finding names ending in `.local` on the local network |
| NXDOMAIN | Non-Existent Domain | DNS answer meaning "that name doesn't exist" |
| NAT | Network Address Translation | Rewrites addresses in packets passing through |
| PAT | Port Address Translation | NAT that also rewrites port numbers |
| NAPT | Network Address Port Translation | Another name for PAT |
| CGNAT | Carrier-Grade Network Address Translation | NAT run by the Internet provider, on top of the customer's own |
| ISP | Internet Service Provider | Connects customers to the Internet |
| IANA | Internet Assigned Numbers Authority | Hands out Internet addresses and numbers at the top level |
| RIR | Regional Internet Registry | Hands out addresses and numbers for one region of the world |
| LIR | Local Internet Registry | A local registry below an RIR, often a provider |
| RIPE NCC | Réseaux IP Européens Network Coordination Centre | The RIR for Europe, the Middle East and parts of Central Asia |
| APNIC | Asia Pacific Network Information Centre | The RIR for Asia-Pacific |
| ARIN | American Registry for Internet Numbers | The RIR for the US, Canada and parts of the Caribbean |
| LACNIC | Latin American and Caribbean Internet Addresses Registry | The RIR for Latin America and parts of the Caribbean |
| AFRINIC | African Network Information Centre | The RIR for Africa |
| AS | Autonomous System | A set of networks run by one organization with one routing policy |
| ASN | Autonomous System Number | The number that identifies an AS |
| BGP | Border Gateway Protocol | How ASes tell each other which addresses they can reach |
| RIB | Routing Information Base | All the routes a router has learned and chosen |
| FIB | Forwarding Information Base | The quick-lookup table used for each packet |
| TCP | Transmission Control Protocol | Delivers data reliably and in order |
| UDP | User Datagram Protocol | Sends separate messages with no promise they arrive, or arrive in order |
| QUIC | QUIC (a name, not an abbreviation) | A newer way of sending data, built on UDP and used by HTTP/3 |
| ICMP | Internet Control Message Protocol | Error and control messages, for example ping and "Time Exceeded" |
| TTL | Time To Live | How many more routers a packet may pass; each router takes one off |
| MTU | Maximum Transmission Unit | The largest packet a link can carry |
| TLS | Transport Layer Security | The encryption layer of HTTPS |
| HTTPS | Hypertext Transfer Protocol Secure | HTTP over an encrypted connection |
| SSH | Secure Shell | Secure remote login |
| DMZ | Demilitarized Zone | A walled-off area for services the public can reach |
| OSI | Open Systems Interconnection | The textbook seven-layer model of networking |
| L2 | Layer 2 | The data link layer: the local network, MAC addresses |
| L3 | Layer 3 | The network layer: IP addresses, routing |
| L4 | Layer 4 | The transport layer: TCP, UDP, ports |
| GW | Gateway | The router used to leave the local network |
| HPC | High-Performance Computing | Clusters of computers for very heavy calculations (supercomputing) |
| RFC | Request for Comments | The series of documents that define Internet standards |
