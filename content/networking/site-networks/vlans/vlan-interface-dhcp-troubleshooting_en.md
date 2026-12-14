---
title: "IV.F.06 Troubleshooting a VLAN Interface That Gets No DHCP Address"
permalink: vlan/vlan_interface_dhcp_troubleshooting_en
---

[[vlan-interface-dhcp-troubleshooting_zh|IV.F.06 中文版]] · [[networking/site-networks/vlans/index|IV.F.00 VLANs]]

A new VLAN interface that stays without an address can fail at several layers: the switch may not deliver the VLAN, DHCP may not answer, or the address may arrive but not work. This note is the method, bottom-up: read the state, check that tagged frames arrive, watch and decode the DHCP exchange, find and check the server, isolate the path with a static IP, and capture evidence before any reboot. The examples come from [[vlan3032-case-report_en|IV.F.02 the VLAN 3032 case]]; the protocol itself is in [[dhcp-exchange-relay-and-scopes_en|IV.E.02 DHCP: Exchange, Relay and Scope Selection]]; all commands on one page are in the [[vlan-networking-cheat-sheet_en|IV.F.07 Cheat Sheet]]. The general layer-by-layer commands for any Linux host, and the order for narrowing down other faults, are in [[linux-network-troubleshooting_en|IV.I.01 Linux Network Inspection and Troubleshooting]].

## 1. Troubleshooting flow

**Debug bottom-up:** link → tagged frames arriving → DHCP exchange → static-IP test → application.

```mermaid
flowchart TD
    A["networkctl status vlanX"] --> B{"State?"}
    B -- "routable (configured)" --> OK["Verify: ip route get + ping"]
    B -- "degraded (configuring)" --> C["tcpdump -i parent -e -n vlan X"]
    C --> D{"Incoming tagged frames<br/>from other MACs?"}
    D -- "No" --> SW["Switch port or trunk<br/>doesn't carry VLAN X"]
    D -- "Yes" --> E["tcpdump -i vlanX -n -v port 67 or port 68"]
    E --> F{"Offer / ACK<br/>coming back?"}
    F -- "Yes, but no IP" --> J["journalctl -u systemd-networkd"]
    F -- "No" --> G["Static test: arping -D, ip addr add, ping"]
    G --> H{"Ping works?"}
    H -- "No" --> X["Wrong VLAN or subnet,<br/>or DHCP snooping / IP Source Guard"]
    H -- "Yes" --> I["L2 path is fine; DHCP is the issue.<br/>Capture evidence (9.1), then reset gently:<br/>reconfigure, recreate, link flap, reboot"]
```

