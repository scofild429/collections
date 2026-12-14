---
title: "IV.K.03 The RDMA Programming Model: Verbs, Memory Registration and Completions"
permalink: infra/rdma_and_roce/rdma_programming_model_en
---

[[rdma-programming-model_zh|IV.K.03 中文版]] · [[networking/data-center/rdma/index|IV.K.00 RDMA over Ethernet]] · [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]]

This note looks at RDMA from the endpoint: what an application asks for, which objects it creates, what the RNIC checks and does, and what a completion actually means. None of this depends on whether the network underneath is InfiniBand or RoCE. How RoCE carries the operations is in [[roce-protocol-and-packet-format_en|IV.K.04 RoCE Protocol and Packet Format]]; the big picture is in [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]].

## 1. Why RDMA lowers CPU cost

### 1.1 Socket path and RDMA path

A typical socket program sends through the kernel:

```text
Application → socket → kernel TCP/IP → NIC
```

On the receive side the data often lands in a kernel buffer first and is then copied into the application's buffer:

```text
NIC → kernel buffer → CPU copy → application buffer
```

RDMA (Remote Direct Memory Access) lets the RNIC move data directly between memories that the applications registered beforehand:

```text
sender application memory → local DMA → sender RNIC
    → network → receiver RNIC → local DMA → receiver application memory
```

The application describes *what* to transfer; the RNIC builds the packets, runs the transport protocol and moves the bytes by DMA. What RDMA brings to the network is therefore not just "faster packets" but **memory semantics**: "write these 4096 bytes into that registered remote buffer."

Traditional TCP stacks also have offloads and zero-copy options; the comparison is between the typical paths, not a claim that every TCP implementation copies data several times.

### 1.2 Three terms to keep apart

- **Kernel bypass:** once resources are set up, the common data path does not go through the kernel network stack for every operation. The kernel is still involved in drivers, resource creation, permission management and error handling.
- **Zero copy:** the CPU avoids intermediate `memcpy()` calls. The data still moves — over DMA, PCIe, the memory controller and the network.
- **Low CPU overhead:** not zero CPU. Organizing communication, posting work requests, polling completions and synchronizing still cost CPU time.

Together they serve one goal: high throughput, low latency, low CPU overhead and more predictable performance.

### 1.3 What an RNIC does that an ordinary NIC does not

An ordinary Ethernet NIC sends and receives frames and offloads checksums, segmentation and DMA. A RoCE-capable RNIC additionally implements, in hardware:

- queue pairs and their state,
- memory registration and access checks,
- the RDMA transport: packet generation, sequence numbers, acknowledgements, retransmission and ordering,
- DMA to and from registered memory,
- completion reporting,
- reacting to congestion: generating and handling CNPs, pacing the sending rate.

Much of RDMA's low CPU overhead comes from this: the RNIC does the per-packet work instead of the host CPU. A high-bandwidth Ethernet NIC is not automatically an RNIC with the RDMA features a workload needs.

## 2. Core objects

| Object | Full name | Meaning and relationships |
|---|---|---|
| RNIC | RDMA-capable Network Interface Card | Executes DMA, QP state, packet generation, the transport protocol, completions and congestion reaction |
| PD | Protection Domain | Groups QPs, MRs and other resources; resources can only be used together inside one PD |
| MR | Memory Region | A memory range registered with the RNIC, with an address range and access rights |
| `lkey` | Local key | Identifies an MR when a local work request (its SGE) refers to it |
| `rkey` | Remote key | Lets a remote peer access an MR; checked together with the address range and rights |
| QP | Queue Pair | The communication endpoint; normally one send queue and one receive queue |
| SQ / RQ | Send Queue / Receive Queue | The SQ takes SEND, READ, WRITE and atomic requests; the RQ holds posted receive buffers |
| WR | Work Request | What the application posts: opcode, local buffers, remote address, length, key |
| WQE | Work Queue Element | The device's form of a WR in a work queue; its format belongs to the device / provider |
| SGE | Scatter/Gather Element | One piece of local memory: address, length, `lkey` |
| CQ | Completion Queue | Receives completion records; can serve the work queues of one or more QPs |
| CQE / WC | Completion Queue Entry / Work Completion | The hardware's completion record, and what the application reads through verbs, including success or error status |

