---
title: "IV.F.04 Connecting Two Subnets: Layer-2 Test and Options"
permalink: vlan/connecting_two_subnets_en
---

[[connecting-two-subnets_zh|IV.F.04 中文版]] · [[networking/site-networks/vlans/index|IV.F.00 VLANs]]

Before choosing how to connect two hosts in different IP subnets, find out whether they share one Layer-2 segment: that single fact decides which fixes can work. This note shows how to test it, lists every option for connecting two subnets, and compares the two that remain when a firewall blocks the routed path. Where this was applied is in [[vlan3032-case-report_en#5.1 Diagnosis, steps 1 and 2|IV.F.02 the VLAN 3032 case report]]; how VLANs split one switch into several is in [[vlan-tagging-and-switch-ports_en|IV.F.03 VLAN Tagging and Switch Ports]].

## 1. Why check Layer 2 first

A host sends packets *directly* only to addresses it believes are **on-link**, meaning inside one of its connected subnets. Everything else goes to its **gateway** (see [[multi-homed-route-selection_en#2. Longest prefix match|IV.B.04 longest prefix match]]). Two different IP subnets *can* share one Layer-2 segment (one VLAN). In that case cheap host-only fixes work. If they are in different VLANs, only a router can connect them.

"Same physical switch" does **not** mean "same Layer-2 network". VLANs split one switch into several independent switches.

```mermaid
flowchart TD
    Q{"Do both hosts share<br/>one Layer-2 segment?<br/>(arping, section 2)"}
    Q -- "Yes" --> H["Host-only fixes:<br/>on-link routes, secondary IP,<br/>merged subnet"]
    Q -- "No" --> R{"Can the routed path<br/>be used or opened?"}
    R -- "Yes" --> FW["Route through the gateway:<br/>firewall/ACL rule by the network team"]
    R -- "No, or not by you" --> J["Join the other subnet's VLAN:<br/>VLAN interface on the host"]
```

## 2. Test whether two subnets share Layer 2

**Tests** (example: host A `192.168.1.10/24` on `eth0`, host B `192.168.2.20/24`):

| Test | Command | How to read it |
|---|---|---|
| ARP probe (most reliable) | `sudo arping -I eth0 -c 3 192.168.2.20` | Reply with B's MAC → same L2. No reply → different VLAN/segment, or B ignores or filters the request |
| Broadcast visibility | On A: `sudo tcpdump -i eth0 -n arp or icmp`. On B: `ping -b -c 3 192.168.2.255` | If A sees B's broadcast, they share a broadcast domain |
| Switch | `show vlan` (managed switch), or the MAC address table | Are both ports in the same VLAN? An unmanaged switch has only one VLAN |
| Host | `ip -d link` | `vlan protocol 802.1Q id 20` or a name like `eth0.20` → the host itself tags traffic |

**Why ARP is the right tool:** ARP is a Layer-2 broadcast. The switch delivers it to every port in the same VLAN, whatever IP subnet the hosts use. If B answers, the frames reached B.

## 3. Options for connecting two subnets

All options considered in the VLAN 3032 case (network C → network A, firewall/ACL on the router blocks C → A):

| Option | How | Fits the VLAN 3032 case? |
|---|---|---|
| On-link routes | `ip route add 192.168.2.0/24 dev eth0` on **both** sides | ❌ Needs the same L2 |
| Secondary IP | `ip addr add 192.168.2.10/24 dev eth0` | ❌ Needs the same L2 |
| Merge the subnets | Widen the mask, e.g. both into `192.168.0.0/22` | ❌ Needs the same L2 and control over addressing |
| L3 switch (one SVI per VLAN) | Gateway IP per VLAN on the switch, IP routing enabled | Already exists: it is exactly the path that is blocked |
| Router-on-a-stick | Router or firewall with one sub-interface per VLAN on a trunk | Same: a routed path, so the firewall decides |
| Linux box as router | A host with a leg in both networks, `sysctl -w net.ipv4.ip_forward=1`, routes on the clients | Possible, but builds a self-made router that bypasses policy |
| Firewall/ACL rule | The network team allows C → A on the needed ports | ✅ Valid, but needs the network team |
| **Join network A's VLAN** | node01 gets a VLAN 3032 interface and an IP in `10.107.32.x` | ✅ **Chosen** |

The last two are compared in [[#4. Route through the gateway or join the VLAN|IV.F.04 section 4]]. How the chosen option is configured is in [[netplan-vlan-interface_en|IV.F.05 Netplan VLAN Interface]].

## 4. Route through the gateway or join the VLAN

| | Route through the gateway (firewall rule) | **Join network A's VLAN (chosen)** |
|---|---|---|
| What changes | A firewall/ACL rule on the router: allow C → A on the needed ports | VLAN 3032 on node01's switch port (it was already there) + a netplan block on node01 |
| Path | node01 → gateway C → router + firewall → server 1 | node01 → switches (VLAN 3032) → server 1 |
| Who acts | Network/security team | You (plus the switch admin, if the VLAN isn't on the port yet) |
| Security control | Central and fine-grained, per host and port | None between node01 and network A: node01 is a full member |
| More nodes | One rule can cover a whole subnet | Each node needs the VLAN on its port + host config |
| Performance | Extra hop, limited by firewall throughput | Pure Layer 2: good for storage traffic |

> **Security consideration:** the firewall that blocked C → A may have been intentional. Joining the VLAN sidesteps it. Make sure whoever owns network A agrees that node01 belongs there.

## 5. Checks for every option

**Don't forget, whichever option you choose:**

- **Firewalls:** iptables, nftables, firewalld and ufw on the hosts, and any firewall or ACL on routers in between.
- **Reverse-path filtering:** strict `rp_filter` silently drops packets on asymmetric paths of multi-homed hosts. See [[multi-homed-route-selection_en#6. Reverse-path filtering|IV.B.04 Route Selection, section 6]].
- **Kubernetes CNI:** if nodes sit in different subnets, the CNI may need to know. For example, Calico uses IP-in-IP or VXLAN in `CrossSubnet` mode.
