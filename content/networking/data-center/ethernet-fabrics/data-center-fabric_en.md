---
title: "IV.J.02 Data Center Fabric: Leaf-Spine, ECMP, Oversubscription and Incast"
permalink: infra/rdma_and_roce/data_center_fabric_en
---

[[data-center-fabric_zh|IV.J.02 中文版]] · [[networking/data-center/ethernet-fabrics/index|IV.J.00 Ethernet fabrics]] · [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]]

This note moves from one switch to the whole network: how AI/HPC clusters connect many servers with a leaf-spine fabric, how ECMP spreads traffic over its paths, and where congestion comes from — oversubscription, hotspots and incast. How a single switch queues packets is in [[ethernet-switch-internals_en|IV.J.01 Inside an Ethernet Switch]]; how the network reacts to congestion is in [[roce-congestion-control_en|IV.K.05 RoCE Congestion Control]]. How the rest of a site network is planned, with addresses, VLANs, gateways and firewalls, is in [[site-network-design_en|IV.D.01 Site Network Design]].

## 1. North-south and east-west traffic

| Type | Direction | Typical traffic |
|---|---|---|
| North-south | Between the data center and the outside | Internet users reaching a service |
| East-west | Between servers inside the data center | GPU-to-GPU communication, gradient synchronization, parameter exchange, distributed storage, RDMA transfers |

```text
North-south:  Internet user → data center → server
East-west:    server A ↔ server B,  GPU A ↔ GPU B
```

AI/HPC clusters are dominated by east-west traffic: collective operations such as AllReduce, AllGather and ReduceScatter (for example in NCCL) move large volumes between GPUs. The internal bandwidth, how evenly the paths are used and the tail latency therefore directly affect compute efficiency.

## 2. Leaf-spine topology

- **Leaf** switches connect directly to servers or GPU nodes.
- **Spine** switches connect the leaves.
- In a typical two-tier Clos design, every leaf connects to every spine, which creates many equal-cost paths.

```mermaid
flowchart TB
    S1["Spine 1"] --- L1["Leaf A"]
    S1 --- L2["Leaf B"]
    S1 --- L3["Leaf C"]
    S2["Spine 2"] --- L1
    S2 --- L2
    S2 --- L3
    L1 --- A["Server / GPU A"]
    L2 --- B["Server / GPU B"]
    L3 --- C["Server / GPU C"]
```

Servers under different leaves talk over `Server A → Leaf A → Spine → Leaf B → Server B`. The hop count is the same for every such pair, so the base path latency is predictable (queuing still adds to it). Traffic between servers on the same leaf does not need a spine at all. Multiple spines provide parallel paths.

Leaf-spine is not a RoCE technology — it answers "how do we build a scalable data center network?" Because RoCEv2 is routable IP traffic, it can use this structure directly, and **RoCEv2 on a Layer 3 leaf-spine fabric** is the common basis of large Ethernet AI clusters.

## 3. ECMP: using the parallel paths

**ECMP (Equal-Cost Multi-Path)** spreads traffic over equal-cost next hops. If Leaf A reaches Leaf B through four spines, the traffic does not all have to cross one spine:

```text
Flow A → Spine 1
Flow B → Spine 2
Flow C → Spine 3
Flow D → Spine 4
```

