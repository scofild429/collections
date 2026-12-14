---
title: "IV.J.01 Inside an Ethernet Switch: Pipeline, QoS, Buffers and Scheduling"
permalink: infra/rdma_and_roce/ethernet_switch_internals_en
---

[[ethernet-switch-internals_zh|IV.J.01 中文版]] · [[networking/data-center/ethernet-fabrics/index|IV.J.00 Ethernet fabrics]] · [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]]

This note follows a packet through one data center switch: how it is parsed and classified, where it waits, how buffers are shared and how the scheduler decides what leaves next. The mechanisms are general Ethernet; RoCE traffic serves as the example class. The congestion control mechanisms that act on these queues — ECN, CNP, DCQCN and PFC — are in [[roce-congestion-control_en|IV.K.05 RoCE Congestion Control]]; how many switches form a network is in [[data-center-fabric_en|IV.J.02 Data Center Fabric]].

## 1. The ASIC and the packet path

A modern high-performance switch is built around an **ASIC (Application-Specific Integrated Circuit)** that does all of this in hardware, at line rate:

- header parsing,
- MAC / IP lookup and routing,
- QoS classification,
- queue and buffer management,
- ECN marking,
- packet scheduling,
- forwarding.

A simplified path through the switch:

```text
Packet → ingress port → header parsing → forwarding lookup → QoS classification
       → switching fabric → buffer / queue → scheduler → egress port
```

## 2. Ingress and egress

- **Ingress:** the direction and port through which a packet enters the switch.
- **Egress:** the direction and port through which it leaves.

If a packet from Server A enters on Port 1 and leaves on Port 8 toward Server B, then for this packet Port 1 is the ingress port and Port 8 the egress port. Ports are full duplex, so one physical port is the ingress for some packets and the egress for others at the same time.

## 3. Parsing and the two decisions

At ingress the ASIC reads the headers:

```text
Ethernet: source MAC, destination MAC, VLAN, PCP
IP:       source IP, destination IP, DSCP, ECN
UDP:      source port, destination port
```

A RoCEv2 packet is `Ethernet → IP → UDP → RoCEv2`, so all of these fields are present. From them the switch makes two logical decisions:

| Decision | Input examples | Output |
|---|---|---|
| Forwarding lookup | Destination MAC / IP, routing table, ECMP hash | Next hop, egress port, forwarding action |
| QoS classification | DSCP, PCP, port policy, classification rules | Internal priority, ingress priority group, egress traffic class / queue |

