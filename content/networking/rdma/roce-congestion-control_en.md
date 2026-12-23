---
title: "IV-L-05 Congestion Control"
permalink: infra/rdma_and_roce/roce_congestion_control_en
---

[[roce-congestion-control_zh|IV-L-05 中文版]] · [[networking/rdma/index|IV-L RDMA over Ethernet]] · [[rdma-roce-overview_en|IV-L-01 RDMA and RoCE Overview]]

This page is about traffic jams in the network: what happens when traffic arrives at a queue faster than it can leave. It covers how **ECN** marks the problem, how **CNPs** carry the news back, how **DCQCN** slows the senders down, and how **PFC** works as an emergency brake, and what that brake costs. It assumes the switch basics (buffers, queues, priorities) from [[ethernet-switch-internals_en|IV-K-01 Inside an Ethernet Switch]]; where congestion comes from is in [[data-center-fabric_en|IV-K-02 Data Center Fabric]].

## 1. Why RoCE cares about congestion

A typical TCP network puts up with lost packets:

```text
queue full → packet dropped → TCP detects the loss → retransmission → congestion window shrinks
```

That works well for the Internet. RDMA, though, aims for very short delays, high speed, hardly any CPU work and predictable performance, and frequent drops, retries, timeouts and recovery hurt all of these. (Why RC can recover from loss at all, and what that costs, is in [[roce-protocol-and-packet-format_en#5.5 Where reliability lives|IV-L-04 RoCE Protocol, §5.5]].) So RoCE setups try to **spot and control congestion before packets get lost**.

The basic problem:

```text
Server A ─┐
Server B ─┤
Server C ─┼── switch ──→ Server X
Server D ─┘
```

Four servers each send 100 Gbit/s toward one 100 Gbit/s port: 400 Gbit/s in, 100 Gbit/s out. The extra can only wait in the switch's memory (its **buffer**), and that memory runs out.

## 2. The mechanisms at a glance

| Mechanism | Full name | Question it answers | Where it runs |
|---|---|---|---|
| ECN | Explicit Congestion Notification | Did this packet go through a jam? | The switch marks it, the receiving end reads it |
| CE | Congestion Experienced | "This IP packet has been marked as having been through a jam" | The packet's ECN field |
| CNP | Congestion Notification Packet | How does the news get back to the RDMA sender? | The receiving RDMA card (RNIC) sends it, the sending RNIC receives it |
| DCQCN | Data Center Quantized Congestion Notification | How much should the sender slow down, and how does it speed up again? | Control logic at the ends, mainly in the sending RNIC |
| PFC | Priority-based Flow Control | How do we stop a buffer overflowing right now? | Each switch or card, toward the device just before it |
| Headroom | — | Where do packets go that still arrive after a pause was sent? | Switch buffer |

**ECN raises the alarm, CNP carries it back, DCQCN changes how fast the sender sends, and PFC stops the link when that isn't enough.** Setting up only one link of this chain doesn't make the whole loop work. In short: ECN + DCQCN are the gentle brake, PFC is the emergency brake.

## 3. Rate, time and capacity

The fluid model from [[ethernet-switch-internals_en#7.2 What a buffer can and cannot do|IV-K-01 Inside an Ethernet Switch, §7.2]] explains why reaction time matters. While more comes in than goes out, the backlog grows at:

```text
dQ/dt ≈ (R_in − R_out) / 8        bytes per second, rates in bit/s
```

### 3.1 How much builds up during the feedback delay

Let `T_feedback` be the time from when the switch starts marking until the slower traffic actually reaches the bottleneck. During that time, the extra backlog is roughly:

```text
ΔQ_feedback ≈ max(0, R_in − R_out) × T_feedback / 8
```

`T_feedback` includes the marked packet traveling on to the receiver, the receiver making a CNP, the CNP traveling back, the sender changing its speed, and the slower traffic reaching the bottleneck again. It isn't simply "one round trip". For 8 × 400G into one 400G port, every microsecond of delay in this loop adds about 350 kB.

So ECN has to start early enough. And even when marking works properly, a strong rush of many senders to one receiver (**incast**) can grow faster than the loop can react, and PFC kicks in.

### 3.2 BDP is not headroom

The **BDP (bandwidth-delay product)** is:

```text
BDP = bandwidth × RTT / 8
```

It estimates how much data must be on its way at once to keep a path busy; 400G with a 10 μs round trip gives 500 kB. BDP, switch queue space and PFC headroom are all "speed × time", but over different spans of time and in different places. Headroom only covers what still arrives on one link before a pause takes effect (§9.3), so the BDP of a whole path isn't the right headroom for every port.

## 4. ECN: mark before dropping

### 4.1 How marking works

The switch watches how full the queue is. When the marking rule is met, it sets **CE** on passing IP packets that can carry ECN, and **keeps sending them on**, so the receiver learns that the path was jammed. It's like a "slow down, jam ahead" stamp on the envelope rather than throwing the letter away.

```mermaid
flowchart LR
    A["Sender: ECT packet"] --> B["Switch: watch queue occupancy"]
    B --> C{"Marking condition met?"}
    C -- "no" --> D["Forward normally"]
    C -- "yes" --> E["Set ECN to CE, keep forwarding"]
    D --> F["Receiver RNIC"]
    E --> F
```

ECN is an existing part of IP, not a RoCE invention. RoCE's contribution is turning the mark into a message for RDMA senders (§5).

### 4.2 ECN codepoints

The two ECN bits in the IP header:

| Bits | Meaning |
|---|---|
| `00` | Not-ECT: the sender doesn't support ECN |
| `10` | ECT(0): the sender can handle ECN |
| `01` | ECT(1): the other "can handle ECN" value |
| `11` | CE: congestion experienced |

A Not-ECT packet must not be treated as ECT, and turning on ECN doesn't mean "no drops": a full buffer, being refused entry or other reasons can still get packets thrown away. These notes only cover the classic RoCE/ECN use and don't mix in what ECT means in other congestion control schemes. Reference: [RFC 3168](https://www.rfc-editor.org/rfc/rfc3168.html).

### 4.3 Thresholds: Kmin, Kmax and marking probability

The simplest picture is a single ECN limit: once the queue is longer than a set level, start marking. Real switches usually use a sliding scale (similar to RED) with `Kmin`, `Kmax` and a top marking chance:

```text
queue below Kmin         → no marking
between Kmin and Kmax    → mark with rising probability
above Kmax               → mark every packet (or as the policy says)
```

The exact curve and its units depend on the device; "x % of the buffer" doesn't describe all hardware.

Choosing the level is a trade-off:

| Threshold | Effect |
|---|---|
| Too low | Short, harmless bursts already trigger ECN → CNP → slowing down; senders slow down too early, and a 400G link may carry only about 200G (the link is underused) |
| Too high | Marking only starts when the queue is already long: more waiting, and the warning arrives so late that PFC becomes more likely |

These results also depend on the DCQCN settings and the traffic pattern, not on the level alone.

## 5. CNP: the receiver hands the signal back

The switch only says "it's jammed here". The one that has to slow down is the **sending RNIC**. RoCE closes this gap: when the receiving RNIC sees a RoCE packet marked CE, it sends a **CNP (Congestion Notification Packet)** back to the sender.

```text
Sender RNIC ── DATA ──→ switch ── DATA + CE ──→ Receiver RNIC
     ↑                                               │
     └──────────────── CNP ──────────────────────────┘
```

This turns an IP congestion mark into **a message for the RDMA sender**. NVIDIA's RoCE documentation describes RoCEv2 congestion management exactly this way: the network uses ECN to tell the receiver there was a jam, and the receiver sends CNPs back to the sender.

Details:

- The receiver still handles the data normally. A CNP is **not an acknowledgement**, and it doesn't carry a speed the sender must switch to.
- CNPs are rationed per flow (or something similar): not every CE-marked packet produces a CNP. The original DCQCN design sends at most one CNP per flow every 50 μs.
- CNPs travel back the other way. If they're delayed, stuck behind data or lost, the loop gets weaker, which is why CNPs usually get their own high-priority class (DSCP 48 → priority 6 in these notes).

## 6. Three roles: CP, NP and RP

| Role | Full name | Usually | Action |
|---|---|---|---|
| CP | Congestion Point | The bottleneck switch | Notices the backlog, marks packets with ECN |
| NP | Notification Point | The receiving RNIC | Sees CE, sends CNPs |
| RP | Reaction Point | The sending RNIC | Reads CNPs, changes how fast it sends |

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

The CP notices the jam, the NP turns it into a message, and the RP actually changes the speed. Roles depend on which way the data flows: one RNIC can be the RP for some flows and the NP for others. For an RDMA READ, the request goes one way and most of the data comes back the other way, so first be clear which data flow you're looking at.

## 7. DCQCN: rate control at the sender

### 7.1 What it is

DCQCN is a classic way for RoCE senders to adjust their speed to congestion, working from one end of the path to the other, with the speed logic running in the RNIC. It's **one** congestion control used with RoCE; it isn't "the RoCE protocol" itself, and it isn't the only option.

Roughly:

```text
CNPs keep arriving:            400G → 300G → 250G → 200G
no new CNPs, recovery phase:   200G → 220G → 240G → 270G → ...
```

These numbers only show the direction; DCQCN doesn't set fixed steps. Jam → slow down; no jam → speed up again, much like a driver easing off and back on the accelerator.

### 7.2 As a control system

| Part of a control system (like a thermostat) | In DCQCN |
|---|---|
| The thing being controlled | Network load, the bottleneck queue |
| Measurement and signal | The CP watching its queue, and ECN CE marks |
| Feedback channel | CNPs from the NP |
| Controller | DCQCN's state and rules in the RP |
| What gets adjusted | Sending speed |
| Goal | Links well used, short queues, short delays, few drops, fair shares between flows |

### 7.3 The algorithm, briefly

The original DCQCN keeps, for each speed-limited flow, a current speed `R_C`, a target speed `R_T` and an estimate `α` of how jammed the path is. When a CNP arrives:

```text
R_T ← R_C
R_C ← R_C × (1 − α/2)
α   ← (1 − g) × α + g
```

Without CNPs, `α` shrinks on a timer (`α ← (1 − g) × α`). Speeding up again is driven by a timer and a byte counter and goes through stages: **fast recovery**, `R_C ← (R_T + R_C) / 2`, for a fixed number of steps; then **additive increase**, which also raises `R_T`; then the bolder **hyper increase**. Chance-based marking at the CP, CNP rationing at the NP and these speed stages together decide the behavior. Starting values, timers, the order of updates and hardware settings are up to each product. Reference: [the original DCQCN paper (Zhu et al., SIGCOMM 2015), §3](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/lossless.pdf).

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

The backlog only shrinks once the total coming in drops below what can actually go out. When demand stays above capacity for a long time, the senders have to share the bottleneck; they can't all keep sending at full speed without queues.

## 8. Why PFC is still needed

DCQCN doesn't act instantly. The full loop (the switch notices the jam, marks packets, a marked packet reaches the receiver, the receiver sends a CNP, the CNP reaches the sender, the sender slows down) takes time, and meanwhile the queue keeps growing:

```text
30% → 40% (ECN starts) → 50% → 60% → 70% → 80% (PFC triggers)
```

A strong incast or a burst from everyone at once can outrun the loop. Then PFC pauses locally, headroom soaks up what's still arriving, and DCQCN later reduces the lasting load at the source.

## 9. PFC: hop-by-hop, per-priority flow control

### 9.1 What it does

PFC (Priority-based Flow Control, IEEE 802.1Qbb) is part of Ethernet DCB (Data Center Bridging); RoCE didn't invent it. When protected memory on the way in reaches its limit, the device sends a PFC frame to **the device right before it** on the path, asking it to stop sending one priority:

```text
data:  A ─────→ B ─────→ C
PFC:   A ←PAUSE B ←PAUSE C
```

B's pause to A is a new control frame that B makes for that one link because its own buffer is filling; C's PFC frame isn't passed along the whole path like an IP packet. Pausing priority 3 lets priorities 0 and 5 carry on, whereas the classic link-level PAUSE stops the whole link. Think of a red light for one lane only, instead of closing the whole road.

### 9.2 XOFF, XON and hysteresis

- **XOFF:** the buffer fills up to the pause level → ask the device before it to pause.
- **XON:** it empties down to the resume level → let the device before it carry on.
- On the same counter, `XON < XOFF`. This gap (**hysteresis**) stops the link from flicking on and off around one single level, the same way a thermostat doesn't switch the heating on and off every second.

Examples such as "pause above 80 %, resume below 40 %" are only illustrations, not hardware advice; real devices are set in bytes, cells, sliding shared-pool levels, or as the gap between XOFF and XON.

A PFC frame carries a pause time for each priority, in units of 512 bit times. The device before it carries on when the time runs out or when it gets a pause time of zero for that priority; while the jam lasts, the pause keeps being renewed. Reference: [NVIDIA Cumulus Linux: buffer and queue management](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-42/Layer-1-and-Switch-Ports/Buffer-and-Queue-Management/).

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

Pausing the device before you doesn't guarantee that your queue empties: if your device is itself paused by the one after it, or that one has failed, the buffer may not drain.

### 9.3 Why headroom is needed

After a PFC frame is sent, the device before it doesn't stop instantly:

1. The jammed device has to notice the level, then build and send the PFC frame.
2. The frame takes time to travel back.
3. The device before it has to read it and stop that priority.
4. Packets already on their way out or on the cable still arrive.

**Headroom** holds this traffic that's already on its way. It's the safety margin after XOFF, set aside in advance, not extra space that magically appears when the buffer is already full. A car still rolls a little after you hit the brake; headroom is the room left in front of it.

A careful, rough estimate for one protected way in:

```text
H_required ≳ R_link × T_stop / 8 + margin for packets, pipelines and accounting
```

`T_stop` covers everything from hitting the level until the last affected byte has arrived: link speed, cable length and travel time, how fast the devices react, the biggest frame size and the chip's internal stages. The formula ignores anything that drains in that time; it gives the rough size and doesn't replace the vendor's own buffer calculation.

Example: a 400G link and an assumed stop time of 2 μs already give `R × T / 8 = 100,000 B` before any safety margin. When several ways in may need headroom at the same time, check both what each one is guaranteed and whether the pool can hold them all at once.

Too little headroom drops packets after PFC was sent but before it took effect; too much takes shared memory away from normal bursts. The setting must match the real links and the chip. Reference: [NVIDIA Cumulus Linux: PFC buffers and link delay](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-517/Layer-1-and-Switch-Ports/Quality-of-Service/).

### 9.4 PFC is flow control, not congestion control

PFC tells the neighbor "stop this priority for now". It doesn't decide:

- which flows should slow down, and by how much;
- how the senders share the bottleneck fairly;
- how lasting demand comes down below the capacity.

It protects buffers by pushing back, which can move the queue further back along the path, while the extra demand is still there. PFC is **flow control** (stop and go on one link), not full **congestion control** from one end to the other.

### 9.5 Side effects

| Problem | How it arises | Impact |
|---|---|---|
| HOL / same-priority blocking | Jammed flows get the priority they share paused | Flows to destinations with no jam stop too |
| Congestion spreading | C pauses B; B backs up and pauses A | A local bottleneck spreads to more links and devices |
| Pause storm | Lasting or abnormal floods of PAUSE frames keep links stopped | Speed collapses, delays grow, failures spread |
| Unfairness | Pauses act per port and priority, but ports carry different numbers of flows | Senders get uneven shares of bandwidth |
| Deadlock | Buffers end up waiting on each other in a circle; devices pause each other and nothing drains | The affected traffic stops for good |

Head-of-line blocking caused by PFC (a stuck car at the front holding up everyone behind):

```text
one priority's queue:
  Packet A → congested destination
  Packet B → normal destination
  Packet C → normal destination
→ the priority is paused because of A, so B and C stop as well
```

Congestion spreading (like a traffic jam backing up onto the roads behind it):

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

A pause storm and a deadlock are related but not the same: a storm is pausing that won't stop, a deadlock is a circle of devices each waiting on the next, like four cars at a crossroads each waiting for the one on its right. Several devices pausing each other doesn't by itself prove a deadlock.

### 9.6 PFC watchdog

Some switches have a **PFC watchdog** that notices queues paused for too long and steps in (for example by ignoring PAUSE frames for a while, or dropping the stuck queue's traffic) to break the standstill and stop it spreading. A watchdog gets things moving again by deliberately giving up on "never drop"; what it does, when it steps in and how widely depends on the device. Reference: [NVIDIA Cumulus Linux: PFC watchdog](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-517/Layer-1-and-Switch-Ports/Quality-of-Service/#pfc-watchdog).

## 10. How ECN/DCQCN and PFC work together

### 10.1 One end-to-end loop plus one hop-by-hop guard

| Aspect | ECN → CNP → DCQCN | PFC |
|---|---|---|
| Reach | From one end to the other | One link at a time |
| How precise | Per flow / QP, or whatever the product tracks speed by | Per priority on a port |
| How the signal travels | Data carries CE to the receiver; a CNP comes back | The jammed device sends a control frame to its neighbor |
| What happens | The sender slows down and speeds up again gradually | The device before it stops and restarts that priority |
| Purpose | Reduce traffic at the source while keeping links busy | Protect a local buffer that's about to run out |
| Speed | About one round trip of feedback | Local and fast, but still takes travel and handling time |
| Limits | Feedback lags; bad settings cause underuse or swinging back and forth | Blocks broadly, spreads congestion, pause storms |

This isn't a step-by-step program in which ECN finishes before PFC starts. Both can be active at the same time and trigger separately; during a PFC pause, earlier data and CNPs are still traveling through the network.

In short: **ECN + CNP + DCQCN = active speed control; PFC = emergency insurance.** For DCQCN to work, PFC mustn't kick in before ECN has had a chance to mark.

### 10.2 Threshold order

On one simplified "how full is it" scale, the design rule reads:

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

That is `Kmin < Kmax < XOFF < buffer full`, with restart at XON: ECN + DCQCN act first and PFC is the last resort. The room between where ECN starts and XOFF has to cover the feedback delay (`ΔQ_feedback`, §3.1).

**In a real switch, ECN usually watches the queue on the way out, while PFC watches how full the priority group is on the way in.** The DCQCN paper points this out directly. So the two settings aren't two readings of one counter, and subtracting one from the other doesn't give the real safety margin. What has to hold in practice:

1. ECN warns early enough while congestion builds up normally.
2. PFC kicks in before the protected memory runs out.
3. Headroom can take the data that arrives before the pause takes effect.
4. All of this still holds with shared pools, sliding entry limits and many busy ways in at once.

Where one counter is a fair approximation, use `ΔQ_feedback` (§3.1) for the room the feedback loop needs and `H_required` (§9.3) for the room the pause needs. They belong to different mechanisms and shouldn't be lumped into one fixed percentage.

### 10.3 Three operating states

| State | What happens | What you observe |
|---|---|---|
| Normal load | Traffic in doesn't stay above what can go out | Short queues, short delays, few or no congestion signals |
| Congestion under control | ECN → CNP → the RP slows down; traffic settles | ECN / CNP activity, queues that stay limited, PFC rare |
| Strong burst or abnormal congestion | The feedback hasn't taken effect yet, or is set up wrong; resources near their limit | PFC and headroom step in; in bad cases drops or watchdog recovery |

The ideal is:

```text
congestion → ECN → CNP → DCQCN → sender slows down → queue drains
```

with PFC kicking in **rarely**, not "PFC, PFC, PFC, PFC". Healthy doesn't mean every ECN / CNP counter stays at zero: those signals are a normal part of congestion control. The goal is busy links, short queues, short delays and very few lost packets.

If PFC fires often, the network needs a closer look: ECN and DCQCN settings, buffers and headroom, QoS mapping, layout, oversubscription and incast. A checklist is in [[roce-configuration-and-troubleshooting_en#9. When PFC fires often|IV-L-06 RoCE Configuration, Bring-up and Troubleshooting, §9]].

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

A common mistake is to think `RoCE = PFC`. RoCE defines how RDMA is carried; PFC is an Ethernet stop-and-go tool. RoCE can run on:

| Design | Usual parts | What must be validated |
|---|---|---|
| Lossless RoCE (no drops) | QoS, ECN / CNP, speed control at the ends, PFC, headroom | Pause margins, the same settings along the whole path, how PFC spreads, recovering from failures |
| Lossy RoCE (drops allowed) | QoS, ECN / CNP, speed control at the ends, recovering lost packets at the ends | How well lost / out-of-order packets are recovered, worst-case delays, running out of retries, what the workload can put up with |

The classic design is ECN + congestion control at the ends + PFC, which avoids drops from buffer overflow. With the right design, capable network cards and a workload that copes, some modern RoCEv2 networks rely mainly on ECN + congestion control at the ends and use PFC less or not at all. Vendor documentation separates a lossless mode with PFC + ECN from a lossy mode with ECN only; you can't tell what's supported from the protocol name alone. Reference: [NVIDIA Cumulus Linux: RoCE lossless and lossy modes](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-512/Layer-1-and-Switch-Ports/Quality-of-Service/RDMA-over-Converged-Ethernet-RoCE/).

PFC is an important tool for **designing a RoCE network**, not part of what RDMA itself means.

### 11.2 "Lossless" is not "reliable"

- **(Nearly) lossless network:** tries not to drop packets because of jams. That's about the network's memory and flow control.
- **Reliable delivery:** notices lost packets and recovers them from end to end, or reports an error when it can't. That's about the connection type.

PFC can't prevent cable or signal errors, broken devices, routes that lead nowhere, wrong settings or watchdog drops, so "lossless" never means "never loses a packet". RC can't finish an operation through endless failures either. In the same way, lossy RoCE doesn't mean "losing packets doesn't matter", and simply switching PFC off isn't a design: the network cards, congestion control, MTU, traffic pattern and failure recovery all have to be checked.

## 12. Common misconceptions

| Common mistake | What's actually true |
|---|---|
| "ECN, CNP and DCQCN are one thing" | One marks, one carries the message back, one controls the speed |
| "DCQCN is RoCE" | DCQCN is one congestion control used with RoCE; there are others |
| "PFC pauses exactly the jammed flow" | It pauses a whole priority on the neighboring link, which can hit many flows |
| "Once PFC is sent, the device before it stops immediately" | Travel and handling take time; that's why headroom exists |
| "ECN and PFC levels can be compared as plain numbers" | First check way in vs. way out, queue vs. PG, the units and how the shared pool is counted |
| "RoCE requires PFC" | PFC is a design choice; lossy RoCE needs network cards that can cope, and testing |
| "No packet loss means good performance" | Also look at speed, fairness, pause time, queue length and worst-case delay |

## 13. Summary

```text
ECN    → detects congestion early and marks packets
CNP    → carries the congestion news back to the sender
DCQCN  → lowers the sending rate, then recovers it
PFC    → pauses one priority on the previous hop if all of this is too slow
```

> **QoS puts RoCE traffic into its own queue, and the buffer soaks up short bursts. ECN marks packets once the queue starts to grow, and the receiver sends CNPs back to the sender. DCQCN slows the sender down or speeds it up again based on that feedback. If congestion grows faster than DCQCN can react, PFC is the last emergency brake, pausing that priority. Together they keep RoCE fast, with short delays and almost no lost packets.**
