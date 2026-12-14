---
title: "IV.K.05 RoCE 拥塞控制：ECN、CNP、DCQCN 与 PFC"
unlisted: true
permalink: infra/rdma_and_roce/roce_congestion_control_zh
---

[[roce-congestion-control_en|IV.K.05 English]] · [[networking/data-center/rdma/index|IV.K.00 以太网上的 RDMA]] · [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE 总览]]

本篇解释流量到达队列的速度超过离开速度时会发生什么：ECN 如何标记问题，CNP 如何把消息带回发送端，DCQCN 如何让发送端降速，PFC 如何充当紧急刹车——以及这个刹车的代价。本篇假定读者已了解 [[ethernet-switch-internals_zh|IV.J.01 Ethernet 交换机内部]] 中的基础知识（Buffer、Queue、优先级）；拥塞从哪里来，见 [[data-center-fabric_zh|IV.J.02 数据中心 Fabric]]。

## 1. RoCE 为什么重视拥塞

典型的 TCP 网络可以容忍丢包：

```text
Queue 满 → 丢包 → TCP 检测到丢包 → 重传 → 拥塞窗口缩小
```

这在 Internet 上运行良好。但 RDMA 追求极低延迟、高吞吐、极低 CPU 开销和可预测的性能，频繁的丢包、重试、超时和恢复会损害所有这些目标。（RC 为什么能够从丢包中恢复、恢复的代价是什么，见 [[roce-protocol-and-packet-format_zh#5.5 可靠性在哪里|IV.K.04 RoCE 协议 §5.5]]。）因此 RoCE 部署力求 **在丢包发生之前发现并控制拥塞**。

基本问题：

```text
Server A ─┐
Server B ─┤
Server C ─┼── Switch ──→ Server X
Server D ─┘
```

四台服务器各以 100 Gbit/s 发往同一个 100 Gbit/s 端口：输入 400 Gbit/s，输出 100 Gbit/s。多出来的数据只能在交换机的 Buffer 中等待，而 Buffer 是有限的。

## 2. 机制一览

| 机制 | 全称 | 回答的问题 | 运行位置 |
|---|---|---|---|
| ECN | Explicit Congestion Notification，显式拥塞通知 | 这个包是否经过了拥塞？ | 交换机标记，端点读取 |
| CE | Congestion Experienced，经历拥塞 | “这个 IP 包已被标记为经历过拥塞” | 包的 ECN 字段 |
| CNP | Congestion Notification Packet，拥塞通知包 | 消息如何回到 RDMA 发送端？ | 接收端 RNIC 发送，发送端 RNIC 接收 |
| DCQCN | Data Center Quantized Congestion Notification | 发送端应降速多少、又如何恢复？ | 端点控制逻辑，主要在发送端 RNIC |
| PFC | Priority-based Flow Control，基于优先级的流控 | 如何立刻阻止 Buffer 溢出？ | 每台交换机或网卡对其相邻上游 |
| Headroom | — | 暂停发出后仍然到达的包放在哪里？ | 交换机 Buffer |

**ECN 产生信号，CNP 传递反馈，DCQCN 改变发送行为，PFC 在这些都来不及时让链路停下来。** 只配置这条链中的某一环，闭环无法工作。简单地说：ECN + DCQCN 是软刹车，PFC 是紧急刹车。

## 3. 速率、时间与容量

[[ethernet-switch-internals_zh#7.2 Buffer 能做什么、不能做什么|IV.J.01 Ethernet 交换机内部 §7.2]] 中的流体模型解释了反应时间为什么重要。当输入超过输出时，积压按以下速率增长：

```text
dQ/dt ≈ (R_in − R_out) / 8        单位为 Byte/s，速率单位为 bit/s
```

### 3.1 反馈延迟期间积压多少

设 `T_feedback` 为从交换机开始标记，到降低后的速率真正作用到瓶颈处所经过的时间。在这段时间内，额外的积压约为：

```text
ΔQ_feedback ≈ max(0, R_in − R_out) × T_feedback / 8
```

`T_feedback` 包括：被标记的包继续传到接收端、接收端生成 CNP、CNP 传回发送端、发送端更新速率，以及降速后的流量重新到达瓶颈。它并不简单等于“一个 RTT”。对于 8 × 400G 汇聚到一个 400G 端口，反馈每延迟 1 微秒，大约多积压 350 kB。

因此 ECN 必须足够早地开始标记——即使标记工作正常，强烈的 Incast 也可能增长得比闭环的反应更快，在闭环生效之前就触发 PFC。

### 3.2 BDP 不是 Headroom

**BDP（Bandwidth-Delay Product，带宽时延积）** 为：

```text
BDP = 带宽 × RTT / 8
```

它估计让一条路径保持满载需要多少在途数据；400G、10 μs RTT 时为 500 kB。BDP、交换机队列容量和 PFC Headroom 都是“速率 × 时间”，但对应的时间跨度和位置各不相同。Headroom 只覆盖暂停生效之前仍会从一条链路上到达的数据（§9.3），因此整条路径的 BDP 并不适合直接作为每个端口的 Headroom。

## 4. ECN：在丢包之前标记

### 4.1 标记如何工作

交换机观察队列占用。当满足标记条件时，它在经过的、支持 ECN 的 IP 包上设置 **CE**，并 **继续转发**，从而让接收端知道路径上发生了拥塞。

```mermaid
flowchart LR
    A["发送端：ECT 包"] --> B["交换机：观察队列占用"]
    B --> C{"满足标记条件？"}
    C -- "否" --> D["正常转发"]
    C -- "是" --> E["ECN 设为 CE，继续转发"]
    D --> F["接收端 RNIC"]
    E --> F
```

ECN 是 IP 已有的机制，不是 RoCE 的发明。RoCE 的贡献在于把这个标记转换成发给 RDMA 发送端的反馈（§5）。

### 4.2 ECN 编码

IP Header 中的两个 ECN bit：

| Bit | 含义 |
|---|---|
| `00` | Not-ECT：发送端不支持 ECN |
| `10` | ECT(0)：支持 ECN 的传输 |
| `01` | ECT(1)：另一个表示支持 ECN 的编码 |
| `11` | CE：经历拥塞 |

Not-ECT 的包不能被当作 ECT 处理；启用 ECN 也不等于“不会丢包”：Buffer 满、准入失败或其他丢弃条件仍可能丢包。本组笔记只讨论经典的 RoCE/ECN 用法，不混入其他拥塞控制方案对 ECT 的不同解释。参考：[RFC 3168](https://www.rfc-editor.org/rfc/rfc3168.html)。

### 4.3 阈值：Kmin、Kmax 与标记概率

最简单的理解是单一的 ECN 阈值：队列深度超过某个值就开始标记。实际交换机通常使用类似 RED 的曲线，参数包括 `Kmin`、`Kmax` 和最大标记概率：

```text
队列低于 Kmin          → 不标记
介于 Kmin 与 Kmax 之间 → 按逐渐升高的概率标记
高于 Kmax              → 标记所有包（或按策略处理）
```

具体曲线及其单位因设备而异；“Buffer 的 x %”并不能描述所有硬件。

阈值的选择是一种权衡：

| 阈值 | 效果 |
|---|---|
| 太低 | 短暂、无害的突发就会触发 ECN → CNP → 降速；发送端过早减速，400G 链路可能只跑到约 200G（利用率不足） |
| 太高 | 队列已经很深才开始标记：排队延迟增大，反馈到得太晚，更容易触发 PFC |

这些结果还取决于 DCQCN 参数和流量模式，而不只取决于阈值本身。

## 5. CNP：接收端把信号交回发送端

交换机只表达“这里拥塞了”，真正需要降速的是 **发送端 RNIC**。RoCE 填补了这个缺口：接收端 RNIC 看到带 CE 标记的 RoCE 包时，向发送端发回一个 **CNP（Congestion Notification Packet，拥塞通知包）**。

```text
Sender RNIC ── DATA ──→ Switch ── DATA + CE ──→ Receiver RNIC
     ↑                                               │
     └──────────────── CNP ──────────────────────────┘
```

这样，IP 层的拥塞标记就变成了 **RDMA 端点之间的反馈**。NVIDIA 的 RoCE 文档正是这样描述 RoCEv2 拥塞管理的：网络通过 ECN 告诉接收端发生了拥塞，接收端再向源端返回 CNP。

细节：

- 接收端仍然正常处理数据。CNP **不是确认（ACK）**，也不携带发送端必须采用的速率。
- CNP 的生成按流（或相关上下文）限速：并非每个 CE 标记的包都会产生 CNP。原始 DCQCN 设计中，每条流每 50 μs 最多发送一个 CNP。
- CNP 走反向路径。如果它被延迟、排在数据后面或丢失，闭环就会变弱——这就是 CNP 通常拥有独立高优先级类别的原因（本组笔记中为 DSCP 48 → Priority 6）。

## 6. 三个角色：CP、NP 与 RP

| 角色 | 全称 | 通常是 | 动作 |
|---|---|---|---|
| CP | Congestion Point，拥塞点 | 瓶颈交换机 | 检测积压，对包做 ECN 标记 |
| NP | Notification Point，通知点 | 接收端 RNIC | 看到 CE，生成 CNP |
| RP | Reaction Point，反应点 | 发送端 RNIC | 处理 CNP，调整发送速率 |

```text
 Sender RNIC              Switch               Receiver RNIC
     RP                     CP                      NP
     │──── RoCE DATA ──────→│                       │
     │                      │ 队列增长              │
     │                      │ ECN CE                │
     │                      └──────────────────────→│
     │←──────────────────── CNP ────────────────────│
     ▼
  速率控制
```

CP 发现拥塞，NP 把它转换成通知，RP 真正改变速率。角色是按数据方向定义的：同一块 RNIC 可以是某些流的 RP，同时又是另一些流的 NP。对于 RDMA READ，请求朝一个方向走，大部分数据却从反方向返回，所以先要弄清楚分析的是哪一个方向的数据流。

## 7. DCQCN：发送端调速

### 7.1 它是什么

DCQCN 是 RoCE 的一种经典端到端、基于速率的拥塞控制，其速率逻辑运行在 RNIC 中。它是与 RoCE 配合使用的 **一种** 拥塞控制——不是“RoCE 协议”本身，也不是唯一的选择。

定性地看：

```text
CNP 持续到达：        400G → 300G → 250G → 200G
没有新 CNP，恢复阶段： 200G → 220G → 240G → 270G → ...
```

这些数字只表示变化方向，DCQCN 并不规定固定的步长。有拥塞 → 降速；无拥塞 → 再逐步提速。

### 7.2 作为控制系统

| 控制系统组成 | 在 DCQCN 中 |
|---|---|
| 被控对象 | 网络负载、瓶颈队列 |
| 测量与信号 | CP 对队列的观察和 ECN CE 标记 |
| 反馈通道 | NP 发出的 CNP |
| 控制器 | RP 中的 DCQCN 状态与算法 |
| 控制量 | 发送速率 |
| 目标 | 高利用率、小队列、低延迟、少丢包、流之间公平 |

### 7.3 算法简述

原始 DCQCN 为每条受限速的流维护当前速率 `R_C`、目标速率 `R_T`，以及对路径拥塞程度的估计 `α`。收到 CNP 时：

```text
R_T ← R_C
R_C ← R_C × (1 − α/2)
α   ← (1 − g) × α + g
```

没有 CNP 时，`α` 由定时器驱动衰减（`α ← (1 − g) × α`）。速率恢复由定时器和字节计数器驱动，分为几个阶段：先是 **快速恢复（Fast Recovery）**，`R_C ← (R_T + R_C) / 2`，持续固定的步数；然后是 **加性增长（Additive Increase）**，同时提高 `R_T`；之后是更激进的 **超级增长（Hyper Increase）**。CP 的概率标记、NP 的 CNP 节奏和这些速率状态共同决定了整体行为。初始值、定时器、更新顺序和硬件参数都属于具体实现。参考：[DCQCN 原始论文（Zhu et al., SIGCOMM 2015）§3](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/lossless.pdf)。

### 7.4 闭环

```mermaid
flowchart LR
    A["RP：发送速率"] --> B["Fabric：多条流竞争资源"]
    B --> C["CP：队列增长"]
    C --> D["包被标记 ECN CE"]
    D --> E["NP：接收数据，发送 CNP"]
    E --> F["RP：更新状态与速率"]
    F --> A
```

只有当总输入降到有效输出以下时，积压才会减少。需求长期超过容量时，发送端必须分摊瓶颈带宽；它们不可能在没有队列的情况下都保持线速。

## 8. 为什么仍然需要 PFC

DCQCN 不是瞬时生效的。完整的闭环——交换机检测到拥塞、标记包、被标记的包到达接收端、接收端发送 CNP、CNP 到达发送端、发送端降速——需要时间，而在此期间队列仍在增长：

```text
30% → 40%（ECN 开始）→ 50% → 60% → 70% → 80%（触发 PFC）
```

强烈的 Incast 或同步突发可能比闭环更快。这时 PFC 在本地暂停，Headroom 吸收仍在到达的数据，之后再由 DCQCN 从源头降低持续的输入。

## 9. PFC：逐跳、按优先级的流控

### 9.1 它做什么

PFC（Priority-based Flow Control，IEEE 802.1Qbb）属于 Ethernet DCB（Data Center Bridging），并不是 RoCE 发明的。当受保护的入口资源达到阈值时，下游设备向它的 **相邻上游** 设备发送 PFC 帧，要求其暂停发送某一个优先级：

```text
数据： A ─────→ B ─────→ C
PFC：  A ←PAUSE B ←PAUSE C
```

B 发给 A 的暂停，是 B 因自身 Buffer 将满而新生成的链路级控制帧——C 的 PFC 帧不会像 IP 包那样被端到端转发。暂停 Priority 3 时，Priority 0 和 5 仍可继续发送；而经典的链路级 PAUSE 会让整条链路停下。

### 9.2 XOFF、XON 与迟滞

- **XOFF：** Buffer 占用达到暂停阈值 → 要求上游暂停。
- **XON：** 占用降到恢复阈值 → 允许上游恢复发送。
- 在同一个计数口径下，`XON < XOFF`。这种 **迟滞（Hysteresis）** 可以避免链路在单一阈值附近反复切换。

“超过 80 % 暂停、低于 40 % 恢复”这类例子只是示意，并非硬件推荐值；实际设备按字节、cell、动态共享池阈值，或 XOFF 与 XON 之间的差值来配置。

PFC 帧为每个优先级携带一个暂停时间，单位为 512 bit time 的 quanta。计时到期，或收到该优先级暂停时间为 0 的帧时，上游恢复发送；持续拥塞期间，暂停会被不断刷新。参考：[NVIDIA Cumulus Linux：Buffer 与队列管理](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-42/Layer-1-and-Switch-Ports/Buffer-and-Queue-Management/)。

```mermaid
flowchart TD
    A["受保护的入口 PG / Buffer 接收数据"] --> B{"达到 XOFF？"}
    B -- "否" --> A
    B -- "是" --> C["向相邻上游发送 PFC PAUSE"]
    C --> D["上游停止发送该优先级"]
    C --> E["Headroom 吸收仍在到达的数据"]
    D --> F["下游可以发送时，积压逐渐排空"]
    E --> F
    F --> G{"降到 XON？"}
    G -- "否" --> F
    G -- "是" --> H["发送恢复；上游继续发送"]
    H --> A
```

暂停上游并不保证队列一定能排空：如果本设备自己也被下游暂停，或者下游发生故障，Buffer 可能无法清空。

### 9.3 为什么需要 Headroom

PFC 帧发出后，上游并不会立即停止：

1. 下游需要检测到阈值，生成并发送 PFC 帧；
2. PFC 帧需要时间传播到上游；
3. 上游的 MAC / 网卡 / 交换机需要处理它并停止该优先级；
4. 已经在其发送流水线中或链路上的包仍会到达。

**Headroom** 用来容纳这些在途流量。它是 XOFF 之后预先保留的安全余量——而不是 Buffer 已经满了才临时找到的无限空间。

对一个受保护的入口，一阶的保守估算：

```text
H_required ≳ R_link × T_stop / 8 + 包、流水线和计数口径的余量
```

`T_stop` 涵盖从阈值触发到最后一个受影响字节到达的全部时间：链路速率、线缆长度与传播时延、设备反应时间、最大帧长和内部流水线。公式忽略了这段时间内的排空；它给出的是数量级，不能替代厂商的 Buffer 计算。

例：400G 链路，假设停止时间为 2 μs，在加任何余量之前，`R × T / 8` 就已经是 100,000 B。当多个入口可能同时需要 Headroom 时，既要检查每个入口各自的保证量，也要检查共享池能否同时容纳它们。

Headroom 太小，会在 PFC 已发出但尚未生效时丢包；太大，则会挤占正常突发可用的共享 Buffer。配置必须与真实链路和芯片相匹配。参考：[NVIDIA Cumulus Linux：PFC Buffer 与链路时延](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-517/Layer-1-and-Switch-Ports/Quality-of-Service/)。

### 9.4 PFC 是流控，不是拥塞控制

PFC 告诉相邻设备“暂时停止发送这个优先级”。它不决定：

- 哪些端到端的流应该降速、降多少；
- 发送端之间如何公平地分摊瓶颈；
- 持续的需求如何降到容量以下。

它通过反压（Backpressure）保护 Buffer——这可能把队列从下游推向上游——而超出容量的需求依然存在。PFC 是 **流控（Flow Control）**，不是完整的端到端 **拥塞控制（Congestion Control）**。

### 9.5 副作用

| 问题 | 如何产生 | 影响 |
|---|---|---|
| HOL / 同优先级阻塞 | 拥塞的流使其共享的优先级被暂停 | 发往未拥塞目的地的流也被停下 |
| 拥塞扩散（Congestion Spreading） | C 暂停 B；B 积压后又暂停 A | 局部瓶颈扩散到更多链路和设备 |
| 暂停风暴（Pause Storm） | 持续或异常的大量 PAUSE 帧让链路一直停止 | 吞吐崩溃、延迟升高、故障扩散 |
| 不公平（Unfairness） | 暂停按端口和优先级起作用，而各端口承载的流数量不同 | 发送端获得的带宽不均 |
| 死锁（Deadlock） | Buffer 依赖形成环路；设备互相暂停，谁都无法排空 | 受影响的流量无限期停止 |

PFC 引起的队头阻塞：

```text
某个优先级的队列：
  Packet A → 拥塞的目的地
  Packet B → 正常的目的地
  Packet C → 正常的目的地
→ 该优先级因为 A 被暂停，B 和 C 也随之停下
```

拥塞扩散：

```text
Switch C 拥塞 → PAUSE → Switch B 被暂停 → B 的 Buffer 积满 → B 暂停 A
A ←PAUSE─ B ←PAUSE─ C
```

暂停风暴：

```text
Switch A ←→ Switch B
   ↑ PAUSE     ↑ PAUSE
Switch C ←→ Switch D
```

暂停风暴和死锁相关但不相同：风暴是持续的暂停，死锁是循环的资源依赖。多台设备互相暂停，本身并不能证明发生了死锁。

### 9.6 PFC Watchdog

一些交换机提供 **PFC Watchdog**，它检测被暂停过久的队列并进行恢复——例如在一段时间内忽略 PAUSE 帧，或丢弃卡住队列的流量——以打破停滞、阻止其扩散。Watchdog 通过主动放弃“无损”行为来恢复转发；其动作、阈值和作用范围取决于设备。参考：[NVIDIA Cumulus Linux：PFC Watchdog](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-517/Layer-1-and-Switch-Ports/Quality-of-Service/#pfc-watchdog)。

## 10. ECN/DCQCN 与 PFC 如何协同

### 10.1 一个端到端闭环加一个逐跳保护

| 方面 | ECN → CNP → DCQCN | PFC |
|---|---|---|
| 作用范围 | 端到端 | 单条链路，逐跳 |
| 粒度 | 按流 / QP，或实现中的速率上下文 | 端口上的某个优先级 |
| 信号路径 | 数据把 CE 带到接收端，CNP 返回 | 下游向相邻设备发送控制帧 |
| 动作 | 发送端降速并逐步恢复 | 上游停止并恢复该优先级 |
| 目的 | 在保持利用率的同时，从源头减少输入 | 保护即将耗尽的本地 Buffer |
| 速度 | 约一个反馈往返 | 本地、快速，但仍有传播和处理时延 |
| 局限 | 反馈滞后；参数不当会导致利用率不足或振荡 | 阻塞粒度粗、拥塞扩散、暂停风暴 |

这不是一个“ECN 执行完再轮到 PFC”的顺序程序。两者可以同时活跃、各自独立触发；PFC 暂停期间，先前发出的数据和 CNP 仍在网络中传输。

简单地说：**ECN + CNP + DCQCN = 主动的速率控制；PFC = 紧急保险。** 要让 DCQCN 发挥作用，PFC 不能在 ECN 有机会标记之前就触发。

### 10.2 阈值顺序

在一个简化的占用刻度上，设计规则如下：

```text
RoCE 优先级占用的 Buffer
  满 ─────────── 丢包（若 PFC 与 Headroom 配置正确，不应因拥塞而发生）
  Headroom ───── 吸收 XOFF 之后仍在途的字节
  XOFF ───────── 向上游发送 PFC PAUSE
  XON ────────── 解除 PAUSE（占用回落时）
  Kmax ───────── 标记所有包
  Kmin ───────── ECN 开始标记，概率逐渐升高
  0 ──────────── 正常转发
```

即 `Kmin < Kmax < XOFF < Buffer 满`，在 XON 处恢复：ECN + DCQCN 先起作用，PFC 是最后手段。从 ECN 开始标记到 XOFF 之间的空间，必须覆盖反馈窗口（`ΔQ_feedback`，§3.1）。

**在实际交换机中，ECN 通常观察出口队列，而 PFC 观察入口 Priority Group 的占用**——DCQCN 论文明确指出了这一点——因此这两组设置并不是同一个计数器上的两个值，把它们相减也得不到真正的反馈余量。实践中需要保证：

1. 拥塞正常形成时，ECN 能足够早地产生反馈；
2. PFC 在受保护资源耗尽之前触发；
3. Headroom 能容纳暂停生效之前到达的数据；
4. 在共享池、动态准入和多个入口同时活跃的情况下，上述条件仍然成立。

在可以近似看作同一个计数器的场合，用 `ΔQ_feedback`（§3.1）估算反馈闭环需要的空间，用 `H_required`（§9.3）估算暂停需要的空间。它们属于不同的控制路径，不应合并成一个固定的百分比。

### 10.3 三种运行状态

| 状态 | 发生了什么 | 能观察到什么 |
|---|---|---|
| 正常负载 | 输入没有持续高于服务速率 | 队列浅、延迟低，拥塞信号很少或没有 |
| 受控拥塞 | ECN → CNP → RP 降速；输入逐渐收敛 | 有 ECN / CNP 活动，队列有界，PFC 很少 |
| 强突发或异常拥塞 | 反馈尚未生效或配置错误；资源接近极限 | PFC 和 Headroom 起作用；严重时出现丢包或 Watchdog 恢复 |

理想状态是：

```text
拥塞 → ECN → CNP → DCQCN → 发送端降速 → 队列排空
```

而 PFC **很少** 触发——不是“PFC、PFC、PFC、PFC”。健康也不意味着所有 ECN / CNP 计数器都保持为零：这些信号是拥塞控制的正常组成部分。目标是高利用率、小队列、低延迟和可接受的低丢包率。

如果 PFC 频繁触发，就需要仔细检查网络：ECN 与 DCQCN 参数、Buffer 与 Headroom、QoS 映射、拓扑、超额订阅和 Incast。检查清单见 [[roce-configuration-and-troubleshooting_zh#9. PFC 频繁触发时|IV.K.06 RoCE 配置、部署验证与排障 §9]]。

### 10.4 完整机制

```mermaid
flowchart TD
    A["发送端 RNIC / RP"] --> B["RoCEv2 数据包"]
    B --> C["QoS 分类：Priority / PG / TC"]
    C --> D["网络资源：Buffer + Queue + Scheduler"]
    D --> E["送达接收端 RNIC / NP"]
    D -. "触发 ECN 策略" .-> F["包被标记 CE"]
    F --> E
    E -. "看到 CE，按规则发送 CNP" .-> G["CNP 返回发送端"]
    G --> H["DCQCN 更新发送速率"]
    H --> A
    D -. "受保护的入口资源达到 XOFF" .-> I["PFC 暂停相邻上游的该优先级"]
    I --> J["Headroom 吸收仍在到达的数据"]
    J --> K["Buffer 排空至 XON"]
    K --> L["该优先级恢复发送"]
```

## 11. Lossless 与 Lossy RoCE

### 11.1 PFC 不属于 RoCEv2 的定义

一个常见的错误是认为 `RoCE = PFC`。RoCE 定义的是如何承载 RDMA；PFC 是 Ethernet 的流控工具。RoCE 可以运行在：

| 设计 | 通常包含 | 需要验证的内容 |
|---|---|---|
| Lossless RoCE | QoS、ECN / CNP、端点速率控制、PFC、Headroom | 暂停余量、全路径配置一致性、PFC 传播和故障恢复 |
| Lossy RoCE | QoS、ECN / CNP、端点速率控制、端点丢包恢复 | 丢包 / 乱序恢复的性能、尾延迟、重试耗尽、业务能容忍什么 |

经典设计是 ECN + 端点拥塞控制 + PFC，它避免了 Buffer 溢出造成的丢包。在设计合适、端点能力足够、业务可以容忍的前提下，一些现代 RoCEv2 网络主要依靠 ECN + 端点拥塞控制，较少使用甚至不使用 PFC。厂商文档区分了 PFC + ECN 的 Lossless 模式和仅用 ECN 的 Lossy 模式；具体能力不能从协议名称推断出来。参考：[NVIDIA Cumulus Linux：RoCE 的 Lossless 与 Lossy 模式](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-512/Layer-1-and-Switch-Ports/Quality-of-Service/RDMA-over-Converged-Ethernet-RoCE/)。

PFC 是 RoCE **网络设计** 中的重要工具，而不是 RDMA 语义的一部分。

### 11.2 “Lossless” 不等于 “可靠”

- **（近似）无损网络：** 尽量不因拥塞而丢包——这是网络资源与流控的属性。
- **可靠传输：** 端到端地发现并恢复丢包，无法恢复时报告错误——这是传输服务的属性。

PFC 无法防止物理错误、设备故障、路由黑洞、配置错误或 Watchdog 丢包，所以“Lossless”从来不意味着“永不丢包”。RC 也不可能穿越无限多的故障完成操作。同样，Lossy RoCE 不意味着“丢包无所谓”，简单地关掉 PFC 也不是一种设计：端点实现、拥塞控制、MTU、流量模式和故障恢复都需要评估。

## 12. 常见误解

| 容易产生的理解 | 更准确的理解 |
|---|---|
| “ECN、CNP 和 DCQCN 是同一个东西” | 它们分别负责标记、传递反馈和控制速率 |
| “DCQCN 就是 RoCE” | DCQCN 是与 RoCE 配合使用的一种拥塞控制，还有其他方案 |
| “PFC 只暂停拥塞的那条流” | 它暂停相邻链路上的整个优先级，可能影响很多流 |
| “PFC 一发出，上游就立即停止” | 传播和处理都需要时间，这正是 Headroom 存在的原因 |
| “ECN 和 PFC 的阈值可以直接比较数值” | 先确认入口还是出口、Queue 还是 PG、单位以及共享池的计数口径 |
| “RoCE 必须使用 PFC” | PFC 是部署选择；Lossy RoCE 需要相应的端点能力并经过验证 |
| “不丢包就说明性能好” | 还要看吞吐、公平性、暂停时间、队列深度和尾延迟 |

## 13. 总结

```text
ECN    → 尽早发现拥塞，并标记数据包
CNP    → 把拥塞消息带回发送端
DCQCN  → 降低发送速率，之后再逐步恢复
PFC    → 以上都太慢时，在上一跳暂停某个优先级
```

> **QoS 把 RoCE 流量放进独立的队列；Buffer 吸收短暂突发；队列开始增长时，ECN 标记数据包；接收端向发送端返回 CNP；DCQCN 根据反馈降低或恢复发送速率；如果拥塞增长得比 DCQCN 的反应还快，PFC 就作为最后的紧急刹车暂停该优先级。它们共同让 RoCE 保持低延迟、高吞吐，并接近无损。**
