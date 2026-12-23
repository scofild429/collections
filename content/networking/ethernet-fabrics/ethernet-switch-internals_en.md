---
title: "IV-K-01 Switch Internals"
permalink: infra/rdma_and_roce/ethernet_switch_internals_en
---

[[ethernet-switch-internals_zh|IV-K-01 中文版]] · [[networking/ethernet-fabrics/index|IV-K Ethernet fabrics]] · [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE Overview]]

This page follows one packet through one data center switch: how the switch reads it and sorts it, where it waits, how the switch's memory is shared out and how the switch decides what to send next. A switch works a lot like a busy post sorting office: read the label, decide the exit and the priority, queue it, then send it when the exit is free.

Everything here applies to Ethernet in general; RoCE traffic is used as the example. The mechanisms that deal with traffic jams in these queues (ECN, CNP, DCQCN and PFC) are in [[roce-congestion-control_en|IV-L-05 RoCE Congestion Control]]; how many switches form a network is in [[data-center-fabric_en|IV-K-02 Data Center Fabric]].

## 1. The ASIC and the packet path

A modern fast switch is built around an **ASIC (Application-Specific Integrated Circuit)**, a chip designed for this one job. It does all of the following in hardware, at the full speed of the links (**line rate**):

- reading the headers (parsing),
- looking up MAC / IP addresses and routes,
- sorting traffic into priority classes (QoS classification),
- managing queues and memory (buffers),
- marking packets to signal congestion (ECN),
- deciding the sending order (scheduling),
- sending packets on (forwarding).

A simplified path through the switch:

```text
Packet → ingress port → header parsing → forwarding lookup → QoS classification
       → switching fabric → buffer / queue → scheduler → egress port
```

## 2. Ingress and egress

- **Ingress:** where a packet comes into the switch (the way in).
- **Egress:** where it leaves (the way out).

If a packet from Server A comes in on Port 1 and leaves on Port 8 toward Server B, then for this packet Port 1 is the ingress port and Port 8 the egress port. Ports send and receive at the same time (**full duplex**), so one physical port is the way in for some packets and the way out for others.

## 3. Parsing and the two decisions

When a packet comes in, the ASIC reads its headers:

```text
Ethernet: source MAC, destination MAC, VLAN, PCP
IP:       source IP, destination IP, DSCP, ECN
UDP:      source port, destination port
```

A RoCEv2 packet is `Ethernet → IP → UDP → RoCEv2`, so all of these fields are there. From them the switch makes two decisions:

| Decision | Input examples | Output |
|---|---|---|
| Where does it go? (forwarding lookup) | Destination MAC / IP, routing table, ECMP hash | Next hop, way-out port, what to do with it |
| How important is it? (QoS classification) | DSCP, PCP, port settings, sorting rules | Internal priority, priority group on the way in, traffic class / queue on the way out |

