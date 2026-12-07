---
title: "Networking"
---

# Networking

How data gets from one machine to another: what an IPv4 address and a subnet mean, how a host and every router after it deliver a packet, how a site network is built from DHCP, VLANs and firewalls, and how a private network reaches the rest of the Internet. The notes cover IPv4 on Ethernet, with Linux (iproute2) commands. Each topic is explained in exactly one note, and every note links to its Chinese version at the top.

Start with [[Network_Overview_EN|Networking Overview]] (中文：[[Network_Overview_ZH|网络总览]]). It sets the example addresses all notes share, follows one website request from start to finish, and indexes every concept and abbreviation.

Then read the groups in order. Within each group, each note builds on the one before it.

## Basics

The vocabulary every other note assumes.

1. [[Network_Building_Blocks_EN|Network Building Blocks]]: hosts, switches and routers, the layers, how each layer wraps the one above it, and what ports are for.

## Addresses

What an address means, and how a prefix separates "on my network" from "somewhere else".

1. [[IPv4_Addresses_EN|IPv4 Addresses]]: the 32-bit address; public, private (RFC 1918) and special-purpose ranges.
2. [[IPv4_Subnetting_and_CIDR_EN|IPv4 Subnetting and CIDR]]: prefixes and masks; calculating network, broadcast and usable host addresses, with a worked `/21`.
3. [[IPv4_Broadcast_EN|IPv4 Broadcast]]: Layer 2 versus IPv4 broadcast, why broadcasts stop at a router, and the protocols that need them.

## Moving packets

What happens when a host sends one packet: three tables consulted in turn, then every router repeating the decision hop by hop.

1. [[Routing_Tables_and_Route_Selection_EN|Routing Tables and Route Selection]]: reading `ip route`; connected and default routes, longest prefix match, policy routing.
2. [[ARP_and_Neighbor_Table_EN|ARP and the Neighbor Table]]: finding the next hop's MAC address, and reading `ip neigh`.
3. [[Ethernet_Switching_and_MAC_Tables_EN|Ethernet Switching and the MAC Address Table]]: how a switch learns, forwards and floods frames.
4. [[Packet_Delivery_EN|Packet Delivery on the Local Network]]: the three tables together, for a local peer and for the first hop toward a remote server.
5. [[IP_Forwarding_Hop_by_Hop_EN|IP Forwarding Hop by Hop]]: what a router does with each packet, what changes at every hop, TTL, and learning routes versus forwarding.

## Building a site network

The administrator's view: configure the hosts, divide the switches, control who may talk to whom, then put it all into one design.

1. [[Host_Network_Configuration_and_DHCP_EN|Host Network Configuration and DHCP]]: the four settings every host needs; static addresses, DHCP leases and relays.
2. [[VLANs_and_Inter_VLAN_Routing_EN|VLANs and Inter-VLAN Routing]]: separate Layer 2 networks, VLAN versus subnet, and L3 switches whose SVIs act as gateways.
3. [[Firewalls_and_DMZ_EN|Firewalls and DMZs]]: why a working route is not permission, why NAT is not a firewall, and what a DMZ is.
4. [[Site_Network_Design_EN|Site Network Design]]: an address plan for an HPC/AI cluster, the full topology, and the order in which a site is brought online.

## Reaching the Internet

From a private address at home or in the data center to a server on the other side of the world.

1. [[Public_IP_Allocation_EN|Public IP Allocation]]: IANA, RIRs and ISPs, and why holding an address does not make it reachable.
2. [[NAT_and_PAT_EN|NAT and PAT]]: how many private hosts share one public address, how replies find their way back, and CGNAT.
3. [[Internet_Routing_ISPs_AS_and_BGP_EN|Internet Routing: ISPs, AS and BGP]]: autonomous systems, how BGP spreads reachability, and why the Internet routes by prefix.

## Names and troubleshooting

Turning names into addresses, and checking each layer when something fails.

1. [[DNS_and_Name_Resolution_EN|DNS and Name Resolution]]: DNS, and how Linux uses NSS, `/etc/hosts`, `resolv.conf` and systemd-resolved.
2. [[Linux_Network_Troubleshooting_EN|Linux Network Inspection and Troubleshooting]]: one command per layer, a read-only exercise, and the order for narrowing down a fault.

## Pick a note by question

| If you want to… | Read |
|---|---|
| Work out the range and broadcast address of a subnet | [[IPv4_Subnetting_and_CIDR_EN#4. Worked example: a prefix that is not a whole octet\|Subnetting, worked example]] |
| Understand why a host reaches its neighbors but not the Internet | [[Packet_Delivery_EN\|Packet Delivery]], then [[Linux_Network_Troubleshooting_EN#3. Narrowing down a fault\|Troubleshooting, section 3]] |
| Know what a home router actually does | [[Network_Building_Blocks_EN#1. What a network is made of\|Building Blocks]], [[Host_Network_Configuration_and_DHCP_EN\|DHCP]], [[NAT_and_PAT_EN\|NAT and PAT]] |
| Plan addresses and VLANs for a cluster | [[Site_Network_Design_EN\|Site Network Design]], then the notes it links to |
| Find out why a name does not resolve | [[DNS_and_Name_Resolution_EN#6. Checking name resolution\|DNS, section 6]] |

## Related notes in other folders

- [[RDMA_RoCE_Overview_EN|RDMA and RoCE Overview]]: the data-center fabric for RDMA, built on the Ethernet and IP basics here.
- [[Ethernet_Switch_Internals_EN|Inside an Ethernet Switch]]: goes past the MAC table into the switch pipeline, QoS, buffers and scheduling.
- [[Data_Center_Fabric_EN|Data Center Fabric]]: leaf-spine topologies, ECMP, oversubscription and incast.
- [[FreeIPA_DNS_Records_EN|FreeIPA DNS Records]]: the DNS records an IdM domain needs.
- [[Ubuntu_DNS_Resolver_Configuration_EN|Linux handbook: DNS Resolver Configuration on Ubuntu]]: file-by-file reference for Ubuntu's resolver setup.
