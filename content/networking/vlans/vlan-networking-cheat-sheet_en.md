---
title: "IV-E-07 VLAN Cheat Sheet"
permalink: vlan/vlan_networking_cheat_sheet_en
---

[[vlan-networking-cheat-sheet_zh|IV-E-07 中文版]] · [[networking/vlans/index|IV-E VLANs]]

This is a one-page list of the commands and terms used across these VLAN notes, for quick lookup. Each row links to the section that explains it; the explanation lives there, not here.

The connection names come from the VLAN 3032 case: the real network card `enp1s0f0np0` and the VLAN connection `vlan3032`. In the commands, `IFACE` stands for a connection such as `vlan3032`, `PARENT` for the real network card under it, `IP` and `SRC_IP` for addresses, and `PREFIX_LEN` for a prefix length such as `24`.

## 1. Commands

| Purpose | Command | Explained in |
|---|---|---|
| Connections and addresses | `ip -br link`, `ip -br addr`, `ip -d link show vlan3032` | [[netplan-vlan-interface_en#9. Verify the result\|IV-E-04 Netplan §9]] |
| Routes and the decision for one destination | `ip route`, `ip route get IP`, `ip route get IP from SRC_IP` | [[multi-homed-route-selection_en#3. Ask the kernel with ip route get\|IV-C-06 Route Selection §3]] |
| Neighbors / ARP cache | `ip neigh show` | [[vlan-tagging-and-switch-ports_en#6. How switches learn MAC addresses\|IV-E-02 VLAN Tagging §6]] |
| Is it on the same local network (L2)? | `sudo arping -I IFACE -c 3 IP` | [[connecting-two-subnets_en#2. Test whether two subnets share Layer 2\|IV-E-03 Connecting Subnets §2]] |
| Is an IP free? (is anyone already using it?) | `sudo arping -D -I IFACE -c 3 IP` (no reply = free) | [[vlan-interface-dhcp-troubleshooting_en#7. Static IP isolation test\|IV-E-05 Troubleshooting §7]] |
| VLAN frames on the parent | `sudo tcpdump -i enp1s0f0np0 -e -n vlan 3032` | [[vlan-interface-dhcp-troubleshooting_en#3. Check that tagged frames arrive\|IV-E-05 Troubleshooting §3]] |
| DHCP conversation | `sudo tcpdump -i vlan3032 -n -v port 67 or port 68` | [[vlan-interface-dhcp-troubleshooting_en#4. Watch the DHCP exchange\|IV-E-05 Troubleshooting §4]] |
| DHCP on parent, tagged + untagged | `sudo tcpdump -i PARENT -e -n '(port 67 or port 68) or (vlan and (port 67 or port 68))'` | [[vlan-interface-dhcp-troubleshooting_en#9.2 Look for the Offer on the parent\|IV-E-05 Troubleshooting §9.2]] |
| Ask DHCP servers directly (with a made-up MAC) | `sudo nmap --script broadcast-dhcp-discover -e vlan3032` | [[vlan-interface-dhcp-troubleshooting_en#8. Probe the DHCP server from the client\|IV-E-05 Troubleshooting §8]] |
| Lease details | `sudo cat /run/systemd/netif/leases/*` | [[dhcp-exchange-relay-and-scopes_en#7. What the client knows and what it receives\|IV-D-02 DHCP §7]] |
| networkd state and log | `networkctl status IFACE`, `journalctl -u systemd-networkd -b` | [[vlan-interface-dhcp-troubleshooting_en#2. Read the interface state\|IV-E-05 Troubleshooting §2]] |
| New DHCP attempt | `sudo networkctl reconfigure IFACE` | [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time\|IV-E-05 Troubleshooting §9.3]] |
| Netplan files | `ls -l /etc/netplan/`, `sudo netplan get` | [[netplan-vlan-interface_en#1. Find and back up the configuration\|IV-E-04 Netplan §1]] |
| Netplan check / apply | `sudo netplan generate`, `sudo netplan try`, `sudo netplan apply` | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV-E-04 Netplan §8]] |
| Temporary address (gone after reboot) | `sudo ip addr add IP/PREFIX_LEN dev IFACE` / `sudo ip addr del …` | [[vlan-interface-dhcp-troubleshooting_en#7. Static IP isolation test\|IV-E-05 Troubleshooting §7]] |
| Recreate a VLAN connection | `sudo ip link delete vlan3032 && sudo netplan apply` | [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time\|IV-E-05 Troubleshooting §9.3]] |
| Linux version / network tool | `cat /etc/os-release`, `nmcli connection show`, `networkctl` | [[netplan-vlan-interface_en#2. Systems without netplan\|IV-E-04 Netplan §2]] |

## 2. Glossary

| Term | Meaning | Explained in |
|---|---|---|
| **VLAN / 802.1Q** | A separate local network on shared switches, identified by a 12-bit number in a 4-byte label (tag) on each frame | [[vlan-tagging-and-switch-ports_en#1. The tag is in the Ethernet frame\|IV-E-02 VLAN Tagging §1]] |
| **Access port** | A switch socket in exactly one VLAN; frames arrive without a tag | [[vlan-tagging-and-switch-ports_en#5. Port membership is configured, not discovered\|IV-E-02 VLAN Tagging §5]] |
| **Trunk port** | A switch socket carrying several VLANs, with tags; frames without a tag belong to the native VLAN | [[vlan-tagging-and-switch-ports_en#5. Port membership is configured, not discovered\|IV-E-02 VLAN Tagging §5]] |
| **Native VLAN** | The VLAN that frames without a tag on a trunk belong to | [[vlan-tagging-and-switch-ports_en#2. How a switch forwards inside a VLAN\|IV-E-02 VLAN Tagging §2]] |
| **SVI** | Switch Virtual Interface: a routing switch's IP address in one VLAN, usually the gateway | [[connecting-two-subnets_en#3. Options for connecting two subnets\|IV-E-03 Connecting Subnets §3]] |
| **On-link** | The destination is in one of your own subnets: no gateway, its MAC comes from ARP | [[multi-homed-route-selection_en#2. Longest prefix match\|IV-C-06 Route Selection §2]] |
| **Longest prefix match** | Linux uses the most specific route that fits | [[multi-homed-route-selection_en#2. Longest prefix match\|IV-C-06 Route Selection §2]] |
| **DORA** | Discover, Offer, Request, Ack: the DHCP conversation | [[dhcp-exchange-relay-and-scopes_en#2. The DORA exchange\|IV-D-02 DHCP §2]] |
| **Scope / pool / reservation** | DHCP settings for one subnet / the range of addresses to hand out / a MAC tied to a fixed IP | [[dhcp-exchange-relay-and-scopes_en#5. Several servers, scopes and pools\|IV-D-02 DHCP §5]], [[dhcp-exchange-relay-and-scopes_en#6. Reservations\|IV-D-02 §6]] |
| **DHCP relay, `giaddr`** | A router passing DHCP broadcasts on to a server elsewhere; `giaddr` tells the server which subnet the request came from | [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool\|IV-D-02 DHCP §4]] |
| **DHCP snooping, IP Source Guard** | Switch features that only allow DHCP answers from trusted ports, and only DHCP-given IPs from computers | [[netplan-vlan-interface_en#10.3 DHCP snooping and IP Source Guard\|IV-E-04 Netplan §10.3]] |
