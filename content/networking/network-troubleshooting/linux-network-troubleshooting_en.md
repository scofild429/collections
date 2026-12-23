---
title: "IV-J-01 Linux Network Checks"
permalink: network/linux_network_troubleshooting_en
---

[[linux-network-troubleshooting_zh|IV-J-01 中文版]] · [[networking/network-troubleshooting/index|IV-J Troubleshooting]] · [[network-overview_en|IV-A-01 Networking Overview]]

When "the network doesn't work", the trick is to check one layer at a time, from the cable up to the program, like a mechanic working through a checklist. This page lists the Linux commands that check each layer, walks through a look-but-don't-touch exercise, gives an order for hunting down a fault and explains what each test does and doesn't prove. The ideas behind each command are in the note linked from its row in section 1.

The examples use the computer `192.168.1.100/24`, the neighbor `192.168.1.20`, the gateway `192.168.1.1` and the Wi-Fi connection `wlan0`. What you see depends on your machine; the connection names and addresses here are only examples.

## 1. Commands by layer

| Layer | Command | What it shows | Concept |
|---|---|---|---|
| Connection | `ip link` | Connection names, MACs, state, MTU, ... | [[network-building-blocks_en#1. What a network is made of\|IV-A-02 Building Blocks]] |
| Physical link | `ethtool IFACE` (wired) | Whether the cable is connected at the other end (`Link detected: yes`), with its speed and duplex | [[network-building-blocks_en#1. What a network is made of\|IV-A-02 Building Blocks]] |
| Address | `ip addr`, `ip -4 addr`, `ip -brief address` | Each connection's IP addresses and prefixes, IPv4 broadcast addresses, ... | [[ipv4-subnetting-and-cidr_en\|IV-B-02 Subnetting]] |
| Policy routing | `ip rule show` | Which rules pick which routing table | [[routing-tables-and-route-selection_en#6. Policy routing: ip rule\|IV-C-01 Routing Tables §6]] |
| Routes | `ip route`, `ip -6 route` | The main IPv4 / IPv6 routing tables, including connected and default routes | [[routing-tables-and-route-selection_en\|IV-C-01 Routing Tables]] |
| Route decision | `ip route get DEST_IP` | The next hop, connection and sender address Linux picks for one destination | [[routing-tables-and-route-selection_en#7. Route first, then deliver directly or via a gateway\|IV-C-01 Routing Tables §7]] |
| Neighbors | `ip neigh` | The neighbor table; for IPv4, the ARP entries and their state | [[arp-and-neighbor-table_en#4. Reading the neighbor table\|IV-C-02 ARP §4]] |
| Name lookup | `getent ahosts NAME`, `dig NAME` | What the system finds (through NSS); what DNS alone says | [[dns-and-name-resolution_en#6. Checking name resolution\|IV-I-01 DNS §6]] |
| DNS settings | `resolvectl status` | DNS settings for each connection, on systems using systemd-resolved | [[dns-and-name-resolution_en#5. systemd-resolved\|IV-I-01 DNS §5]] |
| Can I reach it? | `ping -c 3 DEST_IP` | Whether a ping (ICMP Echo) gets a reply | Section 4 |
| Path | `traceroute DEST_IP`, `tracepath DEST_IP` | A rough list of the routers along the way; `tracepath` also helps find the largest packet size the path allows (path MTU) | [[ip-forwarding-hop-by-hop_en#3. TTL and ICMP Time Exceeded\|IV-C-05 IP Forwarding §3]] |
| Service | `sudo ss -ltnp` (run on the server) | Which programs are listening on which TCP ports | [[network-building-blocks_en#4. Ports, TCP and UDP\|IV-A-02 Building Blocks §4]] |

MTU (Maximum Transmission Unit) is the largest packet a link can carry. For now it's enough to know that data can't always fit into one packet all the way along the path, whatever its size.

`resolvectl` doesn't exist on every Linux system; without systemd-resolved, check that system's network settings tool and `/etc/resolv.conf`. `traceroute`, `tracepath` and `dig` may need to be installed separately.

## 2. A read-only observation exercise

Start by just looking at the current settings; nothing here changes connections or routes:

```bash
ip -4 addr
ip route
ip route get 8.8.8.8
ip neigh
```

If your machine happens to match the example, `ip -4 addr` might show:

```text
inet 192.168.1.100/24 brd 192.168.1.255 scope global wlan0
```

The connection's address is `.100/24`, and `brd` is the broadcast address `.255`. `scope global` is just Linux's label for the address's reach; **it doesn't mean `192.168.1.100` has become a public address.**

Next, compare:

```bash
# Replace the local peer address with one from your own network
ip route get 192.168.1.20
ip route get 8.8.8.8
```

With the example setup, the important part looks roughly like this; your system may show extra fields:

```text
192.168.1.20 dev wlan0 src 192.168.1.100
8.8.8.8 via 192.168.1.1 dev wlan0 src 192.168.1.100
```

The first is delivered directly; the second goes `via` the gateway. Give `ip route get` a real IP address, not a name.

Finally, `ip neigh` lists the gateway's MAC and the entry's state; how to read the states is in [[arp-and-neighbor-table_en#4. Reading the neighbor table|IV-C-02 ARP, section 4]].

## 3. Narrowing down a fault

```mermaid
flowchart TD
    S1["1. Interface and access"] --> S2["2. Address and prefix"] --> S3["3. Routes"] --> S4["4. Local next hop"]
    S4 --> S5["5. Remote IP path"] --> S6["6. Name resolution"] --> S7["7. Application service"]
```

| Step | Inspect or probe | What to decide |
|---|---|---|
| 1. Connection | `ip link`, `ethtool IFACE` for a cable, Wi-Fi status | Is the connection switched on, with a cable plugged in or Wi-Fi joined? |
| 2. Address and prefix | `ip -4 addr` | Is the expected address there, with the right prefix? |
| 3. Routes | `ip rule show`, `ip route`, `ip route get DEST_IP` | Is there a route that fits, with the expected connection and next hop? |
| 4. Next device on the way | `ip neigh`; if needed, `ping -c 3 GATEWAY_IP` | Can the gateway's MAC be found, and does it answer? For a local destination, check that device instead |
| 5. Path to a faraway IP | `ping -c 3 8.8.8.8`, `traceroute` or `tracepath` | Is the problem beyond the local network? |
| 6. Name lookup | `getent ahosts NAME`, `dig NAME`, `resolvectl query NAME` where available | Do names turn into addresses? Can the DNS server be reached? |
| 7. The service itself | A browser or the program's own client; `sudo ss -ltnp` on the server | Is the service listening on the right port, and does the firewall allow it? |

- If a known IP address works but names don't, check DNS first.
- If routes and ARP look fine but the program still fails, move on to firewalls, NAT, the route back and whether the service is running; see [[firewalls-and-dmz_en#2. A route is not permission|IV-F-01 Firewalls, section 2]].
- If a connection never gets an address from DHCP, follow the bottom-up method in [[vlan-interface-dhcp-troubleshooting_en|IV-E-05 Troubleshooting a VLAN Interface That Gets No DHCP Address]]: labelled (tagged) frames, then the DHCP conversation, then a test with a fixed address.

## 4. Reading the results correctly

- `ip route get` only shows the route Linux picked; it does **not** test whether packets arrive, the firewall, an open service port or encryption (TLS).
- `ping` uses ICMP Echo. No reply may only mean a device blocks pings, and a `*` in `traceroute` may only mean one router doesn't answer these tests. Neither one proves the service you want is down.
- The other way round, a successful ping doesn't mean TCP 443 or any other program's port works.
- When `getent ahosts` and `dig` disagree, see [[dns-and-name-resolution_en#6. Checking name resolution|IV-I-01 DNS, section 6]].
