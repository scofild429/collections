---
title: "IV-L-05 拥塞控制"
unlisted: true
permalink: infra/rdma_and_roce/roce_congestion_control_zh
---

[[roce-congestion-control_en|IV-L-05 English]] · [[networking/rdma/index|IV-L 以太网上的 RDMA]] · [[rdma-roce-overview_zh|IV-L-01 RDMA 与 RoCE 总览]]

这一篇讲网络里的堵车：流量到达一个队列比离开得快时会发生什么。它讲 **ECN** 怎样标出问题，**CNP** 怎样把消息带回去，**DCQCN** 怎样让发送端慢下来，以及 **PFC** 怎样充当紧急刹车，这个刹车又有什么代价。这里假定你已经知道 [[ethernet-switch-internals_zh|IV-K-01 Ethernet 交换机内部]] 里讲的交换机基础（缓冲区、队列、优先级）；拥塞从哪里来，见 [[data-center-fabric_zh|IV-K-02 数据中心 Fabric]]。

## 1. RoCE 为什么重视拥塞

一个典型的 TCP 网络能忍受丢包：

```text
Queue 满 → 丢包 → TCP 检测到丢包 → 重传 → 拥塞窗口缩小
```

这对互联网很好用。可 RDMA 要的是极短的延迟、高速度、几乎不占用 CPU，以及可预测的性能，而频繁的丢包、重试、超时和恢复，样样都会伤到这些。（RC 为什么能从丢包中恢复、要付出什么代价，见 [[roce-protocol-and-packet-format_zh#5.5 可靠性在哪里|IV-L-04 RoCE 协议 §5.5]]。）所以 RoCE 部署要 **在丢包之前发现并控制住拥塞**。

基本的问题：

```text
Server A ─┐
Server B ─┤
Server C ─┼── Switch ──→ Server X
Server D ─┘
```

四台服务器各以 100 Gbit/s 发往同一个 100 Gbit/s 端口：进来 400 Gbit/s，出去 100 Gbit/s。多出来的只能在交换机的内存（它的 **缓冲区**，buffer）里等，而这块内存会用完。

## 2. 机制一览

| 机制 | 全称 | 回答什么问题 | 在哪里运行 |
|---|---|---|---|
| ECN | Explicit Congestion Notification，显式拥塞通知 | 这个包经过堵车了吗？ | 交换机标记，接收端读取 |
| CE | Congestion Experienced，遇到了拥塞 | “这个 IP 包被标记为经过了堵车” | 包的 ECN 字段 |
| CNP | Congestion Notification Packet，拥塞通知包 | 消息怎样回到 RDMA 发送端？ | 接收端的 RDMA 网卡（RNIC）发出，发送端的 RNIC 收到 |
| DCQCN | Data Center Quantized Congestion Notification | 发送端该放慢多少，又怎样再提速？ | 两端的控制逻辑，主要在发送端 RNIC |
| PFC | Priority-based Flow Control，基于优先级的流控 | 怎样马上阻止缓冲区溢出？ | 每台交换机或网卡，针对上游紧挨着的那台设备 |
| Headroom | — | 发出暂停之后还在到达的包放在哪里？ | 交换机缓冲区 |

**ECN 拉响警报，CNP 把它带回去，DCQCN 改变发送端发多快，PFC 在这些不够用时让链路停下。**只设置这条链里的一环，整个闭环是转不起来的。简单说：ECN + DCQCN 是轻踩刹车，PFC 是紧急刹车。

## 3. 速率、时间与容量

[[ethernet-switch-internals_zh#7.2 Buffer 能做什么、不能做什么|IV-K-01 Ethernet 交换机内部 §7.2]] 里的流体模型解释了为什么反应时间要紧。进来的比出去的多时，积压按这个速度增长：

```text
dQ/dt ≈ (R_in − R_out) / 8        单位为 Byte/s，速率单位为 bit/s
```

### 3.1 反馈延迟期间积压多少

设 `T_feedback` 是从交换机开始标记，到放慢后的流量真正到达瓶颈处所花的时间。在这段时间里，多出来的积压大约是：

```text
ΔQ_feedback ≈ max(0, R_in − R_out) × T_feedback / 8
```

`T_feedback` 包括：被标记的包继续走到接收端、接收端生成 CNP、CNP 走回去、发送端改变速度，以及放慢后的流量再次到达瓶颈。它不只是“一个来回”。8 × 400G 冲向一个 400G 端口时，这个闭环里每多延迟 1 微秒，就多积压大约 350 kB。

所以 ECN 必须开始得够早。而且即使标记工作正常，许多发送端一起冲向一个接收端（**Incast**）的强烈冲击，队列增长的速度也可能超过闭环的反应速度，这时就要靠 PFC。

### 3.2 BDP 不是 Headroom

**BDP（Bandwidth-Delay Product，带宽时延积）** 是：

```text
BDP = 带宽 × RTT / 8
```

它估算要让一条路保持忙碌，同时得有多少数据在路上；400G、10 μs 来回时是 500 kB。BDP、交换机队列空间和 PFC headroom 都是“速度 × 时间”，但时间跨度和位置各不相同。Headroom 只管暂停生效前还会从一条链路上到达的数据（§9.3），所以整条路的 BDP 并不是每个端口合适的 headroom。

## 4. ECN：在丢包之前标记

### 4.1 标记如何工作

交换机盯着队列有多满。满足标记规则时，它在经过的、能带 ECN 的 IP 包上打上 **CE**，然后 **照样把包发出去**，这样接收端就知道路上堵了。这就像在信封上盖一个“前方拥堵，请减速”的戳，而不是把信扔掉。

```mermaid
flowchart LR
    A["发送端：ECT 包"] --> B["交换机：观察队列占用"]
    B --> C{"满足标记条件？"}
    C -- "否" --> D["正常转发"]
    C -- "是" --> E["ECN 设为 CE，继续转发"]
    D --> F["接收端 RNIC"]
    E --> F
```

ECN 是 IP 本来就有的，不是 RoCE 发明的。RoCE 的贡献是把这个标记变成一条给 RDMA 发送端的消息（§5）。

### 4.2 ECN 编码

IP 头里的两个 ECN bit：

| Bit | 意思 |
|---|---|
| `00` | Not-ECT：发送端不支持 ECN |
| `10` | ECT(0)：发送端能处理 ECN |
| `01` | ECT(1)：另一个“能处理 ECN”的值 |
| `11` | CE：遇到了拥塞 |

Not-ECT 的包不能被当成 ECT 处理，而且打开 ECN 也不等于“不丢包”：缓冲区满了、进不去，或者其他原因，照样可能把包扔掉。这些笔记只讲经典的 RoCE/ECN 用法，不掺进其他拥塞控制方案里 ECT 的不同含义。参考：[RFC 3168](https://www.rfc-editor.org/rfc/rfc3168.html)。

### 4.3 阈值：Kmin、Kmax 与标记概率

最简单的想法是一条 ECN 线：队列长过某个水平就开始标记。真实的交换机通常用一条渐变的曲线（类似 RED），参数有 `Kmin`、`Kmax` 和最大的标记概率：

```text
队列低于 Kmin          → 不标记
介于 Kmin 与 Kmax 之间 → 按逐渐升高的概率标记
高于 Kmax              → 标记所有包（或按策略处理）
```

具体的曲线和单位因设备而异；“缓冲区的 x %”并不能描述所有硬件。

选这条线是一种取舍：

| 阈值 | 效果 |
|---|---|
| 太低 | 短暂、无害的突发也会触发 ECN → CNP → 放慢；发送端放慢得太早，400G 链路可能只跑到大约 200G（链路没用足） |
| 太高 | 队列已经很长才开始标记：等待更久，警告到得太晚，PFC 更容易出手 |

这些结果还取决于 DCQCN 的设置和流量模式，不只取决于这条线本身。

## 5. CNP：接收端把信号交回发送端

交换机只会说“这里堵了”。真正要放慢的是 **发送端的 RNIC**。RoCE 补上了这个缺口：接收端 RNIC 看到一个标了 CE 的 RoCE 包时，就向发送端发回一个 **CNP（Congestion Notification Packet，拥塞通知包）**。

```text
Sender RNIC ── DATA ──→ Switch ── DATA + CE ──→ Receiver RNIC
     ↑                                               │
     └──────────────── CNP ──────────────────────────┘
```

这样，IP 的拥塞标记就变成了 **一条给 RDMA 发送端的消息**。NVIDIA 的 RoCE 文档正是这样描述 RoCEv2 拥塞管理的：网络用 ECN 告诉接收端发生了堵车，接收端再把 CNP 发回给发送端。

细节：

- 接收端照常处理数据。CNP **不是确认（ACK）**，也不带一个发送端必须改用的速度。
- CNP 按每条流（或类似的单位）限量发放：不是每个标了 CE 的包都会产生 CNP。原始的 DCQCN 设计里，每条流每 50 μs 最多发一个 CNP。
- CNP 走的是反方向。如果它被耽搁、卡在数据后面或丢了，闭环就会变弱，所以 CNP 通常有自己的高优先级类别（在这些笔记里是 DSCP 48 → Priority 6）。

## 6. 三个角色：CP、NP 与 RP

| 角色 | 全称 | 通常是 | 做什么 |
|---|---|---|---|
| CP | Congestion Point，拥塞点 | 瓶颈交换机 | 发现积压，给包打 ECN 标记 |
| NP | Notification Point，通知点 | 接收端 RNIC | 看到 CE，发出 CNP |
| RP | Reaction Point，反应点 | 发送端 RNIC | 读 CNP，改变发送的快慢 |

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

CP 发现堵车，NP 把它变成一条消息，RP 真正改变速度。角色取决于数据往哪边流：同一块 RNIC 可以是一些流的 RP，又是另一些流的 NP。对 RDMA READ 来说，请求往一边走，大部分数据却从另一边回来，所以先要弄清你看的是哪个方向的数据流。

## 7. DCQCN：发送端调速

### 7.1 它是什么

DCQCN 是 RoCE 发送端按拥塞调整速度的一种经典办法，从路的一端管到另一端，速度逻辑在 RNIC 里运行。它是和 RoCE 一起用的 **一种** 拥塞控制；它不是“RoCE 协议”本身，也不是唯一的选择。

大致是这样：

```text
CNP 持续到达：        400G → 300G → 250G → 200G
没有新 CNP，恢复阶段： 200G → 220G → 240G → 270G → ...
```

这些数字只表示方向；DCQCN 并不规定固定的步长。堵车时放慢，不堵了再提速，很像司机松一松油门、再踩回去。

### 7.2 作为控制系统

| 控制系统的组成（像恒温器那样） | 在 DCQCN 里 |
|---|---|
| 被控制的东西 | 网络负载、瓶颈队列 |
| 测量和信号 | CP 盯着自己的队列，以及 ECN 的 CE 标记 |
| 反馈通道 | NP 发出的 CNP |
| 控制器 | RP 里 DCQCN 的状态和规则 |
| 被调整的量 | 发送速度 |
| 目标 | 链路用得足、队列短、延迟短、丢包少、各条流公平分享 |

### 7.3 算法简述

原始的 DCQCN 为每条被限速的流记着一个当前速度 `R_C`、一个目标速度 `R_T`，以及一个对路有多堵的估计 `α`。收到 CNP 时：

```text
R_T ← R_C
R_C ← R_C × (1 − α/2)
α   ← (1 − g) × α + g
```

没有 CNP 时，`α` 按定时器慢慢变小（`α ← (1 − g) × α`）。再次提速由一个定时器和一个字节计数器推动，分几个阶段：先是 **快速恢复**（fast recovery），`R_C ← (R_T + R_C) / 2`，走固定的几步；然后是 **加性增长**（additive increase），同时也调高 `R_T`；再然后是更大胆的 **超级增长**（hyper increase）。CP 按概率打标记、NP 限量发 CNP，加上这些速度阶段，一起决定整体表现。起始值、定时器、更新顺序和硬件设置都由各个产品自己定。参考：[DCQCN 原始论文（Zhu et al., SIGCOMM 2015）§3](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/lossless.pdf)。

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

只有进来的总量降到实际出得去的量以下，积压才会变少。需求长时间超过容量时，发送端就得分摊这个瓶颈；它们不可能都满速发送又没有队列。

## 8. 为什么仍然需要 PFC

DCQCN 不是一下子就生效的。整个闭环（交换机发现堵车、标记包、标了的包到达接收端、接收端发 CNP、CNP 到达发送端、发送端放慢）需要时间，而这期间队列还在长：

```text
30% → 40%（ECN 开始）→ 50% → 60% → 70% → 80%（触发 PFC）
```

强烈的 Incast，或所有发送端同时爆发的突发流量，增长可能比闭环的反应还快。这时 PFC 在本地暂停，headroom 接住还在到达的数据，之后再由 DCQCN 从源头降低长期的负载。

## 9. PFC：逐跳、按优先级的流控

### 9.1 它做什么

PFC（Priority-based Flow Control，IEEE 802.1Qbb）是以太网 DCB（Data Center Bridging）的一部分；它不是 RoCE 发明的。当入口处受保护的内存到了上限，设备就向路上 **紧挨在它前面的那台设备** 发一个 PFC 帧，要它停发某一个优先级：

```text
数据： A ─────→ B ─────→ C
PFC：  A ←PAUSE B ←PAUSE C
```

B 发给 A 的暂停，是 B 因为自己的缓冲区快满了、为那一条链路新生成的控制帧；C 的 PFC 帧不会像 IP 包那样沿着整条路传下去。暂停 Priority 3 时，Priority 0 和 5 照样能走，而经典的链路级 PAUSE 会让整条链路停下。可以把它想成只给一条车道亮红灯，而不是封掉整条路。

### 9.2 XOFF、XON 与迟滞

- **XOFF：**缓冲区满到暂停线 → 要前面那台设备暂停。
- **XON：**排空到恢复线 → 让前面那台设备继续。
- 在同一个计数器上，`XON < XOFF`。这段差距（**迟滞**，hysteresis）让链路不会在一条线附近开开关关，就像恒温器不会每秒都开关一次暖气。

“超过 80 % 就暂停、低于 40 % 就恢复”这样的例子只是示意，不是硬件建议；真实设备按字节、cell、渐变的共享池水位，或者 XOFF 和 XON 之间的差距来设置。

一个 PFC 帧为每个优先级带一个暂停时间，单位是 512 bit time。时间到了，或者收到那个优先级暂停时间为零的帧，前面那台设备就继续发送；堵车持续期间，暂停会不断被续上。参考：[NVIDIA Cumulus Linux：Buffer 与队列管理](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-42/Layer-1-and-Switch-Ports/Buffer-and-Queue-Management/)。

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

让前面那台设备暂停，并不保证你的队列能排空：如果你这台设备自己也被后面那台暂停了，或者后面那台坏了，缓冲区可能清不掉。

### 9.3 为什么需要 Headroom

PFC 帧发出后，前面那台设备不会马上停：

1. 堵住的设备得先发现到了线，再生成并发出 PFC 帧；
2. 这个帧走回去要花时间；
3. 前面那台设备得读懂它，再停下那个优先级；
4. 已经在发出途中或在线上的包仍然会到。

**Headroom** 装的就是这些已经在路上的流量。它是 XOFF 之后事先留好的安全余量，不是缓冲区已经满了时凭空冒出来的额外空间。你踩了刹车，车还会往前滑一点；headroom 就是车前面留出来的那段距离。

对一个受保护的入口，一个谨慎的粗略估算：

```text
H_required ≳ R_link × T_stop / 8 + 包、流水线和计数口径的余量
```

`T_stop` 包括从队列碰到 XOFF 线，到最后一个受影响的字节到达，这期间的一切：链路速率、线缆长度和传输时间、设备反应多快、最大帧长，以及芯片内部的各个环节。公式忽略了这段时间里排出去的部分；它给的是大致的量级，代替不了厂商自己的缓冲区计算。

例子：一条 400G 链路，假设停止时间是 2 μs，还没加任何余量，`R × T / 8` 就已经是 100,000 B。几个入口可能同时需要 headroom 时，既要查每个入口各自保证有多少，也要查共享池能不能同时装下它们。

Headroom 太少，会在 PFC 已经发出、还没生效时丢包；太多，又会占掉正常突发要用的共享内存。设置必须和真实的链路及芯片相配。参考：[NVIDIA Cumulus Linux：PFC Buffer 与链路时延](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-517/Layer-1-and-Switch-Ports/Quality-of-Service/)。

### 9.4 PFC 是流控，不是拥塞控制

PFC 告诉邻居“这个优先级先停一停”。它不决定：

- 哪些流该放慢、放慢多少；
- 发送端之间怎样公平地分摊瓶颈；
- 长期的需求怎样降到容量以下。

它靠往回推（反压，backpressure）来保护缓冲区，这可能把队列推到路上更靠后的地方，而多出来的需求依然存在。PFC 是 **流控**（flow control，在一条链路上停和走），不是从一端到另一端的完整 **拥塞控制**（congestion control）。

### 9.5 副作用

| 问题 | 怎么产生的 | 影响 |
|---|---|---|
| HOL / 同优先级阻塞 | 堵住的流让它们共用的优先级被暂停 | 发往不堵的目的地的流也停了 |
| 拥塞扩散（Congestion Spreading） | C 暂停 B；B 积压后又暂停 A | 一个局部瓶颈扩散到更多链路和设备 |
| 暂停风暴（Pause Storm） | 持续或异常的大量 PAUSE 帧让链路一直停着 | 速度暴跌、延迟变长、故障扩散 |
| 不公平（Unfairness） | 暂停按端口和优先级起作用，可各端口带的流数量不同 | 发送端分到的带宽不均 |
| 死锁（Deadlock） | 缓冲区最后绕成一圈互相等待；设备互相暂停，谁也排不空 | 受影响的流量永远停住 |

PFC 引起的队头阻塞（前面一辆车卡住，挡住后面所有的车）：

```text
某个优先级的队列：
  Packet A → 拥塞的目的地
  Packet B → 正常的目的地
  Packet C → 正常的目的地
→ 该优先级因为 A 被暂停，B 和 C 也随之停下
```

拥塞扩散（就像堵车一路排到后面的路上）：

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

暂停风暴和死锁有关系，但不一样：风暴是停不下来的暂停，死锁是一圈设备，每台都在等下一台，就像十字路口的四辆车，每辆都在等右边那辆先走。几台设备互相暂停，本身并不能证明出现了死锁。

### 9.6 PFC Watchdog

有些交换机有 **PFC Watchdog**，它发现被暂停太久的队列就出手（比如一段时间内不理 PAUSE 帧，或者扔掉卡住队列的流量），打破僵局，阻止它扩散。Watchdog 故意放弃“永不丢包”，好让流量重新动起来；它做什么、什么时候出手、管多大范围，取决于设备。参考：[NVIDIA Cumulus Linux：PFC Watchdog](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-517/Layer-1-and-Switch-Ports/Quality-of-Service/#pfc-watchdog)。

## 10. ECN/DCQCN 与 PFC 如何协同

### 10.1 一个端到端闭环加一个逐跳保护

| 方面 | ECN → CNP → DCQCN | PFC |
|---|---|---|
| 范围 | 从一端到另一端 | 一次一条链路 |
| 多精确 | 按流 / QP，或产品用来记速度的单位 | 端口上的一个优先级 |
| 信号怎么走 | 数据把 CE 带到接收端；CNP 回来 | 堵住的设备给邻居发一个控制帧 |
| 发生什么 | 发送端放慢，再慢慢提速 | 前面那台设备停下、再重新开始那个优先级 |
| 目的 | 从源头减少流量，同时让链路保持忙碌 | 保护一块快用完的本地缓冲区 |
| 速度 | 大约一次反馈的来回 | 本地、快，但仍然要花传输和处理时间 |
| 局限 | 反馈滞后；设置不好会让链路用不足或来回摆动 | 挡得太宽、拥塞扩散、暂停风暴 |

这不是一个按步骤执行的流程，并不是 ECN 做完了 PFC 才开始。两者可以同时起作用、各自独立触发；PFC 暂停期间，早先发出的数据和 CNP 还在网络里走着。

简单说：**ECN + CNP + DCQCN = 主动的速度控制；PFC = 紧急保险。**要让 DCQCN 起作用，PFC 就不能在 ECN 还没来得及标记之前就出手。

### 10.2 阈值顺序

在一把简化的“有多满”的尺子上，设计规则是：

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

也就是 `Kmin < Kmax < XOFF < Buffer 满`，在 XON 恢复：ECN + DCQCN 先起作用，PFC 是最后手段。从 ECN 开始标记到 XOFF 之间的空间，必须盖得住反馈的延迟（`ΔQ_feedback`，§3.1）。

**在真实的交换机里，ECN 通常盯着出口的队列，而 PFC 盯着入口 priority group 有多满。**DCQCN 论文直接指出了这一点。所以这两组设置不是同一个计数器上的两个读数，拿一个减另一个也得不到真正的安全余量。实际要做到的是：

1. 拥塞正常形成时，ECN 警告得够早；
2. PFC 在受保护的内存用完之前出手；
3. Headroom 装得下暂停生效前到达的数据；
4. 在共享池、渐变的进入限制，以及许多入口同时忙碌的情况下，这些仍然成立。

在一个计数器可以大致代表两者的地方，用 `ΔQ_feedback`（§3.1）估算反馈闭环需要的空间，用 `H_required`（§9.3）估算暂停需要的空间。它们属于不同的机制，不应该合成一个固定的百分比。

### 10.3 三种运行状态

| 状态 | 发生了什么 | 你能看到什么 |
|---|---|---|
| 正常负载 | 进来的流量没有一直超过出得去的 | 队列短、延迟短，拥塞信号很少或没有 |
| 拥塞受控 | ECN → CNP → RP 放慢；流量稳下来 | 有 ECN / CNP 活动，队列有限，PFC 很少 |
| 强烈突发或异常拥塞 | 反馈还没生效，或者设错了；资源接近极限 | PFC 和 headroom 出手；严重时出现丢包或 Watchdog 恢复 |

理想的情况是：

```text
拥塞 → ECN → CNP → DCQCN → 发送端降速 → 队列排空
```

而 PFC **很少** 出手，不是“PFC、PFC、PFC、PFC”。健康也不意味着每个 ECN / CNP 计数器都保持为零：这些信号是拥塞控制的正常组成部分。目标是链路忙碌、队列短、延迟短，以及极少丢包。

如果 PFC 经常出手，就要仔细看看网络：ECN 和 DCQCN 的设置、缓冲区和 headroom、QoS 对应关系、布局、超额订阅和 Incast。检查清单见 [[roce-configuration-and-troubleshooting_zh#9. PFC 频繁触发时|IV-L-06 RoCE 配置、部署验证与排障 §9]]。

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

一个常见的错误是以为 `RoCE = PFC`。RoCE 规定的是怎样运送 RDMA；PFC 是以太网停和走的工具。RoCE 可以跑在下面两种设计上：

| 设计 | 通常包括 | 要验证什么 |
|---|---|---|
| Lossless RoCE（不丢包） | QoS、ECN / CNP、两端的速度控制、PFC、headroom | 暂停的余量、整条路上设置一致、PFC 怎样扩散、从故障中恢复 |
| Lossy RoCE（允许丢包） | QoS、ECN / CNP、两端的速度控制、两端恢复丢包 | 丢包 / 乱序的包恢复得怎样、最坏情况延迟、重试用完、工作负载能忍受什么 |

经典的设计是 ECN + 两端的拥塞控制 + PFC，它避免了缓冲区溢出造成的丢包。只要设计得当、网卡够强、工作负载应付得来，一些现代 RoCEv2 网络主要靠 ECN + 两端的拥塞控制，少用甚至不用 PFC。厂商文档把用 PFC + ECN 的无损模式和只用 ECN 的有损模式分开；光看协议名字，看不出支持什么。参考：[NVIDIA Cumulus Linux：RoCE 的 Lossless 与 Lossy 模式](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-512/Layer-1-and-Switch-Ports/Quality-of-Service/RDMA-over-Converged-Ethernet-RoCE/)。

PFC 是 **设计 RoCE 网络** 时的一件重要工具，不是 RDMA 本身含义的一部分。

### 11.2 “Lossless” 不等于 “可靠”

- **（近似）无损网络：**尽量不因为堵车而丢包。这说的是网络的内存和流控。
- **可靠投递：**从一端到另一端发现丢包并恢复，恢复不了就报错。这说的是连接类型。

PFC 防不了线缆或信号错误、坏掉的设备、通向死路的路由、错误的设置或 Watchdog 丢包，所以“无损”从来不意味着“永不丢包”。RC 也不可能穿过无穷多的故障把一个操作做完。同样，有损 RoCE 不意味着“丢包无所谓”，光把 PFC 关掉也不算一种设计：网卡、拥塞控制、MTU、流量模式和故障恢复都得检查。

## 12. 常见误解

| 常见的误解 | 实际是怎样 |
|---|---|
| “ECN、CNP 和 DCQCN 是一回事” | 一个负责标记，一个负责把消息带回去，一个负责控制速度 |
| “DCQCN 就是 RoCE” | DCQCN 是和 RoCE 一起用的一种拥塞控制；还有别的 |
| “PFC 只暂停堵住的那条流” | 它暂停邻近链路上的整个优先级，可能波及很多流 |
| “PFC 一发出，前面那台设备就马上停” | 传输和处理都要时间；这就是 headroom 存在的原因 |
| “ECN 和 PFC 的阈值可以直接拿数字比较” | 先查清是入口还是出口、是队列还是 PG、用什么单位，以及共享池怎么计算 |
| “RoCE 必须用 PFC” | PFC 是一种设计选择；有损 RoCE 需要能应付丢包的网卡，还要经过测试 |
| “不丢包就说明性能好” | 还要看速度、公平、暂停时间、队列长度和最坏情况延迟 |

## 13. 总结

```text
ECN    → 尽早发现拥塞，并标记数据包
CNP    → 把拥塞消息带回发送端
DCQCN  → 降低发送速率，之后再逐步恢复
PFC    → 以上都太慢时，在上一跳暂停某个优先级
```

> **QoS 把 RoCE 流量放进它自己的队列；缓冲区吸收短暂的突发；队列开始变长时，ECN 给包打标记；接收端把 CNP 发回给发送端；DCQCN 根据这个反馈让发送端放慢或再提速；如果拥塞加剧得比 DCQCN 的反应还快，PFC 就作为最后的紧急刹车，暂停那个优先级。它们一起让 RoCE 保持快速、延迟短，几乎不丢包。**
