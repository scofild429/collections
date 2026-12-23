---
title: "IV-E-06 VLAN 3032 Case"
permalink: vlan/vlan3032_case_report_en
---

[[vlan3032-case-report_zh|IV-E-06 中文版]] · [[networking/vlans/index|IV-E VLANs]]

On 7–8 December 2026, the machine `node01` couldn't reach server 1 in network A, because a firewall (or access list, ACL) on the router blocked the way through. We solved it by giving node01 its own connection inside network A's VLAN 3032, so it could talk to server 1 directly without going through the router.

This page tells the story: what we saw at each step, what we concluded, what's still unexplained and what we learned. The how-to detail lives in the topic notes it links to: [[connecting-two-subnets_en|IV-E-03 Connecting Two Subnets]], [[netplan-vlan-interface_en|IV-E-04 Netplan VLAN Interface]] and [[vlan-interface-dhcp-troubleshooting_en|IV-E-05 Troubleshooting a VLAN Interface]], with the concepts in [[vlan-tagging-and-switch-ports_en|IV-E-02 VLAN Tagging]], [[multi-homed-route-selection_en|IV-C-06 Route Selection]] and [[dhcp-exchange-relay-and-scopes_en|IV-D-02 DHCP]].

## 1. Case facts

| Item | Detail |
|---|---|
| When | 7–8 December 2026 |
| Machine | `node01` (called "server 2" in the original discussion). Ubuntu, netplan with systemd-networkd, network card `enp1s0f0np0`, MAC `7c:c2:55:42:72:98` |
| Target | server 1, at its address in network A (`10.107.32.x`, VLAN 3032) |
| Related note | `Ceph_Kubernetes_Network_Discussion_2026-12-07_08.md` (Ceph network roles, routing, port tests; not in this folder) |
| Status | ✅ Solved. node01 reaches server 1 directly over VLAN 3032 and gets its address by DHCP. Why DHCP stayed silent until the reboot **hasn't been proven** (see [[#6. Why DHCP stayed silent until the reboot\|IV-E-06 section 6]]) |

> **Key.** ✅ = confirmed by a test on our systems. ⚠️ = worked out from other clues, not seen directly. Addresses such as `192.168.x.x`, `10.107.30.x` and `10.107.32.1` are **examples** to help explain, not real measured values. The notes in this case study use the same marks.

## 2. Problem and constraints

node01 needs to talk to **server 1**.

- node01 has one network cable, `enp1s0f0np0`, with an address in **network C**.
- Server 1 has an address in **network A** (`10.107.32.x`). Network A runs on **VLAN 3032**. ⚠️ It seems to be the Ceph storage network: another machine's VLAN 3032 settings used the DNS search domain `ceph.example.com`.
- Network C and network A are **different VLANs and different IP subnets**. The only way between them goes through a **router (gateway)**, and a **firewall/ACL on that router blocks traffic from C to A**.
- An `arping` from node01 to server 1 got no reply. The two machines are **not on the same local network (Layer 2)**, even though they're plugged into the same set of switches.

**Limits**

- We could only change node01. We had no admin access to the switches, the router/firewall or the DHCP server.
- node01 runs Ubuntu. Its network is set up with **netplan**, and **systemd-networkd** does the actual work underneath.

**Goal:** a working, lasting path from node01 to server 1, without breaking node01's existing network: still exactly one default route, and SSH must stay up.

## 3. Result at a glance

| | Before | After |
|---|---|---|
| node01's connections | `enp1s0f0np0` (network C) | `enp1s0f0np0` (network C, untagged) **+ `vlan3032`** (network A, tagged 3032) |
| node01's address in network A | none | `10.107.32.y`, from DHCP ✅ |
| Path to server 1's network-A IP | through the gateway, **blocked** by the firewall/ACL | straight through the switches inside VLAN 3032, no router ✅ |
| Default route | via network C's gateway | unchanged: still exactly one `default via` line |

```mermaid
flowchart LR
    subgraph NC["Network C"]
        N["node01<br/>enp1s0f0np0"]
    end
    subgraph NA["Network A: VLAN 3032, 10.107.32.x"]
        S["server 1"]
    end
    R["Router / gateway<br/>with firewall/ACL"]
    N -- "before: routed path" --> R
    R -. "C to A blocked" .-> S
    N -- "after: vlan3032, same Layer 2, no router" --> S
```

