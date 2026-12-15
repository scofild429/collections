---
title: "IV-L-03 RDMA Programming"
permalink: infra/rdma_and_roce/rdma_programming_model_en
---

[[rdma-programming-model_zh|IV-L-03 中文版]] · [[networking/rdma/index|IV-L RDMA over Ethernet]] · [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE Overview]]

This page looks at RDMA from one end of the connection: what a program asks for, which objects it creates, what the RDMA network card (**RNIC**) checks and does, and what "done" really means. None of this depends on whether the network underneath is InfiniBand or RoCE. How RoCE carries the operations is in [[roce-protocol-and-packet-format_en|IV-L-04 RoCE Protocol and Packet Format]]; the big picture is in [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE Overview]].

## 1. Why RDMA lowers CPU cost

### 1.1 Socket path and RDMA path

A typical network program (using **sockets**) sends through the operating system's core, the **kernel**:

```text
Application → socket → kernel TCP/IP → NIC
```

On the receiving side the data often lands in the kernel's memory first and is then copied into the program's memory:

```text
NIC → kernel buffer → CPU copy → application buffer
```

RDMA (Remote Direct Memory Access) lets the RNIC move data directly between pieces of memory that the programs registered beforehand:

```text
sender application memory → local DMA → sender RNIC
    → network → receiver RNIC → local DMA → receiver application memory
```

The program says *what* to transfer; the RNIC builds the packets, follows the delivery rules and moves the bytes by itself (**DMA**, direct memory access). So what RDMA brings isn't just "faster packets" but a way of talking in terms of memory: "write these 4096 bytes into that registered memory over there." It's a bit like handing a courier a key to the other office's filing cabinet, instead of passing every page through both receptionists.

Ordinary TCP software also has ways to hand work to the card and skip copies; this compares the typical paths, and doesn't claim that every TCP implementation copies data several times.

### 1.2 Three terms to keep apart

- **Kernel bypass:** once everything is set up, the everyday data path doesn't go through the kernel's network code for every operation. The kernel is still involved in drivers, creating resources, managing permissions and handling errors.
- **Zero copy:** the CPU skips the in-between `memcpy()` copies. The data still moves, over DMA, PCIe, the memory controller and the network.
- **Low CPU overhead:** not zero CPU. Organizing the communication, handing over requests, checking for "done" notices and keeping things in step still cost CPU time.

Together they serve one goal: high speed, short delays, little CPU work and more predictable performance.

### 1.3 What an RNIC does that an ordinary NIC does not

An ordinary Ethernet network card (NIC) sends and receives frames and takes over some chores: checksums, cutting data into pieces, and DMA. A RoCE-capable RNIC also does the following, in hardware:

- connections (queue pairs) and their state,
- memory registration and access checks,
- RDMA delivery: building packets, numbering them, acknowledging, resending and keeping order,
- DMA to and from registered memory,
- reporting when work is done,
- reacting to congestion: sending and handling CNPs, pacing how fast it sends.

That's where much of RDMA's low CPU use comes from: the RNIC does the work for every packet instead of the computer's CPU. A fast Ethernet card isn't automatically an RNIC with the RDMA features a workload needs.

## 2. Core objects

| Object | Full name | Meaning and relationships |
|---|---|---|
| RNIC | RDMA-capable Network Interface Card | Does the DMA, keeps connection state, builds packets, follows the delivery rules, reports "done" and reacts to congestion |
| PD | Protection Domain | Groups QPs, MRs and other resources; they can only be used together inside one PD, like rooms that only open with keys from the same building |
| MR | Memory Region | A piece of memory registered with the RNIC, with an address range and access rights |
| `lkey` | Local key | Names an MR when a local request (its SGE) points at it |
| `rkey` | Remote key | Lets the other side use an MR; checked together with the address range and rights |
| QP | Queue Pair | One end of a connection; usually one send queue and one receive queue |
| SQ / RQ | Send Queue / Receive Queue | The SQ takes SEND, READ, WRITE and atomic requests; the RQ holds memory set aside for incoming messages |
| WR | Work Request | What the program hands over: the operation, local memory, remote address, length, key |
| WQE | Work Queue Element | The card's own version of a WR in a queue; its format depends on the card and its driver |
| SGE | Scatter/Gather Element | One piece of local memory: address, length, `lkey` |
| CQ | Completion Queue | Collects "done" notices; can serve the queues of one or more QPs |
| CQE / WC | Completion Queue Entry / Work Completion | The card's "done" record, and what the program reads through verbs, including whether it worked |

"Queue" here means a list of **jobs to do** (SQ, RQ) or of **"done" notices** (CQ). It has nothing to do with the packet queues inside a switch.

