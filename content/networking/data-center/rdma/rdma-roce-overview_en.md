---
title: "IV.K.01 RDMA and RoCE Overview: From Remote Memory Access to an Ethernet Fabric"
permalink: infra/rdma_and_roce/rdma_roce_overview_en
---

[[rdma-roce-overview_zh|IV.K.01 中文版]] · [[networking/data-center/rdma/index|IV.K.00 RDMA over Ethernet]]

This page is the entry point to the RDMA notes in [[networking/data-center/index|IV.J–K.– data center networking]]. It shows which note answers which question, lays out the big picture (which part does what, in which layer), and then ties everything together by following one RDMA WRITE from the sender's memory to the receiver's memory. Each topic note can be read on its own and links to the others where it needs them.

## 1. Scope and example conventions

- The notes focus on **RoCEv2** (RDMA over Converged Ethernet, version 2) with **RC (Reliable Connected)** queue pairs and a hardware **RNIC** (RDMA-capable network card). InfiniBand, other queue pair types and other devices share many ideas but differ in the details.
- Queue numbers, rates, percentages and buffer sizes illustrate mechanisms. They are not a configuration template: real thresholds depend on the switch chip, the NIC and measurement.
- Linux examples use the rdma-core tools (`ibv_*`, `rdma`, `rping`, perftest) and NVIDIA ConnectX NICs with the `mlx5` driver.

All notes share one set of example values:

| Item | Example value |
|---|---|
| Sender (requester) | Server A |
| Receiver (responder) | Server B |
| Link speed | 400 Gbit/s; some examples use 100 Gbit/s |
| RoCE data class | DSCP 26 → switch priority 3 → queue 3; PFC on priority 3 only |
| CNP class | DSCP 48 → priority 6, strict-priority queue |
| MTU | Host interface 9000 B, switch port ≥ 9216 B, RDMA path MTU 4096 B |
| Example operation | RDMA WRITE of 4096 B from A's address `0xAAAA` to B's address `0xBBBB` |
| Example hardware | NVIDIA ConnectX NICs (`mlx5` driver), FS N9550-64D switch |

CNP DSCP 48 / priority 6, the MTUs and the GID index handling are common NVIDIA RoCE defaults; confirm them on your own hosts and switch.

## 2. Map of the notes and reading order

| Order | Note | Questions it answers |
|---|---|---|
| 1 | This page | What are the parts of an RDMA network? Which layer does what? What happens during one RDMA WRITE, end to end? |
| 2 | [[rdma-programming-model_en\|IV.K.03 The RDMA Programming Model]] | How does an application read and write remote memory? What are QPs, MRs, keys and CQs? When is an operation really "done"? |
| 3 | [[roce-protocol-and-packet-format_en\|IV.K.04 RoCE Protocol and Packet Format]] | How do InfiniBand, RoCEv1, RoCEv2 and iWARP differ? What is inside a RoCEv2 packet? Why UDP, and where does reliability live? |
| 4 | [[ethernet-switch-internals_en\|IV.J.01 Inside an Ethernet Switch]] | What happens to a packet inside a switch? How do QoS, buffers, queues and schedulers work? What are HOL blocking and VOQs? |
| 5 | [[data-center-fabric_en\|IV.J.02 Data Center Fabric]] | Why leaf-spine? How does ECMP spread traffic? What do oversubscription, hotspots and incast mean for AI/HPC? |
| 6 | [[roce-congestion-control_en\|IV.K.05 RoCE Congestion Control]] | How do ECN, CNP and DCQCN slow senders down? What does PFC do, and what does it cost? Lossless or lossy? |
| 7 | [[roce-configuration-and-troubleshooting_en\|IV.K.06 RoCE Configuration, Bring-up and Troubleshooting]] | Which settings must agree on hosts and switches? In what order should a new setup be tested? Which counters show what? |

