---
title: "IV.K.06 RoCE Configuration, Bring-up and Troubleshooting"
permalink: infra/rdma_and_roce/roce_configuration_and_troubleshooting_en
---

[[roce-configuration-and-troubleshooting_zh|IV.K.06 中文版]] · [[networking/data-center/rdma/index|IV.K.00 RDMA over Ethernet]] · [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]]

This note turns the concepts into practice: a reference configuration for one lossless RoCE class, the settings that must agree on hosts and switches, a bottom-up bring-up ladder, and where to look when something goes wrong. The examples use NVIDIA ConnectX NICs with the `mlx5` driver and an FS N9550-64D switch, as on the A3 poster ([IV.K.07 rdma_network_a3.pdf](rdma_network_a3.pdf)), whose tags S1–S8 and checks 1–13 match the tables below. Commands, counter names and values such as CNP DSCP 48 / priority 6, MTU 9000 / 9216 and the GID index are common NVIDIA RoCE defaults; confirm them for your driver version, NIC and switch.

## 1. Reference design

| Item | Value |
|---|---|
| RoCE data | DSCP 26 (ToS 104) → priority 3 → queue 3; ECN marking and PFC on priority 3 only |
| CNPs | DSCP 48 → priority 6 → strict-priority queue |
| Other traffic | Default, lossy classes |
| MTU | Host interface 9000 → RDMA active MTU 4096; switch ports ≥ 9216 |
| Congestion control | ECN + DCQCN act first (soft brake); PFC is the last resort (emergency brake) |
| Design rule | `Kmin < Kmax < XOFF` for queue 3 / priority 3 |

