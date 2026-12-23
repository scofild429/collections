---
title: "IV-L-01 RDMA and RoCE"
permalink: infra/rdma_and_roce/rdma_roce_overview_en
---

[[rdma-roce-overview_zh|IV-L-01 中文版]] · [[networking/rdma/index|IV-L RDMA over Ethernet]]

Normally, when one computer sends data to another, the processors (CPUs) on both sides do a lot of copying and bookkeeping. **RDMA** (Remote Direct Memory Access) lets the network card write straight into the other computer's memory, without bothering either CPU. That makes it very fast, which is why AI and supercomputing clusters rely on it. **RoCE** is RDMA carried over ordinary Ethernet.

This page is the way into the RDMA notes in [[networking/index|IV Networking]]. It shows which note answers which question, lays out the big picture (which part does what, and at which layer), then ties it all together by following one RDMA WRITE from the sender's memory to the receiver's memory. Each note can be read on its own and links to the others where needed.

## 1. Scope and example conventions

- The notes focus on **RoCEv2** (RDMA over Converged Ethernet, version 2) with **RC (Reliable Connected)** connections (queue pairs) and a hardware **RNIC** (a network card that can do RDMA). InfiniBand, other connection types and other devices share many ideas but differ in the details.
- Queue numbers, speeds, percentages and buffer sizes are there to explain how things work. They're not settings to copy: real limits depend on the switch chip, the network card and measurement.
- Linux examples use the rdma-core tools (`ibv_*`, `rdma`, `rping`, perftest) and NVIDIA ConnectX network cards with the `mlx5` driver.

All the notes use the same example values:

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

CNP DSCP 48 / priority 6, the MTUs and the GID index handling are common NVIDIA RoCE defaults; check them on your own machines and switch.

## 2. Map of the notes and reading order

| Order | Note | Questions it answers |
|---|---|---|
| 1 | This page | What are the parts of an RDMA network? Which layer does what? What happens during one RDMA WRITE, from start to finish? |
| 2 | [[rdma-programming-model_en\|IV-L-03 The RDMA Programming Model]] | How does an application read and write remote memory? What are QPs, MRs, keys and CQs? When is an operation really "done"? |
| 3 | [[roce-protocol-and-packet-format_en\|IV-L-04 RoCE Protocol and Packet Format]] | How do InfiniBand, RoCEv1, RoCEv2 and iWARP differ? What is inside a RoCEv2 packet? Why UDP, and where does reliability live? |
| 4 | [[ethernet-switch-internals_en\|IV-K-01 Inside an Ethernet Switch]] | What happens to a packet inside a switch? How do QoS, buffers, queues and schedulers work? What are HOL blocking and VOQs? |
| 5 | [[data-center-fabric_en\|IV-K-02 Data Center Fabric]] | Why leaf-spine? How does ECMP spread traffic? What do oversubscription, hotspots and incast mean for AI/HPC? |
| 6 | [[roce-congestion-control_en\|IV-L-05 RoCE Congestion Control]] | How do ECN, CNP and DCQCN slow senders down? What does PFC do, and what does it cost? Lossless or lossy? |
| 7 | [[roce-configuration-and-troubleshooting_en\|IV-L-06 RoCE Configuration, Bring-up and Troubleshooting]] | Which settings must agree on hosts and switches? In what order should a new setup be tested? Which counters show what? |

Notes 2–3 are about the two computers at the ends, 4–5 about the network in between, 6 about how they work together when traffic jams up, and 7 about putting it all into practice. The first time through, read them in order.

## 3. The big picture

### 3.1 Three separate problems

| Area | Question it answers | Main mechanisms |
|---|---|---|
| The computers at each end | How does a program read or write another computer's memory? Who may access what? When is an operation finished? | Verbs, QP, MR, CQ, RNIC, DMA |
| The network in between | How does a packet reach the other side? Where does it wait? How is bandwidth shared? | Ethernet/IP, lookup, QoS, buffers, queues, schedulers, leaf-spine, ECMP |
| Warnings and protection when traffic jams | When the network can't keep up, how do senders slow down, and how is memory overflow avoided? | ECN, CNP, DCQCN, PFC, headroom |

