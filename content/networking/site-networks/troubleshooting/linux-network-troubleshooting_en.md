---
title: "IV.I.01 Linux Network Inspection and Troubleshooting"
permalink: network/linux_network_troubleshooting_en
---

[[linux-network-troubleshooting_zh|IV.I.01 中文版]] · [[networking/site-networks/troubleshooting/index|IV.I.00 Network troubleshooting]] · [[network-overview_en|IV.B.01 Networking Overview]]

This note lists the Linux commands that show each layer of the network, walks through a read-only observation exercise, gives an order for narrowing down a fault, and explains what each probe does and does not prove. The concepts behind each command are in the note linked from its row in section 1.

Examples use the computer `192.168.1.100/24`, the local peer `192.168.1.20`, the gateway `192.168.1.1` and the wireless interface `wlan0`. Output depends on your machine; interface names and addresses here are only examples.

## 1. Commands by layer

| Layer | Command | What it shows | Concept |
|---|---|---|---|
| Interface | `ip link` | Interface names, MACs, state, MTU, ... | [[network-building-blocks_en#1. What a network is made of\|IV.B.02 Building Blocks]] |
| Physical link | `ethtool IFACE` (wired) | Whether a cable link is detected (`Link detected: yes`), with its speed and duplex | [[network-building-blocks_en#1. What a network is made of\|IV.B.02 Building Blocks]] |
| Address | `ip addr`, `ip -4 addr`, `ip -brief address` | Interface IPs and prefixes, IPv4 broadcast addresses, ... | [[ipv4-subnetting-and-cidr_en\|IV.A.02 Subnetting]] |
| Policy routing | `ip rule show` | Which rules select which routing table | [[routing-tables-and-route-selection_en#6. Policy routing: ip rule\|IV.B.03 Routing Tables §6]] |
| Routes | `ip route`, `ip -6 route` | The main IPv4 / IPv6 routing tables, including connected and default routes | [[routing-tables-and-route-selection_en\|IV.B.03 Routing Tables]] |
| Route decision | `ip route get DEST_IP` | The next hop, interface and source address the kernel picks for one destination | [[routing-tables-and-route-selection_en#7. Route first, then deliver directly or via a gateway\|IV.B.03 Routing Tables §7]] |
| Neighbors | `ip neigh` | The neighbor table; for IPv4, the ARP mappings and their state | [[arp-and-neighbor-table_en#4. Reading the neighbor table\|IV.B.05 ARP §4]] |
| Name resolution | `getent ahosts NAME`, `dig NAME` | The system (NSS) result; the plain DNS result | [[dns-and-name-resolution_en#6. Checking name resolution\|IV.H.01 DNS §6]] |
| DNS configuration | `resolvectl status` | Per-interface DNS settings on systems using systemd-resolved | [[dns-and-name-resolution_en#5. systemd-resolved\|IV.H.01 DNS §5]] |
| Connectivity | `ping -c 3 DEST_IP` | Whether ICMP Echo gets a reply | Section 4 |
| Path | `traceroute DEST_IP`, `tracepath DEST_IP` | Estimates the router hops along the path; `tracepath` also helps observe the path MTU | [[ip-forwarding-hop-by-hop_en#3. TTL and ICMP Time Exceeded\|IV.B.08 IP Forwarding §3]] |
| Service | `sudo ss -ltnp` (run on the server) | Which processes listen on which TCP ports | [[network-building-blocks_en#4. Ports, TCP and UDP\|IV.B.02 Building Blocks §4]] |

MTU (Maximum Transmission Unit) is the largest network-layer packet a link can carry. For now it is enough to know that data of arbitrary size cannot always fit into one packet along the whole path.

`resolvectl` does not apply to every Linux system; without systemd-resolved, check that system's network management tool and `/etc/resolv.conf`. `traceroute`, `tracepath` and `dig` may need to be installed separately.

## 2. A read-only observation exercise

Start by looking at the current configuration; nothing here changes interfaces or routes:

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

The interface address is `.100/24`, and `brd` is the broadcast address `.255`. `scope global` is Linux's address scope classification; **it does not mean `192.168.1.100` has become a public address.**

Next, compare:

```bash
# Replace the local peer address with one from your own network
ip route get 192.168.1.20
ip route get 8.8.8.8
```

Under the example assumptions, the key output looks roughly like this; the system may add other fields:

```text
192.168.1.20 dev wlan0 src 192.168.1.100
8.8.8.8 via 192.168.1.1 dev wlan0 src 192.168.1.100
```

The first is delivered directly; the second goes `via` the gateway. Give `ip route get` an actual, already resolved destination address, not a hostname.

Finally, `ip neigh` lists the gateway's MAC and the entry's state; how to read the states is in [[arp-and-neighbor-table_en#4. Reading the neighbor table|IV.B.05 ARP, section 4]].

## 3. Narrowing down a fault

```mermaid
flowchart TD
    S1["1. Interface and access"] --> S2["2. Address and prefix"] --> S3["3. Routes"] --> S4["4. Local next hop"]
    S4 --> S5["5. Remote IP path"] --> S6["6. Name resolution"] --> S7["7. Application service"]
```

| Step | Inspect or probe | What to decide |
|---|---|---|
| 1. Interface and access | `ip link`, `ethtool IFACE` for a wired link, Wi-Fi status | Is the interface up, with a real link or wireless association? |
| 2. Address and prefix | `ip -4 addr` | Is the expected address there, with the right prefix? |
| 3. Routes | `ip rule show`, `ip route`, `ip route get DEST_IP` | Is there a matching route, with the expected interface and next hop? |
| 4. Local next hop | `ip neigh`; if needed, `ping -c 3 GATEWAY_IP` | Can the gateway be resolved and reached? For a local destination, check the destination device instead |
| 5. Remote IP path | `ping -c 3 8.8.8.8`, `traceroute` or `tracepath` | Is the problem beyond the local link? |
| 6. Name resolution | `getent ahosts NAME`, `dig NAME`, `resolvectl query NAME` where applicable | Do names resolve? Is the DNS server reachable? |
| 7. Application service | A browser or the protocol's client; `sudo ss -ltnp` on the server | Is the service listening on the right port, and does the firewall allow it? |

- If a known IP works but names do not, check DNS first.
- If routes and ARP look fine but the application still fails, move on to firewalls, NAT, return routes and the service's state; see [[firewalls-and-dmz_en#2. A route is not permission|IV.G.01 Firewalls, section 2]].
- If an interface never gets an address from DHCP, follow the bottom-up method in [[vlan-interface-dhcp-troubleshooting_en|IV.F.06 Troubleshooting a VLAN Interface That Gets No DHCP Address]]: tagged frames, the DHCP exchange, then a static test.

## 4. Reading the results correctly

- `ip route get` only shows the route the kernel selected; it does **not** test packet delivery, firewall policy, an open service port or TLS.
- `ping` uses ICMP Echo. A timeout may only mean a device filters ICMP, and a `*` in `traceroute` may only mean one hop does not answer probes. Neither, on its own, proves that the destination service is unavailable.
- Conversely, a successful ping does not mean TCP 443 or any other application port works.
- When `getent ahosts` and `dig` disagree, see [[dns-and-name-resolution_en#6. Checking name resolution|IV.H.01 DNS, section 6]].