The reasons behind these choices: QoS mapping in [[ethernet-switch-internals_en|IV.J.01 Inside an Ethernet Switch]], thresholds in [[roce-congestion-control_en|IV.K.05 RoCE Congestion Control]], MTU and GIDs in [[roce-protocol-and-packet-format_en#8. Addressing and MTU|IV.K.04 RoCE Protocol, §8]].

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

On the sender, the NIC DMA-reads the buffer, builds RoCEv2 packets, marks them DSCP 26 + ECT, paces them (it is the DCQCN reaction point) and obeys PFC on priority 3. On the receiver, the same kind of NIC parses the packet (Ethernet → IP / UDP 4791 → BTH + RETH), checks the QP, packet sequence and `rkey`, DMA-writes the payload into the registered buffer and — as the DCQCN notification point — sends CNPs back when it sees CE marks. If a check fails, it answers with a NAK and writes nothing. For a one-sided WRITE, B's CPU runs no code per packet.

The same card also serves the ordinary Linux network path: kernel sockets, ARP and routing. **`ping` and `iperf3` test that TCP/IP path, not RDMA.** They are still useful lower rungs of the ladder (§5), because RoCEv2 relies on the same IP addresses, routes, VLANs and MTU.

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

A PFC PAUSE goes back to A for priority 3 only — other classes keep flowing — until the queue drains to XON. CNPs from B to A cross the switch as DSCP 48 / priority 6 and are served first.

## 4. Settings that must agree

Each setting lives on more than one box. One mismatch quietly breaks the chain DSCP → priority → queue → ECN / PFC, usually without any error message.

| Tag | Setting | Host side (A and B) | Switch side | If they disagree | Checks |
|---|---|---|---|---|---|
| S1 | Link | Speed / FEC, cable | Port speed / FEC / breakout | Link down, CRC errors, low rate | 2 |
| S2 | VLAN + IP | IP address and subnet on the netdev; a VLAN sub-interface if the port is tagged | Port in the same VLAN (access or trunk) | No ping → no RoCEv2 GID; RDMA_CM cannot reach B | 3, 6 |
| S3 | MTU | netdev MTU 9000 → RDMA active MTU 4096 | Port MTU ≥ 9216 | Small packets pass, big ones are dropped → RDMA stalls | 4, 5 |
| S4 | DSCP marking + trust | `mlnx_qos -i IFACE --trust dscp`; RoCE ToS 104 (= DSCP 26) | Trust DSCP on ingress | RoCE lands in the default, lossy queue | 9 |
| S5 | DSCP → priority → queue | DSCP 26 → priority 3 (default map: priority = DSCP ÷ 8, so 26 → 3 and 48 → 6) | DSCP 26 → priority 3 → queue 3 | ECN and PFC guard queue 3 while RoCE sits somewhere else | 10 |
| S6 | ECN ⇄ DCQCN | DCQCN enabled for priority 3: `roce_np` (receiver side) and `roce_rp` (sender side) | ECN marking on queue 3 (Kmin / Kmax) | No CE → no CNP → only PFC can stop the queue | 11, 12 |
| S7 | PFC (lossless) | `mlnx_qos -i IFACE --pfc 0,0,0,1,0,0,0,0` = PFC on priority 3 only | PFC on priority 3, plus buffer headroom | PAUSE ignored on one side → drops, retransmissions, throughput collapse | 13 |
| S8 | CNP class (typical) | CNPs leave as DSCP 48 / priority 6 (`cnp_dscp`) | DSCP 48 → strict-priority queue | CNPs wait behind data → DCQCN reacts late | 12 |

Host-side examples for the NVIDIA driver stack (paths and tools differ between driver versions). `IFACE` is the NIC's network interface (its netdev):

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

For S4, connections made through RDMA_CM take their ToS from a per-device default — set with NVIDIA's `cma_roce_tos` tool or the kernel's rdma_cm configfs entry `default_roce_tos` — while applications that create QPs directly set the traffic class in their own code. On the switch, use its QoS or RoCE configuration (many network operating systems offer a lossless-RoCE profile); whatever the method, the result must match the switch column above.

## 5. Bring-up ladder: test bottom-up

Fix each rung before climbing to the next. Checks 11–13 need real congestion, for example two senders writing to one receiver with `ib_write_bw`. In the commands, `B_IP` is server B's IP address, `GID_INDEX` the index of its RoCE v2 GID (check 6), and `RDMA_DEV` the RDMA device, such as `mlx5_0`.

| # | Group | Question | Command | Expected |
|---|---|---|---|---|
| 1 | Link | Is the hardware there? | `lspci \| grep -i mellanox` | ConnectX listed; PCIe speed and width as expected (`lspci -vv`) |
| 2 | Link | Is the Ethernet link up? | `ethtool IFACE` | `Link detected: yes` at the right speed |
| 3 | IP | Is IP configured and reachable? | `ip addr`, `ping B_IP` | Replies; if not, `tcpdump` for ARP / ICMP |
| 4 | IP | Do jumbo frames work? | `ping -M do -s 8972 B_IP`, `iperf3` | 9000-byte packets pass unfragmented; plain TCP/IP is fast |
| 5 | RDMA | Does RDMA see the NIC? | `rdma link`, `ibv_devinfo` | `PORT_ACTIVE`, `active_mtu 4096` |
| 6 | RDMA | Is the RoCEv2 address right? | `show_gids` | A RoCE v2 GID with the right IP; its index is what `-x` needs |
| 7 | RDMA | Can an RDMA connection be set up? | `rping -s` on B, `rping -c -a B_IP` on A | The ping-pong completes |
| 8 | RDMA | Is the RDMA data path fast? | `ib_write_bw -x GID_INDEX` on B, `ib_write_bw -x GID_INDEX B_IP` on A | Close to line rate |
| 9 | QoS | Is RoCE classified correctly? | Switch RoCE / QoS statistics, `ethtool -S IFACE` | DSCP 26 counted as priority 3; host `tx_prio3_*` counters grow |
| 10 | QoS | Does it really use queue 3? | Switch queue counters | Packets counted in queue 3 |
| 11 | Congestion | Does the switch warn (ECN)? | Switch ECN counters; on B, `np_ecn_marked_roce_packets` | Marked packets are counted |
| 12 | Congestion | Does B give feedback, and does A react (DCQCN)? | CNP counters: `np_cnp_sent` on B, `rp_cnp_handled` on A | Both grow under congestion |
| 13 | Congestion | Does the emergency brake engage (PFC)? | `ethtool -S IFACE \| grep prio3_pause` | Pause counters move — ideally only under strong bursts |

Notes on the ladder:

- `8972 = 9000 − 20 (IPv4 header) − 8 (ICMP header)`; `-M do` forbids fragmentation.
- `show_gids` comes with NVIDIA's driver package. Without it, `ibv_devinfo -v` lists the GIDs, and `/sys/class/infiniband/RDMA_DEV/ports/1/gids/N` with `.../gid_attrs/types/N` shows each entry and its type.
- The RNIC counters used in checks 11–12 are under `/sys/class/infiniband/RDMA_DEV/ports/1/hw_counters/`.
- perftest tools also take `-d RDMA_DEV` to choose the RDMA device and `-R` to connect through RDMA_CM; both ends must use matching parameters.

## 6. Layered verification

| Layer | What to check | Why |
|---|---|---|
| Endpoint capability | RNIC, driver and firmware, the mapping between RDMA device and netdev | Make sure the intended RDMA interface is really in use |
| Addressing and connection | IP, GID, RoCE version, VLAN, routing, neighbor resolution, QP state | Make sure both ends can build the right data path |
| Packet size | MTU compatibility of hosts, path and RDMA settings | Avoid size mismatches; the Ethernet MTU and the RDMA MTU are different numbers |
| QoS | DSCP / PCP trust; priority, PG, TC and queue mapping | Make sure data reaches the intended resources and policies |
| Control loop | ECN marking, CNP generation and reception, RP rate reaction | Prove that the signals really change the sending behavior |
| Hop-by-hop protection | PFC TX / RX, pause duration, XOFF / XON, headroom, watchdog | Prove that pauses go in the right direction and protect the buffers |
| Real workload | Many flows, incast, mixed traffic, different message sizes, collectives | A perfect result on one link does not predict the cluster |

The GID must match the IP address, network device and RoCE type in use; addressing details differ between applications that use RDMA_CM and those that manage QPs directly. A successful connection test does not prove that the congestion configuration is right.

## 7. Design questions before tuning

| Dimension | Question |
|---|---|
| Capacity and topology | Do the oversubscription ratios, internal bandwidth and receiver capacity fit the workload? |
| Path sharing | Is there enough ECMP entropy? Do elephant collisions or link failures create hotspots? |
| Classification and scheduling | Do RoCE data, CNPs, ordinary TCP and management traffic each get sensible service? |
| Buffers and thresholds | Can the shared pool absorb bursts? Does ECN start early enough? Is the PFC headroom sufficient? |
| Endpoints | Do the RNIC's recovery, rate control, queue sizes, DMA and the host's capacity meet the need? |
| Application | Are the communication phases synchronized bursts? Can chunking, scheduling or a better collective algorithm reduce the pressure? |

There is no universal recipe such as "RoCE queue = 3, ECN = 40 %, PFC = 80 %". Numbers like these help explain the mechanisms; production values come from the device's real accounting units and from measurements.

## 8. Symptoms and where to look first

These starting points follow from the mechanisms; a symptom alone does not prove the root cause.

| Symptom | Check first |
|---|---|
| No connection, or no data at all | RNIC / interface choice, IP / GID, RoCE version, routing / VLAN, QP state, filtering on the path, MTU |
| A single flow is slow, with almost no queuing and no ECN / PFC | Message size, posting depth, CQ handling, PCIe / NUMA, memory or GPU path, serial dependencies in the application |
| With many flows, some paths are busy and others idle | ECMP spread, UDP source-port entropy, elephant-flow collisions |
| Many ECN marks, but the senders do not slow down | CNPs sent by the receiver, the reverse path, CNPs counted at the sender, RP configuration |
| Much PFC, little ECN / CNP | Misclassification, ECN not enabled or its threshold too late — or bursts faster than the feedback loop |
| Much PFC and much ECN / CNP | Sustained lack of capacity, strong incast, feedback delay, too aggressive rate recovery, too small a scheduler share |
| Almost no loss, but high tail latency | Deep queues, long PFC pauses, HOL blocking, congestion spreading, scheduler starvation |
| Drops although PFC triggers | Headroom, shared-pool contention, priority mapping, whether the upstream honors PFC, watchdog or other drop reasons |
| No link is full, but training is still slow | Synchronization waits, the collective algorithm, cross-NUMA / GPU paths, a few slow nodes, application bottlenecks |
| Receive or RNR errors | Whether the application posts and replenishes receives in time; receive resources vs. load |

## 9. When PFC fires often

Frequent PFC is a signal to investigate, not proof that one particular parameter is wrong. Correlate the counters, queue watermarks, pause durations, throughput and application tail latency.

| Direction | Question to answer |
|---|---|
| ECN | Enabled on the right queue? Threshold too late? Are CE marks counted? |
| NP / CNP | Does the receiving RNIC send CNPs? Is the reverse path reachable and fast enough? |
| RP / DCQCN | Does the sending RNIC get the feedback and actually slow down? Does it recover too fast? |
| QoS | Are DSCP / PCP, PG, TC, queue and PFC priority consistent? |
| Buffer / headroom | Resource contention? Wrong assumptions about cable length or speed? Too little pause headroom? |
| Scheduler | Is RoCE's real service share lower than expected? Any starvation? |
| Topology and workload | Long-term oversubscription, ECMP hotspots, strong incast or synchronized bursts? |

If the PFC counters keep climbing, the usual fix is to let ECN / DCQCN react earlier — for example a lower Kmin, or DCQCN tuning — rather than living on PAUSE frames.

## 10. Metrics to watch

- **Links and queues:** throughput per port and per queue, queue occupancy, peak watermarks, buffer-pool use, drop reasons.
- **ECN / CNP:** marked packets and the marking ratio, CNPs sent by receivers (`np_cnp_sent`), CNPs handled by senders (`rp_cnp_handled`), and the resulting rates.
- **PFC:** TX / RX frames per priority (`tx_prio3_pause`, `rx_prio3_pause`), pause duration or duty cycle (`*_prio3_pause_duration`), headroom use, watchdog events.
- **Endpoints and applications:** retries and timeouts, QP / CQ errors, RNR, CPU / GPU utilization, throughput, mean and p99 / p99.9 latency, job completion time.

**PFC TX** means this device asked its neighbor to pause; **PFC RX** means the neighbor asked this device to pause. Read them per interface and per data direction. Counting PAUSE frames alone hides differences in refresh rate and pause duration.

## 11. Benchmarking with perftest

[perftest](https://github.com/linux-rdma/perftest) provides `ib_write_bw`, `ib_read_bw`, `ib_send_bw` and the matching `*_lat` latency tools. Use them to establish a host-memory RDMA baseline, then add complexity step by step:

1. one flow between two hosts — bandwidth and latency close to line rate;
2. many QPs / flows across leaves — the ECMP spread;
3. two or more senders to one receiver — incast, which exercises ECN, CNPs and PFC (checks 11–13);
4. the real GPU / application workload.

The `ib_` prefix does not mean InfiniBand only: the device and its configuration decide the link type. Both ends need matching parameters.
