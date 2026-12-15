---
title: "IV-L-04 RoCE Packet Format"
permalink: infra/rdma_and_roce/roce_protocol_and_packet_format_en
---

[[roce-protocol-and-packet-format_zh|IV-L-04 中文版]] · [[networking/rdma/index|IV-L RDMA over Ethernet]] · [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE Overview]]

This page explains how RDMA (letting a network card write straight into another computer's memory) runs on ordinary Ethernet. It covers why RoCE exists, what it borrows and what it adds, how RoCEv1 and RoCEv2 compare with InfiniBand and iWARP, and what's inside a RoCEv2 packet, field by field. The RDMA operations themselves are explained in [[rdma-programming-model_en|IV-L-03 The RDMA Programming Model]]; what switches do with the packets is in [[ethernet-switch-internals_en|IV-K-01 Inside an Ethernet Switch]].

## 1. Why RoCE exists

InfiniBand was designed for supercomputing (HPC) and RDMA from the start: short delays, high speed, skipping the operating system's core (kernel bypass) and little work for the CPU.

```text
Application → MPI / NCCL → RDMA verbs → InfiniBand transport → InfiniBand network and switches → remote host
```

But InfiniBand is a separate kind of network. Using it means installing InfiniBand network cards (host channel adapters, HCAs), InfiniBand switches, an InfiniBand network and InfiniBand management tools.

Data centers, meanwhile, already run Ethernet cards and switches, IP routing, VLANs, QoS, ECMP, leaf-spine layouts, monitoring and well-practiced ways of running it all. So the obvious question is: **can we keep RDMA's fast way of communicating but run it on Ethernet?** RoCE's answer is to keep the RDMA upper layers and swap out the network underneath:

```text
InfiniBand:  RDMA → IB transport → IB network layer → IB link
RoCE:        RDMA → IB transport semantics → RoCE adaptation → (UDP/IP →) Ethernet
```

In one sentence: **InfiniBand builds a network for RDMA; RoCE fits RDMA onto an Ethernet network you already have.** It's like building a private railway versus putting a fast train on the existing tracks. The two share the same way of programming RDMA, but their links, addresses, routing, flow control and day-to-day running differ.

## 2. Reuse plus adaptation

### 2.1 Reused from RDMA and InfiniBand

RoCE didn't redesign how RDMA is programmed. It keeps verbs, queue pairs, memory regions, completion queues, work requests, RDMA READ / WRITE, SEND / RECEIVE, atomics, and the delivery rules (transport protocol) written by the IBTA (InfiniBand Trade Association). NVIDIA's RoCE software puts this "IBTA transport protocol" directly on top of UDP/IP (RoCEv2) or Ethernet (RoCEv1).

### 2.2 Reused from Ethernet and IP

RoCE didn't reinvent Ethernet frames, Ethernet switches, IP routing, VLANs, DSCP, PCP, QoS, ECN, PFC, buffers, queues, schedulers, ECMP or leaf-spine. Data centers already have all of these; RoCE **uses them to carry and protect RDMA traffic**.

### 2.3 What RoCE actually adds

1. **RDMA delivery on Ethernet**: the basic goal, already met by RoCEv1.
2. **Wrapping in UDP/IP (RoCEv2)**, which makes it routable (Layer 3).
3. **UDP destination port 4791**, which marks a packet as RoCEv2.
4. **The UDP sender port as a source of variety (entropy)**, so existing ECMP can spread RoCE flows over paths.
5. **IP's ECN congestion mark linked to RDMA's "slow down" message**: switch ECN mark → receiver → CNP → sender.
6. **Speed control at the sender**, for example DCQCN, done by the RDMA network card (RNIC).

```mermaid
flowchart TB
    subgraph RDMA["Existing RDMA / InfiniBand technology"]
        A[RDMA verbs]
        B[QP / CQ / MR]
        C[RDMA READ / WRITE]
        D[IB transport semantics]
    end
    subgraph ROCE["RoCE adaptation layer"]
        E[Ethernet encapsulation]
        F[UDP/IP encapsulation]
        G[UDP port 4791]
        H[ECMP flow entropy]
        I[ECN to CNP]
        J[Endpoint rate control]
    end
    subgraph ETH["Existing Ethernet / IP technology"]
        K[Ethernet]
        L[IP routing]
        M[QoS]
        N[Queues / buffers]
        O[ECN]
        P[PFC]
        Q[ECMP]
        R[Leaf-spine]
    end
    RDMA --> ROCE
    ROCE --> ETH
```

### 2.4 Every piece and where it comes from

| Layer | Technology | Origin | Role in RoCE |
|---|---|---|---|
| Application | NCCL, MPI, ... | HPC / AI | Starts the communication |
| Programming interface (API) | RDMA verbs | RDMA / IB | Hands over RDMA operations |
| RDMA state | QP / CQ / MR | RDMA / IB | Connections, memory and "done" notices |
| Delivery rules | InfiniBand transport rules | InfiniBand | Reliability, ordering, RDMA operations |
| Adapter | RoCE | RoCE | Moves RDMA delivery onto Ethernet |
| Wrapping | UDP / IP | Internet protocols | Routing (Layer 3) |
| Label | UDP port 4791 | RoCEv2 | Marks a packet as RoCEv2 |
| Several paths | UDP sender-port variety + ECMP | RoCEv2 + IP | Uses several network paths |
| QoS | DSCP / PCP | IP / Ethernet | Puts RoCE traffic into its own priority |
| Queues and buffers | Switch chip | Ethernet switches | Hold RoCE packets and decide when they go |
| Congestion warning | ECN | IP | Marks congestion early |
| RDMA feedback | CNP | RoCE congestion management | Brings the warning back to the sender |
| Speed control | DCQCN and others | RoCE world | The RNIC slows down |
| Emergency brake | PFC | Ethernet (DCB) | Pauses one priority when congestion is bad |
| Layout | Leaf-spine | Data center design | Builds a large network |
| Routing | ECMP | IP | Spreads traffic over the paths |
| Destination | RNIC + DMA | RDMA | Reads and writes the other machine's memory directly |

The design worked because it didn't ask data centers to build a new kind of network. The Ethernet/IP network keeps doing forwarding, routing, multiple paths, QoS and congestion warnings, while the RNIC takes care of what RDMA operations mean, memory access, connection state, reliability and reacting to congestion.

## 3. InfiniBand, RoCEv1, RoCEv2 and iWARP

| Technology | Protocol path | Network reach and infrastructure | Where reliability and flow control live |
|---|---|---|---|
| InfiniBand | RDMA → IB transport → IB network / link | Its own InfiniBand cards, switches, network and management | The delivery rules provide reliability; each link only sends when the other end has room (credit-based flow control) |
| RoCEv1 | RDMA → IB transport → Ethernet (EtherType `0x8915`) | Plain RoCEv1 stays inside one local network (Layer 2) | RDMA's delivery rules; PFC can be used on the Ethernet side |
| RoCEv2 | RDMA → IB transport → UDP/IP → Ethernet | Routable over IPv4/IPv6; suits routed leaf-spine networks | RC reliability in the RNIC; congestion control can use ECN / CNP / DCQCN |
| iWARP | RDMAP → DDP → MPA → TCP → IP → Ethernet | Another way to run RDMA over IP and Ethernet | TCP provides reliability and congestion control, with the card doing the RDMA work |

iWARP shows that "RDMA over Ethernet" doesn't only mean RoCE. References: [NVIDIA: RoCEv2](https://networking-docs.nvidia.com/winofdocumentation/55052000/rocev2), [IETF RFC 5040: RDMA Protocol (RDMAP)](https://www.rfc-editor.org/info/rfc5040/).

## 4. RoCEv1: RDMA on Layer 2

RoCEv1 puts the InfiniBand delivery layer straight into an Ethernet frame, labeled with EtherType `0x8915`:

```text
RDMA → IB transport → RoCEv1 → Ethernet
```

Two servers on the same Ethernet switch can do RDMA this way. But RoCEv1 can't leave one local network (one Layer 2 broadcast domain), while modern data centers are routed (Layer 3) networks:

```text
Server → Leaf → Spine → Leaf → Server
```

If RDMA can only live inside one local network, it can't grow with the data center. That's why RoCEv2 was created.

## 5. RoCEv2: the packet, field by field

### 5.1 Layers in the packet

RoCEv2 keeps the RDMA delivery layer and wraps it in UDP and IP, like putting a letter in an envelope the postal system already knows how to route:

```text
┌───────────────────────────────────────────────────────┐
│ Ethernet header: destination / source MAC             │
│ optional VLAN tag: VLAN ID, PCP                       │
├───────────────────────────────────────────────────────┤
│ IPv4 / IPv6: source / destination IP, DSCP, ECN       │
├───────────────────────────────────────────────────────┤
│ UDP: source port = flow entropy; destination = 4791   │
├───────────────────────────────────────────────────────┤
│ IB BTH: opcode, destination QP, PSN, ...              │
│ extension header if needed, e.g. RETH: address, rkey, │
│ length                                                │
├───────────────────────────────────────────────────────┤
│ Payload: this packet's share of the data              │
├───────────────────────────────────────────────────────┤
│ ICRC (end to end) · FCS (per link)                    │
└───────────────────────────────────────────────────────┘
```

Because ordinary IP routers can pass it on, RoCEv2 turns "RDMA inside one local network" into **routable RDMA** that crosses IP routers and leaf-spine networks. Red Hat and NVIDIA both describe RoCEv2 as UDP over IPv4 or IPv6 with destination port 4791.

### 5.2 Who uses which field

| Field | Carries | Who uses it |
|---|---|---|
| Ethernet | Destination / sender MAC for the next step (learned through ARP) | Each switch port: local (Layer 2) forwarding |
| VLAN tag | VLAN ID and PCP (802.1Q), if the port uses tags | Switch: which VLAN, and optionally a local priority |
| IPv4 / IPv6 | Sender / destination IP (these are the RoCEv2 GIDs); the ToS / Traffic Class byte with DSCP 26 and the ECN bits | Switches: routing, sorting by DSCP, setting CE when the RoCE queue gets long |
| UDP | Sender port = variety for path picking; destination port 4791 = RoCEv2 | Switches: ECMP hash. Receiving card: "this is RoCE" |
| IB BTH (Base Transport Header) | Operation (for example RDMA WRITE), destination QP, PSN (packet sequence number) | Receiving RNIC: which QP? in the right order? |
| RETH (RDMA Extended Transport Header) | Remote memory address, `rkey`, DMA length | Receiving RNIC: is this allowed? where to write? |
| Payload | At most the RDMA path MTU per packet, for example 4096 B | Written straight into the receiver's memory |
| ICRC (Invariant CRC) | Checksum over the fields that don't change on the way | Receiving RNIC: nothing changed over the whole trip |
| FCS (Frame Check Sequence) | Ethernet checksum | Every step: nothing broke on this link |

This is a simplified view that leaves out padding and some header fields. A large WRITE is cut into several packets: only the first (or only) packet carries the RETH, the rest carry the BTH and the data. Other operations carry other extra headers. The ICRC skips fields that switches are allowed to change, such as the TTL and the ECN bits, so a switch can mark CE without breaking the whole-trip check.

### 5.3 The ToS byte: DSCP and ECN together

In IPv4 the ToS byte (in IPv6, Traffic Class) holds **DSCP in its top 6 bits and ECN in its bottom 2 bits**:

```text
ToS = DSCP × 4 + ECN

DSCP 26, ECN 00 (not ECN-capable)    → ToS 104 (0x68)
DSCP 26, ECN 10 (ECT(0), set by NIC) → ToS 106 (0x6A)
DSCP 26, ECN 11 (CE, set by switch)  → ToS 107 (0x6B)
```

Setup tools often ask for the "RoCE ToS"; 104 means DSCP 26. The card sets the ECT bits ("I can handle congestion marks") when ECN is on, and a jammed switch changes them to CE ("congestion experienced"). How DSCP maps to a switch queue is in [[ethernet-switch-internals_en#6. QoS: classification, priorities and queues|IV-K-01 Inside an Ethernet Switch, §6]]; what a CE mark triggers is in [[roce-congestion-control_en|IV-L-05 RoCE Congestion Control]].

### 5.4 Why UDP and not TCP

RoCEv2 isn't "RDMA over TCP". RDMA's delivery layer already has its own rules for reliability and ordering, so RoCE doesn't need TCP's continuous stream, acknowledgements or sending limits. UDP is a light wrapper with no connection setup: IP handles routing, and the UDP ports name the protocol and help spread traffic over paths. Think of UDP as **the envelope that carries RoCE into the IP world, not the thing that makes RoCE reliable**.

### 5.5 Where reliability lives

```text
Application → RDMA transport (reliability, ordering) → UDP → IP
```

**UDP being unreliable doesn't make everything carried over UDP unreliable.** For RC, the numbering, acknowledgements, resending and error handling are done by RDMA's delivery layer at the two ends; NVIDIA describes RoCEv2 as running InfiniBand's delivery rules, with their own reliable delivery from end to end, over UDP. It's like sending a registered letter: the envelope itself guarantees nothing, but the tracking does. UC and UD promise less, so RC's reliability doesn't apply to all RDMA traffic.

Reliable doesn't mean "losing packets costs nothing" either. Retries, timeouts and recovery add delay, and once retries run out, the operation or the connection fails. How well a particular RNIC copes with lost or out-of-order packets depends on how it's built. That's why RoCE setups try to control congestion before packets get lost; see [[roce-congestion-control_en|IV-L-05 RoCE Congestion Control]].

## 6. UDP source port: entropy for ECMP

Leaf-spine networks spread traffic with ECMP (Equal-Cost Multi-Path), usually by mixing five header fields (the **5-tuple**) into a number, a **hash**, that picks the path:

```text
source IP + destination IP + source port + destination port + IP protocol
```

All RoCEv2 packets have destination port 4791, so the **sender port** carries a flow label that means nothing in itself. Even when many RDMA flows run between the same two machines, the network can put them on different paths, without looking at QPs or memory operations:

```text
IP + UDP headers → ECMP hash → choose a spine
```

Packets of one flow, which must stay in order, should keep the same hash input so they don't get mixed up. How the sender port is chosen and how QPs map to flows is up to the card: don't assume the sender port is the QP number, or that one QP automatically spreads over all ECMP paths. Reference: [NVIDIA: RoCEv2 flow identifier](https://networking-docs.nvidia.com/winofdocumentation/55052000/rocev2). How ECMP behaves in a real network (collisions, hotspots, elephant flows) is in [[data-center-fabric_en|IV-K-02 Data Center Fabric]].

This shows a key idea behind RoCE: **existing Ethernet/IP switches shouldn't need to understand RDMA.**

## 7. What a switch sees and does not see

A switch passing on RoCEv2 reads the Ethernet, IP and UDP headers, DSCP and ECN. It normally doesn't need to understand RDMA WRITE versus READ, queue pairs, memory addresses, `rkey`s or memory regions; those live in the BTH / RETH that only RNICs read, a bit like a postal worker reading the envelope but never the letter:

```text
                    RDMA knowledge
Sender RNIC ─────────────────────────── Receiver RNIC
     │                                        │
     └──────────── Ethernet network ──────────┘
             switches only need to understand
                 Ethernet / IP / UDP / QoS
```

Some devices can look deeper or report more statistics, but basic forwarding doesn't depend on it. This split is what lets RoCE use a standard data center network.

## 8. Addressing and MTU

### 8.1 GIDs: the RoCE address

RDMA names its ports by GIDs (Global Identifiers, 128 bits). On a RoCE port, the RDMA device keeps a **GID table** built from the IP addresses of its Ethernet connection (netdev). An IPv4 address shows up in a padded-out form, such as `::ffff:10.0.0.1`, and every entry has a type, RoCE v1 or RoCE v2. A RoCEv2 GID is really just the connection's IP address.

- Programs that create QPs directly must pick a **GID index** (a row in that table) whose type is RoCE v2 and whose address is the IP (and VLAN) they mean to use; perftest takes it as `-x`.
- RDMA_CM picks the GID from the IP address by itself.
- No IP address on the connection, or the wrong VLAN, means no usable RoCEv2 GID.

### 8.2 Two different MTUs

| MTU | Possible values | Example |
|---|---|---|
| Ethernet MTU of the connection (netdev) | Any size the link supports | 9000 B (jumbo frames) |
| RDMA path MTU | 256, 512, 1024, 2048 or 4096 B | 4096 B |
| Switch port MTU | Up to the switch's maximum | ≥ 9216 B |

The **MTU** is the biggest packet allowed. The RDMA path MTU is the most RDMA data per packet, and it has to fit, along with all the headers, inside the Ethernet MTU: with a 9000-byte connection MTU the RDMA MTU in use is 4096; with 1500 it's 1024. Every switch port along the way must accept the resulting frames. If an MTU is too small somewhere, small packets get through and big ones are dropped, so RDMA stalls while ping still works. The two MTUs are different numbers, and you can't swap one for the other.

## 9. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "RoCE is RDMA" | RDMA is the ability and the way of programming it; RoCE is one way of carrying it over a network |
| "RoCEv2 is ordinary UDP socket traffic" | It's wrapped in UDP, but the data handling and the delivery rules run in the RNIC |
| "UDP is unreliable, so RoCE is unreliable" | RC's reliability comes from RDMA's delivery layer; what's promised depends on the connection type |
| "Switches must understand remote memory addresses" | Forwarding uses Ethernet / IP / UDP / QoS; memory permission checks happen in the RNIC |
| "The Ethernet MTU and the RDMA MTU are the same number" | The RDMA path MTU (at most 4096) has to fit inside the Ethernet MTU along with the headers |

## 10. Summary

> **RoCE didn't design a new network. It keeps RDMA/InfiniBand's verbs, queue pairs, memory registration, READ/WRITE operations and delivery rules, and carries them in Ethernet frames (in RoCEv2 inside UDP/IP, with destination port 4791 and a sender port that gives ECMP its variety), so they run on the Ethernet/IP networks data centers already have. Switches only need to understand Ethernet, IP and UDP; the RNIC handles everything specific to RDMA.**
