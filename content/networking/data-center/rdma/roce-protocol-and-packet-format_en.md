---
title: "IV.K.04 RoCE Protocol: Versions, Encapsulation and Packet Format"
permalink: infra/rdma_and_roce/roce_protocol_and_packet_format_en
---

[[roce-protocol-and-packet-format_zh|IV.K.04 中文版]] · [[networking/data-center/rdma/index|IV.K.00 RDMA over Ethernet]] · [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]]

This note explains how RDMA runs on Ethernet: why RoCE exists, what it reuses and what it adds, how RoCEv1 and RoCEv2 compare with InfiniBand and iWARP, and what a RoCEv2 packet contains, field by field. The RDMA operations themselves are explained in [[rdma-programming-model_en|IV.K.03 The RDMA Programming Model]]; what switches do with the packets is in [[ethernet-switch-internals_en|IV.J.01 Inside an Ethernet Switch]].

## 1. Why RoCE exists

InfiniBand was designed for HPC and RDMA from the start: low latency, high throughput, kernel bypass and low CPU overhead.

```text
Application → MPI / NCCL → RDMA verbs → InfiniBand transport → InfiniBand network and switches → remote host
```

But InfiniBand is a separate network. Using it means deploying IB host channel adapters (HCAs), IB switches, an IB fabric and IB network management.

Data centers, meanwhile, already run Ethernet NICs and switches, IP routing, VLANs, QoS, ECMP, leaf-spine topologies, monitoring and established operations. The natural question: **can we keep RDMA's high-performance communication model but run it on Ethernet?** RoCE's answer is to keep the RDMA upper layers and replace the network underneath:

```text
InfiniBand:  RDMA → IB transport → IB network layer → IB link
RoCE:        RDMA → IB transport semantics → RoCE adaptation → (UDP/IP →) Ethernet
```

In one sentence: **InfiniBand designs a network for RDMA; RoCE adapts RDMA to an existing Ethernet network.** The two share the RDMA programming model, but their links, addressing, routing, flow control and operations differ.

## 2. Reuse plus adaptation

### 2.1 Reused from RDMA and InfiniBand

RoCE did not redesign the RDMA programming model. It keeps verbs, queue pairs, memory regions, completion queues, work requests, RDMA READ / WRITE, SEND / RECEIVE, atomics, and the transport protocol specified by the IBTA (InfiniBand Trade Association). NVIDIA's RoCE protocol stack keeps this "IBTA transport protocol" directly on top of UDP/IP (RoCEv2) or Ethernet (RoCEv1).

### 2.2 Reused from Ethernet and IP

RoCE did not reinvent Ethernet frames, Ethernet switches, IP routing, VLANs, DSCP, PCP, QoS, ECN, PFC, buffers, queues, schedulers, ECMP or leaf-spine. These are existing data center mechanisms; RoCE **uses them to carry and protect RDMA traffic**.

### 2.3 What RoCE actually adds

1. **The RDMA transport on Ethernet** — the basic goal, already met by RoCEv1.
2. **UDP/IP encapsulation (RoCEv2)** — which brings Layer 3 routing.
3. **UDP destination port 4791** — identifies RoCEv2.
4. **The UDP source port as flow entropy** — lets existing ECMP spread RoCE flows over paths.
5. **IP ECN wired into RDMA congestion feedback** — switch ECN mark → receiver → CNP → sender.
6. **Rate control at the endpoint** — for example DCQCN, executed by the RNIC.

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
| API | RDMA verbs | RDMA / IB | Posts RDMA operations |
| RDMA state | QP / CQ / MR | RDMA / IB | Connections, memory and completions |
| Transport | IB transport semantics | InfiniBand | Reliability, ordering, RDMA operations |
| Adaptation | RoCE | RoCE | Moves the RDMA transport onto Ethernet |
| Encapsulation | UDP / IP | Internet protocols | Layer 3 routing |
| Identification | UDP port 4791 | RoCEv2 | Marks a packet as RoCEv2 |
| Multipath | UDP source-port entropy + ECMP | RoCEv2 + IP | Uses several network paths |
| QoS | DSCP / PCP | IP / Ethernet | Puts RoCE traffic into its own priority |
| Queues and buffers | Switch chip | Ethernet switches | Hold and schedule RoCE packets |
| Congestion signal | ECN | IP | Marks congestion early |
| RDMA feedback | CNP | RoCE congestion management | Brings the congestion news back to the sender |
| Rate control | DCQCN and others | RoCE ecosystem | The RNIC slows down |
| Emergency flow control | PFC | Ethernet (DCB) | Pauses a priority under severe congestion |
| Topology | Leaf-spine | Data center design | Builds a large network |
| Routing | ECMP | IP | Spreads traffic over the paths |
| Destination | RNIC + DMA | RDMA | Accesses remote memory directly |

