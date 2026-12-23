---
title: "IV-K-01 交换机内部"
unlisted: true
permalink: infra/rdma_and_roce/ethernet_switch_internals_zh
---

[[ethernet-switch-internals_en|IV-K-01 English]] · [[networking/ethernet-fabrics/index|IV-K 以太网交换网络]] · [[rdma-roce-overview_zh|IV-L-01 RDMA 与 RoCE 总览]]

这一篇跟着一个包穿过一台数据中心交换机：交换机怎样读它、给它分类，它在哪里等待，交换机的内存怎样分配，以及交换机怎样决定下一个发谁。交换机的工作很像一个繁忙的邮件分拣中心：看标签，定出口和优先级，排队，等出口空了再发出去。

这里的一切适用于以太网的一般情况；RoCE 流量只是拿来当例子。处理这些队列拥塞的机制（ECN、CNP、DCQCN 和 PFC）见 [[roce-congestion-control_zh|IV-L-05 RoCE 拥塞控制]]；许多台交换机怎样组成一张网，见 [[data-center-fabric_zh|IV-K-02 数据中心 Fabric]]。

## 1. ASIC 与数据包路径

现代的高速交换机围绕一块 **ASIC（Application-Specific Integrated Circuit，专用集成电路）** 打造，这是专门为这一件事设计的芯片。下面这些它都在硬件里、以链路的满速（**线速**，line rate）完成：

- 读包头（解析）；
- 查 MAC / IP 地址和路由；
- 把流量分进不同的优先级类别（QoS 分类）；
- 管理队列和内存（缓冲区）；
- 给包打标记、发出拥塞信号（ECN）；
- 决定发送顺序（调度）；
- 把包送出去（转发）。

包穿过交换机的简化路径：

```text
Packet → Ingress Port → Header 解析 → 转发查表 → QoS 分类
       → Switching Fabric → Buffer / Queue → Scheduler → Egress Port
```

## 2. Ingress 与 Egress

- **Ingress：**包进入交换机的地方（入口）。
- **Egress：**包离开的地方（出口）。

如果来自 Server A 的包从 Port 1 进来、从 Port 8 出去发往 Server B，那么对这个包来说，Port 1 是入口，Port 8 是出口。端口同时收发（**全双工**），所以一个物理端口对某些包是入口，对另一些包是出口。

## 3. 解析与两类决策

包一进来，ASIC 就读它的包头：

```text
Ethernet：源 MAC、目的 MAC、VLAN、PCP
IP：      源 IP、目的 IP、DSCP、ECN
UDP：     源端口、目的端口
```

RoCEv2 包是 `Ethernet → IP → UDP → RoCEv2`，所以这些字段都在。交换机根据它们做两个决定：

| 决定 | 输入的例子 | 输出 |
|---|---|---|
| 它去哪里？（转发查表） | 目的 MAC / IP、路由表、ECMP 哈希 | 下一跳、出口端口、怎么处理它 |
| 它有多重要？（QoS 分类） | DSCP、PCP、端口设置、分类规则 | 内部优先级、入口的 priority group、出口的 traffic class / queue |