The three depend on each other but have different jobs: a bigger buffer doesn't add link capacity, PFC doesn't touch memory, and UDP doesn't provide RC's reliability.

### 3.2 RoCE: reuse plus adaptation

InfiniBand (IB) already offered RDMA with short delays and the work done in hardware, but it's a separate kind of network with its own cards, switches and management. Data centers already run Ethernet and IP, with well-proven switches, routing, QoS, ECMP and ways of running things. RoCE joins the two: it **keeps RDMA's way of programming and InfiniBand's rules for delivering data, and runs them over Ethernet**. RoCEv2 adds UDP/IP so the traffic can be routed across a routed (Layer 3) network. Programs keep using the same software (`PyTorch → NCCL → RDMA`, or `MPI → verbs`).

> **RoCE = RDMA's way of communicating + Ethernet/IP networks + a thin adapter layer between them.** InfiniBand builds a network for RDMA; RoCE fits RDMA onto an Ethernet network you already have.

What exactly is reused and what is new: [[roce-protocol-and-packet-format_en|IV-L-04 RoCE Protocol and Packet Format]].

### 3.3 The full stack

| Layer | Representative objects or mechanisms | Main job |
|---|---|---|
| Application | MPI, NCCL, UCX, shared storage, databases | Organize the communication and the calculations |
| Programming interface (API) | `ibv_reg_mr()`, `ibv_create_qp()`, `ibv_post_send()`, `ibv_post_recv()`, `ibv_poll_cq()` | Set things up, hand over jobs, collect "done" notices |
| RDMA objects | PD, MR, QP, CQ, WQE | Hold permissions, queues and connection state |
| RDMA transport | For RC: sequence numbers, acknowledgements, resending, ordering, what each operation means | Carry out RDMA operations between the two ends |
| RoCEv2 wrapping | UDP, destination port 4791 | Carry RDMA over IP; give the path-picking hash some variety (entropy) |
| IP | IPv4/IPv6, DSCP, ECN, routing | Routing, marking the traffic class, marking congestion |
| Ethernet | MAC, optional VLAN/PCP, optional PFC | Delivery over each link, and pausing link by link |
| Fabric | Leaf-spine, ECMP, switch chips, queues, buffers, schedulers | Carry and pass on traffic; share the network |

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

| The RDMA network card (RNIC) at each end handles | The network (switches) handles |
|---|---|
| What RDMA means: QPs, MRs, keys, READ / WRITE / SEND / atomics | Ethernet forwarding and IP routing |
| Reading and writing memory directly (DMA), locally and for the other side | Sorting traffic, buffers, queues, turn-taking |
| Connection state, reliability, ordering, "done" notices | ECN marking and PFC pausing, link by link |
| Reacting to congestion: sending CNPs, slowing down | Using several paths (ECMP) over a leaf-spine layout |

A switch passing on RoCEv2 doesn't need to know whether a memory address is valid, whether an `rkey` is right, or whether a packet is part of a READ or a WRITE. **The network keeps doing what networks are good at; the RNIC does the RDMA-specific work.**

### 3.5 The whole path on one page

The A3 poster draws the same system with real settings: Computer A writes into Computer B's memory through one switch, with RoCE data in DSCP 26 → priority 3 → queue 3 and CNPs in DSCP 48 → priority 6.

![IV-L-02 RoCEv2 RDMA network — how it all fits together (A3 poster)](rdma_network_a3.svg)

Printable version: [IV-L-07 rdma_network_a3.pdf](rdma_network_a3.pdf). The tags **S1–S8** mark settings that must agree on every box that has them, and the numbers **1–13** are checks for getting a new setup running; both are explained in [[roce-configuration-and-troubleshooting_en|IV-L-06 RoCE Configuration, Bring-up and Troubleshooting]].

## 4. One RDMA WRITE, end to end

Server A uses a reliable connection (an RC queue pair) to write 4096 bytes from its memory into a piece of memory that Server B has registered and shared. The 15 steps follow the data; ECN marking and PFC only happen if there's congestion, and several switch actions can happen at the same time inside the chip.