| Step | Section |
|---|---|
| Read the state | [[#2. Read the interface state\|IV.F.06 2]] |
| Tagged frames on the parent | [[#3. Check that tagged frames arrive\|IV.F.06 3]] |
| DHCP exchange | [[#4. Watch the DHCP exchange\|IV.F.06 4]] |
| Static test | [[#7. Static IP isolation test\|IV.F.06 7]] |
| Evidence and gentle reset | [[#9. Before you reboot\|IV.F.06 9]] |
| Verify a working interface | [[netplan-vlan-interface_en#9. Verify the result\|IV.F.05 Netplan, section 9]] |

## 2. Read the interface state

```text
$ networkctl status vlan3032
   State: degraded (configuring)
```

| Part | Meaning |
|---|---|
| `degraded` | Operational state: the link is up, but it has only addresses valid on the local link (the IPv6 `fe80::…`). No usable IPv4 |
| `configuring` | Setup state: systemd-networkd hasn't finished. Here it's waiting for a DHCP answer |

Good news: netplan accepted the config and the interface exists. Bad news: no DHCP answer. Next, work up the layers: **are VLAN frames arriving at all → is DHCP answering → does the path work with a static IP**.

The log can show the DHCP client's attempts:

```bash
journalctl -u systemd-networkd -b --no-pager | grep -i vlan3032 | tail -20
```

## 3. Check that tagged frames arrive

The most important test. Capture **on the parent**, with link-level headers (`-e`), only frames tagged 3032:

```bash
sudo tcpdump -i enp1s0f0np0 -e -n -c 20 vlan 3032
```

| Result | Meaning |
|---|---|
| Incoming tagged frames from **other** MAC addresses | ✅ The switch delivers the VLAN to this port. Look at DHCP next |
| Only your own outgoing frames, or nothing | ❌ The switch port, or a trunk in between, doesn't carry the VLAN |

**Example from the VLAN 3032 case:**

```text
... who-has 10.107.32.x tell 10.107.32.82, length 42
20 packets captured
23 packets received by filter
0 packets dropped by kernel
```

This is an **ARP request from another machine** (`10.107.32.82`) asking for the MAC of some host in VLAN 3032. node01 can see it because it is a broadcast in VLAN 3032.

> **Misreading worth remembering:** `10.107.32.82` is **not** node01's new IP. node01 had no IPv4 on `vlan3032` at that moment (`degraded`). `tell 10.107.32.82` names the *sender* of the question. With `-e`, the first MAC on each line is the source. Compare it with `ip link show enp1s0f0np0` to tell incoming from outgoing.

## 4. Watch the DHCP exchange

### 4.1 Capture the exchange

```bash
sudo tcpdump -i vlan3032 -n -v port 67 or port 68     # terminal 1
sudo networkctl reconfigure vlan3032                  # terminal 2: trigger a new attempt
```

### 4.2 Decode a Discover

**Example from the VLAN 3032 case:**

```text
13:14:20.201316 IP (tos 0xc0, ttl 64, id 0, offset 0, flags [none], proto UDP (17), length 306)
    0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 7c:c2:55:42:72:98, length 278, xid 0xfb147111, secs 64, Flags [none]
      Client-Ethernet-Address 7c:c2:55:42:72:98
      Vendor-rfc1048 Extensions
        Magic Cookie 0x63825363
        DHCP-Message (53), length 1: Discover
        Client-ID (61), length 7: ether 7c:c2:55:42:72:98
        Parameter-Request (55), length 9:
          Subnet-Mask (1), Default-Gateway (3), Domain-Name-Server (6), Hostname (12)
          Domain-Name (15), MTU (26), NTP (42), URL (114)
          Unknown (120)
        MSZ (57), length 2: 1472
        SLP-NA (80), length 0""
        Hostname (12), length 6: "node01"
```

| Field | Meaning |
|---|---|
| `0.0.0.0.68 > 255.255.255.255.67` | Source "I have no IP yet" (client port 68) → broadcast "to everyone in this VLAN" (server port 67) |
| `Request from 7c:c2:55:42:72:98` | BOOTP request from node01's MAC. `vlan3032` inherits it from `enp1s0f0np0` |
| `xid 0xfb147111` | Transaction ID. Replies carry the same xid |
| **`secs 64`** | **Seconds since the client started trying: 64 s without an answer** |
| `Flags [none]` | Broadcast flag not set: the client accepts a reply sent as unicast to its MAC |
| `DHCP-Message (53): Discover` | The first step of the DHCP exchange (DORA, see [[dhcp-exchange-relay-and-scopes_en#2. The DORA exchange\|IV.E.02 DHCP, section 2]]) |
| `Client-ID (61): ether 7c:c2:…` | The result of `dhcp-identifier: mac` |
| `Parameter-Request (55)` | What the client **asks** the server for: mask, gateway, DNS, hostname, domain, MTU, NTP, … The client doesn't supply these itself |
| `MSZ (57): 1472` | Largest DHCP message the client accepts |
| `SLP-NA (80)` | Option 80 is **Rapid Commit** today (RFC 4039); tcpdump prints an old name for it |
| `Hostname (12): "node01"` | The client tells the server its hostname |

In the case, only a **Discover** was ever seen, never an **Offer**. The request leaves correctly, tagged 3032, but nobody answers.

### 4.3 tcpdump sees packets before the host firewall

tcpdump captures incoming packets *before* the host firewall (netfilter: ufw, nftables). So "no Offer in tcpdump" means the Offer **never arrived** at the interface. A host firewall dropping it would still show it in tcpdump.

## 5. Find the DHCP server

The client never names a DHCP server (see [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool|IV.E.02 DHCP, section 4]]). To find out who serves the VLAN today, look at a node that already has a DHCP lease there:

```bash
sudo cat /run/systemd/netif/leases/*     # on the other node
# ADDRESS=10.107.32.xx   NETMASK=…   SERVER_ADDRESS=…   ROUTER=…   DNS=…
```

`SERVER_ADDRESS` is the server that answered. A working lease on another node tells you that a scope for the subnet exists and that some path from the VLAN to the server exists (server inside the VLAN, or a relay on the gateway). It does not prove that *new* clients are served: see [[dhcp-exchange-relay-and-scopes_en#3. Renewals do not prove that new clients are served|IV.E.02 DHCP, section 3]].

## 6. Check the DHCP server

With access to the server, this is what to look at:

| Where | What to look at |
|---|---|
| Which software | Linux: `sudo ss -ulnp \| grep ':67'`, `systemctl list-units \| grep -iE 'dhcp\|kea\|dnsmasq'`. Windows: Server Manager → Tools → DHCP |
| The scope for `10.107.32.x` | Free pool, or reservations only? MAC filter (Windows: Filters → Allow)? |
| The log, for `7c:c2:55:42:72:98` | Windows: `C:\Windows\System32\dhcp\DhcpSrvLog-<Day>.log`. Linux: `journalctl -u DHCP_SERVICE` |

| Log says | Meaning |
|---|---|
| "unknown client", "ignored", "no permitted pool", "filtered" | Reservation or allow-listing needed (syntax in [[dhcp-exchange-relay-and-scopes_en#6. Reservations\|IV.E.02 DHCP, section 6]]) |
| "no free leases", "pool exhausted" | Pool is full |
| Nothing about this MAC | The request never reached the server: check the relay and UDP 67/68 between relay and server |

## 7. Static IP isolation test

To separate "the VLAN path is broken" from "DHCP is broken", give the interface a temporary address by hand. `FREE` is a last octet in `10.107.32.x` that no host uses, `PREFIX` is network A's prefix length (for example `24`), and `SERVER1_IP` is server 1's address in network A:

```bash
sudo arping -D -I vlan3032 -c 3 10.107.32.FREE          # duplicate check: no reply = free
sudo ip addr add 10.107.32.FREE/PREFIX dev vlan3032     # same prefix as network A
ping -c 3 SERVER1_IP
sudo ip addr del 10.107.32.FREE/PREFIX dev vlan3032     # remove after the test
```

| Ping result | Meaning |
|---|---|
| ✅ Works | The VLAN carries traffic in both directions and the direct Layer-2 path works. Only addressing is left: DHCP, or a static address (see [[netplan-vlan-interface_en#10. Addressing, DHCP or static\|IV.F.05 Netplan, section 10]]) |
| ❌ Fails | Wrong VLAN or subnet, or the switch blocks non-DHCP addresses (see [[netplan-vlan-interface_en#10.3 DHCP snooping and IP Source Guard\|IV.F.05 Netplan, section 10.3]]) |

This one test separates "path broken" from "DHCP broken" in one step.

## 8. Probe the DHCP server from the client

Three tests check from the client alone whether the server only answers reserved clients:

1. **Does the server answer any new client?**
   ```bash
   sudo apt install nmap
   sudo nmap --script broadcast-dhcp-discover -e vlan3032
   ```
   This sends one DHCP Discover with a fake client MAC (by default `DE:AD:C0:DE:CA:FE`; `--script-args broadcast-dhcp-discover.mac=random` for a random one) and prints any Offer. An Offer means a free pool exists for unknown clients. No Offer means new clients aren't served, or don't reach the server.
2. **Is it the client ID?** Temporarily set `dhcp-identifier: duid`. `vlan3032` shares its MAC with the main interface, so the server sees the same client ID in two networks, and some servers handle that badly.
3. **Is DHCP active in this VLAN at all?** Leave `sudo tcpdump -i vlan3032 -n port 67 or port 68` running. Do Offers or ACKs for *other* MACs appear?

## 9. Before you reboot

A reboot that fixes something doesn't tell you *why*, and the evidence disappears with the problem. To find the real cause, collect evidence *first*, then reset one layer at a time.

### 9.1 Capture the state

```bash
networkctl status vlan3032
journalctl -u systemd-networkd -b --no-pager | grep -i vlan3032 | tail -50
ip -d link show vlan3032
ip -br addr show vlan3032
ps aux | grep -i [d]hclient                     # a competing DHCP client?
```

### 9.2 Look for the Offer on the parent

The Offer might arrive untagged or with a different tag, and then it would never reach `vlan3032`. Capture on the *parent*, with tags:

```bash
sudo tcpdump -i enp1s0f0np0 -e -n '(port 67 or port 68) or (vlan and (port 67 or port 68))'
```

(The double expression is deliberate. After the keyword `vlan`, tcpdump shifts its offsets for the rest of the filter, so tagged and untagged packets need separate sub-expressions.)

Then run the client-side probes from [[#8. Probe the DHCP server from the client|IV.F.06 section 8]] (nmap discover, `duid`, passive tcpdump).

### 9.3 Reset gently, one layer at a time

Test after each reset. The first one that helps tells you where the bad state was:

| Reset | Command | Clears |
|---|---|---|
| a. New DHCP attempt | `sudo networkctl reconfigure vlan3032` | networkd's config and DHCP state for this link |
| b. Recreate the VLAN | `sudo ip link delete vlan3032 && sudo netplan apply` | The kernel VLAN device + networkd state |
| c. Bounce the parent link | `sudo ip link set enp1s0f0np0 down && sudo ip link set enp1s0f0np0 up` | Switch-port state (link flap). ⚠️ **Only from a console (IPMI/BMC), never over SSH through this NIC** |
| d. Reboot | `sudo reboot` | Everything |

The full clean restart of one interface without a reboot (step b, with leftovers removed first):

```bash
sudo ip addr flush dev vlan3032      # remove leftover (e.g. static test) addresses
sudo pkill dhclient                  # only if dhclient was ever started by hand
sudo ip link delete vlan3032         # remove the VLAN interface completely
sudo netplan apply                   # recreate it from the YAML (DHCP version!)
sleep 15; networkctl status vlan3032
```

### 9.4 Ask the DHCP admin

If you can, ask the DHCP admin for log lines about the client's MAC (here `7c:c2:55:42:72:98`) at the time of the failure. What the log lines mean is in [[#6. Check the DHCP server|IV.F.06 section 6]].