Notes 2–3 are about the endpoints, 4–5 about the network, 6 about how endpoints and network cooperate under congestion, and 7 about putting it all into practice. On a first read, go in order.

## 3. The big picture

### 3.1 Three separate problems

| Area | Question it answers | Main mechanisms |
|---|---|---|
| RDMA endpoint | How does an application read or write remote memory? Who may access what? When is an operation complete? | Verbs, QP, MR, CQ, RNIC, DMA |
| Network data path | How does a packet reach the peer? Where does it wait? How is bandwidth shared? | Ethernet/IP, lookup, QoS, buffers, queues, schedulers, leaf-spine, ECMP |
| Congestion feedback and protection | When the network cannot keep up, how is the input reduced, and how is buffer overflow avoided? | ECN, CNP, DCQCN, PFC, headroom |

The three depend on each other but have different jobs: a bigger buffer does not add link capacity, PFC does not perform any memory access, and UDP does not provide RC's reliability.

### 3.2 RoCE: reuse plus adaptation

InfiniBand (IB) already offered RDMA with low latency and hardware offload, but it is a separate network with its own adapters, switches and management. Data centers already run Ethernet and IP, with mature switches, routing, QoS, ECMP and operations. RoCE connects the two: it **keeps the RDMA programming model and the IB transport semantics, and runs them over Ethernet**; RoCEv2 adds UDP/IP so the traffic can be routed across a Layer 3 fabric. Applications keep using the same software (`PyTorch → NCCL → RDMA`, or `MPI → verbs`).

> **RoCE = RDMA communication semantics + Ethernet/IP network infrastructure + a thin adaptation layer between them.** InfiniBand designs a network for RDMA; RoCE adapts RDMA to an existing Ethernet network.

What exactly is reused and what is new: [[roce-protocol-and-packet-format_en|IV.K.04 RoCE Protocol and Packet Format]].

### 3.3 The full stack

| Layer | Representative objects or mechanisms | Main job |
|---|---|---|
| Application | MPI, NCCL, UCX, distributed storage, databases | Organize communication and computation |
| API | `ibv_reg_mr()`, `ibv_create_qp()`, `ibv_post_send()`, `ibv_post_recv()`, `ibv_poll_cq()` | Manage resources, post operations, collect completions |
| RDMA objects | PD, MR, QP, CQ, WQE | Hold permissions, queues and connection state |
| RDMA transport | For RC: sequence numbers, acknowledgements, retries, ordering, operation semantics | Execute RDMA operations between two endpoints |
| RoCEv2 encapsulation | UDP, destination port 4791 | Carry the RDMA transport over IP; provide entropy for flow hashing |
| IP | IPv4/IPv6, DSCP, ECN, routing | Routing, traffic-class marking, congestion marking |
| Ethernet | MAC, optional VLAN/PCP, optional PFC | Link delivery and hop-by-hop flow control |
| Fabric | Leaf-spine, ECMP, switch chips, queues, buffers, schedulers | Carry and forward traffic; share network resources |

```mermaid
flowchart TB
    A["Application: NCCL / MPI / storage / DB"] --> B["RDMA verbs: MR / QP / CQ"]
    B --> C["Sender RNIC: DMA + RDMA transport"]
    C --> D["RoCEv2: UDP / IP / Ethernet"]
    D --> E["Ethernet fabric: forwarding + QoS + queues / buffers + scheduler"]
    E --> F["Receiver RNIC: permission check + DMA"]
    F --> G["Remote registered memory"]
    E -. "ECN CE mark travels with the data" .-> F
    F -. "CNP: end-to-end feedback" .-> C
    E -. "PFC: pause one priority on the adjacent upstream" .-> H["Adjacent upstream RNIC or switch"]
```

### 3.4 Who does what

