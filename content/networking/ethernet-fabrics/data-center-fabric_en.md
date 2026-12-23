---
title: "IV-K-02 Data Center Fabric"
permalink: infra/rdma_and_roce/data_center_fabric_en
---

[[data-center-fabric_zh|IV-K-02 中文版]] · [[networking/ethernet-fabrics/index|IV-K Ethernet fabrics]] · [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE Overview]]

This page zooms out from one switch to the whole network of a big computing cluster. It covers how AI and supercomputing (HPC) clusters wire many servers together in a **leaf-spine fabric**, how **ECMP** spreads traffic over the many paths, and where traffic jams (**congestion**) come from: too little uplink capacity (oversubscription), overloaded single paths (hotspots) and many senders hitting one receiver (incast).

How a single switch queues packets is in [[ethernet-switch-internals_en|IV-K-01 Inside an Ethernet Switch]]; how the network reacts to congestion is in [[roce-congestion-control_en|IV-L-05 RoCE Congestion Control]]. How the rest of a site network is planned, with addresses, VLANs, gateways and firewalls, is in [[site-network-design_en|IV-G-01 Site Network Design]].

## 1. North-south and east-west traffic

| Type | Direction | Typical traffic |
|---|---|---|
| North-south | In and out of the data center | Internet users reaching a service |
| East-west | Between servers inside the data center | GPUs talking to each other, sharing training results (gradients and parameters), shared storage, RDMA transfers |

```text
North-south:  Internet user → data center → server
East-west:    server A ↔ server B,  GPU A ↔ GPU B
```

In AI/HPC clusters, east-west traffic dominates. Group operations in which every GPU exchanges data with the others, such as AllReduce, AllGather and ReduceScatter (for example in the NCCL library), move huge amounts of data between GPUs. So the internal bandwidth, how evenly the paths are used and the slowest delays (**tail latency**) directly decide how much work the cluster gets done.

## 2. Leaf-spine topology

- **Leaf** switches connect directly to servers or GPU machines.
- **Spine** switches connect the leaves to each other.
- In a typical two-layer design (called a **Clos** network), every leaf connects to every spine, which creates many equally good paths.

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

Servers under different leaves talk over `Server A → Leaf A → Spine → Leaf B → Server B`. Every such pair is the same number of steps apart, so the basic delay is predictable (waiting in queues still adds to it). Servers on the same leaf don't need a spine at all. Several spines give several paths side by side, like parallel motorway lanes.

Leaf-spine isn't a RoCE technology; it answers "how do we build a data center network that can keep growing?". Because RoCEv2 is ordinary routable IP traffic, it can use this structure directly, and **RoCEv2 on a routed (Layer 3) leaf-spine fabric** is the usual basis of large Ethernet AI clusters.

## 3. ECMP: using the parallel paths

**ECMP (Equal-Cost Multi-Path)** spreads traffic over several equally good next steps. If Leaf A reaches Leaf B through four spines, the traffic doesn't all have to cross one spine:

```text
Flow A → Spine 1
Flow B → Spine 2
Flow C → Spine 3
Flow D → Spine 4
```