**In one sentence:** instead of asking the router to let network C into network A, we gave node01 its own connection *inside* network A's VLAN. node01 and server 1 became neighbors on the same local network, so their traffic never reaches the router or its firewall. It's like getting a desk in the other department instead of asking security to let you through the door every time.

## 4. Timeline

```mermaid
flowchart LR
    subgraph P1["5.1 Diagnose"]
        direction TB
        S1["1. arping: no reply<br/>different VLANs"] --> S2["2. Strategy:<br/>join VLAN 3032"]
    end
    subgraph P2["5.2 Configure"]
        direction TB
        S3["3–5. netplan vlans block,<br/>generate + try"] --> S6["6. degraded (configuring):<br/>no IPv4"]
    end
    subgraph P3["5.3 Isolate the fault"]
        direction TB
        S7["7. Tagged frames arrive ✅"] --> S8["8. Discover for 64 s,<br/>no Offer ❌"]
        S8 --> S9["9. Server = central DNS server;<br/>reservation suspected"]
        S9 --> S10["10. Static IP: ping works ✅"]
    end
    subgraph P4["5.4 Resolve"]
        direction TB
        S12["11–12. Reboot:<br/>DHCP works ✅"] --> S13["13. Verified: direct path,<br/>one default route"]
    end
    P1 --> P2 --> P3 --> P4
```