| The RNIC (endpoint) handles | The network (switches) handles |
|---|---|
| RDMA semantics: QPs, MRs, keys, READ / WRITE / SEND / atomics | Ethernet forwarding and IP routing |
| Local DMA and remote memory access | Classification, buffers, queues, scheduling |
| Transport state, reliability, ordering, completions | ECN marking and PFC hop-by-hop flow control |
| Reacting to congestion: CNP generation, rate control | Multipath (ECMP) over a leaf-spine topology |

A switch forwarding RoCEv2 does not need to know whether a remote address is valid, whether an `rkey` is correct, or whether a packet belongs to a READ or a WRITE. **The network keeps doing what networks are good at; the RNIC does the RDMA-specific work.**

### 3.5 The whole path on one page

The A3 poster draws the same system with concrete settings: Computer A writes into Computer B's memory through one switch, with RoCE data in DSCP 26 → priority 3 → queue 3 and CNPs in DSCP 48 → priority 6.

![IV.K.02 RoCEv2 RDMA network — how it all fits together (A3 poster)](rdma_network_a3.svg)

Printable version: [IV.K.07 rdma_network_a3.pdf](rdma_network_a3.pdf). The tags **S1–S8** mark settings that must agree on every box that carries them, and the numbers **1–13** are bring-up checks; both are explained in [[roce-configuration-and-troubleshooting_en|IV.K.06 RoCE Configuration, Bring-up and Troubleshooting]].

## 4. One RDMA WRITE, end to end

Server A uses an RC queue pair to write 4096 bytes from its memory into a buffer that Server B has registered and shared. The 15 steps follow the data; ECN marking and PFC are conditional branches, and several switch actions can happen in parallel inside the chip.

