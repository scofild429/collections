---
title: "IV Networking"
permalink: network/index
cssclasses: [reading-index]
---

Follow a packet across a local link, through a site and out to the Internet. The VLAN case study and the data center notes apply the same ideas to Linux hosts and fast Ethernet fabrics.

- **[[networking/network-basics/index|IV-A Network basics]]** — The [[network-overview_en|IV-A-01 Networking Overview]] ([[network-overview_zh|IV-A-01 网络总览]]) maps the shared addresses, concept index and related notes. Learn the devices, layers and ports before tracing a packet.
- **[[networking/ipv4/index|IV-B IPv4 addressing]]** — Use a prefix to decide which addresses are local and which need a router.
- **[[networking/packet-delivery/index|IV-C Packet delivery]]** — Trace one website request using IPv4 on Ethernet and Linux iproute2 commands. Read the route, neighbor and MAC tables, then repeat the forwarding decision at each hop.
- **[[networking/dhcp/index|IV-D DHCP]]** — Configure a host and follow a lease across a relay.
- **[[networking/vlans/index|IV-E VLANs]]** — Divide a switch into separate networks and work through a VLAN incident on a Linux host whose tagged interface receives no address.
- **[[networking/firewalls/index|IV-F Firewalls]]** — Check which traffic may cross a site boundary or reach a service on Linux.
- **[[networking/site-design/index|IV-G Site network design]]** — Choose an address plan, topology and bring-up order for a cluster.
- **[[networking/internet-access/index|IV-H Internet access]]** — Follow a private address at home or in the data center to a remote server through NAT and Internet routing.
- **[[networking/dns/index|IV-I DNS]]** — Resolve names and configure the Ubuntu resolver.
- **[[networking/network-troubleshooting/index|IV-J Troubleshooting]]** — Check each layer when connectivity fails, from the link to the application.
- **[[networking/ethernet-fabrics/index|IV-K Ethernet fabrics]]** — Look inside an Ethernet switch, then connect switches in a leaf-spine fabric.
- **[[networking/rdma/index|IV-L RDMA over Ethernet]]** — Trace RDMA traffic across a leaf-spine fabric and connect queues and buffers to RoCE congestion control and end-to-end testing.