The usual method hashes header fields — source IP, destination IP, source port, destination port, protocol — and uses the result to choose a path. All packets of one flow hash the same way, so a flow normally stays on one path and its packets are not reordered; many flows together use many paths. RoCEv2 makes this work by putting flow entropy into the UDP source port; see [[roce-protocol-and-packet-format_en#6. UDP source port: entropy for ECMP|IV.K.04 RoCE Protocol, §6]].

**ECMP is a path selection mechanism, not a congestion feedback controller.** It does not guarantee an even spread at every moment, and it does not tell senders to slow down.

## 4. Hash collisions, hotspots, elephants and mice

Different flows can hash to the same path — say flows A, B and C all go through Spine 1 and only D through Spine 2:

```text
Spine 1 █████████████   congested
Spine 2 ███
Spine 3 ██
Spine 4 ███
```

This is an **ECMP hash collision**, and it creates a **hotspot**: one link or queue is overloaded while the rest of the network still has room. **A large total capacity does not mean that every flow's path has spare capacity.**

| Flow type | Typical characteristics | Examples and impact |
|---|---|---|
| Mice flow | Small, usually short-lived | RPCs, control messages, small interactions; completion time matters most |
| Elephant flow | Large, usually long-lived | Large tensor transfers; a few colliding elephants can fill one link for a long time |

Interactive SSH messages are a typical small flow, even though an SSH session can last for hours — classify flows by their actual traffic. AI/HPC traffic contains many elephants, and when several of them hash onto one link they quickly form a hotspot:

```text
Elephant A ─┐
Elephant B ─┼──→ same link
Elephant C ─┘
```

An equal number of flows per path is not the same as an equal number of bytes per path. Using more QPs or flows can give the hash more chances to spread the load, but it is not free and not guaranteed to help.

## 5. Oversubscription and non-blocking fabrics

At the leaf (access) layer, the oversubscription ratio is usually defined as:

```text
oversubscription ratio = total server-facing (downlink) bandwidth : available uplink bandwidth
```

| Example | Downlink total | Uplink total | Ratio |
|---|---:|---:|---:|
| 8 × 100G servers, 2 × 100G uplinks | 800G | 200G | 4:1 |
| 8 × 400G GPU nodes, 4 × 400G uplinks | 3.2 Tbit/s | 1.6 Tbit/s | 2:1 |
| 8 × 100G servers, 8 × 100G uplinks | 800G | 800G | 1:1 |

At 4:1 the servers can in theory generate four times what the uplinks carry. If they all send across leaves at once, 800G of demand meets 200G of uplink capacity: the egress queues grow, ECN → CNP → DCQCN make the senders share the bottleneck, and a strong burst may also trigger PFC. The same happens at 2:1 when GPUs communicate across leaves at the same time.

A 1:1 design removes this static oversubscription at that layer and is an important condition for an (approximately) **non-blocking** fabric — one whose topology does not limit communication between all servers because the uplinks are too small. True non-blocking behavior also depends on the other tiers, internal switch capacity, routing, failures and the traffic matrix. Even a 1:1 fabric can have incast at a receiver or ECMP hotspots.

Oversubscription describes a capacity relationship, not constant congestion: if most traffic stays within a leaf, or the nodes send at different times, the uplink demand may never exceed the capacity.

## 6. Incast

Incast is many senders converging on one receiver at the same time:

```text
Node 1 ─┐
Node 2 ─┤
  ...   ├─→ one egress port ─→ Node X
Node 8 ─┘
```

If eight nodes each send at 400G to a receiver with a single 400G port, 3.2 Tbit/s of instantaneous demand meets a 400G egress. The last hop backs up even if the fabric has no oversubscription at all: the queue grows at 2.8 Tbit/s, about 3.5 MB every 10 μs (see the queue model in [[ethernet-switch-internals_en#7. Buffers and queues|IV.J.01 Inside an Ethernet Switch, §7]]).

```text
many flows → one egress port → egress queue builds up
```

Incast shows up in AI parameter synchronization, some phases of collective communication, distributed storage and large-scale RDMA fan-in. Whether a real fan-in forms depends on the algorithm and its schedule: a ring AllReduce, for example, is not "everyone sends to one node at once".

## 7. Three sources of congestion

| Source | Root cause | Main concerns |
|---|---|---|
| Oversubscription | One tier's aggregate capacity is smaller than the potential demand | Capacity planning, traffic locality, effective bandwidth |
| Incast | Many flows compete for one receiver or final egress at the same time | Synchronized bursts, receiver capacity, feedback speed |
| ECMP hotspot | Traffic is spread unevenly across paths | Entropy, flow sizes, hashing and path utilization |

All three make queues grow, but they need different fixes: more spines do not help incast at a receiver, and a bigger buffer does not fix a long-term lack of capacity.

## 8. Why AI/HPC wants low oversubscription

Distributed training alternates computation with exchanges of gradients, parameters and tensors. If the GPUs compute quickly but cross-node communication is limited by 4:1 oversubscription, incast, hotspots or long tail latency, nodes wait at synchronization points for the slowest participant:

```text
GPU utilization ↓   training time ↑
```

Large AI clusters therefore aim for 1:1 or near-1:1, high-capacity fabrics, and also keep tail latency under control. AllReduce, AllGather, ReduceScatter, parameter synchronization and distributed storage produce different traffic patterns, so tests should use the real workload.

## 9. From fabric congestion to queue growth

All three sources end the same way, inside some switch: more traffic arrives than an egress can send.

```text
traffic demand > capacity of some egress
   → queue and buffer occupancy grow
   → ECN marks → CNP → DCQCN lowers the senders' rates
   → if the growth is too fast: PFC pauses that priority on the upstream link
```

How these mechanisms work and how they are tuned is in [[roce-congestion-control_en|IV.K.05 RoCE Congestion Control]].

## 10. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "A 1:1 leaf-spine never congests" | Incast at a receiver, ECMP hotspots, scheduler competition and reduced capacity after failures still happen |
| "ECMP lets every flow use all paths" | Per-flow hashing puts one flow on one path; only many flows share the load |
| "Lots of free bandwidth means my flow is fine" | A flow only sees its own path; a hotspot can coexist with an idle fabric |
| "More spines fix incast" | Incast is limited by the receiver's last hop |

## 11. Summary

| Term | Meaning | Role |
|---|---|---|
| Leaf | Switch that connects servers | Access layer |
| Spine | Switch that connects leaves | Fabric backbone |
| ECMP | Equal-cost multi-path | Uses the parallel paths |
| Oversubscription | Downlink capacity larger than uplink capacity | Creates competition for bandwidth |
| Hotspot | Local congestion point | One link or queue overloaded |
| Incast | Many senders → one receiver | Severe egress congestion |
| Elephant / mice flow | Large / small flows | Elephants cause long-lived hotspots |

> **Leaf-spine gives every pair of servers several equal-cost paths, and ECMP spreads flows over them by hashing their headers — RoCEv2's UDP source port supplies the entropy. Congestion still appears wherever demand meets a narrower point: oversubscribed uplinks, a receiver hit by incast, or a path that collected too many elephant flows. AI/HPC fabrics therefore aim for low oversubscription, good path balance and fast congestion control.**