| Step | Who | What happens | Details |
|---|---|---|---|
| 1. Prepare memory | A and B: applications, drivers | B registers a memory region (MR) that allows remote write; A registers its source buffer | [[rdma-programming-model_en#3. Memory registration and access rights\|IV.K.03 Programming model §3]] |
| 2. Set up the connection | Both applications; RDMA_CM or their own channel | Create PD, CQ and QP; bring the RC QP to the ready-to-send state; exchange B's buffer address, length and `rkey` | [[rdma-programming-model_en#6. Queue pairs and connection setup\|IV.K.03 Programming model §6]] |
| 3. Post the WRITE | A's application | `ibv_post_send()` with a local SGE, opcode `IBV_WR_RDMA_WRITE`, remote address, length and `rkey` | [[rdma-programming-model_en#4. Operations\|IV.K.03 Programming model §4]] |
| 4. Into the send queue | Verbs provider, A's RNIC | The request becomes a WQE in the send queue; a doorbell tells the RNIC there is new work | [[rdma-programming-model_en#2. Core objects\|IV.K.03 Programming model §2]] |
| 5. Read local data | A's RNIC | DMA-reads the payload from A's memory; the CPU does not copy it | [[rdma-programming-model_en#1. Why RDMA lowers CPU cost\|IV.K.03 Programming model §1]] |
| 6. Build transport packets | A's RNIC | Builds the IB transport headers (BTH with QP and packet sequence number, RETH with address, `rkey` and length) and splits the message to the path MTU | [[roce-protocol-and-packet-format_en#5. RoCEv2: the packet, field by field\|IV.K.04 Protocol §5]] |
| 7. RoCEv2 encapsulation | A's RNIC | Adds UDP (destination port 4791), IP (DSCP 26 + ECT) and Ethernet headers | [[roce-protocol-and-packet-format_en#5. RoCEv2: the packet, field by field\|IV.K.04 Protocol §5]] |
| 8. Enter the switch | Switch ingress | Parses the Ethernet / IP / UDP headers and looks up the next hop | [[ethernet-switch-internals_en#3. Parsing and the two decisions\|IV.J.01 Switch §3]] |
| 9. Classify and queue | Switch | Trusts DSCP 26 → priority 3 → queue 3; buffer admission; the scheduler serves the queue | [[ethernet-switch-internals_en#6. QoS: classification, priorities and queues\|IV.J.01 Switch §6–§9]] |
| 10. Pick a path | Switch forwarding | ECMP hashes the 5-tuple, including the UDP source port, to choose an uplink / spine | [[data-center-fabric_en#3. ECMP: using the parallel paths\|IV.J.02 Fabric §3]] |
| 11. Congestion branch | Congestion point (CP) | If queue 3 is deep enough, the switch sets the ECN bits to CE and still forwards the packet | [[roce-congestion-control_en#4. ECN: mark before dropping\|IV.K.05 Congestion control §4]] |
| 12. Buffer-protection branch | The congested switch | If PFC is enabled and XOFF is reached, it pauses priority 3 on the upstream link; headroom catches the bytes already in flight | [[roce-congestion-control_en#9. PFC: hop-by-hop, per-priority flow control\|IV.K.05 Congestion control §9]] |
| 13. Receive | B's RNIC | Strips Ethernet / IP / UDP, finds the destination QP, checks the packet sequence | [[roce-protocol-and-packet-format_en#5. RoCEv2: the packet, field by field\|IV.K.04 Protocol §5]] |
| 14. Check and write | B's RNIC | Checks MR, `rkey`, permission and address range, then DMA-writes the payload into B's memory; RC acknowledges | [[rdma-programming-model_en#3. Memory registration and access rights\|IV.K.03 Programming model §3]] |
| 15. Complete | A's RNIC and application; B's application protocol | A gets a completion if it asked for one; a plain WRITE gives B's application no completion, so the application protocol must tell B | [[rdma-programming-model_en#7. Completions and when an operation is done\|IV.K.03 Programming model §7]] |

The work request in step 3 can be read as:

```text
Opcode         = RDMA_WRITE
Local address  = 0xAAAA     (inside A's registered source buffer)
Local lkey     = key of A's MR
Length         = 4096 bytes
Remote address = 0xBBBB     (inside B's registered buffer)
Remote rkey    = key that B shared with A
```

The addresses are illustrative; a real access must fall inside a valid registered range.

### 4.1 Three paths: data, feedback and pause

```text
Data path:
A memory → A RNIC → RoCEv2 → leaf / spine → B RNIC → B memory

End-to-end feedback:
congested queue → packet marked CE → B RNIC → CNP → A RNIC → lower sending rate

Hop-by-hop protection:
protected buffer near its limit → PFC → adjacent upstream pauses that priority
                                       ↓
                       headroom absorbs the bytes already in flight
```

The three paths work together but do not replace each other. A packet can arrive and complete normally and still trigger a CNP; a CNP does not mean the WRITE failed. A PFC pause is neither an RDMA acknowledgement nor a completion.

### 4.2 As a sequence diagram

```mermaid
sequenceDiagram
    participant AppA as A application
    participant NA as A RNIC (RP)
    participant SW as Fabric (CP)
    participant NB as B RNIC (NP)
    participant MemB as B registered memory
    AppA->>NA: Post WRITE work request (address, length, key)
    NA->>NA: DMA-read A's memory, build and encapsulate packets
    NA->>SW: RoCEv2 DATA
    opt queue meets the ECN marking condition
        SW->>SW: set ECN to CE
    end
    SW->>NB: DATA (possibly CE-marked)
    NB->>NB: check QP, sequence, rkey, range
    NB->>MemB: DMA write
    NB-->>NA: RC acknowledgement (simplified)
    opt CE seen and the CNP rules allow one
        NB-->>NA: CNP
        NA->>NA: lower the rate for later packets
    end
    NA-->>AppA: completion, if one was requested
    Note over NB,MemB: a plain WRITE creates no completion for B's application
```

The order of the acknowledgement and the CNP is only illustrative; they do different jobs, and their timing depends on the devices.

## 5. Memory aids

### 5.1 The highway analogy

| Network concept | Analogy | Where the analogy stops |
|---|---|---|
| Buffer | Temporary parking space | Limited; cannot hold excess traffic forever |
| Queue | Cars waiting to pass | The longer the line, the longer the wait |
| QoS | Sorting vehicles into lanes | Lanes may still share one exit |
| Scheduler | Decides which lane goes next, and how often | Always favoring one lane starves the others |
| ECN | Congestion warning sign | Only a signal; it does not reduce traffic by itself |
| CNP | Passing the warning back to the on-ramp | The message takes time too |
| DCQCN | Drivers at the on-ramp slow down | Must balance utilization against congestion |
| PFC | A red light for one class of vehicle on the previous road segment | Stops the whole class, not one destination |
| Headroom | Space for the cars already past the light when it turned red | Must be reserved in advance |

### 5.2 The whole chain

```text
Application needs remote memory access
  → verbs + QP / MR / CQ
  → RNIC runs the RDMA transport and DMA
  → RoCEv2 carries it in UDP / IP / Ethernet
  → leaf-spine + ECMP provide the paths
  → QoS maps packets to buffers / queues; the scheduler shares the egress
  → input above the service rate builds a backlog
      ├─ ECN → CNP → DCQCN → the sender slows down
      └─ if needed, PFC → the adjacent upstream pauses; headroom absorbs the rest
  → the receiving RNIC checks permissions and writes the target memory
  → completions are reported per the operation's semantics; applications synchronize
```

### 5.3 In one sentence

> **RoCE keeps RDMA's verbs, queue pairs, memory registration, READ/WRITE operations and IB transport semantics, and carries them over Ethernet — routed through UDP/IP in RoCEv2. The network keeps using its existing QoS, queues, buffers, ECN, PFC, ECMP and leaf-spine designs, while the RNIC turns the network's congestion signals into CNPs and endpoint rate control. The result is RDMA with low CPU overhead, low latency and high throughput that scales across large Layer 3 Ethernet data centers.**

## 6. Glossary

| Abbreviation | Full name | Meaning | Explained in |
|---|---|---|---|
| RDMA | Remote Direct Memory Access | A NIC moves data between registered memories without per-byte CPU copies | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| RoCE | RDMA over Converged Ethernet | RDMA carried over Ethernet; RoCEv2 over UDP/IP | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| IB / IBTA | InfiniBand / InfiniBand Trade Association | A network designed for RDMA / the body that specifies it | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| iWARP | Internet Wide Area RDMA Protocol | RDMA over TCP/IP | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| HCA / RNIC | Host Channel Adapter / RDMA-capable NIC | The adapter that executes RDMA (IB / Ethernet naming) | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| Verbs | — | The RDMA resource and operation API (libibverbs) | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| DMA | Direct Memory Access | A device reads or writes host memory by itself | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| PD / MR | Protection Domain / Memory Region | Resource grouping / registered memory with access rights | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| lkey / rkey | Local key / remote key | Access identifiers for local and remote use of an MR | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| QP / SQ / RQ | Queue Pair / Send Queue / Receive Queue | The communication endpoint and its two work queues | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| WR / WQE / SGE | Work Request / Work Queue Element / Scatter-Gather Element | An operation request, its device form, one piece of local buffer | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| CQ / CQE / WC | Completion Queue / Completion Queue Entry / Work Completion | Where completions land / one completion record / its verbs view | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| RC / UC / UD | Reliable Connected / Unreliable Connected / Unreliable Datagram | Queue pair transport service types | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| RDMA_CM | RDMA Communication Manager | Library (librdmacm) that sets up RDMA connections by IP address | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| ODP | On-Demand Paging | Memory registration without pinning every page up front | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| RNR | Receiver Not Ready | A SEND arrived but no receive request was posted | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| GPUDirect RDMA | — | The RNIC reads and writes GPU memory directly | [[rdma-programming-model_en\|IV.K.03 Programming model]] |
| GID | Global Identifier | RDMA port address; for RoCEv2 derived from the interface's IP | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| BTH / RETH | Base Transport Header / RDMA Extended Transport Header | IB transport headers inside a RoCE packet | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| PSN | Packet Sequence Number | Orders a QP's packets and reveals missing ones | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| ICRC / FCS | Invariant CRC / Frame Check Sequence | End-to-end / per-link checksums | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| ToS | Type of Service | The IPv4 byte that holds DSCP and ECN | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| MTU | Maximum Transmission Unit | Largest packet a link (or RDMA path) carries | [[roce-protocol-and-packet-format_en\|IV.K.04 Protocol]] |
| ASIC | Application-Specific Integrated Circuit | The chip that forwards packets in a switch | [[ethernet-switch-internals_en\|IV.J.01 Switch]] |
| QoS | Quality of Service | Classifying traffic and giving each class its own resources | [[ethernet-switch-internals_en\|IV.J.01 Switch]] |
| PCP / DSCP | Priority Code Point / Differentiated Services Code Point | 3-bit VLAN priority / 6-bit IP traffic class | [[ethernet-switch-internals_en\|IV.J.01 Switch]] |
| PG / TC | Priority Group / Traffic Class | Ingress buffer group / egress queue class | [[ethernet-switch-internals_en\|IV.J.01 Switch]] |
| HOL | Head-of-Line blocking | A stuck packet at the head blocks those behind it | [[ethernet-switch-internals_en\|IV.J.01 Switch]] |
| VOQ | Virtual Output Queue | One ingress queue per output, to avoid HOL blocking | [[ethernet-switch-internals_en\|IV.J.01 Switch]] |
| WRR / DRR / WFQ | Weighted Round Robin / Deficit Round Robin / Weighted Fair Queuing | Weighted schedulers | [[ethernet-switch-internals_en\|IV.J.01 Switch]] |
| ETS | Enhanced Transmission Selection | IEEE 802.1Qaz bandwidth sharing between traffic classes | [[ethernet-switch-internals_en\|IV.J.01 Switch]] |
| ECMP | Equal-Cost Multi-Path | Spreads flows over equal-cost paths | [[data-center-fabric_en\|IV.J.02 Fabric]] |
| Leaf / Spine | — | Switch that connects servers / switch that connects leaves | [[data-center-fabric_en\|IV.J.02 Fabric]] |
| Incast | — | Many senders converge on one receiver at once | [[data-center-fabric_en\|IV.J.02 Fabric]] |
| BDP | Bandwidth-Delay Product | Data in flight needed to keep a path busy | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |
| ECN / ECT / CE | Explicit Congestion Notification / ECN-Capable Transport / Congestion Experienced | IP congestion signaling and its codepoints | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |
| CNP | Congestion Notification Packet | Receiver-to-sender congestion feedback in RoCE | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |
| DCQCN | Data Center Quantized Congestion Notification | A rate-based congestion control for RoCE | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |
| CP / NP / RP | Congestion Point / Notification Point / Reaction Point | Switch, receiver and sender roles in DCQCN | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |
| Kmin / Kmax | — | ECN marking thresholds: start marking / mark every packet | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |
| PFC | Priority-based Flow Control | Per-priority, hop-by-hop pause (IEEE 802.1Qbb) | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |
| XOFF / XON | — | Pause / resume thresholds of PFC | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |
| DCB | Data Center Bridging | IEEE Ethernet extensions that include PFC and ETS | [[roce-congestion-control_en\|IV.K.05 Congestion control]] |

---

These notes were reorganized on 2026-12-03 from four earlier notes — `RoCE.md`, `Switch.md`, `PFC+DCQCN.md` and `RoCE_RDMA.md` (which had already merged the first three into one long document) — and the A3 poster `rdma_network_a3.svg` / `rdma_network_a3.pdf`. The content is split by topic and provided in English and Chinese.