"Queue" here means a queue of **work descriptions** (SQ, RQ) or of **completion records** (CQ). It has nothing to do with the packet queues inside a switch.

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

It ties a memory range to a protection domain, sets up address translation for the RNIC and records which operations are allowed. Classic registration pins the pages in memory; implementations with **ODP (On-Demand Paging)** can bring pages in on demand, so not every MR is permanently pinned physical memory.

The access flags separately allow local write, remote read, remote write and remote atomic operations. For a plain RDMA WRITE:

- the **sender** needs its local source buffer and its `lkey`, plus the remote address, the writable length and the `rkey` that the receiver shared;
- the **receiving RNIC** checks that the MR is valid, that the access stays inside its range, that the `rkey` matches and that remote write is allowed. If any check fails, nothing is written and the operation fails (for RC, with an error reported back to the sender).

Two cautions:

- An `rkey` is an access identifier, not an encryption key. It does not replace trustworthy connection setup and application-level authorization.
- A buffer must not be freed, deregistered or reused for unrelated data while an outstanding operation may still access it.

Reference: [`ibv_reg_mr`](https://man7.org/linux/man-pages/man3/ibv_reg_mr.3.html).

## 4. Operations

For the common RC case:

| Operation | Data direction and target | Does the peer need a posted receive? | What the peer application sees |
|---|---|---|---|
| RDMA WRITE | Local memory → a remote address chosen by the initiator (address + `rkey`) | No | Nothing: no completion |
| RDMA READ | A remote address → local memory | No | Nothing |
| SEND / RECEIVE | Data lands in a receive buffer the receiver posted in advance; the receiver decides where | Yes | A receive completion |
| RDMA WRITE with immediate | Data goes to the given remote address and also carries a 32-bit immediate value | Yes, to deliver the notification; the data still goes into the MR | A receive completion carrying the immediate value |
| Atomic | Compare-and-swap or fetch-and-add on a supported remote location | No | Nothing; the initiator gets the old value back |

**One-sided** operations (READ, WRITE, atomics): once the remote side has registered memory and shared its key, it does not take part in each transfer. **Two-sided** operations (SEND/RECEIVE): both sides post work requests. Which operations are available depends on the QP type and the device. Reference: [NVIDIA RDMA Aware Networks Programming User Manual](https://docs.nvidia.com/rdma-aware-networks-programming-user-manual-1-7.pdf).

## 5. Transport service types

| Type | Connection | Reliability | Typical operations |
|---|---|---|---|
| RC — Reliable Connected | One QP talks to exactly one remote QP | Acknowledgements, retransmission, in-order delivery; errors are reported | SEND, WRITE, READ, atomics |
| UC — Unreliable Connected | One to one | No acknowledgements or retransmission; a lost packet loses the message | SEND, WRITE |
| UD — Unreliable Datagram | One QP can talk to many peers | No acknowledgements; each message must fit into one packet | SEND only |

Other types exist (for example XRC, or NVIDIA's Dynamically Connected transport). These notes assume RC. The reliability RC provides is a property of the RC transport, not of RDMA traffic in general.

## 6. Queue pairs and connection setup

### 6.1 QP state

A QP is more than two queues: it also holds the connection state — the remote QP number, packet sequence numbers, the path and the transport parameters. An RC QP moves through several states before it can carry data:

```text
RESET → INIT → RTR (Ready to Receive) → RTS (Ready to Send)
```

An error moves it to an error state; it then has to be reset and connected again.

### 6.2 Control path and data path

Applications set up the communication context with RDMA_CM (librdmacm, which resolves IP addresses and exchanges the connection parameters) or through a channel of their own, such as a TCP socket. Three kinds of information are involved:

- **Connection parameters:** device, address, QP numbers, path, negotiated state.
- **Application memory metadata:** remote buffer address, length, `rkey`. Usually exchanged by the application's own protocol; setting up a connection does not automatically publish every MR.
- **Data path:** once the connection and the memory are ready, the RNIC executes the RDMA operations, many times over.

"CM" is ambiguous: **RDMA_CM** is the RDMA communication (connection) manager, while RoCE **congestion management** is something unrelated.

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

A successful `ibv_post_send()` only means the request was accepted. The application learns the outcome by polling the CQ with `ibv_poll_cq()` (or by waiting for a completion event) and must check the status of each completion.

- Whether a send-side completion is generated depends on the QP setting and on whether the WR was *signaled*. Unsignaled WRs do not each produce a successful CQE.
- Until the completion arrives, a non-inline source buffer must stay valid and unchanged. Data posted *inline* is copied into the WQE, so its buffer can be reused at once. Reference: [`ibv_post_send`](https://man7.org/linux/man-pages/man3/ibv_post_send.3.html).

Three different things can be called "done":

1. **The local operation completed** according to its transport semantics, with a successful status.
2. **The remote application knows the new data is there.** A plain WRITE produces no completion at the target; use WRITE with immediate, a SEND, or an explicit application-level protocol.
3. **The remote side has processed or persisted the data.** A transport completion does not prove that the peer consumed the data, finished a GPU computation or wrote it to durable storage.

So a WRITE is not "completed on both sides at the same moment".

## 8. RNR: receiver not ready

A SEND or a WRITE with immediate needs a receive request already posted at the target. If none is available, the target answers with an **RNR (Receiver Not Ready)** negative acknowledgement; the sender retries after a delay and, once its RNR retry budget is used up, the operation fails. RNR is a shortage of posted receive work at the endpoint — it is not PFC, and a bigger switch buffer cannot fix it. Applications must post receives ahead of time and keep replenishing them.

## 9. GPUDirect RDMA

With ordinary RDMA the endpoint is registered host memory. **GPUDirect RDMA** lets a supported RNIC read and write GPU memory directly, instead of staging the data through host memory. It works with both InfiniBand and RoCE.

```text
Staged through host memory: GPU memory ↔ host memory ↔ RNIC ↔ network
GPUDirect RDMA:             GPU memory ↔ RNIC ↔ network
```

Whether the direct path is available depends on the GPU, the RNIC, the drivers, how the memory is registered and the PCIe topology. A finished transfer also does not replace correct GPU memory visibility and execution synchronization. Reference: [NVIDIA GPUDirect RDMA](https://docs.nvidia.com/cuda/gpudirect-rdma/).

## 10. Endpoint limits: when the switch is not the bottleneck

End-to-end RDMA throughput can be limited before any switch queue fills:

- how fast the application posts work, message sizes, batching, the number of QPs and of outstanding requests;
- CQ polling or event handling, and whether receive requests are replenished in time;
- RNIC capability, PCIe bandwidth, memory bandwidth and NUMA placement;
- the PCIe path between GPU and RNIC, and whether direct DMA is possible;
- receiver processing, synchronization and serial dependencies in the application.

These typically look like "slow, but no queues, no ECN, no PFC". Network-side causes are covered in [[roce-congestion-control_en|IV.K.05 RoCE Congestion Control]]; a symptom table is in [[roce-configuration-and-troubleshooting_en|IV.K.06 RoCE Configuration, Bring-up and Troubleshooting]].

## 11. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "Kernel bypass means no kernel and no CPU" | It bypasses the per-operation data path; setup, control and application work remain |
| "RDMA queues are switch queues" | SQs and RQs hold work descriptions, CQs hold completion records; switch queues hold packets |
| "A plain WRITE gives both applications a completion" | The target gets no completion; it must be told through WRITE with immediate, a SEND or the application protocol |
| "A posted WR is a finished transfer" | Posting only queues the request; check the completion and its status |
| "An `rkey` is a secret key" | It is an access identifier, checked together with the range and permissions; it is not encryption |
| "RDMA is always reliable" | RC is reliable; UC and UD are not, and even RC fails once its retries run out |
