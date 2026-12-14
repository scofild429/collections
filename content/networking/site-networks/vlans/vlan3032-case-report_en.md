---
title: "IV.F.02 Case Report: Reaching Network A over VLAN 3032"
permalink: vlan/vlan3032_case_report_en
---

[[vlan3032-case-report_zh|IV.F.02 中文版]] · [[networking/site-networks/vlans/index|IV.F.00 VLANs]]

On 7–8 December 2026, `node01` could not reach server 1 in network A, because a firewall/ACL on the router blocked the routed path. We solved it by giving node01 its own interface inside network A's VLAN 3032. This note tells the story: what we saw at each step, what we concluded, what is still unexplained, and what we learned. The how-to detail lives in the topic notes it links to: [[connecting-two-subnets_en|IV.F.04 Connecting Two Subnets]], [[netplan-vlan-interface_en|IV.F.05 Netplan VLAN Interface]] and [[vlan-interface-dhcp-troubleshooting_en|IV.F.06 Troubleshooting a VLAN Interface]], with the concepts in [[vlan-tagging-and-switch-ports_en|IV.F.03 VLAN Tagging]], [[multi-homed-route-selection_en|IV.B.04 Route Selection]] and [[dhcp-exchange-relay-and-scopes_en|IV.E.02 DHCP]].

## 1. Case facts