| # | Step | Outcome | Method |
|---|---|---|---|
| 1 | Check whether both subnets share one local network | ❌ They don't: `arping` got no reply | [[connecting-two-subnets_en#2. Test whether two subnets share Layer 2\|IV-E-03 Layer-2 test]] |
| 2 | Choose a strategy | Join network A's VLAN instead of routing | [[connecting-two-subnets_en#3. Options for connecting two subnets\|IV-E-03 Options]] |
| 3 | Find and back up the netplan files | Files in `/etc/netplan/`; backup kept outside that folder | [[netplan-vlan-interface_en#1. Find and back up the configuration\|IV-E-04 Netplan §1]] |
| 4 | Add a `vlans:` block for VLAN 3032 | Connection `vlan3032` created | [[netplan-vlan-interface_en#3. The vlans block\|IV-E-04 Netplan §3]] |
| 5 | Apply without reboot (`netplan generate` / `try`) | Settings accepted | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV-E-04 Netplan §8]] |
| 6 | Read the connection's state | `degraded (configuring)`: no IP | [[vlan-interface-dhcp-troubleshooting_en#2. Read the interface state\|IV-E-05 Troubleshooting §2]] |
| 7 | Does VLAN 3032 reach the port? (`tcpdump -e … vlan 3032`) | ✅ Yes: ARP from another machine seen | [[vlan-interface-dhcp-troubleshooting_en#3. Check that tagged frames arrive\|IV-E-05 Troubleshooting §3]] |
| 8 | Watch the DHCP conversation | ❌ DISCOVER for 64 s, no OFFER | [[vlan-interface-dhcp-troubleshooting_en#4. Watch the DHCP exchange\|IV-E-05 Troubleshooting §4]] |
| 9 | Find out who the DHCP server is | The central DNS server (`SERVER_ADDRESS` in another machine's lease) | [[vlan-interface-dhcp-troubleshooting_en#5. Find the DHCP server\|IV-E-05 Troubleshooting §5]] |
| 10 | Fixed-IP test (**option B**) | ✅ `ping` to server 1 works: the solution is proven | [[vlan-interface-dhcp-troubleshooting_en#7. Static IP isolation test\|IV-E-05 Troubleshooting §7]] |
| 11 | Question the "reservation needed" theory | Tests prepared; not needed in the end | [[vlan-interface-dhcp-troubleshooting_en#8. Probe the DHCP server from the client\|IV-E-05 Troubleshooting §8]] |
| 12 | Reboot | ✅ DHCP works, no reservation needed | [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time\|IV-E-05 Troubleshooting §9.3]] |
| 13 | Final checks and tidy-up | One default route, direct path through `vlan3032` | [[netplan-vlan-interface_en#9. Verify the result\|IV-E-04 Netplan §9]] |

## 5. Findings step by step

### 5.1 Diagnosis, steps 1 and 2

- **Step 1.** The ARP test from node01 to server 1 got no reply → different VLANs. "Same physical switch" didn't mean "same local network", so the simple fixes on the machines alone were ruled out.
- **Step 2.** A route through the gateway already existed, and that was exactly what the firewall/ACL blocked. A firewall rule would have needed the network team, and we could only change node01. So node01 joined network A's VLAN. The full list of options, and the comparison of the last two, are in [[connecting-two-subnets_en#3. Options for connecting two subnets|IV-E-03 Connecting Two Subnets, sections 3 and 4]].

### 5.2 Configuration, steps 3 to 6

- **Step 3.** The netplan files were in `/etc/netplan/`; the backup went to `/root/`, outside that folder.
- **Step 4.** The `vlans:` block for `vlan3032` was copied from a machine already in VLAN 3032: DHCP with `dhcp-identifier: mac`, `use-routes: false`, `use-dns: false`, `optional: true`. The block and every key are explained in [[netplan-vlan-interface_en#3. The vlans block|IV-E-04 Netplan, section 3]].
- **Step 5.** `netplan generate` and `netplan try` accepted the settings.
- **Step 6.** `networkctl status vlan3032` showed `degraded (configuring)`: the connection existed, but had no IPv4 address and was waiting for a DHCP answer.

### 5.3 Isolating the fault, steps 7 to 10

- **Step 7.** `tcpdump` on the real network card (the parent) showed an ARP request coming in from another machine, `10.107.32.82` (not node01's IP). ✅ VLAN 3032 reaches node01. The switch and the links between switches are fine. The problem is DHCP. The capture and how to read it are in [[vlan-interface-dhcp-troubleshooting_en#3. Check that tagged frames arrive|IV-E-05 Troubleshooting, section 3]].
  ⚠️ Worked out from this: node01's switch port carries network C **without tags** (access or native VLAN) and VLAN 3032 **with tags**, on the same cable. Otherwise both connections couldn't work at the same time.
- **Step 8.** node01 sent DHCP Discovers for 64 s (`secs 64`). Only a Discover was ever seen, never an Offer, and since tcpdump sees packets before the machine's own firewall, the Offer really never arrived. The decoded capture is in [[vlan-interface-dhcp-troubleshooting_en#4.2 Decode a Discover|IV-E-05 Troubleshooting, section 4.2]].
- **Step 9.** In another machine's lease, `SERVER_ADDRESS` was the **central DNS server**. What this told us:
  - ⚠️ A DHCP scope for `10.107.32.x` exists, because the other machine gets leases from it.
  - ⚠️ There's some path from VLAN 3032 to that server: the server is either inside the VLAN, or reached through a DHCP relay on gateway A.

  **The guess at that point:** the server only answers **reserved** MACs (common in storage networks), and node01's MAC isn't registered. We couldn't check this: no access to the DHCP server or its log. **It later turned out to be wrong** (step 12). What we would have checked on the server is in [[vlan-interface-dhcp-troubleshooting_en#6. Check the DHCP server|IV-E-05 Troubleshooting, section 6]].
- **Step 10.** With a temporary fixed address on `vlan3032`: ✅ **The ping works.** This one test proves the whole solution:
  - VLAN 3032 carries traffic both ways between node01 and server 1.
  - The direct path through the switches goes around the router and its firewall.
  - The only problem left is how node01 gets its address: DHCP or fixed, compared in [[netplan-vlan-interface_en#10. Addressing, DHCP or static|IV-E-04 Netplan, section 10]].

### 5.4 Resolution, steps 11 to 13

- **Step 11.** I doubted the reservation theory, and rightly so. Three tests were prepared to check it from node01 alone ([[vlan-interface-dhcp-troubleshooting_en#8. Probe the DHCP server from the client|IV-E-05 Troubleshooting, section 8]]). They also brought out a subtle point: the other machine keeping its lease does **not** prove that new machines get answers ([[dhcp-exchange-relay-and-scopes_en#3. Renewals do not prove that new clients are served|IV-D-02 DHCP, section 3]]). The reboot solved the problem before these tests were needed. They're still the right next step if this ever happens again ([[vlan-interface-dhcp-troubleshooting_en#9. Before you reboot|IV-E-05 Troubleshooting, section 9]]).
- **Step 12.** I asked whether the VLAN's DHCP setting needed a reboot. In principle, no: `netplan apply` creates the VLAN and starts asking DHCP while the machine runs. But leftovers from all the testing *can* get in the way, and a reboot starts everything fresh from the YAML. The clean restart without a reboot is in [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time|IV-E-05 Troubleshooting, section 9.3]].
  **Result:** ✅ **After the reboot, `vlan3032` got a `10.107.32.x` address by DHCP.** No reservation was needed, so my doubt was right. Why the reboot helped is discussed in [[#6. Why DHCP stayed silent until the reboot|IV-E-06 section 6]].
- **Step 13.** The final checks passed ([[netplan-vlan-interface_en#9. Verify the result|IV-E-04 Netplan, section 9]]): a `10.107.32.x` address from a DHCP lease, still exactly one `default via` line, and `ip route get SERVER1_IP` (`SERVER1_IP` = server 1's address in network A) showing `dev vlan3032` with no `via`. What's left to do is in [[#7. Loose ends|IV-E-06 section 7]].

## 6. Why DHCP stayed silent until the reboot

### 6.1 What we know for certain

| Fact | Evidence |
|---|---|
| Before the reboot, `vlan3032` existed and was switched on | `networkctl status`: `degraded (configuring)` ✅ |
| node01 sent DHCP Discovers into VLAN 3032 for at least 64 s | `tcpdump -i vlan3032`: `Discover`, `secs 64` ✅ |
| No Offer ever **arrived** at `vlan3032` | tcpdump (which sees packets before the machine's own firewall) showed none ✅ |
| VLAN 3032 works both ways | Incoming ARP from `10.107.32.82` ✅, and ping with a fixed IP ✅ |
| After the reboot, with the DHCP settings, DHCP works | Address on `vlan3032` ✅. Confirm with the lease file |
| No reservation was needed | DHCP works without one ✅ (assuming nobody added one in the meantime) |

### 6.2 Open questions and hypotheses

There's **no proof** of why no Offer arrived before the reboot. A reboot that fixes something doesn't tell you *why*. Here are the possible explanations, with what speaks for and against each:

| Hypothesis | For | Against |
|---|---|---|
| **Leftovers on node01**: the VLAN created while running, networkd's DHCP state, a `dhclient` run by hand, addresses added by hand | A reboot clears all of it. Changes to a virtual connection that *already exists* aren't always fully reapplied while running | The machine *was* sending correct Discovers, and no Offer arrived on the wire. Leftovers on node01 can't stop an Offer from arriving |
| **Switch-port state reset when the link dropped**: a reboot takes the network link down and up, which resets the switch's memory for that port (for example DHCP snooping records, port security) | It would explain why only a reboot helped | Can't be seen without switch access |
| **Something on the server or relay changed over time** (clash detection, an old record for this client ID, an admin change, …) | Time passed between the failed test and the reboot | Can't be seen without server access |
| **Missing reservation** | Typical for storage networks | ❌ Disproved: works without one |

### 6.3 A correction to the conversation

> During the discussion, the AI assistant suggested the **temporary fixed test IP** as the leftover that caused trouble. But the fixed IP was added **after** the DHCP failure was seen (step 10 came after step 8). It can't explain the original silence; at most it could have disturbed later retries. The honest answer is **"cause unknown; most likely something cleared by the link going down during the reboot, or by time, outside node01's own network settings"**.

To find the real cause next time, follow [[vlan-interface-dhcp-troubleshooting_en#9. Before you reboot|IV-E-05 Before you reboot]]: capture the evidence first, then reset one layer at a time, and ask the DHCP admin for log lines about `7c:c2:55:42:72:98` at the time of the failure.

## 7. Loose ends

- **Use the right destination address.** node01 must talk to server 1's **network-A IP**. Any other IP of server 1 only fits the default route, so traffic goes through the gateway and the firewall again ([[multi-homed-route-selection_en#7. Address the peer inside the shared subnet|IV-C-06 Multi-Homed Routing §7]]). Update hostnames, `/etc/hosts` and program settings (Slurm, Ceph clients, …) to match.
- **The address is lent by DHCP.** It usually stays the same, but that isn't guaranteed. If other systems depend on it, refer to node01 by name, or get a reservation later.
- **Switch firewalls back on** if any were turned off on server 1 or node01 during testing.
- **Remove leftovers from testing**, such as a fixed-IP block in a second netplan file.
- **Check with whoever owns network A that node01 belongs there**: joining the VLAN goes around the firewall ([[connecting-two-subnets_en#4. Route through the gateway or join the VLAN|IV-E-03 security consideration]]).

## 8. Who configures what, and how we knew

| # | Where | What must exist | Status | How we knew |
|---|---|---|---|---|
| 1 | Switches | VLAN 3032 set up; node01's port carries it (tagged); the links between switches allow it | ✅ | Incoming tagged ARP + working ping. To check directly: `show vlan brief`, `show interfaces trunk` (Cisco), `display vlan`, `display port vlan` (Huawei/H3C) |
| 2 | Router / gateway | A VLAN 3032 connection with the gateway IP; a DHCP relay if the server is elsewhere | ⚠️ Worked out | The other machine gets leases from a central server. To check directly: `arping -I vlan3032 ROUTER_IP` (`ROUTER_IP` = the router address from the lease), or `show ip interface brief` and `ip helper-address` on the router |
| 3 | DHCP server | A scope for `10.107.32.x`, with a range and/or reservations | ✅ Exists and serves node01 (after the reboot) | The other machine's lease; node01's lease now |
| 4 | Router firewall/ACL | Rules between VLANs | Not needed | node01 ↔ server 1 stays inside VLAN 3032 |
| 5 | The machine | `vlan3032` in netplan | ✅ | `networkctl status`, `ip route get` |
| 6 | DNS / IP list (good habit) | Write down node01's network-A IP and name | ❓ Recommended | — |

For a **brand-new** VLAN, the network admins have to do rows 1–3 *before* `dhcp4: true` on any machine can get an answer (see [[dhcp-exchange-relay-and-scopes_en#1. Who decides the subnet of a VLAN|IV-D-02 who decides the subnet]]). Here they already existed: we only added node01 to a network that was already there.

## 9. Misconceptions corrected along the way

| What we thought | What's actually true | Explained in |
|---|---|---|
| "Two subnets on the same switch can talk" | Not across VLANs. Same switch ≠ same local network | [[connecting-two-subnets_en#1. Why check Layer 2 first\|IV-E-03 Connecting Subnets §1]] |
| "A VLAN is a wrapper around the IP" | The tag is on the **Ethernet frame** (802.1Q). The IP packet travels inside. They're only linked by habit: one subnet per VLAN | [[vlan-tagging-and-switch-ports_en#1. The tag is in the Ethernet frame\|IV-E-02 VLAN Tagging §1]] |
| "Same VLAN = same tag on both sides" | Same VLAN **membership**. Access ports have no tags; switches add and remove them | [[vlan-tagging-and-switch-ports_en#4. Each port carries the VLAN its own way\|IV-E-02 VLAN Tagging §4]] |
| "The switch recognizes VLANs by itself" | The admin sets up which port is in which VLAN. The switch only works out MACs | [[vlan-tagging-and-switch-ports_en#5. Port membership is configured, not discovered\|IV-E-02 VLAN Tagging §5]] |
| "A VLAN connection needs `nameservers`" | Optional. DNS applies to the whole system | [[netplan-vlan-interface_en#5. DNS settings are optional\|IV-E-04 Netplan §5]] |
| "I must run `ip link set vlan3032 up`" | Netplan switches it on. `ip link` changes are temporary anyway | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV-E-04 Netplan §8]] |
| "Saving the YAML applies it" | Only `netplan apply` / `try`, or a reboot, applies it | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV-E-04 Netplan §8]] |
| "`10.107.32.82` is my new IP" | It was another machine's ARP request, seen because it was a broadcast | [[vlan-interface-dhcp-troubleshooting_en#3. Check that tagged frames arrive\|IV-E-05 Troubleshooting §3]] |
| "The VLAN, or DHCP, decides the subnet" | The admin decides; the router and the DHCP scope put it into practice | [[dhcp-exchange-relay-and-scopes_en#1. Who decides the subnet of a VLAN\|IV-D-02 DHCP §1]] |
| "My settings must name the DHCP server and range" | The computer broadcasts; the VLAN it asks in picks the server and scope | [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool\|IV-D-02 DHCP §4]] |
| "A reservation is needed" (the AI assistant's guess) | ❌ Disproved: DHCP worked after the reboot without one | [[#5.4 Resolution, steps 11 to 13\|IV-E-06 §5.4]] |
| "A reboot is never needed" (the AI assistant's first claim) | True in principle, but leftovers can need a clean restart, and the real cause is still unknown | [[#6. Why DHCP stayed silent until the reboot\|IV-E-06 §6]] |
| "The fixed test IP caused the DHCP failure" (the AI assistant's later claim) | Impossible: it was added *after* the failure | [[#6.3 A correction to the conversation\|IV-E-06 §6.3]] |

## 10. Relation to the Ceph and Kubernetes work

This connects to the 7–8 December note `Ceph_Kubernetes_Network_Discussion_2026-12-07_08.md` (outside this folder):

| That note says | Here |
|---|---|
| Kubernetes machines don't *have* to share a VLAN or subnet with the Ceph public network; access through a router works *if the firewall allows it* | The route through the router was blocked by a firewall/ACL, so joining the VLAN was the practical fix ([[connecting-two-subnets_en#4. Route through the gateway or join the VLAN\|IV-E-03 comparison]]) |
| The Ceph public network doesn't have to be the default route | `use-routes: false` keeps network C's default route and reaches network A through its connected route only ([[multi-homed-route-selection_en#5. Keep exactly one default route\|IV-C-06 one default route]]) |
| Use `ip route get` to see which way the machine will send | `ip route get SERVER1_IP` → `dev vlan3032`, no `via` |

**Next steps, if `10.107.32.x` is the Ceph public network:**

1. Check that the addresses Ceph tells clients to use are in it: `ceph mon dump`, `ceph fs dump`, `ceph osd dump`.
2. From node01: `ip route get MON_IP` (`MON_IP` = a monitor address from `ceph mon dump`) must show `dev vlan3032` with no `via`.
3. Run the targeted TCP tests from that note's §6 over the VLAN: `nc -vz -w 3 MON_IP 3300`, then the MDS and OSD addresses Ceph hands out. Agree them with the security team first, as that note says, so they aren't mistaken for an attack (a port scan).
4. **The other four machines:** each needs VLAN 3032 on its switch port (check with `tcpdump -e … vlan 3032` first) plus the same netplan block.
5. **Pods:** Ceph CSI mounts storage on behalf of the machine, so the machine's `vlan3032` address is the sender. Programs running *inside* Pods depend on the Kubernetes network plug-in's routing and NAT (that note's §3.4).

## 11. Key lessons

| # | Lesson | Detail |
|---|---|---|
| 1 | **Same switch ≠ same local network.** Check with `arping` or `tcpdump -e` before choosing a fix | [[connecting-two-subnets_en#2. Test whether two subnets share Layer 2\|IV-E-03 Connecting Subnets §2]] |
| 2 | **Talking directly needs the same VLAN *and* the same subnet.** Otherwise a router, and its firewall, sits in between | [[vlan-tagging-and-switch-ports_en#3. Direct traffic needs the same VLAN and the same subnet\|IV-E-02 VLAN Tagging §3]] |
| 3 | **The VLAN tag lives in the Ethernet frame**, not in IP. Switches read tags and MACs; computers and routers read IP addresses | [[vlan-tagging-and-switch-ports_en#1. The tag is in the Ethernet frame\|IV-E-02 VLAN Tagging §1]] |
| 4 | **A VLAN connection is a virtual network card:** parent (`link`) + `id`, same MAC as the parent, packet size (MTU) no bigger than the parent's | [[netplan-vlan-interface_en#7. Properties of a VLAN interface\|IV-E-04 Netplan §7]] |
| 5 | **For an extra network, take the address but not the gateway** (`use-routes: false`). Keep exactly one default route | [[multi-homed-route-selection_en#5. Keep exactly one default route\|IV-C-06 Route Selection §5]] |
| 6 | **Linux picks the connection by the most specific route.** `ip route get` shows the choice. Use the other machine's address *in the shared subnet* | [[multi-homed-route-selection_en#2. Longest prefix match\|IV-C-06 Route Selection §2]] |
| 7 | **Saving YAML does nothing by itself.** Run `generate` → `try` → check, straight away | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV-E-04 Netplan §8]] |
| 8 | **DHCP clients never name a server or a range.** The VLAN their broadcast goes into decides both | [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool\|IV-D-02 DHCP §4]] |
| 9 | **Work from the bottom up:** link → tagged frames arriving → DHCP conversation → fixed-IP test → program | [[vlan-interface-dhcp-troubleshooting_en#1. Troubleshooting flow\|IV-E-05 Troubleshooting §1]] |
| 10 | **A fixed test IP tells "path broken" apart from "DHCP broken"** in one step | [[vlan-interface-dhcp-troubleshooting_en#7. Static IP isolation test\|IV-E-05 Troubleshooting §7]] |
| 11 | **tcpdump sees incoming packets before the machine's firewall does.** "Not in tcpdump" means "never arrived" | [[vlan-interface-dhcp-troubleshooting_en#4.3 tcpdump sees packets before the host firewall\|IV-E-05 Troubleshooting §4.3]] |
| 12 | **Keep what you proved apart from what you guessed.** Mark which is which. A fix (like a reboot) doesn't explain the cause | [[#6. Why DHCP stayed silent until the reboot\|IV-E-06 §6]] |
| 13 | **Before rebooting, save the evidence and reset gently, one layer at a time.** Otherwise the evidence disappears along with the problem | [[vlan-interface-dhcp-troubleshooting_en#9. Before you reboot\|IV-E-05 Troubleshooting §9]] |
| 14 | **Write down fixed IPs and keep them outside the DHCP range**, and watch out for DHCP snooping / IP Source Guard | [[netplan-vlan-interface_en#10.2 The static block\|IV-E-04 Netplan §10.2]] |

## 12. Where each topic is explained

The case relies on six topic notes and a cheat sheet. The map shows which note leads to which; start from the one that matches your question. General background that applies to any network (VLANs and routing between them, routing tables, computer settings and DHCP, and troubleshooting) is in the [[network-overview_en|IV-A-01 Networking notes]].

```mermaid
flowchart LR
    CASE["Case report<br/>(this note)"] --> CONN["Connecting<br/>two subnets"]
    CASE --> NET["Netplan<br/>VLAN interface"]
    CASE --> TS["Troubleshooting<br/>no DHCP address"]
    CONN --> VLAN["VLAN tagging<br/>and switch ports"]
    NET --> ROUTE["Route selection<br/>on a multi-homed host"]
    TS --> DHCP["DHCP exchange,<br/>relay and scopes"]
    TS --> CHEAT["Cheat sheet"]
```

| Note | What it covers |
|---|---|
| [[connecting-two-subnets_en\|IV-E-03 Connecting Two Subnets]] | Testing whether two machines share a local network, every option, routing versus joining the VLAN |
| [[netplan-vlan-interface_en\|IV-E-04 Netplan VLAN Interface]] | The `vlans:` block key by key, applying without a reboot, checking, DHCP versus fixed |
| [[vlan-interface-dhcp-troubleshooting_en\|IV-E-05 Troubleshooting a VLAN Interface]] | Bottom-up method: tagged frames, decoding a Discover, server checks, fixed-IP test, evidence before rebooting |
| [[vlan-tagging-and-switch-ports_en\|IV-E-02 VLAN Tagging and Switch Ports]] | The 802.1Q tag, how switches keep VLANs apart, access and trunk ports, how switches learn MACs |
| [[multi-homed-route-selection_en\|IV-C-06 Route Selection on a Multi-Homed Host]] | Connected routes, longest prefix match, `ip route get`, one default route, `rp_filter` |
| [[dhcp-exchange-relay-and-scopes_en\|IV-D-02 DHCP: Exchange, Relay and Scope Selection]] | The DORA conversation, renewals, relays and `giaddr`, scopes and reservations, the lease file |
| [[vlan-networking-cheat-sheet_en\|IV-E-07 VLAN and DHCP Cheat Sheet]] | Every command and term on one page, each linked to its explanation |