For example: destination IP → routing table → way out on Port 8; and at the same time DSCP 26 → QoS sorting → RoCE priority → RoCE queue. These describe what depends on what; not every chip does them in the same strict order. How the MAC table behind the Layer 2 lookup is learned is in [[ethernet-switching-and-mac-tables_en|IV-C-03 Ethernet Switching]], and how a routing table picks the longest matching prefix in [[routing-tables-and-route-selection_en#5. Longest prefix match|IV-C-01 Routing Tables, section 5]].

## 4. The switching fabric

The **switching fabric** is the very fast path inside the switch that connects the ways in to the ways out:

```text
P1 ─┐                          ┌──→ P5
P2 ─┤   ┌──────────────────┐   ├──→ P6
P3 ─┼──→│ switching fabric │──→┼──→ P7
P4 ─┘   └──────────────────┘   └──→ P8
```

It doesn't decide where a packet goes; the forwarding lookup has already done that. Its job is to carry the packet (or the small pieces, called **cells**, that the chip cuts it into) from the right way in to the right way out.

Don't confuse this **switching fabric** inside one device with an **Ethernet / leaf-spine fabric**, which is a network built from many switches.

## 5. Why queues build up at the egress

```text
Port 1 ──100G──┐
Port 2 ──100G──┤
Port 3 ──100G──┼──→ Port 8 ──100G──→ receiver
Port 4 ──100G──┘
```

Four ports send to Port 8 at the same time: 400 Gbit/s arrive, but Port 8 can only send 100 Gbit/s. More comes in than can go out, so packets can't leave straight away; they take up memory (**buffer**) and wait in line, like four lanes of traffic merging into one:

```text
multiple inputs → switching fabric → [ egress queue ███████████ ] → 100 Gbit/s port
```

That's why most RoCE congestion shows up as **a growing queue at the way out**. "Congestion happens at the egress" describes where the bottleneck usually is; it doesn't mean every queue physically sits at the way out. Depending on the chip's design, the backlog may be held or counted at the way in, at the way out or in shared memory (see §8).

## 6. QoS: classification, priorities and queues

### 6.1 What QoS solves

QoS (Quality of Service) sorts traffic into classes and gives each class its own resources and turn-taking rules, so TCP, storage, RoCE and management traffic on one port can be treated differently, like separate lanes for buses, cars and emergency vehicles. One possible setup:

| Traffic | Example queue | Policies that can be set per queue |
|---|---|---|
| Ordinary TCP | Queue 0 | Memory limits, share of sending time, optional ECN |
| Storage | Queue 1 | Share of bandwidth, queue management |
| RoCE data | Queue 3 | ECN, memory, turn-taking, and PFC matching its priority |
| Management | Queue 7 | Protected delay and bandwidth |

These numbers are examples, not rules of the protocol. Storage may itself run over RoCE, so "kind of service" and "transport protocol" can overlap.

### 6.2 Markings on the wire and objects inside the switch

| Concept | Where it lives | Purpose |
|---|---|---|
| PCP | 802.1Q VLAN tag, 3 bits | Priority on the link, 0–7; without a VLAN tag there's no PCP |
| DSCP | Top 6 bits of the IPv4 ToS / IPv6 Traffic Class byte | IP traffic class, 0–63 |
| ECN | Bottom 2 bits of the same byte | "Can signal congestion" and "congestion seen" marks; not a priority |
| Internal priority | The switch's own notes on the packet | The class worked out from the PCP, DSCP or other rules it trusts |
| Priority group (PG) | Shared memory on the way in | Links one or more internal priorities to memory and flow control on the way in |
| Traffic class (TC) / queue | What the way out schedules | Queuing, share of sending time and the related ECN settings |
| PFC priority | One of the 8 priorities on the link | Tells the neighbor which priorities to pause |

```text
PCP / DSCP / classification rules
          ↓
   internal priority
          ├─→ ingress PG / buffer / PFC policy
          └─→ egress TC / queue / ECN / scheduler
```

**PCP 3, priority 3, TC 3 and queue 3 aren't automatically the same thing.** A device can be set up that way, or with a different mapping. The *trust* setting decides whether the switch believes the PCP, the DSCP or other sorting results, and rewriting the marks (remarking) can change what the next link sees. Reference: [NVIDIA Cumulus Linux: QoS classification and mapping](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-513/Layer-1-and-Switch-Ports/Quality-of-Service/).

### 6.3 A worked mapping

The example network in these notes uses one class that never drops packets (**lossless**) for RoCE data, and a separate high-priority class for congestion warnings:

| Traffic | DSCP | Priority | Queue | Treatment |
|---|---|---|---|---|
| RoCE data | 26 | 3 | 3 | ECN marking + PFC (lossless) |
| CNPs (congestion warnings) | 48 | 6 | Strict-priority queue | Sent before data |
| Other traffic | Other values | Default class | Default queue | Ordinary; packets may be dropped |

On NVIDIA network cards that trust DSCP, the default rule is *priority = DSCP ÷ 8* (whole-number division), so 26 → 3 and 48 → 6; the switch must be set up with the same mapping. Where each of these settings lives on hosts and switches is listed in [[roce-configuration-and-troubleshooting_en#4. Settings that must agree|IV-L-06 RoCE Configuration, Bring-up and Troubleshooting, §4]].

### 6.4 Consistency along the path, and the limits of isolation

The sorting must mean the same thing on the sending RDMA network card (RNIC), on every switch along the way and at the receiver: data must land in the intended queue, ECN must act on that traffic, and the PFC priority must match the memory set aside to protect it. A single mismatch quietly breaks the chain DSCP → priority → queue → ECN / PFC.

PFC can pause one priority while the others keep flowing, so it's more precise than a link-level PAUSE that stops the whole port:

```text
Priority 3 → PAUSE
Priority 0 → continue
Priority 5 → continue
```

But QoS doesn't remove all sharing. The classes still share the physical link, the internal switching fabric and the shared memory, and a PFC pause still stops every flow of the paused priority on that link.

CNPs need sensible sorting too, so that they don't get stuck behind big piles of data. A separate strict-priority class (as above) is common, but check the numbers, bandwidth and turn-taking against the device and the overall QoS plan.

## 7. Buffers and queues

### 7.1 A buffer is not a queue

- **Buffer:** the memory that actually holds the packets.
- **Queue:** the waiting line: which packets are waiting for the same way out, and in what order they leave.
- **Queue occupancy:** how much buffer a queue is using right now, counted in bytes, packets, cells or other hardware units.

Think of the buffer as warehouse space and the queue as the line at the loading dock. Several queues can share one memory, and one packet can count against both a way-in and a way-out allowance without being stored twice.

### 7.2 What a buffer can and cannot do

A buffer soaks up **short bursts**. It can't fix a lasting `input rate > output rate`: it only puts off the moment it fills up, and a longer queue means a longer wait.

A simple model, treating traffic like water flowing into a tank, makes this concrete (rates in bit/s, buffers in bytes; packet overhead and the fine details of scheduling are ignored). While a queue is neither empty nor full:

```text
dQ/dt ≈ (R_in − R_out) / 8

Queueing delay ≈ 8 × Q / R_out
Time to fill   ≈ 8 × B_free / (R_in − R_out),   if R_in > R_out
```

`Q` is the backlog in bytes, `R_in` the total rate coming into the queue, `R_out` the rate at which it's actually emptied and `B_free` the free buffer. A queue can't go below zero; when it's full, entry limits, dropping or other protection take over.

| Scenario | Input | Output | Net growth | Added in 10 μs |
|---|---:|---:|---:|---:|
| 4 × 100G → 100G | 400G | 100G | 300 Gbit/s = 37.5 GB/s | 375 kB |
| 8 × 400G → 400G | 3.2T | 400G | 2.8 Tbit/s = 350 GB/s | 3.5 MB |

(Decimal kB / MB / GB.) Emptying 1 MB takes about 20 μs at 400G and 80 μs at 100G, and longer if the queue only gets part of the port (§9.4). So a reaction time of just a few microseconds can mean megabytes of backlog. **A bigger buffer isn't automatically better:** it soaks up bigger bursts, but it also allows longer queues and longer worst-case delays (tail latency).

### 7.3 Why shared buffers

Suppose a switch has 32 ports with 8 queues each:

```text
32 × 8 = 256 queues
```

Giving each queue a fixed 2 MB would need `256 × 2 MB = 512 MB`, most of it sitting empty most of the time. A **shared buffer** lets the queues that are busy right now borrow free space, so the memory is used much better:

```text
           shared packet memory
         ┌──────────────────────┐
         │ data of many queues  │
         └──────────────────────┘
             ↑      ↑      ↑
            Q0     Q1     Q3
```

### 7.4 Risks of sharing, and the controls

Sharing means competing: if one badly jammed queue takes 90 MB of a 100 MB shared pool, all the other queues together have only 10 MB left. (Made-up numbers, not a real switch's specification.) So switches combine several controls so that one queue can't take everything:

| Control | Purpose |
|---|---|
| Minimum reservation | Guarantees each a minimum, so other traffic can't take everything |
| Maximum limit | Caps what a single port, PG or queue may use |
| Dynamic threshold | Sets each queue's allowance from the free space left in the pool |
| Shared pools | Organize shared space for different kinds of traffic |
| Headroom | Set aside for data that's still arriving after a PFC pause has been sent |
| ECN threshold | Starts warning senders before a queue gets too long |
| PFC XOFF / XON | Pauses before protected memory runs out, and resumes once it's emptied |

### 7.5 Headroom in the buffer layout

A lossless RoCE priority also needs **headroom**: memory kept free for packets that are still on the cable after the switch has sent a PFC pause, just as a car still rolls a little after you brake.

```text
total buffer
┌───────────────────────────────┐
│ shared buffer: normal queues  │
├───────────────────────────────┤
│ RoCE headroom                 │
└───────────────────────────────┘
```

Headroom can be separate memory or a protected part of the shared pool; what matters is that it's really there when needed, and that ordinary traffic can't use it up. How big to make it is covered in [[roce-congestion-control_en#9. PFC: hop-by-hop, per-priority flow control|IV-L-05 RoCE Congestion Control, §9]].

## 8. Head-of-line blocking and virtual output queues

### 8.1 Ingress queues and HOL blocking

Queues don't only exist at the way out. Some designs also queue on the way in, before the internal switching fabric:

```text
ingress port → ingress buffer / queue → switching fabric → egress queue
```

Suppose one FIFO ingress queue holds:

```text
head  Packet A → Port 8 (congested)
      Packet B → Port 7 (idle)
      Packet C → Port 6 (idle)
```

A can't move, and B and C can't overtake it, so traffic for idle ports is stuck too. This is **HOL (head-of-line) blocking**, like a car waiting to turn left holding up everyone behind it who wants to go straight on.

### 8.2 VOQ: one queue per output

A **VOQ (virtual output queue)** design sorts packets on the way in by the port they'll leave from (and possibly by class), like giving each turn its own lane:

```text
Ingress Port 1
  ├─ VOQ → Port 5
  ├─ VOQ → Port 6 (moving)
  ├─ VOQ → Port 7 (moving)
  └─ VOQ → Port 8 (blocked)
```

When Port 8 is jammed, only its VOQ waits; the others can still be served:

```text
without VOQ: A blocked → B blocked → C blocked
with VOQ:    Port 8 queue blocked; Port 7 and Port 6 queues continue
```

VOQ stops one jammed way out from blocking unrelated ones. It doesn't add bandwidth to Port 8, and it doesn't remove competition for the shared memory, congestion on the incoming link itself, or a PFC pause of a whole priority.

## 9. Schedulers

### 9.1 Why one egress port has several queues

Different kinds of traffic on one port get different queues, which then compete for the same physical way out:

```text
TCP ─────────→ Queue 0 ┐
Storage ─────→ Queue 1 ┤
RoCE ────────→ Queue 3 ┼─→ scheduler ─→ egress port
Management ──→ Queue 7 ┘
```

This lets each queue have its own priority, memory limit, turn-taking rules, ECN settings and PFC settings. The **scheduler** decides which queue sends next, how big a share each queue gets, and whether any queue is left waiting forever (**starves**).

### 9.2 Strict priority

With the order `Queue 7 > Queue 3 > Queue 1 > Queue 0`, as long as Queue 7 has packets (and nothing else limits it), it always goes first, like an ambulance that always gets through. High-priority traffic gets short delays; the risk is that lower queues never get to send, which is **starvation**. Queue numbers don't set this order by themselves; the scheduler has to be set up that way.

### 9.3 Weighted scheduling

Weights or bandwidth shares let several busy queues all make progress, taking turns in proportion:

| Queue | Example share |
|---|---:|
| Queue 0 | 20% |
| Queue 1 | 20% |
| Queue 3 (RoCE) | 50% |
| Queue 7 | 10% |

RoCE gets more bandwidth, while ordinary TCP can still send. Common methods are WRR (Weighted Round Robin), DRR (Deficit Round Robin) and WFQ (Weighted Fair Queuing); data center switches usually describe this as **ETS (Enhanced Transmission Selection, IEEE 802.1Qaz)**, often combined with strict priority for a few classes. They differ in how they take turns, keep count and judge fairness, so they don't behave exactly alike. With a typical scheduler that never leaves the link idle while something is waiting, the shares only apply when queues compete and aren't hard limits: if the other queues are empty, RoCE can use more. Shaping and policing (hard rate limits) can change that.

### 9.4 The scheduler sets the capacity congestion control sees

If a 400 Gbit/s port gives the RoCE queue a 50% share when queues compete, that queue can only empty at about 200 Gbit/s. With 300 Gbit/s of RoCE arriving, the RoCE queue grows even though the port is officially 400G.

```text
QoS classification → buffer / queue resources → effective service rate from the scheduler
                                                        ↓
                                              ECN / PFC trigger conditions
                                                        ↓
                                              DCQCN adjusts sending rates
```

Tuning DCQCN without checking the queue's share may not fix a speed problem. RoCE performance depends on QoS, queues, buffers, the scheduler, ECN, PFC and DCQCN all together.

## 10. The life of a packet in one switch

```mermaid
flowchart TD
    A["Ingress port"] --> B["Header parsing"]
    B --> C["MAC/IP lookup + ECMP: choose the egress"]
    B --> D["QoS classification: priority and resource mapping"]
    C --> E["Internal switching fabric"]
    D --> E
    E --> F["Packet buffer and logical egress queue"]
    F --> G["Scheduler"]
    G --> H["Egress port"]
    F -. "queue occupancy meets the ECN policy" .-> I["Set CE on ECN-capable packets passing through"]
    D -. "ingress PG / buffer reaches XOFF" .-> J["Send PFC to the adjacent upstream"]
```

This is a model to help understanding. Real devices may have way-in buffers, way-out buffers, shared memory, VOQs or several levels of scheduling, and where ECN is decided and how PFC counts vary between chips. PFC is usually triggered by how full the **way-in** priority group / buffer is, not by the way-out queue that ECN watches. Reference: [NVIDIA Cumulus Linux: buffer and queue management](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-42/Layer-1-and-Switch-Ports/Buffer-and-Queue-Management/).

## 11. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "DSCP, PCP, TC and queue numbers are naturally the same" | They're different fields and resources, only linked by mappings someone set up |
| "A bigger buffer solves congestion" | It soaks up short bursts; lasting overload needs less traffic or more capacity, and long queues add delay |
| "All queues sit at the way out" | Depending on the chip, the backlog may be held or counted on the way in, on the way out or in shared memory |
| "A 400G port gives RoCE 400G" | When queues compete, RoCE gets its scheduler share |
| "VOQ adds bandwidth" | It only stops one jammed way out from blocking the others |

## 12. Summary

| Term | Meaning | Role |
|---|---|---|
| ASIC | The switch chip | Handles packets at full link speed |
| Ingress / egress | Where a packet comes in / leaves | Receive / send |
| Switching fabric | Very fast path inside the switch | Way in → way out |
| Buffer | Packet memory | Holds data for a short time |
| Queue | Waiting line | Orders the packets waiting to be sent |
| Shared buffer | Memory shared by many queues | Uses the memory better |
| Scheduler | The queues' referee | Decides who sends next |
| Strict priority | Fixed-order turn-taking | Highest priority always first |
| VOQ | Virtual output queue | Reduces HOL blocking |
| HOL blocking | Head-of-line blocking | A stuck packet at the front holds up those behind it |

> **A switch reads each packet as it comes in, looks up where it goes and sorts it into a priority class (QoS), carries it through the internal switching fabric to a way-out queue, and uses shared memory and a scheduler to decide when it leaves. When several inputs compete for a limited way out, queues build up. VOQs reduce head-of-line blocking; ECN, DCQCN and PFC are the congestion controls that work on top of these queues and buffers.**
