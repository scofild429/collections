---
title: "VLAN and DHCP Cheat Sheet: Commands and Glossary"
---

# VLAN and DHCP Cheat Sheet: Commands and Glossary

中文版：[[VLAN_Networking_Cheat_Sheet_ZH]] · Index: [[VLAN/index|VLAN 3032 Notes]]

A one-page reference for the commands and terms used across these notes. Each row links to the section that explains it; the explanation is there, not here. Interface names are from the VLAN 3032 case: parent `enp1s0f0np0`, VLAN interface `vlan3032`. In the commands, `IFACE` stands for an interface such as `vlan3032`, `PARENT` for its parent NIC, `IP` and `SRC_IP` for addresses, and `PREFIX_LEN` for a prefix length such as `24`.

## 1. Commands

| Purpose | Command | Explained in |
|---|---|---|
| Interfaces and addresses | `ip -br link`, `ip -br addr`, `ip -d link show vlan3032` | [[Netplan_VLAN_Interface_EN#9. Verify the result\|Netplan §9]] |
| Routes and the decision for one destination | `ip route`, `ip route get IP`, `ip route get IP from SRC_IP` | [[Multi_Homed_Route_Selection_EN#3. Ask the kernel with ip route get\|Route Selection §3]] |
| Neighbours / ARP cache | `ip neigh show` | [[VLAN_Tagging_and_Switch_Ports_EN#6. How switches learn MAC addresses\|VLAN Tagging §6]] |
| L2 reachability | `sudo arping -I IFACE -c 3 IP` | [[Connecting_Two_Subnets_EN#2. Test whether two subnets share Layer 2\|Connecting Subnets §2]] |
| Is an IP free? (duplicate detection) | `sudo arping -D -I IFACE -c 3 IP` (no reply = free) | [[VLAN_Interface_DHCP_Troubleshooting_EN#7. Static IP isolation test\|Troubleshooting §7]] |
| VLAN frames on the parent | `sudo tcpdump -i enp1s0f0np0 -e -n vlan 3032` | [[VLAN_Interface_DHCP_Troubleshooting_EN#3. Check that tagged frames arrive\|Troubleshooting §3]] |
| DHCP exchange | `sudo tcpdump -i vlan3032 -n -v port 67 or port 68` | [[VLAN_Interface_DHCP_Troubleshooting_EN#4. Watch the DHCP exchange\|Troubleshooting §4]] |
| DHCP on parent, tagged + untagged | `sudo tcpdump -i PARENT -e -n '(port 67 or port 68) or (vlan and (port 67 or port 68))'` | [[VLAN_Interface_DHCP_Troubleshooting_EN#9.2 Look for the Offer on the parent\|Troubleshooting §9.2]] |
| Active DHCP probe (fake MAC) | `sudo nmap --script broadcast-dhcp-discover -e vlan3032` | [[VLAN_Interface_DHCP_Troubleshooting_EN#8. Probe the DHCP server from the client\|Troubleshooting §8]] |
| Lease details | `sudo cat /run/systemd/netif/leases/*` | [[DHCP_Exchange_Relay_and_Scopes_EN#7. What the client knows and what it receives\|DHCP §7]] |
| networkd state and log | `networkctl status IFACE`, `journalctl -u systemd-networkd -b` | [[VLAN_Interface_DHCP_Troubleshooting_EN#2. Read the interface state\|Troubleshooting §2]] |
| New DHCP attempt | `sudo networkctl reconfigure IFACE` | [[VLAN_Interface_DHCP_Troubleshooting_EN#9.3 Reset gently, one layer at a time\|Troubleshooting §9.3]] |
| Netplan files | `ls -l /etc/netplan/`, `sudo netplan get` | [[Netplan_VLAN_Interface_EN#1. Find and back up the configuration\|Netplan §1]] |
| Netplan check / apply | `sudo netplan generate`, `sudo netplan try`, `sudo netplan apply` | [[Netplan_VLAN_Interface_EN#8. Apply without a reboot\|Netplan §8]] |
| Temporary address | `sudo ip addr add IP/PREFIX_LEN dev IFACE` / `sudo ip addr del …` | [[VLAN_Interface_DHCP_Troubleshooting_EN#7. Static IP isolation test\|Troubleshooting §7]] |
| Recreate a VLAN interface | `sudo ip link delete vlan3032 && sudo netplan apply` | [[VLAN_Interface_DHCP_Troubleshooting_EN#9.3 Reset gently, one layer at a time\|Troubleshooting §9.3]] |
| OS / network manager | `cat /etc/os-release`, `nmcli connection show`, `networkctl` | [[Netplan_VLAN_Interface_EN#2. Systems without netplan\|Netplan §2]] |

## 2. Glossary

| Term | Meaning | Explained in |
|---|---|---|
| **VLAN / 802.1Q** | A separate Layer-2 network on shared switches, identified by a 12-bit ID in a 4-byte frame tag | [[VLAN_Tagging_and_Switch_Ports_EN#1. The tag is in the Ethernet frame\|VLAN Tagging §1]] |
| **Access port** | Switch port in exactly one VLAN; frames arrive untagged | [[VLAN_Tagging_and_Switch_Ports_EN#5. Port membership is configured, not discovered\|VLAN Tagging §5]] |
| **Trunk port** | Switch port carrying several VLANs, tagged; untagged frames belong to the native VLAN | [[VLAN_Tagging_and_Switch_Ports_EN#5. Port membership is configured, not discovered\|VLAN Tagging §5]] |
| **Native VLAN** | The VLAN that untagged frames on a trunk belong to | [[VLAN_Tagging_and_Switch_Ports_EN#2. How a switch forwards inside a VLAN\|VLAN Tagging §2]] |
| **SVI** | Switch Virtual Interface: an IP interface of an L3 switch in one VLAN, usually the gateway | [[Connecting_Two_Subnets_EN#3. Options for connecting two subnets\|Connecting Subnets §3]] |
| **On-link** | Destination is in a directly connected subnet: no gateway, resolved by ARP | [[Multi_Homed_Route_Selection_EN#2. Longest prefix match\|Route Selection §2]] |
| **Longest prefix match** | Linux uses the most specific matching route | [[Multi_Homed_Route_Selection_EN#2. Longest prefix match\|Route Selection §2]] |
| **DORA** | Discover, Offer, Request, Ack: the DHCP exchange | [[DHCP_Exchange_Relay_and_Scopes_EN#2. The DORA exchange\|DHCP §2]] |
| **Scope / pool / reservation** | Per-subnet DHCP configuration / range of dynamic addresses / MAC → fixed IP | [[DHCP_Exchange_Relay_and_Scopes_EN#5. Several servers, scopes and pools\|DHCP §5]], [[DHCP_Exchange_Relay_and_Scopes_EN#6. Reservations\|§6]] |
| **DHCP relay, `giaddr`** | A router forwarding DHCP broadcasts to a remote server; `giaddr` tells the server which subnet the request came from | [[DHCP_Exchange_Relay_and_Scopes_EN#4. How a client reaches the right server and pool\|DHCP §4]] |
| **DHCP snooping, IP Source Guard** | Switch features allowing DHCP answers only from trusted ports, and only DHCP-assigned IPs from clients | [[Netplan_VLAN_Interface_EN#10.3 DHCP snooping and IP Source Guard\|Netplan §10.3]] |