For example: destination IP → routing table → egress Port 8; and at the same time DSCP 26 → QoS classification → RoCE priority → RoCE queue. These are logical relationships; ASICs do not all run them in the same strict order. How the MAC table behind the Layer 2 lookup is learned is in [[ethernet-switching-and-mac-tables_en|IV.B.06 Ethernet Switching]], and how a routing table picks the longest matching prefix in [[routing-tables-and-route-selection_en#5. Longest prefix match|IV.B.03 Routing Tables, section 5]].

## 4. The switching fabric

The **switching fabric** is the high-speed path inside the switch that connects ingress ports to egress ports:

```text
P1 ─┐                          ┌──→ P5
P2 ─┤   ┌──────────────────┐   ├──→ P6
P3 ─┼──→│ switching fabric │──→┼──→ P7
P4 ─┘   └──────────────────┘   └──→ P8
```

It does not decide where a packet goes — the forwarding lookup has already done that. Its job is to move the packet (or the chip's internal cells) from the right ingress to the right egress.

Do not confuse this internal **switching fabric** of one device with an **Ethernet / leaf-spine fabric**, which is a network built from many switches.

## 5. Why queues build up at the egress

```text
Port 1 ──100G──┐
Port 2 ──100G──┤
Port 3 ──100G──┼──→ Port 8 ──100G──→ receiver
Port 4 ──100G──┘
```

Four ports send to Port 8 at the same time: 400 Gbit/s arrive, but Port 8 can send only 100 Gbit/s. The input rate is higher than the output rate, so packets cannot leave immediately; they occupy buffer and wait in line:

```text
multiple inputs → switching fabric → [ egress queue ███████████ ] → 100 Gbit/s port
```

This is why much RoCE congestion shows up as **egress queue growth**. "Congestion happens at the egress" describes where the bottleneck usually is; it does not mean every queue physically sits at the egress. Depending on the architecture, the backlog may be held or accounted at ingress, at egress or in shared memory (see §8).

## 6. QoS: classification, priorities and queues

### 6.1 What QoS solves

QoS (Quality of Service) classifies traffic and gives each class its own resources and scheduling, so TCP, storage, RoCE and management traffic on one port can be treated differently. One possible deployment:

| Traffic | Example queue | Policies that can be set per queue |
|---|---|---|
| Ordinary TCP | Queue 0 | Buffer limits, scheduling share, optional ECN |
| Storage | Queue 1 | Bandwidth share, queue management |
| RoCE data | Queue 3 | ECN, buffer, scheduling, and PFC matching its priority |
| Management | Queue 7 | Latency and bandwidth protection |

These numbers are examples, not protocol requirements. Storage may itself run over RoCE, so "type of service" and "transport protocol" are not mutually exclusive categories.

### 6.2 Markings on the wire and objects inside the switch

| Concept | Where it lives | Purpose |
|---|---|---|
| PCP | 802.1Q VLAN tag, 3 bits | Link priority 0–7; without a VLAN tag there is no PCP |
| DSCP | Upper 6 bits of the IPv4 ToS / IPv6 Traffic Class byte | IP traffic class, 0–63 |
| ECN | Lower 2 bits of the same byte | ECN capability and congestion marking — not a priority |
| Internal priority | Switch-internal metadata | Class derived from the trusted PCP, DSCP or other rules |
| Priority group (PG) | A common ingress buffer resource | Maps one or more internal priorities to ingress buffer and flow-control resources |
| Traffic class (TC) / queue | Egress scheduling object | Queuing, service share and the related ECN policy |
| PFC priority | One of the 8 priorities on the link | Tells the neighbor which priorities to pause |

```text
PCP / DSCP / classification rules
          ↓
   internal priority
          ├─→ ingress PG / buffer / PFC policy
          └─→ egress TC / queue / ECN / scheduler
```

**PCP 3, priority 3, TC 3 and queue 3 are not automatically the same thing.** A device can be configured that way, or with a different mapping. The *trust* setting decides whether the switch believes PCP, DSCP or other classification results, and remarking can change what the next link sees. Reference: [NVIDIA Cumulus Linux: QoS classification and mapping](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-513/Layer-1-and-Switch-Ports/Quality-of-Service/).

### 6.3 A worked mapping

The example network in these notes uses one lossless class for RoCE data and a separate high-priority class for congestion notifications:

| Traffic | DSCP | Priority | Queue | Treatment |
|---|---|---|---|---|
| RoCE data | 26 | 3 | 3 | ECN marking + PFC (lossless) |
| CNPs (congestion notifications) | 48 | 6 | Strict-priority queue | Served before data |
| Other traffic | Other values | Default class | Default queue | Ordinary, lossy |

On NVIDIA NICs in DSCP-trust mode the default map is *priority = DSCP ÷ 8* (integer division), so 26 → 3 and 48 → 6; the switch must be configured with the same mapping. Where each of these settings lives on hosts and switches is listed in [[roce-configuration-and-troubleshooting_en#4. Settings that must agree|IV.K.06 RoCE Configuration, Bring-up and Troubleshooting, §4]].

### 6.4 Consistency along the path, and the limits of isolation

The classification must mean the same thing on the sending RNIC, on every switch hop and at the receiver: data must land in the intended queue, ECN must act on that traffic, and the PFC priority must match the buffer resources that protect it. One mismatch quietly breaks the chain DSCP → priority → queue → ECN / PFC.

PFC can pause one priority while the others keep flowing, so it is finer than a link-level PAUSE that stops the whole port:

```text
Priority 3 → PAUSE
Priority 0 → continue
Priority 5 → continue
```

But QoS does not remove all sharing. The classes still share the physical link, the internal switching fabric and the shared buffer, and a PFC pause still stops every flow of the paused priority on that link.

CNPs need sensible classification too, so that they do not wait behind large data backlogs. A separate strict-priority class (as above) is common, but the numbers, bandwidth and scheduling should be validated against the device and the overall QoS plan.

## 7. Buffers and queues

### 7.1 A buffer is not a queue

- **Buffer:** the memory that actually holds packets — the packet memory.
- **Queue:** the logical structure that decides which packets wait for the same service and in what order they leave.
- **Queue occupancy:** how much buffer a queue currently uses — counted in bytes, packets, cells or other hardware units.

Think of the buffer as warehouse space and the queue as the line at the loading dock. Several logical queues can share one physical memory, and one packet can count against both an ingress and an egress resource without being stored twice.

### 7.2 What a buffer can and cannot do

A buffer absorbs **short bursts**. It cannot fix a sustained `input rate > output rate`: it only delays the moment it fills up, and a deeper queue adds latency.

A simple fluid model makes this concrete (rates in bit/s, buffers in bytes; packet overhead and scheduling granularity are ignored). While a queue is non-empty and not yet full:

```text
dQ/dt ≈ (R_in − R_out) / 8

Queueing delay ≈ 8 × Q / R_out
Time to fill   ≈ 8 × B_free / (R_in − R_out),   if R_in > R_out
```

`Q` is the backlog in bytes, `R_in` the total input rate of the queue, `R_out` the rate at which it is actually served and `B_free` the free buffer. A queue cannot drop below zero; when it is full, admission limits, drops or other protection take over.

| Scenario | Input | Output | Net growth | Added in 10 μs |
|---|---:|---:|---:|---:|
| 4 × 100G → 100G | 400G | 100G | 300 Gbit/s = 37.5 GB/s | 375 kB |
| 8 × 400G → 400G | 3.2T | 400G | 2.8 Tbit/s = 350 GB/s | 3.5 MB |

(Decimal kB / MB / GB.) Draining 1 MB takes about 20 μs at 400G and 80 μs at 100G — longer if the queue gets only part of the port (§9.4). A reaction time of a few microseconds can therefore mean megabytes of backlog. **A bigger buffer is not automatically better:** it absorbs stronger bursts, but it also allows deeper queues and longer tail latency.

### 7.3 Why shared buffers

Suppose a switch has 32 ports with 8 queues each:

```text
32 × 8 = 256 queues
```

Giving each queue a fixed 2 MB would need `256 × 2 MB = 512 MB`, most of it idle most of the time. A **shared buffer** lets the queues that are congested right now borrow free space, which raises the overall utilization:

```text
           shared packet memory
         ┌──────────────────────┐
         │ data of many queues  │
         └──────────────────────┘
             ↑      ↑      ↑
            Q0     Q1     Q3
```

### 7.4 Risks of sharing, and the controls

Sharing means competition: if one badly congested queue takes 90 MB of a 100 MB shared pool, all other queues together have only 10 MB left. (Illustrative numbers, not a switch specification.) Switches therefore combine several controls so that one queue cannot take everything:

| Control | Purpose |
|---|---|
| Minimum reservation | Guarantees a minimum so other traffic cannot take everything |
| Maximum limit | Caps what a single port, PG or queue may use |
| Dynamic threshold | Sets each queue's allowance from the free space left in the pool |
| Shared pools | Organize shared space for different traffic types and resource domains |
| Headroom | Reserved for data that still arrives after a PFC pause has been sent |
| ECN threshold | Produces feedback before a queue gets too deep |
| PFC XOFF / XON | Pauses before a protected resource runs out, resumes after it drains |

### 7.5 Headroom in the buffer layout

A lossless RoCE priority also needs **headroom**: buffer kept for packets that are still on the wire after the switch has sent a PFC pause.

```text
total buffer
┌───────────────────────────────┐
│ shared buffer: normal queues  │
├───────────────────────────────┤
│ RoCE headroom                 │
└───────────────────────────────┘
```

Headroom may be dedicated or a protected part of the shared pool; what matters is that it is really available when needed and that ordinary traffic cannot use it up. How to size it is covered in [[roce-congestion-control_en#9. PFC: hop-by-hop, per-priority flow control|IV.K.05 RoCE Congestion Control, §9]].

## 8. Head-of-line blocking and virtual output queues

### 8.1 Ingress queues and HOL blocking

Queues do not only exist at the egress. Some architectures also queue at ingress, before the internal switching fabric:

```text
ingress port → ingress buffer / queue → switching fabric → egress queue
```

Suppose one FIFO ingress queue holds:

```text
head  Packet A → Port 8 (congested)
      Packet B → Port 7 (idle)
      Packet C → Port 6 (idle)
```

A cannot move, and B and C cannot overtake it, so traffic to idle ports is blocked as well. This is **HOL (head-of-line) blocking**.

### 8.2 VOQ: one queue per output

A **VOQ (virtual output queue)** design sorts packets at ingress by their future egress port (and possibly by class):

```text
Ingress Port 1
  ├─ VOQ → Port 5
  ├─ VOQ → Port 6 (moving)
  ├─ VOQ → Port 7 (moving)
  └─ VOQ → Port 8 (blocked)
```

When Port 8 is congested, only its VOQ waits; the others can still be served by the internal scheduler:

```text
without VOQ: A blocked → B blocked → C blocked
with VOQ:    Port 8 queue blocked; Port 7 and Port 6 queues continue
```

VOQ keeps one congested output from blocking unrelated outputs. It does not add bandwidth to Port 8, and it does not remove shared-buffer competition, congestion on the ingress link itself, or a PFC pause of a whole priority.

## 9. Schedulers

### 9.1 Why one egress port has several queues

Different kinds of traffic on one port get different queues, which then compete for the same physical egress:

```text
TCP ─────────→ Queue 0 ┐
Storage ─────→ Queue 1 ┤
RoCE ────────→ Queue 3 ┼─→ scheduler ─→ egress port
Management ──→ Queue 7 ┘
```

This lets each queue have its own priority, buffer limit, scheduling, ECN policy and PFC policy. The **scheduler** decides which queue sends next, how much service each queue gets, and whether any queue starves.

### 9.2 Strict priority

With the order `Queue 7 > Queue 3 > Queue 1 > Queue 0`, as long as Queue 7 has packets (and nothing else limits it), it is always served first. High-priority traffic gets low latency; the risk is that lower queues never get to send — **starvation**. Queue numbers do not imply this order by themselves; the scheduler has to be configured that way.

### 9.3 Weighted scheduling

Weights or bandwidth shares let several busy queues all make progress:

| Queue | Example share |
|---|---:|
| Queue 0 | 20% |
| Queue 1 | 20% |
| Queue 3 (RoCE) | 50% |
| Queue 7 | 10% |

RoCE gets more bandwidth, while ordinary TCP can still send. Common methods are WRR (Weighted Round Robin), DRR (Deficit Round Robin) and WFQ (Weighted Fair Queuing); data center switches usually express this as **ETS (Enhanced Transmission Selection, IEEE 802.1Qaz)**, often combined with strict priority for a few classes. Their round-robin, accounting and fairness details differ, so they do not behave identically. With a typical work-conserving scheduler the shares apply under contention and are not hard caps: if the other queues are idle, RoCE can use more. Shaping and policing can change that.

### 9.4 The scheduler sets the capacity congestion control sees

If a 400 Gbit/s port gives the RoCE queue a 50% share under contention, that queue can drain at about 200 Gbit/s. With 300 Gbit/s of RoCE arriving, the RoCE queue grows even though the port is nominally 400G.

```text
QoS classification → buffer / queue resources → effective service rate from the scheduler
                                                        ↓
                                              ECN / PFC trigger conditions
                                                        ↓
                                              DCQCN adjusts sending rates
```

Tuning DCQCN without checking the queue's service share may not fix a throughput problem. RoCE performance depends on QoS, queues, buffers, the scheduler, ECN, PFC and DCQCN together.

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

This is a model for understanding. Real devices may have ingress buffers, egress buffers, shared memory, VOQs or multi-level scheduling, and where ECN is decided and how PFC is counted vary between chips. PFC is typically triggered by **ingress** priority-group / buffer occupancy, not by the egress queue that ECN watches. Reference: [NVIDIA Cumulus Linux: buffer and queue management](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-42/Layer-1-and-Switch-Ports/Buffer-and-Queue-Management/).

## 11. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "DSCP, PCP, TC and queue numbers are naturally the same" | They are different fields and resources, linked only by configured maps |
| "A bigger buffer solves congestion" | It absorbs short bursts; sustained overload needs less input or more capacity, and deep queues add delay |
| "All queues sit at the egress" | Depending on the chip, the backlog may be held or accounted at ingress, at egress or in shared memory |
| "A 400G port gives RoCE 400G" | Under contention, RoCE gets its scheduler share |
| "VOQ adds bandwidth" | It only keeps one congested output from blocking the others |

## 12. Summary

| Term | Meaning | Role |
|---|---|---|
| ASIC | The switch chip | Processes packets at line rate |
| Ingress / egress | Where a packet enters / leaves | Receive / send |
| Switching fabric | Internal high-speed path | Ingress → egress |
| Buffer | Packet memory | Holds data temporarily |
| Queue | Logical waiting line | Orders packets waiting to be sent |
| Shared buffer | Memory shared by many queues | Better buffer utilization |
| Scheduler | Queue arbiter | Decides who sends next |
| Strict priority | Fixed-order scheduling | Highest priority first |
| VOQ | Virtual output queue | Reduces HOL blocking |
| HOL blocking | Head-of-line blocking | A stuck head packet blocks those behind it |

> **A switch parses each packet at ingress, looks up where it goes and classifies it with QoS, moves it through the internal switching fabric to an egress queue, and uses shared buffers and a scheduler to decide when it leaves. When several inputs compete for limited egress bandwidth, queues build up. VOQs reduce head-of-line blocking; ECN, DCQCN and PFC are congestion control mechanisms that work on top of these queues and buffers.**