比如：目的 IP → 路由表 → 从 Port 8 出去；同时 DSCP 26 → QoS 分类 → RoCE 优先级 → RoCE 队列。这里讲的是谁依赖谁；并不是每块芯片都严格按同样的先后顺序来做。二层查表所用的 MAC 表怎样学习，见[[ethernet-switching-and-mac-tables_zh|IV-C-03 以太网交换与 MAC 地址表]]；路由表怎样选出最长的匹配前缀，见[[routing-tables-and-route-selection_zh#5. 最长前缀匹配|IV-C-01 路由表第 5 节]]。

## 4. Switching Fabric

**Switching Fabric**（交换结构）是交换机里面一条非常快的通路，把各个入口连到各个出口：

```text
P1 ─┐                          ┌──→ P5
P2 ─┤   ┌──────────────────┐   ├──→ P6
P3 ─┼──→│ Switching Fabric │──→┼──→ P7
P4 ─┘   └──────────────────┘   └──→ P8
```

它不决定包去哪里；转发查表已经定好了。它的活是把包（或者芯片把包切成的小块，叫 **cell**）从正确的入口搬到正确的出口。

别把一台设备里面的这个 **Switching Fabric** 和 **以太网 / Leaf-Spine Fabric** 弄混，后者是由许多台交换机组成的网络。

## 5. 为什么队列常在 Egress 积压

```text
Port 1 ──100G──┐
Port 2 ──100G──┤
Port 3 ──100G──┼──→ Port 8 ──100G──→ Receiver
Port 4 ──100G──┘
```

四个端口同时往 Port 8 发：进来 400 Gbit/s，Port 8 却只能发出 100 Gbit/s。进来的比出得去的多，包没法马上离开；它们占着内存（**缓冲区**，buffer）排队等着，就像四条车道并成一条：

```text
多个输入 → Switching Fabric → [ Egress Queue ███████████ ] → 100 Gbit/s 端口
```

所以大多数 RoCE 拥塞表现为 **出口处一个越来越长的队列**。“拥塞发生在出口”说的是瓶颈通常在哪里；并不是说每个队列在物理上都在出口。积压可能存放或计算在入口、出口或共享内存里，这取决于芯片的设计（见 §8）。

## 6. QoS：分类、优先级与队列

### 6.1 QoS 解决什么问题

QoS（**Quality of Service**，服务质量）把流量分成几类，给每一类自己的资源和轮流规则，这样同一个端口上的 TCP、存储、RoCE 和管理流量就能被区别对待，就像给公交车、小汽车和急救车各分一条车道。一种可能的设置：

| 流量 | 例子队列 | 每个队列可以单独设置的规则 |
|---|---|---|
| 普通 TCP | Queue 0 | 内存上限、发送时间的份额、可选的 ECN |
| 存储 | Queue 1 | 带宽份额、队列管理 |
| RoCE 数据 | Queue 3 | ECN、内存、轮流规则，以及和它的优先级对应的 PFC |
| 管理流量 | Queue 7 | 受保护的延迟和带宽 |

这些编号只是例子，不是协议的规定。存储本身也可能跑在 RoCE 上，所以“哪种服务”和“哪种传输协议”可能有重叠。

### 6.2 线上标记与交换机内部对象

| 概念 | 所在位置 | 作用 |
|---|---|---|
| PCP | 802.1Q VLAN 标签，3 bit | 链路上的优先级，0–7；没有 VLAN 标签就没有 PCP |
| DSCP | IPv4 ToS / IPv6 Traffic Class 字节的高 6 bit | IP 流量类别，0–63 |
| ECN | 同一个字节的低 2 bit | “能发拥塞信号”和“遇到了拥塞”的标记；不是优先级 |
| Internal Priority | 交换机自己贴在包上的备注 | 根据它信任的 PCP、DSCP 或其他规则算出来的类别 |
| Priority Group（PG） | 入口处的共享内存 | 把一个或多个内部优先级对应到入口处的内存和流控 |
| Traffic Class（TC）/ Queue | 出口要调度的对象 | 排队、发送时间的份额，以及相关的 ECN 设置 |
| PFC Priority | 链路上的 8 个优先级之一 | 告诉邻居要暂停哪些优先级 |

```text
PCP / DSCP / 分类规则
          ↓
    Internal Priority
          ├─→ Ingress PG / Buffer / PFC 策略
          └─→ Egress TC / Queue / ECN / Scheduler
```

**PCP = 3、Priority = 3、TC = 3、Queue = 3 并不自动是同一回事。**设备可以这样设置，也可以用不同的对应关系。*Trust* 设置决定交换机相信 PCP、DSCP 还是其他分类结果，而重写标记（remarking）可能改变下一条链路看到的值。参考：[NVIDIA Cumulus Linux：QoS 分类与映射](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-513/Layer-1-and-Switch-Ports/Quality-of-Service/)。

### 6.3 一个具体的映射示例

这些笔记里的示例网络给 RoCE 数据用一个永不丢包（**无损**，lossless）的类别，给拥塞警告另外用一个高优先级类别：

| 流量 | DSCP | Priority | Queue | 处理方式 |
|---|---|---|---|---|
| RoCE 数据 | 26 | 3 | 3 | ECN 标记 + PFC（无损） |
| CNP（拥塞警告） | 48 | 6 | 严格优先级队列 | 比数据先发 |
| 其他流量 | 其他值 | 默认类别 | 默认队列 | 普通的；包可能被丢 |

在信任 DSCP 的 NVIDIA 网卡上，默认规则是 *Priority = DSCP ÷ 8*（整数除法），所以 26 → 3，48 → 6；交换机也必须设成同样的对应关系。这些设置分别放在主机和交换机的哪里，见 [[roce-configuration-and-troubleshooting_zh#4. 必须一致的配置|IV-L-06 RoCE 配置、部署验证与排障 §4]]。

### 6.4 全路径一致性与隔离的边界

分类在发送端的 RDMA 网卡（RNIC）、路上的每台交换机和接收端，意思都必须一样：数据要进预期的队列，ECN 要作用在这类流量上，PFC 优先级要和为保护它而留出的内存对得上。只要一处不一致，就会悄悄打断 DSCP → Priority → Queue → ECN / PFC 这条链。

PFC 可以只暂停一个优先级，其他的照样流动，所以它比让整个端口停下的链路级 PAUSE 更精确：

```text
Priority 3 → PAUSE
Priority 0 → continue
Priority 5 → continue
```

但 QoS 并没有去掉所有共享。各个类别仍然共用物理链路、内部的 Switching Fabric 和共享内存，而 PFC 暂停时，这条链路上被暂停的那个优先级的每条流都会停下。

CNP 也需要合理地分类，免得卡在一大堆数据后面。给它单独设一个严格优先级类别（像上面那样）很常见，但编号、带宽和轮流方式要对照设备和整体 QoS 方案检查。

## 7. Buffer 与 Queue

### 7.1 Buffer 与 Queue 不是同一个东西

- **Buffer（缓冲区）：**真正存放包的内存。
- **Queue（队列）：**排队的队伍：哪些包在等同一个出口，按什么顺序离开。
- **Queue Occupancy（队列占用）：**一个队列现在用了多少缓冲区，可能按字节、包、cell 或其他硬件单位来算。

可以把缓冲区想成仓库的空间，把队列想成装货口前排的队。几个队列可以共用一块内存，一个包也可以同时算进入口和出口的额度，而不用存两份。

### 7.2 Buffer 能做什么、不能做什么

缓冲区能吸收 **短时的突发**。它解决不了长期的 `输入速率 > 输出速率`：它只是推迟被填满的那一刻，而队列越长，等待也越长。

用一个简单的模型，把流量想成往水箱里灌水，就能把这一点说得具体（速率用 bit/s，缓冲区用字节；忽略包的额外开销和调度的细节）。当一个队列既不空也不满时：

```text
dQ/dt ≈ (R_in − R_out) / 8

排队延迟（Queueing Delay） ≈ 8 × Q / R_out
填满时间（Time to Fill）   ≈ 8 × B_free / (R_in − R_out)，条件是 R_in > R_out
```

`Q` 是积压的字节数，`R_in` 是进入这个队列的总速率，`R_out` 是它实际被排空的速率，`B_free` 是剩下的空闲缓冲区。队列不会低于零；满了以后，进入限制、丢包或其他保护机制接手。

| 场景 | 进来 | 出去 | 净增长 | 10 μs 内增加 |
|---|---:|---:|---:|---:|
| 4 × 100G → 100G | 400G | 100G | 300 Gbit/s = 37.5 GB/s | 375 kB |
| 8 × 400G → 400G | 3.2T | 400G | 2.8 Tbit/s = 350 GB/s | 3.5 MB |

（用十进制的 kB / MB / GB。）排空 1 MB，在 400G 上大约要 20 μs，在 100G 上大约 80 μs；如果这个队列只分到端口的一部分（§9.4），还要更久。所以仅仅几微秒的反应时间，就可能意味着几 MB 的积压。**缓冲区越大不自动越好：**它能吸收更大的突发，但也允许更长的队列和更长的最坏情况延迟（尾延迟）。

### 7.3 为什么需要 Shared Buffer

假设一台交换机有 32 个端口，每个端口 8 个队列：

```text
32 × 8 = 256 Queues
```

给每个队列固定 2 MB，就需要 `256 × 2 MB = 512 MB`，而其中大部分在大部分时间里都空着。**共享缓冲区**（shared buffer）让此刻忙的队列借用空闲的空间，内存就用得好多了：

```text
           Shared Packet Memory
         ┌──────────────────────┐
         │   多个队列的数据     │
         └──────────────────────┘
             ↑      ↑      ↑
            Q0     Q1     Q3
```

### 7.4 共享的风险与约束机制

共享就意味着争抢：如果一个堵得厉害的队列占了 100 MB 共享池里的 90 MB，其他所有队列加起来只剩 10 MB。（编出来的数字，不是哪台真实交换机的规格。）所以交换机会把几种控制手段组合起来，让一个队列没法把一切都拿走：

| 控制手段 | 用途 |
|---|---|
| Minimum Reservation | 保证每个队列都有一个最低额度，不会被别的流量全部占走 |
| Maximum Limit | 给单个端口、PG 或队列设一个用量上限 |
| Dynamic Threshold | 根据池里还剩多少空间，定每个队列的额度 |
| Shared Pool | 为不同种类的流量组织共享空间 |
| Headroom | 预留空间，接住发出 PFC 暂停之后仍在陆续到达的数据 |
| ECN Threshold | 在队列太长之前就开始警告发送端 |
| PFC XOFF / XON | 受保护的内存用完之前暂停，排空后恢复 |

### 7.5 缓冲布局中的 Headroom

无损的 RoCE 优先级还需要 **headroom**：交换机发出 PFC 暂停后，为还在线上的包空出来的内存，就像你踩了刹车，车还会往前滑一点。

```text
Total Buffer
┌───────────────────────────────┐
│ Shared Buffer：普通队列数据   │
├───────────────────────────────┤
│ RoCE Headroom                 │
└───────────────────────────────┘
```

Headroom 可以是单独的内存，也可以是共享池里受保护的一部分；重要的是需要时它真的在，而且普通流量用不掉它。该设多大，见 [[roce-congestion-control_zh#9. PFC：逐跳、按优先级的流控|IV-L-05 RoCE 拥塞控制 §9]]。

## 8. 队头阻塞与 VOQ

### 8.1 Ingress Queue 与队头阻塞

队列不只在出口才有。有些设计在入口、进入内部 Switching Fabric 之前也会排队：

```text
Ingress Port → Ingress Buffer / Queue → Switching Fabric → Egress Queue
```

假设一个先进先出（FIFO）的入口队列里有：

```text
队首  Packet A → Port 8（拥塞）
      Packet B → Port 7（空闲）
      Packet C → Port 6（空闲）
```

A 走不了，B 和 C 又不能超过它，于是发往空闲端口的流量也被卡住。这就是 **HOL（head-of-line）阻塞**（队头阻塞），就像一辆等着左转的车，挡住了后面所有想直行的车。

### 8.2 VOQ：每个出口一个队列

**VOQ（virtual output queue，虚拟输出队列）** 设计在入口就按包将来要走的出口（可能还按类别）把包分开排，就像给每个转向方向各开一条车道：

```text
Ingress Port 1
  ├─ VOQ → Port 5
  ├─ VOQ → Port 6（可继续）
  ├─ VOQ → Port 7（可继续）
  └─ VOQ → Port 8（阻塞）
```

Port 8 堵住时，只有它的 VOQ 在等；其他的照样能被服务：

```text
没有 VOQ：A 阻塞 → B 阻塞 → C 阻塞
有 VOQ：  Port 8 的队列阻塞；Port 7、Port 6 的队列继续
```

VOQ 让一个堵住的出口不会挡住其他无关的出口。它不会给 Port 8 增加带宽，也去不掉对共享内存的争抢、进来那条链路本身的拥塞，或者 PFC 对一整个优先级的暂停。

## 9. Scheduler

### 9.1 为什么一个 Egress Port 有多个 Queue

同一个端口上不同种类的流量进不同的队列，然后争抢同一个物理出口：

```text
TCP ─────────→ Queue 0 ┐
Storage ─────→ Queue 1 ┤
RoCE ────────→ Queue 3 ┼─→ Scheduler ─→ Egress Port
Management ──→ Queue 7 ┘
```

这样每个队列就能有自己的优先级、内存上限、轮流规则、ECN 设置和 PFC 设置。**调度器**（scheduler）决定下一个由哪个队列发、每个队列分到多大份额，以及有没有哪个队列永远在等（**饿死**，starve）。

### 9.2 Strict Priority

按 `Queue 7 > Queue 3 > Queue 1 > Queue 0` 的顺序，只要 Queue 7 里有包（又没有别的限制），它就永远先走，就像一辆永远能通过的救护车。高优先级流量的延迟很短；风险是低一些的队列永远轮不到发送，这就是 **饥饿**（starvation）。队列编号本身不决定这个顺序；调度器得这样设置才行。

### 9.3 Weighted Scheduling

用权重或带宽份额，可以让几个忙碌的队列都有进展，按比例轮流：

| Queue | 例子份额 |
|---|---:|
| Queue 0 | 20% |
| Queue 1 | 20% |
| Queue 3（RoCE） | 50% |
| Queue 7 | 10% |

RoCE 拿到更多带宽，普通 TCP 也仍然能发。常见的方法有 WRR（Weighted Round Robin）、DRR（Deficit Round Robin）和 WFQ（Weighted Fair Queuing）；数据中心交换机通常把这叫作 **ETS（Enhanced Transmission Selection，IEEE 802.1Qaz）**，并常和少数几个类别的严格优先级一起用。它们在怎样轮流、怎样记账、怎样判断公平上各不相同，所以表现并不完全一样。对一个典型的、只要有包在等就绝不让链路闲着的调度器来说，这些份额只在队列互相争抢时才生效，并不是硬上限：如果其他队列都空着，RoCE 可以用更多。整形（shaping）和限速（policing，硬性的速率上限）会改变这一点。

### 9.4 Scheduler 决定了拥塞控制看到的容量

如果一个 400 Gbit/s 的端口在队列争抢时给 RoCE 队列 50% 的份额，这个队列最多只能以大约 200 Gbit/s 排空。如果有 300 Gbit/s 的 RoCE 流量进来，即使端口名义上是 400G，RoCE 队列也会变长。

```text
QoS 分类 → Buffer / Queue 资源 → Scheduler 给出的有效服务速率
                                          ↓
                                  ECN / PFC 的触发条件
                                          ↓
                                  DCQCN 调整发送速率
```

只调 DCQCN、不看队列的份额，可能解决不了速度问题。RoCE 的性能由 QoS、队列、缓冲区、调度器、ECN、PFC 和 DCQCN 一起决定。

## 10. 一个数据包在交换机内的生命周期

```mermaid
flowchart TD
    A["Ingress Port"] --> B["Header 解析"]
    B --> C["MAC/IP 查表 + ECMP：决定出口"]
    B --> D["QoS 分类：决定优先级与资源映射"]
    C --> E["内部 Switching Fabric"]
    D --> E
    E --> F["Packet Buffer 与逻辑出口队列"]
    F --> G["Scheduler"]
    G --> H["Egress Port"]
    F -. "队列占用触发 ECN 策略" .-> I["对经过的 ECN-capable 包设置 CE"]
    D -. "入口 PG / Buffer 达到 XOFF" .-> J["向相邻上游发送 PFC"]
```

这是一个帮助理解的模型。真实设备可能有入口缓冲、出口缓冲、共享内存、VOQ 或好几层调度，而 ECN 在哪里判断、PFC 怎么计数，各块芯片也不一样。PFC 通常是由 **入口** 的 priority group / 缓冲区有多满来触发的，而不是由 ECN 监视的那个出口队列。参考：[NVIDIA Cumulus Linux：Buffer 与队列管理](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-42/Layer-1-and-Switch-Ports/Buffer-and-Queue-Management/)。

## 11. 常见误解

| 常见的误解 | 实际是怎样 |
|---|---|
| “DSCP、PCP、TC 和 Queue 编号天生就一样” | 它们是不同的字段和资源，只是通过管理员设好的对应关系连在一起 |
| “缓冲区越大，越能解决拥塞” | 它吸收短暂的突发；长期过载需要减少流量或增加容量，长队列还会增加延迟 |
| “所有队列都在出口” | 取决于芯片，积压可能存放或计算在入口、出口或共享内存里 |
| “400G 端口就能给 RoCE 400G” | 队列互相争抢时，RoCE 拿到的是调度器给它的份额 |
| “VOQ 能增加带宽” | 它只是让一个堵住的出口不挡住其他出口 |

## 12. 总结

| 名词 | 意思 | 作用 |
|---|---|---|
| ASIC | 交换芯片 | 以链路满速处理包 |
| Ingress / Egress | 包进来 / 离开的地方 | 接收 / 发送 |
| Switching Fabric | 交换机里面非常快的通路 | 入口 → 出口 |
| Buffer | 存包的内存 | 短时间存放数据 |
| Queue | 排的队 | 安排等着发送的包的顺序 |
| Shared Buffer | 许多队列共用的内存 | 把内存用得更好 |
| Scheduler | 各个队列的裁判 | 决定下一个谁发 |
| Strict Priority | 固定顺序的轮流 | 最高优先级永远先走 |
| VOQ | 虚拟输出队列 | 减少 HOL 阻塞 |
| HOL Blocking | 队头阻塞 | 排在最前面卡住的包，挡住了后面的包 |

> **交换机在包进来时读它，查它去哪里，把它分进一个优先级类别（QoS），通过内部的 Switching Fabric 把它送到一个出口队列，再用共享内存和调度器决定它什么时候离开。几个输入争抢一个有限的出口时，队列就会堆起来。VOQ 减少队头阻塞；ECN、DCQCN 和 PFC 是在这些队列和缓冲区之上工作的拥塞控制手段。**