| Item | Detail |
|---|---|
| When | 7–8 December 2026 |
| Host | `node01` (called "server 2" in the conversation). Ubuntu, netplan with systemd-networkd, NIC `enp1s0f0np0`, MAC `7c:c2:55:42:72:98` |
| Target | server 1, at its address in network A (`10.107.32.x`, VLAN 3032) |
| Related note | `Ceph_Kubernetes_Network_Discussion_2026-12-07_08.md` (Ceph network roles, routing, port tests; not in this folder) |
| Status | ✅ Solved. node01 reaches server 1 directly over VLAN 3032 and gets its address by DHCP. Why DHCP stayed silent until the reboot is **not proven** (see [[#6. Why DHCP stayed silent until the reboot\|IV.F.02 section 6]]) |

> **Legend.** ✅ = confirmed by a test on our systems. ⚠️ = inferred, not seen directly. Addresses such as `192.168.x.x`, `10.107.30.x` and `10.107.32.1` are **examples** used for explanation, not measured values. The same marks are used in the notes in this case study.

## 2. Problem and constraints

node01 must communicate with **server 1**.

- node01 has one uplink, `enp1s0f0np0`, with an address in **network C**.
- Server 1 has an address in **network A** (`10.107.32.x`). Network A is carried on **VLAN 3032**. ⚠️ It appears to be the Ceph/storage network: another node's VLAN 3032 configuration used the DNS search domain `ceph.example.com`.
- Network C and network A are **different VLANs and different IP subnets**. The only path between them goes through a **router/gateway**, and a **firewall/ACL on that router blocks traffic from C to A**.
- An `arping` from node01 to server 1 got no reply. The two hosts are **not in the same Layer-2 network**, even though they are connected to the same switch infrastructure.

**Constraints**

- We can change only node01. We have no admin access to the switches, the router/firewall or the DHCP server.
- node01 runs Ubuntu. Its network is configured with **netplan**, and **systemd-networkd** does the actual work underneath.

**Goal:** a working, persistent path from node01 to server 1, without breaking node01's existing network: exactly one default route, and SSH stays up.

## 3. Result at a glance

| | Before | After |
|---|---|---|
| node01's interfaces | `enp1s0f0np0` (network C) | `enp1s0f0np0` (network C, untagged) **+ `vlan3032`** (network A, tagged 3032) |
| node01's address in network A | none | `10.107.32.y`, from DHCP ✅ |
| Path to server 1's network-A IP | via the gateway, **blocked** by the firewall/ACL | directly through the switches inside VLAN 3032, no router ✅ |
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

**In one sentence:** instead of asking the router to let network C into network A, we gave node01 its own interface *inside* network A's VLAN. node01 and server 1 became Layer-2 neighbours, so their traffic never reaches the router or its firewall.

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
| 1 | Check whether both subnets share one Layer-2 segment | ❌ They don't: `arping` got no reply | [[connecting-two-subnets_en#2. Test whether two subnets share Layer 2\|IV.F.04 Layer-2 test]] |
| 2 | Choose a strategy | Join network A's VLAN instead of routing | [[connecting-two-subnets_en#3. Options for connecting two subnets\|IV.F.04 Options]] |
| 3 | Find and back up the netplan files | Files in `/etc/netplan/`; backup outside that folder | [[netplan-vlan-interface_en#1. Find and back up the configuration\|IV.F.05 Netplan §1]] |
| 4 | Add a `vlans:` block for VLAN 3032 | Interface `vlan3032` created | [[netplan-vlan-interface_en#3. The vlans block\|IV.F.05 Netplan §3]] |
| 5 | Apply without reboot (`netplan generate` / `try`) | Config accepted | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV.F.05 Netplan §8]] |
| 6 | Read the interface state | `degraded (configuring)`: no IP | [[vlan-interface-dhcp-troubleshooting_en#2. Read the interface state\|IV.F.06 Troubleshooting §2]] |
| 7 | Does VLAN 3032 reach the port? (`tcpdump -e … vlan 3032`) | ✅ Yes: ARP from another host seen | [[vlan-interface-dhcp-troubleshooting_en#3. Check that tagged frames arrive\|IV.F.06 Troubleshooting §3]] |
| 8 | Watch the DHCP exchange | ❌ DISCOVER for 64 s, no OFFER | [[vlan-interface-dhcp-troubleshooting_en#4. Watch the DHCP exchange\|IV.F.06 Troubleshooting §4]] |
| 9 | Find out who the DHCP server is | Central DNS server (`SERVER_ADDRESS` in another node's lease) | [[vlan-interface-dhcp-troubleshooting_en#5. Find the DHCP server\|IV.F.06 Troubleshooting §5]] |
| 10 | Static IP test (**way B**) | ✅ `ping` to server 1 works: the solution is proven | [[vlan-interface-dhcp-troubleshooting_en#7. Static IP isolation test\|IV.F.06 Troubleshooting §7]] |
| 11 | Challenge the "reservation needed" theory | Tests prepared; not needed in the end | [[vlan-interface-dhcp-troubleshooting_en#8. Probe the DHCP server from the client\|IV.F.06 Troubleshooting §8]] |
| 12 | Reboot | ✅ DHCP works, no reservation needed | [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time\|IV.F.06 Troubleshooting §9.3]] |
| 13 | Final verification and clean-up | One default route, direct path via `vlan3032` | [[netplan-vlan-interface_en#9. Verify the result\|IV.F.05 Netplan §9]] |

## 5. Findings step by step

### 5.1 Diagnosis, steps 1 and 2

- **Step 1.** The ARP test from node01 to server 1 got no reply → different VLANs. "Same physical switch" did not mean "same Layer-2 network", so the cheap host-only fixes were ruled out.
- **Step 2.** The routed path already existed, through the gateway, and it was exactly what the firewall/ACL blocked. A firewall rule would have needed the network team, and we could change only node01. So node01 joined network A's VLAN. The full list of options and the comparison of the last two are in [[connecting-two-subnets_en#3. Options for connecting two subnets|IV.F.04 Connecting Two Subnets, sections 3 and 4]].

### 5.2 Configuration, steps 3 to 6

- **Step 3.** The netplan files were in `/etc/netplan/`; the backup went to `/root/`, outside that folder.
- **Step 4.** The `vlans:` block for `vlan3032` was copied from a node already in VLAN 3032: DHCP with `dhcp-identifier: mac`, `use-routes: false`, `use-dns: false`, `optional: true`. The block and every key are explained in [[netplan-vlan-interface_en#3. The vlans block|IV.F.05 Netplan, section 3]].
- **Step 5.** `netplan generate` and `netplan try` accepted the config.
- **Step 6.** `networkctl status vlan3032` showed `degraded (configuring)`: the interface existed, but had no IPv4 and was waiting for a DHCP answer.

### 5.3 Isolating the fault, steps 7 to 10

- **Step 7.** `tcpdump` on the parent showed an incoming ARP request from another host, `10.107.32.82` (not node01's IP). ✅ VLAN 3032 reaches node01. The switch and trunks are fine. The problem is DHCP. The capture and how to read it are in [[vlan-interface-dhcp-troubleshooting_en#3. Check that tagged frames arrive|IV.F.06 Troubleshooting, section 3]].
  ⚠️ Inferred from this: node01's switch port carries network C **untagged** (access or native VLAN) and VLAN 3032 **tagged**, on the same cable. Otherwise both interfaces could not work at the same time.
- **Step 8.** node01 sent DHCP Discovers for 64 s (`secs 64`). Only a Discover was ever seen, never an Offer, and since tcpdump sees packets before the host firewall, the Offer never arrived. The decoded capture is in [[vlan-interface-dhcp-troubleshooting_en#4.2 Decode a Discover|IV.F.06 Troubleshooting, section 4.2]].
- **Step 9.** In another node's lease, `SERVER_ADDRESS` was the **central DNS server**. What this told us:
  - ⚠️ A DHCP scope for `10.107.32.x` exists, because the other node gets leases from it.
  - ⚠️ Some path from VLAN 3032 to that server exists: the server is either inside the VLAN, or reached through a DHCP relay on gateway A.

  **The hypothesis at that point:** the server answers only **reserved** MACs (common in storage networks), and node01's MAC isn't registered. This could not be checked: no access to the DHCP server or its log. **It later turned out to be wrong** (step 12). What we would have checked on the server is in [[vlan-interface-dhcp-troubleshooting_en#6. Check the DHCP server|IV.F.06 Troubleshooting, section 6]].
- **Step 10.** With a temporary static address on `vlan3032`: ✅ **The ping works.** This one test proves the whole solution:
  - VLAN 3032 carries traffic in both directions between node01 and server 1.
  - The direct Layer-2 path bypasses the router and its firewall.
  - The only remaining problem is how node01 gets its address: DHCP or static, compared in [[netplan-vlan-interface_en#10. Addressing, DHCP or static|IV.F.05 Netplan, section 10]].

### 5.4 Resolution, steps 11 to 13

- **Step 11.** You doubted the reservation theory, and rightly so. Three tests were prepared to check it from node01 alone ([[vlan-interface-dhcp-troubleshooting_en#8. Probe the DHCP server from the client|IV.F.06 Troubleshooting, section 8]]). They also showed a subtle point: the other node keeping its lease does **not** prove that new clients are answered ([[dhcp-exchange-relay-and-scopes_en#3. Renewals do not prove that new clients are served|IV.E.02 DHCP, section 3]]). The reboot solved the problem before these tests were needed. They remain the right next step if this ever happens again ([[vlan-interface-dhcp-troubleshooting_en#9. Before you reboot|IV.F.06 Troubleshooting, section 9]]).
- **Step 12.** You asked whether the VLAN's DHCP setting needed a reboot. In principle, no: `netplan apply` creates the VLAN and starts its DHCP client at runtime. But state left over from all the testing *can* get in the way, and a reboot starts everything fresh from the YAML. The clean restart without a reboot is in [[vlan-interface-dhcp-troubleshooting_en#9.3 Reset gently, one layer at a time|IV.F.06 Troubleshooting, section 9.3]].
  **Result:** ✅ **After the reboot, `vlan3032` got a `10.107.32.x` address by DHCP.** No reservation was needed, so your assumption was right. Why the reboot helped is discussed in [[#6. Why DHCP stayed silent until the reboot|IV.F.02 section 6]].
- **Step 13.** The final checks passed ([[netplan-vlan-interface_en#9. Verify the result|IV.F.05 Netplan, section 9]]): a `10.107.32.x` address from a DHCP lease, still exactly one `default via` line, and `ip route get SERVER1_IP` (`SERVER1_IP` = server 1's address in network A) showing `dev vlan3032` with no `via`. What is left to do is in [[#7. Loose ends|IV.F.02 section 7]].

## 6. Why DHCP stayed silent until the reboot

### 6.1 What we know for certain

| Fact | Evidence |
|---|---|
| Before the reboot, `vlan3032` existed and was up | `networkctl status`: `degraded (configuring)` ✅ |
| node01 sent DHCP Discovers into VLAN 3032 for ≥ 64 s | `tcpdump -i vlan3032`: `Discover`, `secs 64` ✅ |
| No Offer ever **arrived** at `vlan3032` | tcpdump (which sees packets before the host firewall) showed none ✅ |
| VLAN 3032 works in both directions | Incoming ARP from `10.107.32.82` ✅, and ping with a static IP ✅ |
| After the reboot, with the DHCP config, DHCP works | Address on `vlan3032` ✅. Confirm with the lease file |
| No reservation was needed | DHCP works without one ✅ (assuming nobody added one in the meantime) |

### 6.2 Open questions and hypotheses

There is **no proof** of why no Offer arrived before the reboot. A reboot that fixes something doesn't tell you *why*. Hypotheses, with what speaks for and against each:

| Hypothesis | For | Against |
|---|---|---|
| **Stale host state**: VLAN created at runtime, networkd's DHCP client state, a hand-run `dhclient`, manual addresses | A reboot clears all of it. Changes to an *existing* virtual interface aren't always fully reapplied at runtime | The client *was* sending correct Discovers, and no Offer arrived on the wire. Host-side state can't stop an Offer from arriving |
| **Switch-port state reset by the link flap**: a reboot takes the NIC link down and up, which resets per-port switch state (e.g. DHCP snooping bindings, port security) | It would explain why only a reboot helped | Not observable without switch access |
| **Server or relay state changed over time** (conflict detection, a stale binding for this client ID, an admin change, …) | Time passed between the failed test and the reboot | Not observable without server access |
| **Missing reservation** | Typical for storage networks | ❌ Disproved: works without one |

### 6.3 A correction to the conversation

> The conversation suggested the **temporary static test IP** as leftover state. But the static IP was added **after** the DHCP failure was observed (step 10 came after step 8). It can't explain the original silence; it could at most disturb later retries. The honest status is **"cause unknown; most likely something cleared by the reboot's link reset or by time, outside node01's IP stack"**.

To find the real cause next time, follow [[vlan-interface-dhcp-troubleshooting_en#9. Before you reboot|IV.F.06 Before you reboot]]: capture the evidence first, then reset one layer at a time, and ask the DHCP admin for log lines about `7c:c2:55:42:72:98` at the time of the failure.

## 7. Loose ends

- **Use the right destination address.** node01 must talk to server 1's **network-A IP**. Any other IP of server 1 matches only the default route and goes through the gateway and the firewall again ([[multi-homed-route-selection_en#7. Address the peer inside the shared subnet|IV.B.04 why]]). Update hostnames, `/etc/hosts` and app configs (Slurm, Ceph clients, …) accordingly.
- **The address is a dynamic lease.** It usually stays the same, but that isn't guaranteed. If other systems depend on it, refer to node01 by hostname, or get a reservation later.
- **Turn firewalls back on** if any were disabled on server 1 or node01 during testing.
- **Remove test leftovers**, such as a static-IP block in a second netplan file.
- **Confirm that node01 belongs in network A** with whoever owns it: joining the VLAN sidesteps the firewall ([[connecting-two-subnets_en#4. Route through the gateway or join the VLAN|IV.F.04 security consideration]]).

## 8. Who configures what, and how we knew

| # | Where | What must exist | Status | How we knew |
|---|---|---|---|---|
| 1 | Switches | VLAN 3032 defined; node01's port carries it (tagged); trunks in between allow it | ✅ | Incoming tagged ARP + working ping. Direct check: `show vlan brief`, `show interfaces trunk` (Cisco), `display vlan`, `display port vlan` (Huawei/H3C) |
| 2 | Router / gateway | A VLAN 3032 interface with the gateway IP; a DHCP relay if the server is elsewhere | ⚠️ Inferred | The other node gets leases from a central server. Direct check: `arping -I vlan3032 ROUTER_IP` (`ROUTER_IP` = the router address from the lease), or `show ip interface brief` and `ip helper-address` on the router |
| 3 | DHCP server | A scope for `10.107.32.x`, with a pool and/or reservations | ✅ Exists and serves node01 (after the reboot) | Other node's lease; node01's lease now |
| 4 | Router firewall/ACL | Rules between VLANs | Not needed | node01 ↔ server 1 stays inside VLAN 3032 |
| 5 | Host | `vlan3032` in netplan | ✅ | `networkctl status`, `ip route get` |
| 6 | DNS / IPAM (good practice) | Record node01's network-A IP and name | ❓ Recommended | — |

For a **brand-new** VLAN, rows 1–3 must be done by the network admins *before* `dhcp4: true` on any host can get an answer (see [[dhcp-exchange-relay-and-scopes_en#1. Who decides the subnet of a VLAN|IV.E.02 who decides the subnet]]). Here they already existed: we only added node01 to an existing network.

## 9. Misconceptions corrected along the way

| Thought | Correction | Explained in |
|---|---|---|
| "Two subnets on the same switch can talk" | Not across VLANs. Same switch ≠ same Layer 2 | [[connecting-two-subnets_en#1. Why check Layer 2 first\|IV.F.04 Connecting Subnets §1]] |
| "A VLAN is a wrapper around the IP" | The tag is on the **Ethernet frame** (802.1Q). The IP packet rides inside. They're linked only by convention: one subnet per VLAN | [[vlan-tagging-and-switch-ports_en#1. The tag is in the Ethernet frame\|IV.F.03 VLAN Tagging §1]] |
| "Same VLAN = same tag on both sides" | Same VLAN **membership**. Access ports are untagged; switches add and remove tags | [[vlan-tagging-and-switch-ports_en#4. Each port carries the VLAN its own way\|IV.F.03 VLAN Tagging §4]] |
| "The switch recognises VLANs by itself" | The admin configures port membership. The switch learns only MACs | [[vlan-tagging-and-switch-ports_en#5. Port membership is configured, not discovered\|IV.F.03 VLAN Tagging §5]] |
| "A VLAN interface needs `nameservers`" | Optional. DNS is system-wide | [[netplan-vlan-interface_en#5. DNS settings are optional\|IV.F.05 Netplan §5]] |
| "I must run `ip link set vlan3032 up`" | Netplan brings it up. `ip link` changes are temporary anyway | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV.F.05 Netplan §8]] |
| "Saving the YAML applies it" | Only `netplan apply` / `try`, or a boot, applies it | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV.F.05 Netplan §8]] |
| "`10.107.32.82` is my new IP" | It was another host's ARP request seen as a broadcast | [[vlan-interface-dhcp-troubleshooting_en#3. Check that tagged frames arrive\|IV.F.06 Troubleshooting §3]] |
| "The VLAN, or DHCP, decides the subnet" | The admin decides; the router and the DHCP scope implement it | [[dhcp-exchange-relay-and-scopes_en#1. Who decides the subnet of a VLAN\|IV.E.02 DHCP §1]] |
| "My config must name the DHCP server and pool" | The client broadcasts; the VLAN it asks in selects server and scope | [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool\|IV.E.02 DHCP §4]] |
| "A reservation is needed" (assistant's hypothesis) | ❌ Disproved: DHCP worked after the reboot without one | [[#5.4 Resolution, steps 11 to 13\|IV.F.02 §5.4]] |
| "A reboot is never needed" (assistant's first claim) | True in principle, but stale state can need a clean restart, and the real cause is still unknown | [[#6. Why DHCP stayed silent until the reboot\|IV.F.02 §6]] |
| "The static test IP caused the DHCP failure" (assistant's later claim) | Impossible: it was added *after* the failure | [[#6.3 A correction to the conversation\|IV.F.02 §6.3]] |

## 10. Relation to the Ceph and Kubernetes work

This connects to the 7–8 December note `Ceph_Kubernetes_Network_Discussion_2026-12-07_08.md` (outside this folder):

| That note says | Here |
|---|---|
| Kubernetes nodes don't *have* to share a VLAN or subnet with the Ceph public network; routed access works *if the firewall allows it* | The routed path was blocked by a firewall/ACL, so joining the VLAN was the practical fix ([[connecting-two-subnets_en#4. Route through the gateway or join the VLAN\|IV.F.04 comparison]]) |
| The Ceph public network doesn't have to be the default route | `use-routes: false` keeps network C's default route and reaches network A through its connected route only ([[multi-homed-route-selection_en#5. Keep exactly one default route\|IV.B.04 one default route]]) |
| Use `ip route get` to see the local decision | `ip route get SERVER1_IP` → `dev vlan3032`, no `via` |

**Next steps, if `10.107.32.x` is the Ceph public network:**

1. Check that the advertised Ceph addresses are in it: `ceph mon dump`, `ceph fs dump`, `ceph osd dump`.
2. From node01: `ip route get MON_IP` (`MON_IP` = a monitor address from `ceph mon dump`) must show `dev vlan3032` with no `via`.
3. Run the targeted TCP tests from that note's §6 over the VLAN: `nc -vz -w 3 MON_IP 3300`, then the advertised MDS and OSD endpoints. Coordinate them with the security team, as that note says, so they aren't flagged as a port scan.
4. **The other four nodes:** each needs VLAN 3032 on its switch port (check with `tcpdump -e … vlan 3032` first) plus the same netplan block.
5. **Pods:** Ceph CSI mounts in the node context, so the node's `vlan3032` address is the source. Clients running *inside* Pods depend on the CNI's routing and NAT (that note's §3.4).

## 11. Key lessons

| # | Lesson | Detail |
|---|---|---|
| 1 | **Same switch ≠ same Layer 2.** Check with `arping` or `tcpdump -e` before choosing a fix | [[connecting-two-subnets_en#2. Test whether two subnets share Layer 2\|IV.F.04 Connecting Subnets §2]] |
| 2 | **Direct communication needs the same VLAN *and* the same subnet.** Otherwise a router, and its firewall, sits in between | [[vlan-tagging-and-switch-ports_en#3. Direct traffic needs the same VLAN and the same subnet\|IV.F.03 VLAN Tagging §3]] |
| 3 | **The VLAN tag lives in the Ethernet frame**, not in IP. Switches read tags and MACs; hosts and routers read IPs | [[vlan-tagging-and-switch-ports_en#1. The tag is in the Ethernet frame\|IV.F.03 VLAN Tagging §1]] |
| 4 | **A VLAN interface is a virtual NIC:** parent (`link`) + `id`, same MAC as the parent, MTU ≤ the parent's | [[netplan-vlan-interface_en#7. Properties of a VLAN interface\|IV.F.05 Netplan §7]] |
| 5 | **For an extra network, take the address, not the gateway** (`use-routes: false`). Keep exactly one default route | [[multi-homed-route-selection_en#5. Keep exactly one default route\|IV.B.04 Route Selection §5]] |
| 6 | **Linux picks the interface by longest prefix match.** `ip route get` shows the decision. Use the peer's address *in the shared subnet* | [[multi-homed-route-selection_en#2. Longest prefix match\|IV.B.04 Route Selection §2]] |
| 7 | **Saving YAML does nothing.** Run `generate` → `try` → verify, right away | [[netplan-vlan-interface_en#8. Apply without a reboot\|IV.F.05 Netplan §8]] |
| 8 | **DHCP clients never name a server or a pool.** The VLAN their broadcast enters decides both | [[dhcp-exchange-relay-and-scopes_en#4. How a client reaches the right server and pool\|IV.E.02 DHCP §4]] |
| 9 | **Debug bottom-up:** link → tagged frames arriving → DHCP exchange → static-IP test → application | [[vlan-interface-dhcp-troubleshooting_en#1. Troubleshooting flow\|IV.F.06 Troubleshooting §1]] |
| 10 | **A static test IP separates "path broken" from "DHCP broken"** in one step | [[vlan-interface-dhcp-troubleshooting_en#7. Static IP isolation test\|IV.F.06 Troubleshooting §7]] |
| 11 | **tcpdump sees incoming packets before the host firewall.** "Not in tcpdump" means "never arrived" | [[vlan-interface-dhcp-troubleshooting_en#4.3 tcpdump sees packets before the host firewall\|IV.F.06 Troubleshooting §4.3]] |
| 12 | **Separate evidence from inference.** Mark what a test proved and what you guessed. A fix (like a reboot) doesn't explain the cause | [[#6. Why DHCP stayed silent until the reboot\|IV.F.02 §6]] |
| 13 | **Before rebooting, capture state and reset gently, one layer at a time.** Otherwise the evidence disappears with the problem | [[vlan-interface-dhcp-troubleshooting_en#9. Before you reboot\|IV.F.06 Troubleshooting §9]] |
| 14 | **Document static IPs and keep them outside the DHCP pool**, and watch for DHCP snooping / IP Source Guard | [[netplan-vlan-interface_en#10.2 The static block\|IV.F.05 Netplan §10.2]] |

## 12. Where each topic is explained

The case relies on six topic notes and a cheat sheet. The map shows which note leads to which; start from the one that matches your question. The general background for any network, VLANs and inter-VLAN routing, routing tables, host configuration and DHCP, and troubleshooting, is in the [[network-overview_en|IV.B.01 Networking notes]].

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
| [[connecting-two-subnets_en\|IV.F.04 Connecting Two Subnets]] | Testing whether two hosts share Layer 2, every option, routing versus joining the VLAN |
| [[netplan-vlan-interface_en\|IV.F.05 Netplan VLAN Interface]] | The `vlans:` block key by key, applying without a reboot, verifying, DHCP versus static |
| [[vlan-interface-dhcp-troubleshooting_en\|IV.F.06 Troubleshooting a VLAN Interface]] | Bottom-up method: tagged frames, decoding a Discover, server checks, static test, evidence before rebooting |
| [[vlan-tagging-and-switch-ports_en\|IV.F.03 VLAN Tagging and Switch Ports]] | The 802.1Q tag, per-VLAN forwarding, access and trunk ports, MAC learning |
| [[multi-homed-route-selection_en\|IV.B.04 Route Selection on a Multi-Homed Host]] | Connected routes, longest prefix match, `ip route get`, one default route, `rp_filter` |
| [[dhcp-exchange-relay-and-scopes_en\|IV.E.02 DHCP: Exchange, Relay and Scope Selection]] | DORA, renewals, relays and `giaddr`, scopes and reservations, the lease file |
| [[vlan-networking-cheat-sheet_en\|IV.F.07 VLAN and DHCP Cheat Sheet]] | Every command and term on one page, each linked to its explanation |