| Step | Who | What happens | Details |
|---|---|---|---|
| 1. Prepare memory | A and B: programs, drivers | B registers a memory region (MR) that others may write into; A registers the memory it will send from | [[rdma-programming-model_en#3. Memory registration and access rights\|IV-L-03 Programming model §3]] |
| 2. Set up the connection | Both programs; RDMA_CM or their own channel | Create PD, CQ and QP; get the RC QP ready to send; swap B's memory address, length and `rkey` (its access key) | [[rdma-programming-model_en#6. Queue pairs and connection setup\|IV-L-03 Programming model §6]] |
| 3. Hand over the WRITE | A's program | `ibv_post_send()` with a local SGE, opcode `IBV_WR_RDMA_WRITE`, the remote address, length and `rkey` | [[rdma-programming-model_en#4. Operations\|IV-L-03 Programming model §4]] |
| 4. Into the send queue | The verbs library, A's RNIC | The request becomes a WQE in the send queue; a "doorbell" tells the RNIC there's new work | [[rdma-programming-model_en#2. Core objects\|IV-L-03 Programming model §2]] |
| 5. Read the local data | A's RNIC | Reads the data straight from A's memory (DMA); the CPU doesn't copy it | [[rdma-programming-model_en#1. Why RDMA lowers CPU cost\|IV-L-03 Programming model §1]] |
| 6. Build the packets | A's RNIC | Builds the InfiniBand headers (BTH with the QP and packet sequence number, RETH with address, `rkey` and length) and cuts the message to the path MTU | [[roce-protocol-and-packet-format_en#5. RoCEv2: the packet, field by field\|IV-L-04 Protocol §5]] |
| 7. RoCEv2 wrapping | A's RNIC | Adds UDP (destination port 4791), IP (DSCP 26 + ECT) and Ethernet headers | [[roce-protocol-and-packet-format_en#5. RoCEv2: the packet, field by field\|IV-L-04 Protocol §5]] |
| 8. Into the switch | Switch, way in | Reads the Ethernet / IP / UDP headers and looks up the next hop | [[ethernet-switch-internals_en#3. Parsing and the two decisions\|IV-K-01 Switch §3]] |
| 9. Sort and queue | Switch | Trusts DSCP 26 → priority 3 → queue 3; checks there's memory for it; the scheduler serves the queue | [[ethernet-switch-internals_en#6. QoS: classification, priorities and queues\|IV-K-01 Switch §6–§9]] |
| 10. Pick a path | Switch forwarding | ECMP hashes the address and port details, including the UDP sender port, to choose an uplink / spine | [[data-center-fabric_en#3. ECMP: using the parallel paths\|IV-K-02 Fabric §3]] |
| 11. If congested: warn | Congestion point (CP) | If queue 3 is long enough, the switch sets the ECN bits to CE ("congestion experienced") and still passes the packet on | [[roce-congestion-control_en#4. ECN: mark before dropping\|IV-L-05 Congestion control §4]] |
| 12. If memory runs low: pause | The jammed switch | If PFC is on and XOFF is reached, it pauses priority 3 on the link it's coming from; headroom catches the bytes already on their way | [[roce-congestion-control_en#9. PFC: hop-by-hop, per-priority flow control\|IV-L-05 Congestion control §9]] |
| 13. Receive | B's RNIC | Removes Ethernet / IP / UDP, finds the destination QP, checks the packet order | [[roce-protocol-and-packet-format_en#5. RoCEv2: the packet, field by field\|IV-L-04 Protocol §5]] |
| 14. Check and write | B's RNIC | Checks MR, `rkey`, permission and address range, then writes the data straight into B's memory (DMA); RC sends an acknowledgement | [[rdma-programming-model_en#3. Memory registration and access rights\|IV-L-03 Programming model §3]] |
| 15. Done | A's RNIC and program; B's program logic | A gets a "done" notice (completion) if it asked for one; a plain WRITE gives B's program no notice, so the programs must agree on another way to tell B | [[rdma-programming-model_en#7. Completions and when an operation is done\|IV-L-03 Programming model §7]] |

The request in step 3 reads like this:

```text
Opcode         = RDMA_WRITE
Local address  = 0xAAAA     (inside A's registered source buffer)
Local lkey     = key of A's MR
Length         = 4096 bytes
Remote address = 0xBBBB     (inside B's registered buffer)
Remote rkey    = key that B shared with A
```

The addresses are examples; a real access must fall inside a registered memory range.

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

The three paths work together but don't replace each other. A packet can arrive and finish normally and still trigger a CNP; a CNP doesn't mean the WRITE failed. A PFC pause is neither an RDMA acknowledgement nor a "done" notice.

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

The order of the acknowledgement and the CNP is only an example; they do different jobs, and their timing depends on the devices.

## 5. Memory aids

### 5.1 The highway analogy

| Network concept | Analogy | Where the analogy stops |
|---|---|---|
| Buffer | Temporary parking space | Limited; can't hold extra traffic forever |
| Queue | Cars waiting to get through | The longer the line, the longer the wait |
| QoS | Sorting vehicles into lanes | Lanes may still share one exit |
| Scheduler | Decides which lane goes next, and how often | Always favoring one lane leaves the others stuck |
| ECN | A "traffic jam ahead" sign | Only a warning; it doesn't reduce traffic by itself |
| CNP | Passing the warning back to the on-ramp | The message takes time too |
| DCQCN | Drivers at the on-ramp slow down | Has to balance using the road fully against causing jams |
| PFC | A red light for one kind of vehicle on the road before | Stops all of that kind, not just those heading for the jam |
| Headroom | Room for the cars already past the light when it turned red | Has to be set aside in advance |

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

> **RoCE keeps RDMA's programming interface (verbs), queue pairs, memory registration, READ/WRITE operations and InfiniBand's delivery rules, and carries them over Ethernet, routed through UDP/IP in RoCEv2. The network keeps using its usual QoS, queues, buffers, ECN, PFC, ECMP and leaf-spine designs, while the RDMA network card turns the network's congestion warnings into CNPs and slows the sender down. The result is RDMA that barely uses the CPU, with short delays and high speed, across large routed Ethernet data centers.**

## 6. Glossary

| Abbreviation | Full name | Meaning | Explained in |
|---|---|---|---|
| RDMA | Remote Direct Memory Access | A network card moves data between registered memory on two machines, without the CPU copying it | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| RoCE | RDMA over Converged Ethernet | RDMA carried over Ethernet; RoCEv2 over UDP/IP | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| IB / IBTA | InfiniBand / InfiniBand Trade Association | A network built for RDMA / the group that writes its standard | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| iWARP | Internet Wide Area RDMA Protocol | RDMA over TCP/IP | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| HCA / RNIC | Host Channel Adapter / RDMA-capable NIC | The network card that does RDMA (InfiniBand / Ethernet name) | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| Verbs | — | The RDMA programming interface for setting things up and doing operations (libibverbs) | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| DMA | Direct Memory Access | A device reads or writes the computer's memory by itself | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| PD / MR | Protection Domain / Memory Region | A group of resources / registered memory with access rights | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| lkey / rkey | Local key / remote key | Access keys for using an MR locally and from the other side | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| QP / SQ / RQ | Queue Pair / Send Queue / Receive Queue | The connection end and its two job queues | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| WR / WQE / SGE | Work Request / Work Queue Element / Scatter-Gather Element | A request, the card's version of it, one piece of local memory | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| CQ / CQE / WC | Completion Queue / Completion Queue Entry / Work Completion | Where "done" notices land / one notice / how the program sees it | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| RC / UC / UD | Reliable Connected / Unreliable Connected / Unreliable Datagram | Types of queue pair connection | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| RDMA_CM | RDMA Communication Manager | A library (librdmacm) that sets up RDMA connections by IP address | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| ODP | On-Demand Paging | Registering memory without locking every page in place first | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| RNR | Receiver Not Ready | A SEND arrived but no receive request was waiting | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| GPUDirect RDMA | — | The RNIC reads and writes GPU memory directly | [[rdma-programming-model_en\|IV-L-03 Programming model]] |
| GID | Global Identifier | An RDMA port's address; for RoCEv2 it comes from the connection's IP | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| BTH / RETH | Base Transport Header / RDMA Extended Transport Header | InfiniBand headers inside a RoCE packet | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| PSN | Packet Sequence Number | Puts a QP's packets in order and shows when one is missing | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| ICRC / FCS | Invariant CRC / Frame Check Sequence | Checksums for the whole trip / for each link | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| ToS | Type of Service | The IPv4 byte that holds DSCP and ECN | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| MTU | Maximum Transmission Unit | Largest packet a link (or RDMA path) carries | [[roce-protocol-and-packet-format_en\|IV-L-04 Protocol]] |
| ASIC | Application-Specific Integrated Circuit | The chip that passes packets on in a switch | [[ethernet-switch-internals_en\|IV-K-01 Switch]] |
| QoS | Quality of Service | Sorting traffic and giving each class its own resources | [[ethernet-switch-internals_en\|IV-K-01 Switch]] |
| PCP / DSCP | Priority Code Point / Differentiated Services Code Point | 3-bit VLAN priority / 6-bit IP traffic class | [[ethernet-switch-internals_en\|IV-K-01 Switch]] |
| PG / TC | Priority Group / Traffic Class | Memory group on the way in / queue class on the way out | [[ethernet-switch-internals_en\|IV-K-01 Switch]] |
| HOL | Head-of-Line blocking | A stuck packet at the front holds up those behind it | [[ethernet-switch-internals_en\|IV-K-01 Switch]] |
| VOQ | Virtual Output Queue | One queue per way out, on the way in, to avoid HOL blocking | [[ethernet-switch-internals_en\|IV-K-01 Switch]] |
| WRR / DRR / WFQ | Weighted Round Robin / Deficit Round Robin / Weighted Fair Queuing | Ways of taking turns by weight | [[ethernet-switch-internals_en\|IV-K-01 Switch]] |
| ETS | Enhanced Transmission Selection | IEEE 802.1Qaz sharing of bandwidth between traffic classes | [[ethernet-switch-internals_en\|IV-K-01 Switch]] |
| ECMP | Equal-Cost Multi-Path | Spreads flows over equally good paths | [[data-center-fabric_en\|IV-K-02 Fabric]] |
| Leaf / Spine | — | Switch that connects servers / switch that connects leaves | [[data-center-fabric_en\|IV-K-02 Fabric]] |
| Incast | — | Many senders sending to one receiver at once | [[data-center-fabric_en\|IV-K-02 Fabric]] |
| BDP | Bandwidth-Delay Product | How much data must be on its way at once to keep a path busy | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |
| ECN / ECT / CE | Explicit Congestion Notification / ECN-Capable Transport / Congestion Experienced | IP congestion marks and their values | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |
| CNP | Congestion Notification Packet | The receiver's "slow down" message to the sender in RoCE | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |
| DCQCN | Data Center Quantized Congestion Notification | A way for RoCE senders to adjust their speed to congestion | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |
| CP / NP / RP | Congestion Point / Notification Point / Reaction Point | The switch, receiver and sender roles in DCQCN | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |
| Kmin / Kmax | — | ECN marking limits: start marking / mark every packet | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |
| PFC | Priority-based Flow Control | Pausing one priority, link by link (IEEE 802.1Qbb) | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |
| XOFF / XON | — | PFC's pause / resume levels | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |
| DCB | Data Center Bridging | IEEE Ethernet additions that include PFC and ETS | [[roce-congestion-control_en\|IV-L-05 Congestion control]] |

<!-- These notes were reorganized on 2026-12-03 from four earlier notes (`RoCE.md`, `Switch.md`, `PFC+DCQCN.md` and `RoCE_RDMA.md`, the last of which had already merged the first three into one long document) and the A3 poster `rdma_network_a3.svg` / `rdma_network_a3.pdf`. The content is split by topic, in English and Chinese. -->
