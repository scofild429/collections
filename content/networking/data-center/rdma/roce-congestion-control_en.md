---
title: "IV.K.05 RoCE Congestion Control: ECN, CNP, DCQCN and PFC"
permalink: infra/rdma_and_roce/roce_congestion_control_en
---

[[roce-congestion-control_zh|IV.K.05 中文版]] · [[networking/data-center/rdma/index|IV.K.00 RDMA over Ethernet]] · [[rdma-roce-overview_en|IV.K.01 RDMA and RoCE Overview]]

This note explains what happens when traffic arrives at a queue faster than it can leave: how ECN marks the problem, how CNPs carry the news back, how DCQCN slows the senders down, and how PFC acts as an emergency brake — and what that brake costs. It assumes the switch basics (buffers, queues, priorities) from [[ethernet-switch-internals_en|IV.J.01 Inside an Ethernet Switch]]; where congestion comes from is in [[data-center-fabric_en|IV.J.02 Data Center Fabric]].

## 1. Why RoCE cares about congestion

A typical TCP network tolerates loss:

```text
queue full → packet dropped → TCP detects the loss → retransmission → congestion window shrinks
```

That works well for the Internet. RDMA, however, aims for very low latency, high throughput, very low CPU overhead and predictable performance, and frequent drops, retries, timeouts and recovery hurt all of these. (Why RC can recover from loss at all, and what that costs, is in [[roce-protocol-and-packet-format_en#5.5 Where reliability lives|IV.K.04 RoCE Protocol, §5.5]].) RoCE deployments therefore try to **detect and control congestion before packets are lost**.

The basic problem:

```text
Server A ─┐
Server B ─┤
Server C ─┼── switch ──→ Server X
Server D ─┘
```

Four servers each send 100 Gbit/s toward one 100 Gbit/s port: 400 Gbit/s in, 100 Gbit/s out. The excess can only wait in the switch's buffer, and that buffer is finite.

## 2. The mechanisms at a glance

| Mechanism | Full name | Question it answers | Where it runs |
|---|---|---|---|
| ECN | Explicit Congestion Notification | Did this packet pass through congestion? | Switch marks, endpoint reads |
| CE | Congestion Experienced | "This IP packet has been marked as having seen congestion" | The ECN field of the packet |
| CNP | Congestion Notification Packet | How does the news get back to the RDMA sender? | Receiving RNIC sends, sending RNIC receives |
| DCQCN | Data Center Quantized Congestion Notification | How much should the sender slow down, and how does it recover? | Endpoint control logic, mainly in the sending RNIC |
| PFC | Priority-based Flow Control | How do we stop a buffer from overflowing right now? | Each switch or NIC toward its adjacent upstream |
| Headroom | — | Where do the packets go that still arrive after a pause was sent? | Switch buffer |

**ECN produces the signal, CNP carries the feedback, DCQCN changes the sending behavior, and PFC stops the link when that is not enough.** Configuring only one link of this chain does not make the loop work. In short: ECN + DCQCN are the soft brake, PFC is the emergency brake.

## 3. Rate, time and capacity

The fluid model from [[ethernet-switch-internals_en#7.2 What a buffer can and cannot do|IV.J.01 Inside an Ethernet Switch, §7.2]] explains why reaction time matters. While the input exceeds the output, the backlog grows at:

```text
dQ/dt ≈ (R_in − R_out) / 8        bytes per second, rates in bit/s
```

### 3.1 How much builds up during the feedback delay

Let `T_feedback` be the time from the switch starting to mark until the lower rate actually reaches the bottleneck. During that time the extra backlog is roughly:

```text
ΔQ_feedback ≈ max(0, R_in − R_out) × T_feedback / 8
```

`T_feedback` includes the marked packet traveling on to the receiver, the receiver generating a CNP, the CNP traveling back, the sender updating its rate, and the slower traffic reaching the bottleneck again. It is not simply "one RTT". For 8 × 400G into one 400G port, every microsecond of feedback delay adds about 350 kB.

So ECN must start early enough — and even when marking works correctly, a strong incast can grow faster than the loop can react before PFC triggers.

### 3.2 BDP is not headroom

The **BDP (bandwidth-delay product)** is:

```text
BDP = bandwidth × RTT / 8
```

It estimates how much data must be in flight to keep a path busy; 400G with a 10 μs RTT gives 500 kB. BDP, switch queue capacity and PFC headroom are all "rate × time", but over different time spans and in different places. Headroom only covers what still arrives on one link before a pause takes effect (§9.3), so a whole-path BDP is not the right headroom for every port.

## 4. ECN: mark before dropping

### 4.1 How marking works

The switch watches the queue occupancy. When the marking condition is met, it sets **CE** on ECN-capable IP packets passing through and **keeps forwarding them**, so the receiver learns that the path was congested.

```mermaid
flowchart LR
    A["Sender: ECT packet"] --> B["Switch: watch queue occupancy"]
    B --> C{"Marking condition met?"}
    C -- "no" --> D["Forward normally"]
    C -- "yes" --> E["Set ECN to CE, keep forwarding"]
    D --> F["Receiver RNIC"]
    E --> F
```

ECN is an existing IP mechanism, not a RoCE invention. RoCE's contribution is turning the mark into feedback for RDMA senders (§5).

### 4.2 ECN codepoints

The two ECN bits in the IP header:

| Bits | Meaning |
|---|---|
| `00` | Not-ECT: the sender does not support ECN |
| `10` | ECT(0): ECN-capable transport |
| `01` | ECT(1): the other ECN-capable codepoint |
| `11` | CE: congestion experienced |

A Not-ECT packet must not be treated as ECT, and enabling ECN does not mean "no drops": a full buffer, admission failures or other drop conditions can still discard packets. These notes cover the classic RoCE/ECN usage only and do not mix in ECT meanings from other congestion control schemes. Reference: [RFC 3168](https://www.rfc-editor.org/rfc/rfc3168.html).

### 4.3 Thresholds: Kmin, Kmax and marking probability

The simplest picture is a single ECN threshold: above a certain queue depth, start marking. Real switches usually use a RED-like curve with `Kmin`, `Kmax` and a maximum probability:

```text
queue below Kmin         → no marking
between Kmin and Kmax    → mark with rising probability
above Kmax               → mark every packet (or as the policy says)
```

The exact curve and its units are device-specific; "x % of the buffer" does not describe all hardware.

Choosing the threshold is a trade-off:

| Threshold | Effect |
|---|---|
| Too low | Short, harmless bursts already trigger ECN → CNP → rate cuts; senders slow down too early, and a 400G link may carry only about 200G (underutilization) |
| Too high | Marking starts only when the queue is already deep: more queuing delay, and the feedback arrives so late that PFC becomes more likely |

These outcomes also depend on the DCQCN parameters and the traffic pattern, not on the threshold alone.

## 5. CNP: the receiver hands the signal back

The switch only says "it is congested here". The one that must slow down is the **sending RNIC**. RoCE bridges this gap: when the receiving RNIC sees a CE-marked RoCE packet, it sends a **CNP (Congestion Notification Packet)** back to the sender.

```text
Sender RNIC ── DATA ──→ switch ── DATA + CE ──→ Receiver RNIC
     ↑                                               │
     └──────────────── CNP ──────────────────────────┘
```

This turns an IP-level congestion mark into **RDMA endpoint feedback**. NVIDIA's RoCE documentation describes RoCEv2 congestion management exactly this way: the network uses ECN to tell the receiver that congestion was experienced, and the receiver returns CNPs to the source.

Details:

- The receiver still processes the data normally. A CNP is **not an acknowledgement**, and it does not carry a rate that the sender must adopt.
- CNP generation is rate-limited per flow (or a related context): not every CE-marked packet produces a CNP. The original DCQCN design sends at most one CNP per flow every 50 μs.
- CNPs travel on the reverse path. If they are delayed, queued behind data or lost, the loop weakens — which is why CNPs usually get their own high-priority class (DSCP 48 → priority 6 in these notes).

## 6. Three roles: CP, NP and RP

| Role | Full name | Usually | Action |
|---|---|---|---|
| CP | Congestion Point | The bottleneck switch | Detects the backlog, ECN-marks packets |
| NP | Notification Point | The receiving RNIC | Sees CE, generates CNPs |
| RP | Reaction Point | The sending RNIC | Processes CNPs, adjusts its sending rate |

```text
 Sender RNIC              Switch               Receiver RNIC
     RP                     CP                      NP
     │──── RoCE DATA ──────→│                       │
     │                      │ queue grows           │
     │                      │ ECN CE                │
     │                      └──────────────────────→│
     │←──────────────────── CNP ────────────────────│
     ▼
 rate control
```

The CP detects congestion, the NP turns it into a notification, and the RP actually changes the rate. Roles are defined per data direction: one RNIC can be the RP for some flows and the NP for others. For an RDMA READ the request goes one way and most of the data comes back the other way, so first be clear which data flow you are analyzing.

## 7. DCQCN: rate control at the sender

### 7.1 What it is

DCQCN is a classic end-to-end, rate-based congestion control for RoCE whose rate logic runs in the RNIC. It is **one** congestion control used with RoCE — not "the RoCE protocol" itself, and not the only option.

Qualitatively:

```text
CNPs keep arriving:            400G → 300G → 250G → 200G
no new CNPs, recovery phase:   200G → 220G → 240G → 270G → ...
```

These numbers only show the direction; DCQCN does not prescribe fixed steps. Congestion → decrease the rate; no congestion → increase it again.

### 7.2 As a control system

| Control-system part | In DCQCN |
|---|---|
| Plant | Network load, the bottleneck queue |
| Measurement and signal | The CP's queue observation and ECN CE marks |
| Feedback channel | CNPs from the NP |
| Controller | DCQCN state and algorithm in the RP |
| Control variable | Sending rate |
| Goal | High utilization, small queues, low latency, few drops, fairness between flows |

### 7.3 The algorithm, briefly

The original DCQCN keeps, for each rate-limited flow, a current rate `R_C`, a target rate `R_T` and an estimate `α` of how congested the path is. When a CNP arrives:

```text
R_T ← R_C
R_C ← R_C × (1 − α/2)
α   ← (1 − g) × α + g
```

Without CNPs, `α` decays on a timer (`α ← (1 − g) × α`). Recovery is driven by a timer and a byte counter and goes through phases: **fast recovery**, `R_C ← (R_T + R_C) / 2`, for a fixed number of steps; then **additive increase**, which also raises `R_T`; then the more aggressive **hyper increase**. Probabilistic marking at the CP, CNP pacing at the NP and these rate states together determine the behavior. Initial values, timers, update order and hardware parameters belong to the implementation. Reference: [the original DCQCN paper (Zhu et al., SIGCOMM 2015), §3](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/lossless.pdf).

### 7.4 The closed loop

```mermaid
flowchart LR
    A["RP: sending rate"] --> B["Fabric: flows compete for resources"]
    B --> C["CP: queue grows"]
    C --> D["Packets marked ECN CE"]
    D --> E["NP: receives data, sends CNP"]
    E --> F["RP: updates state and rate"]
    F --> A
```

The backlog only shrinks once the total input falls below the effective output. When demand exceeds capacity for a long time, the senders have to share the bottleneck; they cannot all keep their line rate without queues.

## 8. Why PFC is still needed

DCQCN does not act instantly. The full loop — the switch detects congestion, marks packets, a marked packet reaches the receiver, the receiver sends a CNP, the CNP reaches the sender, the sender slows down — takes time, and meanwhile the queue keeps growing:

```text
30% → 40% (ECN starts) → 50% → 60% → 70% → 80% (PFC triggers)
```

A strong incast or a synchronized burst can outrun the loop. Then PFC pauses locally, headroom absorbs what is still arriving, and DCQCN later reduces the sustained input at the source.

## 9. PFC: hop-by-hop, per-priority flow control

### 9.1 What it does

PFC (Priority-based Flow Control, IEEE 802.1Qbb) belongs to Ethernet DCB (Data Center Bridging); RoCE did not invent it. When a protected ingress resource reaches its threshold, the downstream device sends a PFC frame to its **adjacent upstream** device, asking it to stop sending one priority:

```text
data:  A ─────→ B ─────→ C
PFC:   A ←PAUSE B ←PAUSE C
```

B's pause to A is a new link-level control frame that B generates because its own buffer is filling — C's PFC frame is not forwarded end to end like an IP packet. Pausing priority 3 lets priorities 0 and 5 continue, whereas the classic link-level PAUSE stops the whole link.

### 9.2 XOFF, XON and hysteresis

- **XOFF:** buffer occupancy reaches the pause threshold → ask the upstream to pause.
- **XON:** occupancy falls to the resume threshold → let the upstream resume.
- Measured on the same counter, `XON < XOFF`. This **hysteresis** keeps the link from flapping around a single threshold.

Examples such as "pause above 80 %, resume below 40 %" are illustrations, not hardware recommendations; real devices are configured in bytes, cells, dynamic shared-pool thresholds, or as the gap between XOFF and XON.

A PFC frame carries a pause time for each priority, in quanta of 512 bit times. The upstream resumes when the time expires or when it receives a pause time of zero for that priority; during sustained congestion the pause is refreshed. Reference: [NVIDIA Cumulus Linux: buffer and queue management](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-42/Layer-1-and-Switch-Ports/Buffer-and-Queue-Management/).

```mermaid
flowchart TD
    A["Protected ingress PG / buffer receives data"] --> B{"Reached XOFF?"}
    B -- "no" --> A
    B -- "yes" --> C["Send PFC PAUSE to the adjacent upstream"]
    C --> D["Upstream stops that priority"]
    C --> E["Headroom absorbs data still arriving"]
    D --> F["Backlog drains while the downstream can send"]
    E --> F
    F --> G{"Down to XON?"}
    G -- "no" --> F
    G -- "yes" --> H["Send resume; upstream continues"]
    H --> A
```

Pausing the upstream does not guarantee that the queue drains: if this device is itself paused by its downstream, or the downstream has failed, the buffer may not empty.

### 9.3 Why headroom is needed

After a PFC frame is sent, the upstream does not stop instantly:

1. The downstream has to detect the threshold and generate and send the PFC frame.
2. The frame needs time to propagate to the upstream.
3. The upstream MAC / NIC / switch has to process it and stop that priority.
4. Packets already in its transmit pipeline or on the wire still arrive.

**Headroom** holds this in-flight traffic. It is the safety margin after XOFF, reserved in advance — not unlimited space found when the buffer is already full.

A conservative first-order estimate for one protected ingress:

```text
H_required ≳ R_link × T_stop / 8 + margin for packets, pipelines and accounting
```

`T_stop` covers everything from the threshold trigger until the last affected byte has arrived: link speed, cable length and propagation, device reaction, maximum frame size and internal pipelines. The formula ignores any draining during that time; it gives the order of magnitude and does not replace the vendor's buffer calculation.

Example: a 400G link and an assumed 2 μs stop time already give `R × T / 8 = 100,000 B` before any margin. When several ingresses may need headroom at the same time, check both each one's guarantee and whether the pool can hold them all together.

Too little headroom drops packets after PFC was sent but before it took effect; too much takes shared buffer away from normal bursts. The setting must match the real links and the chip. Reference: [NVIDIA Cumulus Linux: PFC buffers and link delay](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-517/Layer-1-and-Switch-Ports/Quality-of-Service/).

### 9.4 PFC is flow control, not congestion control

PFC tells the neighbor "stop this priority for now". It does not decide:

- which end-to-end flows should slow down, and by how much;
- how the senders share the bottleneck fairly;
- how sustained demand comes down below the capacity.

It protects buffers through backpressure — which can push the queue from downstream to upstream — while the excess demand remains. PFC is **flow control**, not complete end-to-end **congestion control**.

### 9.5 Side effects

| Problem | How it arises | Impact |
|---|---|---|
| HOL / same-priority blocking | Congested flows get their shared priority paused | Flows to uncongested destinations stop as well |
| Congestion spreading | C pauses B; B backs up and pauses A | A local bottleneck spreads to more links and devices |
| Pause storm | Sustained or abnormal floods of PAUSE frames keep links stopped | Throughput collapses, latency rises, failures spread |
| Unfairness | Pauses act per port and priority, but ports carry different numbers of flows | Senders get uneven bandwidth |
| Deadlock | Buffer dependencies form a cycle; devices pause each other and nothing drains | The affected traffic stops indefinitely |

Head-of-line blocking caused by PFC:

```text
one priority's queue:
  Packet A → congested destination
  Packet B → normal destination
  Packet C → normal destination
→ the priority is paused because of A, so B and C stop as well
```

Congestion spreading:

```text
Switch C congested → PAUSE → Switch B paused → B's buffer fills → B pauses A
A ←PAUSE─ B ←PAUSE─ C
```

Pause storm:

```text
Switch A ←→ Switch B
   ↑ PAUSE     ↑ PAUSE
Switch C ←→ Switch D
```

A pause storm and a deadlock are related but not the same: a storm is persistent pausing, a deadlock is a cyclic resource dependency. Several devices pausing each other does not by itself prove a deadlock.

### 9.6 PFC watchdog

Some switches have a **PFC watchdog** that detects queues paused for too long and recovers — for example by ignoring PAUSE frames for a while or dropping the stuck queue's traffic — to break the stall and stop it from spreading. A watchdog restores progress by deliberately giving up "lossless" behavior; its actions, thresholds and scope depend on the device. Reference: [NVIDIA Cumulus Linux: PFC watchdog](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-517/Layer-1-and-Switch-Ports/Quality-of-Service/#pfc-watchdog).

## 10. How ECN/DCQCN and PFC work together

### 10.1 One end-to-end loop plus one hop-by-hop guard

| Aspect | ECN → CNP → DCQCN | PFC |
|---|---|---|
| Scope | End to end | One link, hop by hop |
| Granularity | Per flow / QP, or the implementation's rate context | Per priority on a port |
| Signal path | Data carries CE to the receiver; a CNP comes back | The downstream sends a control frame to its neighbor |
| Action | The sender lowers its rate and recovers gradually | The upstream stops and resumes that priority |
| Purpose | Reduce the input at the source while keeping utilization | Protect a local buffer that is about to run out |
| Speed | About one feedback round trip | Local and fast, but still has propagation and processing delay |
| Limits | Feedback lag; bad parameters cause underuse or oscillation | Coarse blocking, congestion spreading, pause storms |

This is not a sequential program in which ECN finishes before PFC starts. Both can be active at the same time and trigger independently; during a PFC pause, earlier data and CNPs are still traveling through the network.

In short: **ECN + CNP + DCQCN = active rate control; PFC = emergency insurance.** For DCQCN to be effective, PFC must not trigger before ECN has had a chance to mark.

### 10.2 Threshold order

On one simplified occupancy scale, the design rule reads:

```text
buffer used by the RoCE priority
  full ──────── drop (should not happen from congestion if PFC + headroom are right)
  headroom ──── absorbs bytes already in flight after XOFF
  XOFF ──────── send PFC PAUSE upstream
  XON ───────── PAUSE released (on the way down)
  Kmax ──────── mark every packet
  Kmin ──────── ECN starts marking, probability rises
  0 ─────────── forward normally
```

That is `Kmin < Kmax < XOFF < buffer full`, with resume at XON: ECN + DCQCN act first and PFC is the last resort. The room between the ECN start and XOFF has to cover the feedback window (`ΔQ_feedback`, §3.1).

**In a real switch, ECN usually watches the egress queue while PFC watches ingress priority-group occupancy** — the DCQCN paper points this out explicitly — so the two settings are not two values of one counter, and subtracting them does not give the real feedback margin. What has to hold in practice:

1. ECN produces feedback early enough while congestion builds up normally.
2. PFC triggers before the protected resource is exhausted.
3. Headroom can take the data that arrives before the pause takes effect.
4. All of this still holds with shared pools, dynamic admission and many active ingresses at once.

Where one counter is a fair approximation, use `ΔQ_feedback` (§3.1) for the room the feedback loop needs and `H_required` (§9.3) for the room the pause needs. They belong to different control paths and should not be merged into one fixed percentage.

### 10.3 Three operating states

| State | What happens | What you observe |
|---|---|---|
| Normal load | The input does not stay above the service rate | Shallow queues, low latency, few or no congestion signals |
| Controlled congestion | ECN → CNP → the RP slows down; the input converges | ECN / CNP activity, bounded queues, PFC rare |
| Strong burst or abnormal congestion | The feedback is not yet effective, or is misconfigured; resources near their limit | PFC and headroom engage; in bad cases drops or watchdog recovery |

The ideal is:

```text
congestion → ECN → CNP → DCQCN → sender slows down → queue drains
```

with PFC triggering **rarely** — not "PFC, PFC, PFC, PFC". Healthy does not mean that all ECN / CNP counters stay at zero: those signals are a normal part of congestion control. The goal is high utilization, small queues, low latency and an acceptably low loss rate.

If PFC fires often, the network needs a closer look: ECN and DCQCN parameters, buffers and headroom, QoS mapping, topology, oversubscription and incast. A checklist is in [[roce-configuration-and-troubleshooting_en#9. When PFC fires often|IV.K.06 RoCE Configuration, Bring-up and Troubleshooting, §9]].

### 10.4 The whole mechanism

```mermaid
flowchart TD
    A["Sending RNIC / RP"] --> B["RoCEv2 packets"]
    B --> C["QoS classification: priority / PG / TC"]
    C --> D["Network resources: buffer + queue + scheduler"]
    D --> E["Delivered to the receiving RNIC / NP"]
    D -. "ECN policy triggers" .-> F["Packet gets CE"]
    F --> E
    E -. "sees CE, sends CNP per its rules" .-> G["CNP back to the sender"]
    G --> H["DCQCN updates the sending rate"]
    H --> A
    D -. "protected ingress resource reaches XOFF" .-> I["PFC pauses that priority on the adjacent upstream"]
    I --> J["Headroom absorbs data still arriving"]
    J --> K["Buffer drains to XON"]
    K --> L["Priority resumes"]
```

## 11. Lossless and lossy RoCE

### 11.1 PFC is not part of the definition of RoCEv2

A common mistake is to think `RoCE = PFC`. RoCE defines how RDMA is carried; PFC is an Ethernet flow-control tool. RoCE can run on:

| Design | Usual parts | What must be validated |
|---|---|---|
| Lossless RoCE | QoS, ECN / CNP, endpoint rate control, PFC, headroom | Pause margins, consistent configuration along the whole path, PFC propagation and failure recovery |
| Lossy RoCE | QoS, ECN / CNP, endpoint rate control, endpoint loss recovery | Performance of loss / reordering recovery, tail latency, retry exhaustion, what the workload tolerates |

The classic design is ECN + endpoint congestion control + PFC, which avoids drops from buffer overflow. With a suitable design, capable endpoints and a tolerant workload, some modern RoCEv2 networks rely mainly on ECN + endpoint congestion control and use PFC less or not at all. Vendor documentation distinguishes a lossless mode with PFC + ECN from a lossy mode with ECN only; the capabilities cannot be inferred from the protocol name. Reference: [NVIDIA Cumulus Linux: RoCE lossless and lossy modes](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-512/Layer-1-and-Switch-Ports/Quality-of-Service/RDMA-over-Converged-Ethernet-RoCE/).

PFC is an important tool of RoCE **network design**, not part of RDMA semantics.

### 11.2 "Lossless" is not "reliable"

- **(Nearly) lossless network:** tries not to drop packets because of congestion — a property of network resources and flow control.
- **Reliable transport:** detects and recovers losses end to end, or reports an error when it cannot — a property of the transport service.

PFC cannot prevent physical errors, device failures, routing black holes, misconfiguration or watchdog drops, so "lossless" never means "never loses a packet". RC cannot complete an operation through unlimited failures either. Likewise, lossy RoCE does not mean "loss doesn't matter", and simply turning PFC off is not a design: the endpoint implementation, congestion control, MTU, traffic pattern and failure recovery all have to be evaluated.

## 12. Common misconceptions

| Misconception | Better understanding |
|---|---|
| "ECN, CNP and DCQCN are one thing" | They mark, carry the feedback and control the rate, respectively |
| "DCQCN is RoCE" | DCQCN is one congestion control used with RoCE; others exist |
| "PFC pauses exactly the congested flow" | It pauses a whole priority on the adjacent link, which can affect many flows |
| "Once PFC is sent, the upstream stops immediately" | Propagation and processing take time; that is why headroom exists |
| "ECN and PFC thresholds can be compared as plain numbers" | First check ingress vs. egress, queue vs. PG, the units and the shared-pool accounting |
| "RoCE requires PFC" | PFC is a deployment choice; lossy RoCE needs matching endpoint capability and validation |
| "No packet loss means good performance" | Also look at throughput, fairness, pause time, queue depth and tail latency |

## 13. Summary

```text
ECN    → detects congestion early and marks packets
CNP    → carries the congestion news back to the sender
DCQCN  → lowers the sending rate, then recovers it
PFC    → pauses one priority on the previous hop if all of this is too slow
```

> **QoS puts RoCE traffic into its own queue; the buffer absorbs short bursts; ECN marks packets once the queue starts to grow; the receiver returns CNPs to the sender; DCQCN lowers or restores the sending rate from that feedback; and if congestion grows faster than DCQCN can react, PFC acts as the last emergency brake by pausing that priority. Together they keep RoCE low-latency, high-throughput and close to lossless.**