The usual method is to **hash** some of the packet's header fields (sender IP, destination IP, sender port, destination port, protocol): mix them into a number and use that number to pick a path. All packets of one conversation (a **flow**) give the same number, so a flow normally stays on one path and its packets don't arrive out of order; many flows together use many paths. RoCEv2 makes this work by varying the UDP sender port between flows (adding **entropy**, or variety); see [[roce-protocol-and-packet-format_en#6. UDP source port: entropy for ECMP|IV-L-04 RoCE Protocol, §6]].

**ECMP only picks paths; it doesn't react to traffic jams.** It doesn't promise an even spread at every moment, and it doesn't tell senders to slow down.

## 4. Hash collisions, hotspots, elephants and mice

Different flows can land on the same path by chance. Say flows A, B and C all go through Spine 1 and only D goes through Spine 2:

```text
Spine 1 █████████████   congested
Spine 2 ███
Spine 3 ██
Spine 4 ███
```

This is an **ECMP hash collision**, and it creates a **hotspot**: one link or queue is overloaded while the rest of the network still has room. **A lot of total capacity doesn't mean every flow's path has room to spare.**

| Flow type | Typical characteristics | Examples and impact |
|---|---|---|
| Mice flow | Small, usually short-lived | Remote calls, control messages, small back-and-forths; how fast they finish matters most |
| Elephant flow | Large, usually long-lived | Big data transfers (tensors); a few elephants landing on the same link can fill it for a long time |

Typing in an SSH session is a typical small flow, even though the session can last for hours: judge a flow by how much data it actually moves. AI/HPC traffic has many elephants, and when several of them land on one link they quickly make a hotspot:

```text
Elephant A ─┐
Elephant B ─┼──→ same link
Elephant C ─┘
```

The same number of flows on each path isn't the same as the same amount of data on each path. Using more connections (RDMA QPs) or flows gives the hash more chances to spread the load, but it has a cost and isn't guaranteed to help.

## 5. Oversubscription and non-blocking fabrics

**Oversubscription** means more capacity facing the servers than facing the rest of the network, like a road where eight lanes merge into two. At the leaf layer, the ratio is usually defined as:

```text
oversubscription ratio = total server-facing (downlink) bandwidth : available uplink bandwidth
```

| Example | Downlink total | Uplink total | Ratio |
|---|---:|---:|---:|
| 8 × 100G servers, 2 × 100G uplinks | 800G | 200G | 4:1 |
| 8 × 400G GPU nodes, 4 × 400G uplinks | 3.2 Tbit/s | 1.6 Tbit/s | 2:1 |
| 8 × 100G servers, 8 × 100G uplinks | 800G | 800G | 1:1 |

At 4:1 the servers could in theory send four times what the uplinks can carry. If they all send to other leaves at once, 800G of demand meets 200G of uplink capacity: the outgoing queues grow, the congestion signals (ECN → CNP → DCQCN) make the senders share the bottleneck, and a strong burst may also trigger the pause mechanism (PFC). The same happens at 2:1 when GPUs talk across leaves at the same time.

A 1:1 design removes this built-in oversubscription at that layer, and it's an important condition for an (approximately) **non-blocking** fabric: one where the layout never limits communication between servers because the uplinks are too small. Truly non-blocking behavior also depends on the other layers, the switches' internal capacity, routing, failures and who talks to whom. Even a 1:1 fabric can have incast at a receiver or ECMP hotspots.

Oversubscription describes how much capacity there is, not a permanent traffic jam: if most traffic stays within a leaf, or the machines send at different times, the uplink demand may never go over the capacity.

## 6. Incast

**Incast** is many senders sending to one receiver at the same moment, like everyone trying to leave a stadium through one gate:

```text
Node 1 ─┐
Node 2 ─┤
  ...   ├─→ one egress port ─→ Node X
Node 8 ─┘
```

If eight machines each send at 400G to a receiver with a single 400G port, 3.2 Tbit/s of instant demand meets a 400G way out. The last step backs up even if the fabric has no oversubscription at all: the queue grows at 2.8 Tbit/s, about 3.5 MB every 10 μs (see the queue model in [[ethernet-switch-internals_en#7. Buffers and queues|IV-K-01 Inside an Ethernet Switch, §7]]).

```text
many flows → one egress port → egress queue builds up
```

Incast shows up when AI training shares parameters, in some phases of group communication, in shared storage and whenever many RDMA senders converge on one machine. Whether it really happens depends on the algorithm and its timing: a ring AllReduce, for example, isn't "everyone sends to one machine at once".

## 7. Three sources of congestion

| Source | Root cause | Main concerns |
|---|---|---|
| Oversubscription | One layer's total capacity is smaller than the possible demand | Capacity planning, keeping traffic local, usable bandwidth |
| Incast | Many flows compete for one receiver or last link at the same time | Bursts that happen all at once, receiver capacity, how fast feedback arrives |
| ECMP hotspot | Traffic is spread unevenly over the paths | Variety in the headers (entropy), flow sizes, hashing and how much each path is used |

All three make queues grow, but they need different fixes: more spines don't help incast at a receiver, and a bigger buffer doesn't fix a long-term lack of capacity.

## 8. Why AI/HPC wants low oversubscription

Training a model across many machines alternates between calculating and swapping results (gradients, parameters, tensors). If the GPUs calculate quickly but communication between machines is held back by 4:1 oversubscription, incast, hotspots or long tail latency, every machine waits at each meeting point for the slowest one, like a group walk that's only as fast as its slowest member:

```text
GPU utilization ↓   training time ↑
```

So large AI clusters aim for 1:1 or nearly 1:1, high-capacity fabrics, and also keep tail latency under control. AllReduce, AllGather, ReduceScatter, parameter sharing and shared storage each create different traffic patterns, so test with the real workload.

## 9. From fabric congestion to queue growth

All three end the same way, inside some switch: more traffic arrives than one way out can send.

```text
traffic demand > capacity of some egress
   → queue and buffer occupancy grow
   → ECN marks → CNP → DCQCN lowers the senders' rates
   → if the growth is too fast: PFC pauses that priority on the upstream link
```

How these mechanisms work and how they are tuned is in [[roce-congestion-control_en|IV-L-05 RoCE Congestion Control]].

## 10. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "A 1:1 leaf-spine never gets congested" | Incast at a receiver, ECMP hotspots, competition inside the switch and lost capacity after failures still happen |
| "ECMP lets every flow use all paths" | Hashing puts each flow on one path; only many flows together share the load |
| "Lots of free bandwidth means my flow is fine" | A flow only sees its own path; one hotspot can sit in an otherwise idle fabric |
| "More spines fix incast" | Incast is limited by the receiver's last link |

## 11. Summary

| Term | Meaning | Role |
|---|---|---|
| Leaf | Switch that connects servers | Access layer |
| Spine | Switch that connects leaves | Fabric backbone |
| ECMP | Equal-cost multi-path | Uses the parallel paths |
| Oversubscription | More capacity toward the servers than toward the network | Makes flows compete for bandwidth |
| Hotspot | One overloaded spot | One link or queue overloaded |
| Incast | Many senders → one receiver | A bad jam on the last link |
| Elephant / mice flow | Large / small flows | Elephants cause long-lived hotspots |

> **Leaf-spine gives every pair of servers several equally good paths, and ECMP spreads flows over them by hashing their headers; RoCEv2's UDP sender port supplies the variety. Traffic jams still appear wherever demand meets a narrower point: oversubscribed uplinks, a receiver hit by incast, or a path that collected too many elephant flows. So AI/HPC fabrics aim for low oversubscription, well-balanced paths and fast congestion control.**
