---
title: "IV.F.07 VLAN and DHCP Cheat Sheet: Commands and Glossary"
permalink: vlan/vlan_networking_cheat_sheet_en
---

[[vlan-networking-cheat-sheet_zh|IV.F.07 中文版]] · [[networking/site-networks/vlans/index|IV.F.00 VLANs]]

A one-page reference for the commands and terms used across these notes. Each row links to the section that explains it; the explanation is there, not here. Interface names are from the VLAN 3032 case: parent `enp1s0f0np0`, VLAN interface `vlan3032`. In the commands, `IFACE` stands for an interface such as `vlan3032`, `PARENT` for its parent NIC, `IP` and `SRC_IP` for addresses, and `PREFIX_LEN` for a prefix length such as `24`.

## 1. Commands

| Purpose | Command | Explained in |
|---|---|---|
| Interfaces and addresses | `ip -br link`, `ip -br addr`, `ip -d link show vlan3032` | [[netplan-vlan-interface_en#9. Verify the result\|IV.F.05 Netplan §9]] |
| Routes and the decision for one destination | `ip route`, `ip route get IP`, `ip route get IP from SRC_IP` | [[multi-homed-route-selection_en#3. Ask the kernel with ip route get\|IV.B.04 Route Selection §3]] |
| Neighbours / ARP cache | `ip neigh show` | [[vlan-tagging-and-switch-ports_en#6. How switches learn MAC addresses\|IV.F.03 VLAN Tagging §6]] |
| L2 reachability | `sudo arping -I IFACE -c 3 IP` | [[connecting-two-subnets_en#2. Test whether two subnets share Layer 2\|IV.F.04 Connecting Subnets §2]] |
| Is an IP free? (duplicate detection) | `sudo arping -D -I IFACE -c 3 IP` (no reply = free) | [[vlan-interface-dhcp-troubleshooting_en#7. Static IP isolation test\|IV.F.06 Troubleshooting §7]] |
| VLAN frames on the parent | `sudo tcpdump -i enp1s0f0np0 -e -n vlan 3032` | [[vlan-interface-dhcp-troubleshooting_en#3. Check that tagged frames arrive\|IV.F.06 Troubleshooting §3]] |
| DHCP exchange | `sudo tcpdump -i vlan3032 -n -v port 67 or port 68` | [[vlan-interface-dhcp-troubleshooting_en#4. Watch the DHCP exchange\|IV.F.06 Troubleshooting §4]] |
| DHCP on parent, tagged + untagged | `sudo tcpdump -i PARENT -e -n '(port 67 or port 68) or (vlan and (port 67 or port 68))'` | [[vlan-interface-dhcp-troubleshooting_en#9.2 Look for the Offer on the parent\|IV.F.06 Troubleshooting §9.2]] |
| Active DHCP probe (fake MAC) | `sudo nmap --script broadcast-dhcp-discover -e vlan3032` | [[vlan-interface-dhcp-troubleshooting_en#8. Probe the DHCP server from the client\|IV.F.06 Troubleshooting §8]] |
| Lease details | `sudo cat /run/systemd/netif/leases/*` | [[dhcp-exchange-relay-and-scopes_en#7. What the client knows and what it receives\|IV.E.02 DHCP §7]] |
| networkd state and log | `networkctl status IFACE`, `journalctl -u systemd-networkd -b` | [[vlan-interface-dhcp-troubleshooting_en#2. Read the interface state\|IV.F.06 Troubleshooting §2]] |
| New DHCP attempt | `sudo networkctl reconfigure IFACE` | [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time\|IV.F.06 Troubleshooting §9.3]] |
| Netplan files | `ls -l /etc/netplan/`, `sudo netplan get` | [[netplan-vlan-interface_en#1. Find and back up the configuration\|IV.F.05 Netplan §1]] |
| Netplan check / apply | `sudo netplan generate`, `sudo netplan try`, `sudo netplan apply` | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV.F.05 Netplan §8]] |
| Temporary address | `sudo ip addr add IP/PREFIX_LEN dev IFACE` / `sudo ip addr del …` | [[vlan-interface-dhcp-troubleshooting_en#7. Static IP isolation test\|IV.F.06 Troubleshooting §7]] |
| Recreate a VLAN interface | `sudo ip link delete vlan3032 && sudo netplan apply` | [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time\|IV.F.06 Troubleshooting §9.3]] |
| OS / network manager | `cat /etc/os-release`, `nmcli connection show`, `networkctl` | [[netplan-vlan-interface_en#2. Systems without netplan\|IV.F.05 Netplan §2]] |

## 2. Glossary

| Term | Meaning | Explained in |
|---|---|---|
| **VLAN / 802.1Q** | A separate Layer-2 network on shared switches, identified by a 12-bit ID in a 4-byte frame tag | [[vlan-tagging-and-switch-ports_en#1. The tag is in the Ethernet frame\|IV.F.03 VLAN Tagging §1]] |
| **Access port** | Switch port in exactly one VLAN; frames arrive untagged | [[vlan-tagging-and-switch-ports_en#5. Port membership is configured, not discovered\|IV.F.03 VLAN Tagging §5]] |
| **Trunk port** | Switch port carrying several VLANs, tagged; untagged frames belong to the native VLAN | [[vlan-tagging-and-switch-ports_en#5. Port membership is configured, not discovered\|IV.F.03 VLAN Tagging §5]] |
| **Native VLAN** | The VLAN that untagged frames on a trunk belong to | [[vlan-tagging-and-switch-ports_en#2. How a switch forwards inside a VLAN\|IV.F.03 VLAN Tagging §2]] |
| **SVI** | Switch Virtual Interface: an IP interface of an L3 switch in one VLAN, usually the gateway | [[connecting-two-subnets_en#3. Options for connecting two subnets\|IV.F.04 Connecting Subnets §3]] |
| **On-link** | Destination is in a directly connected subnet: no gateway, resolved by ARP | [[multi-homed-route-selection_en#2. Longest prefix match\|IV.B.04 Route Selection §2]] |
| **Longest prefix match** | Linux uses the most specific matching route | [[multi-homed-route-selection_en#2. Longest prefix match\|IV.B.04 Route Selection §2]] |
| **DORA** | Discover, Offer, Request, Ack: the DHCP exchange | [[dhcp-exchange-relay-and-scopes_en#2. The DORA exchange\|IV.E.02 DHCP §2]] |
| **Scope / pool / reservation** | Per-subnet DHCP configuration / range of dynamic addresses / MAC → fixed IP | [[dhcp-exchange-relay-and-scopes_en#5. Several servers, scopes and pools\|IV.E.02 DHCP §5]], [[dhcp-exchange-relay-and-scopes_en#6. Reservations\|IV.E.02 §6]] |
| **DHCP relay, `giaddr`** | A router forwarding DHCP broadcasts to a remote server; `giaddr` tells the server which subnet the request came from | [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool\|IV.E.02 DHCP §4]] |
| **DHCP snooping, IP Source Guard** | Switch features allowing DHCP answers only from trusted ports, and only DHCP-assigned IPs from clients | [[netplan-vlan-interface_en#10.3 DHCP snooping and IP Source Guard\|IV.F.05 Netplan §10.3]] |