```text
Application creates a PD
  ├─ registers MRs → gets lkey / rkey
  └─ creates a QP → SQ / RQ → attached to CQs

Application posts a WR → provider / device form a WQE → the RNIC executes it
                                                          ↓
                                    a CQE is produced according to the completion rules
                                                          ↓
                                    the application polls the CQ or waits for an event
```

More definitions of PDs, keys and receive requests: [NVIDIA RDMA Aware Networks Programming Guide](https://networking-docs.nvidia.com/doca/archive/3-5-0/rdma-aware-networks-programming-guide).

## 3. Memory registration and access rights

Registration has the basic form:

```c
ibv_reg_mr(pd, address, length, access_flags);
```

It ties a piece of memory to a protection domain, tells the RNIC how to find it, and records which operations are allowed. Classic registration locks the pages in place (**pins** them) so they can't move; with **ODP (On-Demand Paging)** pages can be brought in when needed, so not every MR is locked in physical memory for good.

Separate switches (access flags) allow local write, remote read, remote write and remote atomic operations. For a plain RDMA WRITE:

- the **sender** needs the memory it sends from and its `lkey`, plus the remote address, how much may be written and the `rkey` that the receiver shared;
- the **receiving RNIC** checks that the MR is valid, that the access stays inside its range, that the `rkey` matches and that remote writing is allowed. If any check fails, nothing is written and the operation fails (for RC, with an error sent back to the sender).

Two warnings:

- An `rkey` is an access number, not an encryption key. It doesn't replace a trustworthy connection setup and the program's own permission checks.
- Don't free, unregister or reuse a piece of memory for something else while an unfinished operation may still touch it.

Reference: [`ibv_reg_mr`](https://man7.org/linux/man-pages/man3/ibv_reg_mr.3.html).

## 4. Operations

For the usual RC case:

| Operation | Which way the data goes | Must the other side have a receive waiting? | What the other program sees |
|---|---|---|---|
| RDMA WRITE | Local memory → a remote address the sender picks (address + `rkey`) | No | Nothing: no "done" notice |
| RDMA READ | A remote address → local memory | No | Nothing |
| SEND / RECEIVE | Data lands in memory the receiver set aside in advance; the receiver decides where | Yes | A "received" notice |
| RDMA WRITE with immediate | Data goes to the given remote address and also carries a small 32-bit value | Yes, to deliver the notice; the data still goes into the MR | A "received" notice carrying the small value |
| Atomic | Compare-and-swap or fetch-and-add on a remote spot that supports it | No | Nothing; the sender gets the old value back |

**One-sided** operations (READ, WRITE, atomics): once the other side has registered memory and shared its key, it doesn't take part in each transfer, like a shared folder you can drop files into without the owner doing anything. **Two-sided** operations (SEND/RECEIVE): both sides hand over requests, like a letter that needs someone to open it. Which operations are available depends on the QP type and the card. Reference: [NVIDIA RDMA Aware Networks Programming User Manual](https://docs.nvidia.com/rdma-aware-networks-programming-user-manual-1-7.pdf).

## 5. Transport service types

| Type | Connection | Reliability | Typical operations |
|---|---|---|---|
| RC — Reliable Connected | One QP talks to exactly one QP on the other side | Acknowledgements, resending, delivery in order; errors are reported | SEND, WRITE, READ, atomics |
| UC — Unreliable Connected | One to one | No acknowledgements or resending; a lost packet loses the message | SEND, WRITE |
| UD — Unreliable Datagram | One QP can talk to many others | No acknowledgements; each message must fit into one packet | SEND only |

Other types exist (for example XRC, or NVIDIA's Dynamically Connected transport). These notes assume RC. The reliability comes from RC itself, not from RDMA traffic in general.

## 6. Queue pairs and connection setup

### 6.1 QP state

A QP is more than two queues: it also holds the connection state, meaning the other side's QP number, packet sequence numbers, the path and the delivery settings. An RC QP goes through several states before it can carry data:

```text
RESET → INIT → RTR (Ready to Receive) → RTS (Ready to Send)
```

An error puts it into an error state; then it has to be reset and connected again.

### 6.2 Control path and data path

Programs set up the connection with RDMA_CM (librdmacm, which looks up IP addresses and swaps the connection details) or through a channel of their own, such as a TCP socket. Three kinds of information are involved:

- **Connection details:** card, address, QP numbers, path, agreed state.
- **Details about the program's memory:** the remote memory address, length and `rkey`. Usually swapped by the programs' own messages; setting up a connection doesn't automatically share every MR.
- **The data itself:** once the connection and the memory are ready, the RNIC carries out the RDMA operations, over and over.

"CM" can mean two things: **RDMA_CM** is the RDMA connection manager, while RoCE **congestion management** is something unrelated.

### 6.3 A typical call sequence

```text
ibv_get_device_list / ibv_open_device   choose the RDMA device, e.g. mlx5_0
ibv_alloc_pd                            protection domain
ibv_reg_mr                              register buffers → lkey / rkey
ibv_create_cq                           completion queue(s)
ibv_create_qp                           queue pair, attached to the CQs
ibv_modify_qp: RESET→INIT→RTR→RTS       with the peer's QP number, PSN and path (or let RDMA_CM do it)
exchange address + length + rkey        the application's own protocol
ibv_post_recv                           for SEND / WRITE with immediate
ibv_post_send                           WRITE / READ / SEND / atomic
ibv_poll_cq                             collect completions and check their status
```

## 7. Completions and when an operation is done

A successful `ibv_post_send()` only means the request was accepted, like a parcel being handed in at the counter. The program finds out what happened by checking the CQ with `ibv_poll_cq()` (or by waiting for a "done" event), and it must check whether each one succeeded.

- Whether the sender gets a "done" notice depends on the QP setting and on whether the WR asked for one (*signaled*). Requests that don't ask (unsignaled) don't each produce a success notice (CQE).
- Until the notice arrives, the memory being sent from must stay valid and unchanged, unless the data was sent *inline*: then it was copied into the WQE, so its memory can be reused straight away. Reference: [`ibv_post_send`](https://man7.org/linux/man-pages/man3/ibv_post_send.3.html).

Three different things can be called "done":

1. **The local operation finished**, by the delivery rules, and succeeded.
2. **The other program knows the new data is there.** A plain WRITE gives the receiving side no notice; use WRITE with immediate, a SEND, or a message the programs agree on.
3. **The other side has used or safely stored the data.** A "done" notice doesn't prove that the other side read the data, finished a GPU calculation or saved it to disk.

So a WRITE isn't "done on both sides at the same moment".

## 8. RNR: receiver not ready

A SEND or a WRITE with immediate needs a receive request already waiting at the other side. If there isn't one, the other side answers with an **RNR (Receiver Not Ready)** "no"; the sender tries again after a pause and, once it runs out of RNR retries, the operation fails. RNR means the receiving program hasn't set aside enough receive slots, like a mailbox with no room. It isn't PFC, and a bigger switch buffer can't fix it. Programs must post receives ahead of time and keep topping them up.

## 9. GPUDirect RDMA

With ordinary RDMA, the data goes to and from the computer's main memory. **GPUDirect RDMA** lets a supported RNIC read and write the graphics card's (GPU's) memory directly, instead of making a stop in main memory first. It works with both InfiniBand and RoCE.

```text
Staged through host memory: GPU memory ↔ host memory ↔ RNIC ↔ network
GPUDirect RDMA:             GPU memory ↔ RNIC ↔ network
```

Whether the direct path works depends on the GPU, the RNIC, the drivers, how the memory is registered and how the cards are connected inside the machine (the PCIe layout). A finished transfer also doesn't mean the GPU already sees the new data or has finished its work; that still has to be kept in step properly. Reference: [NVIDIA GPUDirect RDMA](https://docs.nvidia.com/cuda/gpudirect-rdma/).

## 10. Endpoint limits: when the switch is not the bottleneck

RDMA speed can be limited at the two ends, before any switch queue fills up:

- how fast the program hands over work, message sizes, grouping, the number of QPs and of unfinished requests;
- checking the CQ or handling events, and whether receive requests are topped up in time;
- what the RNIC can do, PCIe bandwidth, memory bandwidth and which processor the memory belongs to (NUMA);
- the PCIe path between GPU and RNIC, and whether direct DMA is possible;
- the receiver's own processing, waiting on each other, and steps in the program that must happen one after another.

These usually look like "slow, but no queues, no ECN, no PFC". Network-side causes are covered in [[roce-congestion-control_en|IV-L-05 RoCE Congestion Control]]; a symptom table is in [[roce-configuration-and-troubleshooting_en|IV-L-06 RoCE Configuration, Bring-up and Troubleshooting]].

## 11. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "Kernel bypass means no kernel and no CPU" | It skips the kernel for each operation; setup, control and the program's own work remain |
| "RDMA queues are switch queues" | SQs and RQs hold jobs, CQs hold "done" notices; switch queues hold packets |
| "A plain WRITE gives both programs a 'done' notice" | The receiving side gets none; it must be told through WRITE with immediate, a SEND or the programs' own messages |
| "A posted WR is a finished transfer" | Posting only queues the request; check the "done" notice and whether it succeeded |
| "An `rkey` is a secret key" | It's an access number, checked together with the range and permissions; it isn't encryption |
| "RDMA is always reliable" | RC is reliable; UC and UD aren't, and even RC fails once its retries run out |
