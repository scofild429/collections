---
title: "IV-L-06 RoCE Configuration"
permalink: infra/rdma_and_roce/roce_configuration_and_troubleshooting_en
---

[[roce-configuration-and-troubleshooting_zh|IV-L-06 中文版]] · [[networking/rdma/index|IV-L RDMA over Ethernet]] · [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE Overview]]

This page is the hands-on part: a sample setup for one RoCE traffic class that never drops packets (**lossless**), the settings that must match on the servers and the switches, a step-by-step test ladder for a new setup, and where to look when something goes wrong.

The examples use NVIDIA ConnectX network cards with the `mlx5` driver and an FS N9550-64D switch, as on the A3 poster ([IV-L-07 rdma_network_a3.pdf](rdma_network_a3.pdf)), whose tags S1–S8 and checks 1–13 match the tables below. Commands, counter names and values such as CNP DSCP 48 / priority 6, MTU 9000 / 9216 and the GID index are common NVIDIA RoCE defaults; check them for your driver version, network card and switch.

## 1. Reference design

| Item | Value |
|---|---|
| RoCE data | DSCP 26 (ToS 104) → priority 3 → queue 3; ECN marking and PFC on priority 3 only |
| CNPs | DSCP 48 → priority 6 → strict-priority queue |
| Other traffic | Default classes, where packets may be dropped |
| MTU | Server connection 9000 → RDMA MTU in use 4096; switch ports ≥ 9216 |
| Congestion control | ECN + DCQCN act first (gentle brake); PFC is the last resort (emergency brake) |
| Design rule | `Kmin < Kmax < XOFF` for queue 3 / priority 3 |

