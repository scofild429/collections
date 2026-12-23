---
title: "IV-E-03 Linking Two Subnets"
permalink: vlan/connecting_two_subnets_en
---

[[connecting-two-subnets_zh|IV-E-03 中文版]] · [[networking/vlans/index|IV-E VLANs]]

You have two computers in different IP subnets and want them to talk. Before choosing how, find out one thing: are they on the same local network underneath (the same **Layer 2 segment**, usually the same VLAN)? That single fact decides which fixes can work.

This page shows how to test it, lists every way to connect two subnets, and compares the two that are left when a firewall blocks the route through the router. Where this was applied is in [[vlan3032-case-report_en#5.1 Diagnosis, steps 1 and 2|IV-E-06 the VLAN 3032 case report]]; how VLANs split one switch into several is in [[vlan-tagging-and-switch-ports_en|IV-E-02 VLAN Tagging and Switch Ports]].

## 1. Why check Layer 2 first

A computer only sends packets *directly* to addresses it believes are **on-link**, meaning inside one of its own subnets. Everything else goes to its **gateway** (see [[multi-homed-route-selection_en#2. Longest prefix match|IV-C-06 longest prefix match]]). Two different IP subnets *can* share one local network (one VLAN). Then simple fixes on the computers alone will work. If they're in different VLANs, only a router can connect them.

"Same physical switch" does **not** mean "same local network". VLANs split one switch into several independent switches.

```mermaid
flowchart TD
    Q{"Do both hosts share<br/>one Layer-2 segment?<br/>(arping, section 2)"}
    Q -- "Yes" --> H["Host-only fixes:<br/>on-link routes, secondary IP,<br/>merged subnet"]
    Q -- "No" --> R{"Can the routed path<br/>be used or opened?"}
    R -- "Yes" --> FW["Route through the gateway:<br/>firewall/ACL rule by the network team"]
    R -- "No, or not by you" --> J["Join the other subnet's VLAN:<br/>VLAN interface on the host"]
```

## 2. Test whether two subnets share Layer 2

**Tests** (example: computer A `192.168.1.10/24` on `eth0`, computer B `192.168.2.20/24`):

| Test | Command | How to read it |
|---|---|---|
| ARP test (most reliable) | `sudo arping -I eth0 -c 3 192.168.2.20` | A reply with B's MAC → same local network. No reply → different VLAN or segment, or B ignores or blocks the request |
| Can A see B's broadcasts? | On A: `sudo tcpdump -i eth0 -n arp or icmp`. On B: `ping -b -c 3 192.168.2.255` | If A sees B's broadcast, they share a broadcast domain |
| Switch | `show vlan` (on a managed switch), or the MAC address table | Are both ports in the same VLAN? A simple unmanaged switch has only one VLAN |
| Computer | `ip -d link` | `vlan protocol 802.1Q id 20` or a name like `eth0.20` → the computer tags its own traffic |

**Why ARP is the right tool:** ARP is a local-network broadcast. The switch delivers it to every port in the same VLAN, whatever IP subnet the computers use. If B answers, the frames reached B.

## 3. Options for connecting two subnets

All the options considered in the VLAN 3032 case (network C → network A, where a firewall or access list (ACL) on the router blocks C → A):

| Option | How | Fits the VLAN 3032 case? |
|---|---|---|
| Direct (on-link) routes | `ip route add 192.168.2.0/24 dev eth0` on **both** sides | ❌ Needs the same local network |
| A second IP address | `ip addr add 192.168.2.10/24 dev eth0` | ❌ Needs the same local network |
| Merge the subnets | Make the range bigger, for example both into `192.168.0.0/22` | ❌ Needs the same local network and control over the addresses |
| L3 switch (one SVI per VLAN) | A gateway IP for each VLAN on the switch, with IP routing switched on | Already exists: it's exactly the path that's blocked |
| Router-on-a-stick | A router or firewall with one virtual connection per VLAN on a trunk | The same: a routed path, so the firewall decides |
| A Linux machine as router | A machine connected to both networks, `sysctl -w net.ipv4.ip_forward=1`, routes on the other machines | Possible, but you'd be building a home-made router that gets around the rules |
| Firewall/ACL rule | The network team allows C → A on the ports needed | ✅ Fine, but needs the network team |
| **Join network A's VLAN** | node01 gets a VLAN 3032 connection and an IP in `10.107.32.x` | ✅ **Chosen** |

The last two are compared in [[#4. Route through the gateway or join the VLAN|IV-E-03 section 4]]. How the chosen option is set up is in [[netplan-vlan-interface_en|IV-E-04 Netplan VLAN Interface]].

## 4. Route through the gateway or join the VLAN

| | Route through the gateway (firewall rule) | **Join network A's VLAN (chosen)** |
|---|---|---|
| What changes | A firewall/ACL rule on the router: allow C → A on the ports needed | VLAN 3032 on node01's switch port (it was already there) + a netplan block on node01 |
| Path | node01 → gateway C → router + firewall → server 1 | node01 → switches (VLAN 3032) → server 1 |
| Who does it | Network/security team | You (plus the switch admin, if the VLAN isn't on the port yet) |
| Security control | Central and precise, per machine and port | None between node01 and network A: node01 is a full member |
| More machines | One rule can cover a whole subnet | Each machine needs the VLAN on its port + its own settings |
| Speed | An extra step, limited by how fast the firewall is | Straight through the switches: good for storage traffic |

> **Security point:** the firewall that blocked C → A may have been there on purpose. Joining the VLAN goes around it. Make sure whoever owns network A agrees that node01 belongs there.

## 5. Checks for every option

**Whichever option you choose, don't forget:**

- **Firewalls:** iptables, nftables, firewalld and ufw on the computers, and any firewall or ACL on routers in between.
- **Reverse-path filtering:** strict `rp_filter` silently drops packets that come back a different way on computers with several network connections. See [[multi-homed-route-selection_en#6. Reverse-path filtering|IV-C-06 Route Selection, section 6]].
- **Kubernetes networking (CNI):** if the machines are in different subnets, the CNI plug-in may need to know. For example, Calico wraps traffic in IP-in-IP or VXLAN in `CrossSubnet` mode.