The design succeeded because it did not ask data centers to build a new kind of network. The Ethernet/IP infrastructure keeps doing forwarding, routing, multipath, QoS and congestion signaling, while the RNIC takes care of RDMA semantics, memory access, transport state, reliability and congestion reaction.

## 3. InfiniBand, RoCEv1, RoCEv2 and iWARP

| Technology | Protocol path | Network reach and infrastructure | Where reliability and flow control live |
|---|---|---|---|
| InfiniBand | RDMA → IB transport → IB network / link | Dedicated IB HCAs, switches, fabric and management | The transport services provide reliability; links use credit-based flow control |
| RoCEv1 | RDMA → IB transport → Ethernet (EtherType `0x8915`) | Native RoCEv1 stays inside one Layer 2 domain | RDMA transport semantics; PFC can be deployed on the Ethernet side |
| RoCEv2 | RDMA → IB transport → UDP/IP → Ethernet | Routable over IPv4/IPv6; suits Layer 3 leaf-spine | RC reliability in the RNIC; congestion control can use ECN / CNP / DCQCN |
| iWARP | RDMAP → DDP → MPA → TCP → IP → Ethernet | Another way to run RDMA over IP and Ethernet | TCP provides reliability and congestion control, combined with RDMA offload |

iWARP shows that "RDMA over Ethernet" does not mean only RoCE. References: [NVIDIA: RoCEv2](https://networking-docs.nvidia.com/winofdocumentation/55052000/rocev2), [IETF RFC 5040: RDMA Protocol (RDMAP)](https://www.rfc-editor.org/info/rfc5040/).

## 4. RoCEv1: RDMA on Layer 2

RoCEv1 puts the IB transport directly into an Ethernet frame, identified by EtherType `0x8915`:

```text
RDMA → IB transport → RoCEv1 → Ethernet
```

Two servers on the same Ethernet switch can do RDMA this way. But RoCEv1 stays inside one Layer 2 broadcast domain, while modern data centers are routed Layer 3 fabrics:

```text
Server → Leaf → Spine → Leaf → Server
```

If RDMA can only live inside one Layer 2 domain, it cannot grow with the fabric. That is why RoCEv2 was created.

## 5. RoCEv2: the packet, field by field

### 5.1 Layers in the packet

RoCEv2 keeps the RDMA transport and wraps it in UDP and IP:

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

Because ordinary IP routers can forward it, RoCEv2 turns "Layer 2 RDMA" into **routable Layer 3 RDMA** that crosses IP routers and leaf-spine fabrics. Red Hat and NVIDIA both describe RoCEv2 as UDP over IPv4 or IPv6 with destination port 4791.

### 5.2 Who uses which field

| Field | Carries | Who uses it |
|---|---|---|
| Ethernet | Destination / source MAC of the next hop (learned through ARP) | Each switch port: Layer 2 forwarding |
| VLAN tag | VLAN ID and PCP (802.1Q), if the port is tagged | Switch: VLAN membership, optionally Layer 2 priority |
| IPv4 / IPv6 | Source / destination IP (these are the RoCEv2 GIDs); the ToS / Traffic Class byte with DSCP 26 and the ECN bits | Switches: routing, classification on DSCP, setting CE when the RoCE queue is deep |
| UDP | Source port = flow entropy; destination port 4791 = RoCEv2 | Switches: ECMP hash. Receiving NIC: "this is RoCE" |
| IB BTH (Base Transport Header) | Opcode (for example RDMA WRITE), destination QP, PSN (packet sequence number) | Receiving RNIC: which QP? in order? |
| RETH (RDMA Extended Transport Header) | Remote virtual address, `rkey`, DMA length | Receiving RNIC: is this allowed? where to DMA? |
| Payload | At most the RDMA path MTU per packet, e.g. 4096 B | DMA into the receiver's memory |
| ICRC (Invariant CRC) | Checksum over the fields that do not change in transit | Receiving RNIC: end-to-end integrity |
| FCS (Frame Check Sequence) | Ethernet checksum | Every hop: per-link integrity |

This is a logical view that leaves out padding and some header fields. A large WRITE is split into several packets: only the first (or only) packet carries the RETH, the rest carry the BTH and payload. Other operations carry other extension headers. The ICRC skips fields that switches may legitimately change, such as the TTL and the ECN bits, so a switch can mark CE without breaking the end-to-end check.

### 5.3 The ToS byte: DSCP and ECN together

In IPv4 the ToS byte (in IPv6, Traffic Class) holds **DSCP in its upper 6 bits and ECN in its lower 2 bits**:

```text
ToS = DSCP × 4 + ECN

DSCP 26, ECN 00 (not ECN-capable)    → ToS 104 (0x68)
DSCP 26, ECN 10 (ECT(0), set by NIC) → ToS 106 (0x6A)
DSCP 26, ECN 11 (CE, set by switch)  → ToS 107 (0x6B)
```

Configuration tools often ask for the "RoCE ToS"; 104 means DSCP 26. The NIC sets the ECT bits when ECN is enabled, and a congested switch rewrites them to CE. How DSCP maps to a switch queue is in [[ethernet-switch-internals_en#6. QoS: classification, priorities and queues|IV.J.01 Inside an Ethernet Switch, §6]]; what a CE mark triggers is in [[roce-congestion-control_en|IV.K.05 RoCE Congestion Control]].

### 5.4 Why UDP and not TCP

RoCEv2 is not "RDMA over TCP". The RDMA transport already has its own reliability and ordering semantics, so RoCE does not need TCP's byte stream, acknowledgements or congestion window. UDP is a light, connectionless wrapper: IP provides routing, and the UDP ports identify the protocol and help spread traffic over paths. Think of UDP as **the shell that carries RoCE into the IP world, not RoCE's reliability layer**.

### 5.5 Where reliability lives

```text
Application → RDMA transport (reliability, ordering) → UDP → IP
```

**UDP being unreliable does not make everything carried over UDP unreliable.** For RC, the sequence numbers, acknowledgements, retransmission and error handling are implemented by the RDMA transport at the endpoints; NVIDIA describes RoCEv2 as running the IB transport protocol, with its own end-to-end reliable delivery, over UDP. UC and UD give weaker guarantees, so RC's reliability cannot be generalized to all RDMA traffic.

Reliable does not mean "loss costs nothing" either. Retries, timeouts and recovery add latency, and once retries run out, the operation or the connection fails. How well a particular RNIC copes with loss and reordering depends on its implementation. This is why RoCE deployments try to control congestion before packets are lost; see [[roce-congestion-control_en|IV.K.05 RoCE Congestion Control]].

## 6. UDP source port: entropy for ECMP

Leaf-spine networks spread traffic with ECMP (Equal-Cost Multi-Path), usually by hashing the 5-tuple:

```text
source IP + destination IP + source port + destination port + IP protocol
```

All RoCEv2 packets have destination port 4791, so the **source port** carries an opaque flow identifier. Even when many RDMA flows run between the same two hosts, the network can map them to different paths — without parsing QPs or memory operations:

```text
IP + UDP headers → ECMP hash → choose a spine
```

Packets of one ordered flow should keep the same hash input, to avoid reordering. How the source port is derived and how QPs map to flows is up to the device: do not assume the source port is the QP number, or that one QP automatically spreads over all ECMP paths. Reference: [NVIDIA: RoCEv2 flow identifier](https://networking-docs.nvidia.com/winofdocumentation/55052000/rocev2). How ECMP behaves in a fabric — collisions, hotspots, elephant flows — is in [[data-center-fabric_en|IV.J.02 Data Center Fabric]].

This reflects a central design idea of RoCE: **existing Ethernet/IP switches should not need to understand RDMA.**

## 7. What a switch sees and does not see

A switch forwarding RoCEv2 reads the Ethernet, IP and UDP headers, DSCP and ECN. It normally does not need to understand RDMA WRITE versus READ, queue pairs, remote addresses, `rkey`s or memory regions — those live in the BTH / RETH that only RNICs interpret:

```text
                    RDMA knowledge
Sender RNIC ─────────────────────────── Receiver RNIC
     │                                        │
     └──────────── Ethernet network ──────────┘
             switches only need to understand
                 Ethernet / IP / UDP / QoS
```

Some devices offer deeper protocol recognition or telemetry, but basic forwarding does not depend on it. This split is what lets RoCE use a standard data center network.

## 8. Addressing and MTU

### 8.1 GIDs: the RoCE address

RDMA identifies ports by GIDs (Global Identifiers, 128 bits). On a RoCE port, the RDMA device keeps a **GID table** derived from the IP addresses of its Ethernet interface (netdev). An IPv4 address appears in IPv4-mapped form, such as `::ffff:10.0.0.1`, and every entry has a type, RoCE v1 or RoCE v2. A RoCEv2 GID is, in effect, the interface's IP address.

- Applications that create QPs directly must choose a **GID index** whose type is RoCE v2 and whose address is the intended IP (and VLAN); perftest takes it as `-x`.
- RDMA_CM chooses the GID from the IP address automatically.
- No IP address on the interface, or the wrong VLAN, means no usable RoCEv2 GID.

### 8.2 Two different MTUs

| MTU | Possible values | Example |
|---|---|---|
| Ethernet MTU of the interface (netdev) | Any size the link supports | 9000 B (jumbo frames) |
| RDMA path MTU | 256, 512, 1024, 2048 or 4096 B | 4096 B |
| Switch port MTU | Up to the switch's maximum | ≥ 9216 B |

The RDMA path MTU is the largest RDMA payload per packet, and it must fit, together with all headers, into the Ethernet MTU: with a 9000-byte interface MTU the active RDMA MTU is 4096; with 1500 it is 1024. Every switch port on the path must accept the resulting frames. If an MTU is too small somewhere, small packets pass and large ones are dropped — RDMA stalls while ping still works. The two MTUs are different numbers and are not interchangeable.

## 9. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "RoCE is RDMA" | RDMA is the capability and the programming model; RoCE is one way of carrying it over a network |
| "RoCEv2 is ordinary UDP socket traffic" | It uses UDP encapsulation, but the data path and the transport semantics run in the RNIC |
| "UDP is unreliable, so RoCE is unreliable" | RC's reliability comes from the RDMA transport; the guarantee depends on the service type |
| "Switches must understand remote memory addresses" | Forwarding uses Ethernet / IP / UDP / QoS; memory permission checks happen in the RNIC |
| "The Ethernet MTU and the RDMA MTU are the same number" | The RDMA path MTU (at most 4096) must fit inside the Ethernet MTU together with the headers |

## 10. Summary

> **RoCE did not design a new network. It keeps RDMA/InfiniBand's verbs, queue pairs, memory registration, READ/WRITE operations and transport semantics, and carries them in Ethernet frames — in RoCEv2 inside UDP/IP, with destination port 4791 and a source port that gives ECMP its entropy — so that they run on existing Ethernet/IP fabrics. Switches only need to understand Ethernet, IP and UDP; the RNIC handles everything RDMA-specific.**