Why these choices were made: QoS mapping in [[ethernet-switch-internals_en|IV-K-01 Inside an Ethernet Switch]], thresholds in [[roce-congestion-control_en|IV-L-05 RoCE Congestion Control]], MTU and GIDs in [[roce-protocol-and-packet-format_en#8. Addressing and MTU|IV-L-04 RoCE Protocol, §8]].

## 2. The host stack, layer by layer

```text
Application — NCCL / MPI / UCX                 "write this buffer into Server B's memory"
RDMA API — libibverbs / librdmacm              posts an RDMA WRITE to a QP: local buffer + B's address + rkey
Linux RDMA core                                device mlx5_0 ↔ its netdev; GID table (RoCEv2 GID = the netdev's IP)
netdev (Ethernet interface)                    IP address · MTU 9000 · VLAN
NVIDIA mlx5 driver (mlx5_core + mlx5_ib)       QoS via mlnx_qos · DCQCN knobs in sysfs …/ecn/roce_np, …/ecn/roce_rp
PCIe                                           doorbells + DMA between host memory and the NIC
ConnectX NIC                                   one card, two faces: RNIC + Ethernet NIC
```

- **On the sender**, the network card reads the data straight from memory (DMA), builds RoCEv2 packets and marks them DSCP 26 + ECT. It paces them (it's the DCQCN "reaction point") and obeys PFC pauses on priority 3.
- **On the receiver**, the same kind of card unpacks the packet (Ethernet → IP / UDP 4791 → BTH + RETH), checks the QP, the packet order and the `rkey`, and writes the data straight into the registered memory. As the DCQCN "notification point", it sends CNPs back when it sees CE marks. If a check fails, it answers with a NAK ("no") and writes nothing.

For a one-sided WRITE, B's CPU doesn't do anything for each packet.

The same card also handles ordinary Linux networking: the kernel's sockets, ARP and routing. **`ping` and `iperf3` test that ordinary TCP/IP path, not RDMA.** They're still useful lower rungs of the ladder (§5), because RoCEv2 relies on the same IP addresses, routes, VLANs and MTU.

## 3. The switch pipeline for a RoCE packet

```text
Ethernet port in      link up · speed / FEC · MTU ≥ 9216                       S1, S3
VLAN                  the port belongs to the RoCE VLAN                        S2
DSCP classification   trust DSCP → reads 26 from the IP header                 S4
local priority 3      DSCP 26 → priority 3 (lossless); CNP DSCP 48 → priority 6 S5
queue 3               packets wait here; ECN marks CE above Kmin               S6
buffer                priority 3's share fills; PFC PAUSE at XOFF              S7
scheduler             ETS / strict priority picks the next queue               S8
Ethernet port out     → Computer B
```

A PFC PAUSE goes back to A for priority 3 only (other classes keep flowing) until the queue empties down to XON. CNPs from B to A cross the switch as DSCP 48 / priority 6 and go first.

## 4. Settings that must agree

Each setting lives on more than one box. A single mismatch quietly breaks the chain DSCP → priority → queue → ECN / PFC, usually without any error message. It's like a relay race where one runner has the wrong route: nobody shouts, the baton just never arrives.

| Tag | Setting | Host side (A and B) | Switch side | If they disagree | Checks |
|---|---|---|---|---|---|
| S1 | Link | Speed / FEC (error correction), cable | Port speed / FEC / breakout | Link down, CRC errors, slow | 2 |
| S2 | VLAN + IP | IP address and subnet on the netdev; a VLAN sub-connection if the port uses tags | Port in the same VLAN (access or trunk) | No ping → no RoCEv2 GID; RDMA_CM can't reach B | 3, 6 |
| S3 | MTU | netdev MTU 9000 → RDMA MTU in use 4096 | Port MTU ≥ 9216 | Small packets get through, big ones are dropped → RDMA stalls | 4, 5 |
| S4 | DSCP marking + trust | `mlnx_qos -i IFACE --trust dscp`; RoCE ToS 104 (= DSCP 26) | Trust DSCP on the way in | RoCE lands in the default queue, where packets can be dropped | 9 |
| S5 | DSCP → priority → queue | DSCP 26 → priority 3 (default rule: priority = DSCP ÷ 8, so 26 → 3 and 48 → 6) | DSCP 26 → priority 3 → queue 3 | ECN and PFC guard queue 3 while RoCE sits somewhere else | 10 |
| S6 | ECN ⇄ DCQCN | DCQCN switched on for priority 3: `roce_np` (receiver side) and `roce_rp` (sender side) | ECN marking on queue 3 (Kmin / Kmax) | No CE → no CNP → only PFC can stop the queue | 11, 12 |
| S7 | PFC (lossless) | `mlnx_qos -i IFACE --pfc 0,0,0,1,0,0,0,0` = PFC on priority 3 only | PFC on priority 3, plus buffer headroom | PAUSE ignored on one side → drops, resending, speed collapses | 13 |
| S8 | CNP class (typical) | CNPs leave as DSCP 48 / priority 6 (`cnp_dscp`) | DSCP 48 → strict-priority queue | CNPs wait behind data → DCQCN reacts late | 12 |

Server-side examples for the NVIDIA driver software (paths and tools differ between driver versions). `IFACE` is the network card's connection name in Linux (its netdev):

```bash
# S4: classify by DSCP instead of PCP
mlnx_qos -i IFACE --trust dscp

# S7: PFC on priority 3 only
mlnx_qos -i IFACE --pfc 0,0,0,1,0,0,0,0

# S6: DCQCN on priority 3 — notification point (receiver) and reaction point (sender)
echo 1 > /sys/class/net/IFACE/ecn/roce_np/enable/3
echo 1 > /sys/class/net/IFACE/ecn/roce_rp/enable/3

# S8: DSCP used for outgoing CNPs
cat /sys/class/net/IFACE/ecn/roce_np/cnp_dscp
```

For S4, connections made through RDMA_CM take their ToS from a default for each device (set with NVIDIA's `cma_roce_tos` tool or the kernel's rdma_cm configfs entry `default_roce_tos`), while programs that create QPs directly set the traffic class in their own code. On the switch, use its QoS or RoCE settings (many switch operating systems offer a ready-made lossless-RoCE profile); however you do it, the result must match the switch column above.

## 5. Bring-up ladder: test bottom-up

Fix each rung before climbing to the next, the same way you'd check the plug before blaming the TV. Checks 11–13 need a real traffic jam, for example two senders writing to one receiver with `ib_write_bw`. In the commands, `B_IP` is server B's IP address, `GID_INDEX` the index of its RoCE v2 GID (check 6), and `RDMA_DEV` the RDMA device, such as `mlx5_0`.

| # | Group | Question | Command | Expected |
|---|---|---|---|---|
| 1 | Link | Is the hardware there? | `lspci \| grep -i mellanox` | ConnectX listed; PCIe speed and lane count as expected (`lspci -vv`) |
| 2 | Link | Is the Ethernet link up? | `ethtool IFACE` | `Link detected: yes` at the right speed |
| 3 | IP | Is IP configured and reachable? | `ip addr`, `ping B_IP` | Replies; if not, `tcpdump` for ARP / ICMP |
| 4 | IP | Do big (jumbo) frames work? | `ping -M do -s 8972 B_IP`, `iperf3` | 9000-byte packets get through without being split; plain TCP/IP is fast |
| 5 | RDMA | Does RDMA see the card? | `rdma link`, `ibv_devinfo` | `PORT_ACTIVE`, `active_mtu 4096` |
| 6 | RDMA | Is the RoCEv2 address right? | `show_gids` | A RoCE v2 GID with the right IP; its index is what `-x` needs |
| 7 | RDMA | Can an RDMA connection be set up? | `rping -s` on B, `rping -c -a B_IP` on A | The back-and-forth finishes |
| 8 | RDMA | Is RDMA data fast? | `ib_write_bw -x GID_INDEX` on B, `ib_write_bw -x GID_INDEX B_IP` on A | Close to full link speed |
| 9 | QoS | Is RoCE sorted into the right class? | Switch RoCE / QoS statistics, `ethtool -S IFACE` | DSCP 26 counted as priority 3; the server's `tx_prio3_*` counters grow |
| 10 | QoS | Does it really use queue 3? | Switch queue counters | Packets counted in queue 3 |
| 11 | Congestion | Does the switch warn (ECN)? | Switch ECN counters; on B, `np_ecn_marked_roce_packets` | Marked packets are counted |
| 12 | Congestion | Does B send feedback, and does A react (DCQCN)? | CNP counters: `np_cnp_sent` on B, `rp_cnp_handled` on A | Both grow during a jam |
| 13 | Congestion | Does the emergency brake work (PFC)? | `ethtool -S IFACE \| grep prio3_pause` | Pause counters move, ideally only during strong bursts |

Notes on the ladder:

- `8972 = 9000 − 20 (IPv4 header) − 8 (ICMP header)`; `-M do` forbids splitting the packet.
- `show_gids` comes with NVIDIA's driver package. Without it, `ibv_devinfo -v` lists the GIDs, and `/sys/class/infiniband/RDMA_DEV/ports/1/gids/N` with `.../gid_attrs/types/N` shows each entry and its type.
- The RDMA card counters used in checks 11–12 are under `/sys/class/infiniband/RDMA_DEV/ports/1/hw_counters/`.
- perftest tools also take `-d RDMA_DEV` to choose the RDMA device and `-R` to connect through RDMA_CM; both ends must use matching options.

## 6. Layered verification

| Layer | What to check | Why |
|---|---|---|
| What the ends can do | RDMA card, driver and firmware, which RDMA device belongs to which netdev | Make sure the RDMA connection you meant is really the one in use |
| Addresses and connection | IP, GID, RoCE version, VLAN, routing, finding neighbors (ARP), QP state | Make sure both ends can build the right path |
| Packet size | MTUs on the servers, along the path and in the RDMA settings fit together | Avoid size mismatches; the Ethernet MTU and the RDMA MTU are different numbers |
| QoS | DSCP / PCP trust; priority, PG, TC and queue mapping | Make sure data reaches the memory and rules meant for it |
| Feedback loop | ECN marking, CNPs sent and received, the sender slowing down | Prove that the signals really change how fast the sender sends |
| Link-by-link protection | PFC TX / RX, pause time, XOFF / XON, headroom, watchdog | Prove that pauses go the right way and protect the buffers |
| Real workload | Many flows, incast, mixed traffic, different message sizes, group operations | A perfect result on one link doesn't tell you how the whole cluster behaves |

The GID must match the IP address, network device and RoCE type in use; the details differ between programs that use RDMA_CM and those that manage QPs themselves. A successful connection test doesn't prove the congestion settings are right.

## 7. Design questions before tuning

| Dimension | Question |
|---|---|
| Capacity and layout | Do the oversubscription ratios, internal bandwidth and receiver capacity fit the workload? |
| Sharing paths | Is there enough variety (entropy) for ECMP? Do colliding big flows or broken links create hotspots? |
| Sorting and turn-taking | Do RoCE data, CNPs, ordinary TCP and management traffic each get sensible treatment? |
| Buffers and levels | Can the shared pool soak up bursts? Does ECN start early enough? Is there enough PFC headroom? |
| The ends | Are the RDMA card's recovery, speed control, queue sizes, DMA and the server's capacity good enough? |
| Application | Does everyone talk in bursts at the same moment? Can splitting data into chunks, better timing or a better group algorithm ease the pressure? |

There's no one-size-fits-all recipe such as "RoCE queue = 3, ECN = 40 %, PFC = 80 %". Numbers like these help explain how things work; real-world values come from the device's actual units and from measuring.

## 8. Symptoms and where to look first

These starting points come from how the mechanisms work; a symptom on its own doesn't prove the cause.

| Symptom | Check first |
|---|---|
| No connection, or no data at all | Which RDMA card / connection is used, IP / GID, RoCE version, routing / VLAN, QP state, filtering along the way, MTU |
| A single flow is slow, with almost no queuing and no ECN / PFC | Message size, how many requests are queued up, handling of "done" notices (CQ), PCIe / NUMA, memory or GPU path, steps in the program that must wait for each other |
| With many flows, some paths are busy and others idle | ECMP spread, variety in the UDP sender port, big flows colliding |
| Many ECN marks, but the senders don't slow down | CNPs sent by the receiver, the way back, CNPs counted at the sender, sender (RP) settings |
| Lots of PFC, little ECN / CNP | Traffic sorted into the wrong class, ECN off or starting too late, or bursts faster than the feedback loop |
| Lots of PFC and lots of ECN / CNP | Lasting lack of capacity, strong incast, slow feedback, speeding up again too eagerly, too small a scheduler share |
| Almost no loss, but long worst-case delays | Long queues, long PFC pauses, HOL blocking, congestion spreading, queues left waiting by the scheduler |
| Drops even though PFC kicks in | Headroom, competition for the shared pool, priority mapping, whether the device before it obeys PFC, watchdog or other reasons for drops |
| No link is full, but training is still slow | Waiting at meeting points, the group algorithm, paths across NUMA / GPUs, a few slow machines, bottlenecks in the program |
| Receive or RNR errors | Whether the program posts and tops up receives in time; receive slots compared with the load |

## 9. When PFC fires often

Frequent PFC is a reason to look closer, not proof that one particular setting is wrong. Compare the counters, the highest queue levels, pause times, speed and the program's worst-case delays side by side.

| Direction | Question to answer |
|---|---|
| ECN | On for the right queue? Starting too late? Are CE marks counted? |
| NP / CNP | Does the receiving RDMA card send CNPs? Is the way back open and fast enough? |
| RP / DCQCN | Does the sending card get the feedback and really slow down? Does it speed up again too fast? |
| QoS | Do DSCP / PCP, PG, TC, queue and PFC priority all match? |
| Buffer / headroom | Competition for memory? Wrong guesses about cable length or speed? Too little pause headroom? |
| Scheduler | Is RoCE's real share lower than expected? Is any queue left waiting? |
| Layout and workload | Lasting oversubscription, ECMP hotspots, strong incast or everyone bursting at once? |

If the PFC counters keep climbing, the usual fix is to let ECN / DCQCN react earlier (for example a lower Kmin, or DCQCN tuning) instead of relying on PAUSE frames all the time.

## 10. Metrics to watch

- **Links and queues:** speed per port and per queue, how full the queues are, their highest levels, buffer-pool use, reasons for drops.
- **ECN / CNP:** marked packets and the share that are marked, CNPs sent by receivers (`np_cnp_sent`), CNPs handled by senders (`rp_cnp_handled`), and the speeds that result.
- **PFC:** frames sent / received (TX / RX) per priority (`tx_prio3_pause`, `rx_prio3_pause`), how long or how much of the time links are paused (`*_prio3_pause_duration`), headroom use, watchdog events.
- **The ends and the programs:** retries and timeouts, QP / CQ errors, RNR, CPU / GPU use, speed, average and p99 / p99.9 delay (the slowest 1 % / 0.1 %), how long jobs take.

**PFC TX** means this device asked its neighbor to pause; **PFC RX** means the neighbor asked this device to pause. Read them per connection and per direction of data. Just counting PAUSE frames hides how often they're renewed and how long each pause lasts.

## 11. Benchmarking with perftest

[perftest](https://github.com/linux-rdma/perftest) provides `ib_write_bw`, `ib_read_bw`, `ib_send_bw` and the matching `*_lat` delay tools. Use them to get a starting measurement for RDMA between servers' main memory, then add complexity one step at a time:

1. one flow between two servers: bandwidth and delay close to full link speed;
2. many QPs / flows across leaves: how ECMP spreads them;
3. two or more senders to one receiver: incast, which exercises ECN, CNPs and PFC (checks 11–13);
4. the real GPU / application workload.

The `ib_` prefix doesn't mean InfiniBand only: the device and its settings decide the link type. Both ends need matching options.
