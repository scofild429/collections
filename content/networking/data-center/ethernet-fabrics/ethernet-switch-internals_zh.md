---
title: "IV.J.01 Ethernet 交换机内部：处理流水线、QoS、缓冲与调度"
unlisted: true
permalink: infra/rdma_and_roce/ethernet_switch_internals_zh
---

[[ethernet-switch-internals_en|IV.J.01 English]] · [[networking/data-center/ethernet-fabrics/index|IV.J.00 以太网交换网络]] · [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE 总览]]

本篇跟随一个数据包穿过一台数据中心交换机：它如何被解析和分类、在哪里等待、缓冲如何共享、Scheduler 如何决定下一个发送谁。这些机制属于通用 Ethernet 知识，RoCE 流量只是示例类别。作用在这些队列上的拥塞控制机制——ECN、CNP、DCQCN 和 PFC——见 [[roce-congestion-control_zh|IV.K.05 RoCE 拥塞控制]]；多台交换机如何组成网络，见 [[data-center-fabric_zh|IV.J.02 数据中心 Fabric]]。

## 1. ASIC 与数据包路径

现代高性能交换机的核心通常是 **ASIC（Application-Specific Integrated Circuit，专用集成电路）**，它在硬件中以线速完成：

- Header 解析；
- MAC / IP 查表与路由；
- QoS 分类；
- Queue 与 Buffer 管理；
- ECN 标记；
- 数据包调度；
- 转发。

数据包穿过交换机的简化过程：

```text
Packet → Ingress Port → Header 解析 → 转发查表 → QoS 分类
       → Switching Fabric → Buffer / Queue → Scheduler → Egress Port
```

## 2. Ingress 与 Egress

- **Ingress：** 数据包进入交换机的方向和端口。
- **Egress：** 数据包离开交换机的方向和端口。

例如来自 Server A 的包从 Port 1 进入、从 Port 8 发往 Server B，则对这个包而言，Port 1 是 Ingress，Port 8 是 Egress。端口是全双工的，因此同一个物理端口可以同时作为某些包的 Ingress 和另一些包的 Egress。

## 3. 解析与两类决策

在 Ingress 阶段，ASIC 读取各层 Header：

```text
Ethernet：源 MAC、目的 MAC、VLAN、PCP
IP：      源 IP、目的 IP、DSCP、ECN
UDP：     源端口、目的端口
```

RoCEv2 报文的结构是 `Ethernet → IP → UDP → RoCEv2`，因此这些字段都存在。交换机据此做出两类逻辑决策：

| 决策 | 输入示例 | 输出 |
|---|---|---|
| 转发查表（Forwarding Lookup） | 目的 MAC / IP、路由表、ECMP Hash | 下一跳、出口端口、转发动作 |
| QoS 分类（QoS Classification） | DSCP、PCP、端口策略、分类规则 | 内部优先级、入口 Priority Group、出口 Traffic Class / Queue |

例如：目的 IP → 路由表 → 出口 Port 8；同时 DSCP 26 → QoS 分类 → RoCE Priority → RoCE Queue。这些是逻辑关系，并不代表所有 ASIC 都严格按同一串行顺序执行。二层查表所用的 MAC 表怎样学习，见[[ethernet-switching-and-mac-tables_zh|IV.B.06 以太网交换与 MAC 地址表]]；路由表怎样选出最长的匹配前缀，见[[routing-tables-and-route-selection_zh#5. 最长前缀匹配|IV.B.03 路由表第 5 节]]。

## 4. Switching Fabric

**Switching Fabric** 是交换机内部连接各 Ingress 端口与 Egress 端口的高速数据通路：

```text
P1 ─┐                          ┌──→ P5
P2 ─┤   ┌──────────────────┐   ├──→ P6
P3 ─┼──→│ Switching Fabric │──→┼──→ P7
P4 ─┘   └──────────────────┘   └──→ P8
```

它不负责决定包去哪里——转发查表已经做了这个决定。它的任务是把包（或芯片内部的 cell）从正确的 Ingress 搬运到正确的 Egress。

不要把单台设备内部的 **Switching Fabric** 与 **Ethernet / Leaf-Spine Fabric** 混淆：后者是由多台交换机构成的网络。

## 5. 为什么队列常在 Egress 积压

```text
Port 1 ──100G──┐
Port 2 ──100G──┤
Port 3 ──100G──┼──→ Port 8 ──100G──→ Receiver
Port 4 ──100G──┘
```

四个端口同时向 Port 8 发送：输入共 400 Gbit/s，而 Port 8 只能发出 100 Gbit/s。输入速率大于输出速率，包无法立即离开，只能占用缓冲并排队：

```text
多个输入 → Switching Fabric → [ Egress Queue ███████████ ] → 100 Gbit/s 端口
```

因此很多 RoCE 拥塞实际上表现为 **Egress Queue 增长**。“拥塞经常发生在 Egress”描述的是常见的瓶颈位置，不等于“所有 Queue 都物理位于 Egress”。积压的数据计入入口、出口还是共享资源，取决于具体架构（见 §8）。

## 6. QoS：分类、优先级与队列

### 6.1 QoS 解决什么问题

QoS（**Quality of Service**）对流量进行分类，并为每一类分配资源和调度策略，使同一端口上的 TCP、存储、RoCE 和管理流量可以区别对待。一种可能的部署：

| 流量 | 示例 Queue | 可单独配置的策略 |
|---|---|---|
| 普通 TCP | Queue 0 | Buffer 限制、调度份额、按需 ECN |
| 存储 | Queue 1 | 带宽份额、队列管理 |
| RoCE 数据 | Queue 3 | ECN、Buffer、调度，以及与其优先级匹配的 PFC |
| 管理流量 | Queue 7 | 延迟和带宽保护 |

这些编号只是示例，不是协议要求。存储业务本身也可能运行在 RoCE 上，所以“业务类型”与“传输协议”并不是互斥的分类。

### 6.2 线上标记与交换机内部对象

| 概念 | 所在位置 | 作用 |
|---|---|---|
| PCP | 802.1Q VLAN Tag，3 bit | 链路优先级 0–7；没有 VLAN Tag 就没有 PCP |
| DSCP | IPv4 ToS / IPv6 Traffic Class 字节的高 6 bit | IP 业务分类，范围 0–63 |
| ECN | 同一字节的低 2 bit | 表示 ECN 能力和拥塞标记，不是业务优先级 |
| Internal Priority | 交换机内部元数据 | 根据可信的 PCP、DSCP 或其他规则得出的内部分类 |
| Priority Group（PG） | 常见的入口缓冲资源 | 把一个或多个内部优先级映射到入口缓冲与流控资源 |
| Traffic Class（TC）/ Queue | 出口调度对象 | 决定排队、服务份额和相关 ECN 策略 |
| PFC Priority | 链路上的 8 个优先级之一 | 告诉相邻设备暂停哪些优先级 |

```text
PCP / DSCP / 分类规则
          ↓
    Internal Priority
          ├─→ Ingress PG / Buffer / PFC 策略
          └─→ Egress TC / Queue / ECN / Scheduler
```

**PCP = 3、Priority = 3、TC = 3、Queue = 3 并非天然等价。** 设备可以这样配置，也可以使用不同的映射。QoS *Trust* 设置决定交换机信任 PCP、DSCP 还是其他分类结果；重新标记（remarking）还可能改变下一条链路看到的值。参考：[NVIDIA Cumulus Linux：QoS 分类与映射](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-513/Layer-1-and-Switch-Ports/Quality-of-Service/)。

### 6.3 一个具体的映射示例

本组笔记的示例网络为 RoCE 数据使用一个无损类别，为拥塞通知单独使用一个高优先级类别：

| 流量 | DSCP | Priority | Queue | 处理方式 |
|---|---|---|---|---|
| RoCE 数据 | 26 | 3 | 3 | ECN 标记 + PFC（无损） |
| CNP（拥塞通知） | 48 | 6 | 严格优先级队列 | 先于数据发送 |
| 其他流量 | 其他值 | 默认类别 | 默认队列 | 普通、有损 |

NVIDIA 网卡在 DSCP Trust 模式下的默认映射是 *Priority = DSCP ÷ 8*（整除），因此 26 → 3，48 → 6；交换机也必须配置成同样的映射。这些配置分别位于主机和交换机的哪里，见 [[roce-configuration-and-troubleshooting_zh#4. 必须一致的配置|IV.K.06 RoCE 配置、部署验证与排障 §4]]。

### 6.4 全路径一致性与隔离的边界

分类必须在发送 RNIC、每一跳交换机和接收端上含义一致：数据要进入预期的队列，ECN 要作用于这类流量，PFC 优先级要与保护它的缓冲资源相匹配。任何一处不一致，都会悄无声息地打断 DSCP → Priority → Queue → ECN / PFC 这条链。

PFC 可以只暂停一个优先级，其他优先级继续发送，因此比暂停整个端口的链路级 PAUSE 更精细：

```text
Priority 3 → PAUSE
Priority 0 → continue
Priority 5 → continue
```

但 QoS 不能消除所有共享：各类别仍共享物理链路、内部 Switching Fabric 和 Shared Buffer；PFC 暂停时，这条链路上同一优先级的所有流都会停下。

CNP 也需要合理的分类，避免排在大量数据后面。为它单独设置一个严格优先级类别（如上表）很常见，但编号、带宽和调度方式应结合设备和整体 QoS 方案验证。

## 7. Buffer 与 Queue

### 7.1 Buffer 与 Queue 不是同一个东西

- **Buffer：** 实际保存 Packet 的内存，即 Packet Memory。
- **Queue：** 决定哪些 Packet 等待同一类服务、按什么顺序出队的逻辑结构。
- **Queue Occupancy：** 队列当前占用的缓冲资源，可能按字节、包、cell 或其他硬件单位统计。

可以把 Buffer 看成仓库空间，把 Queue 看成出库等待的队伍。多个逻辑队列可以共享同一块物理内存；一份数据也可能同时计入入口和出口资源，而不必真的保存两份。

### 7.2 Buffer 能做什么、不能做什么

Buffer 能吸收 **短时突发**，但不能解决长期的 `输入速率 > 输出速率`：它只会推迟缓冲被填满的时刻，而且更深的队列会增加延迟。

用一个简化的流体模型可以把这一点量化（速率单位 bit/s，缓冲单位 Byte，忽略报文开销和调度离散性）。在队列非空且未满时：

```text
dQ/dt ≈ (R_in − R_out) / 8

排队延迟（Queueing Delay） ≈ 8 × Q / R_out
填满时间（Time to Fill）   ≈ 8 × B_free / (R_in − R_out)，条件是 R_in > R_out
```

`Q` 是排队字节数，`R_in` 是该队列的总输入速率，`R_out` 是它实际得到的服务速率，`B_free` 是剩余缓冲。队列降到零后不会继续减少；满了以后，则由准入限制、丢包或其他保护机制接管。

| 场景 | 输入 | 输出 | 净增长速率 | 持续 10 μs 增加的缓冲 |
|---|---:|---:|---:|---:|
| 4 × 100G → 100G | 400G | 100G | 300 Gbit/s = 37.5 GB/s | 375 kB |
| 8 × 400G → 400G | 3.2T | 400G | 2.8 Tbit/s = 350 GB/s | 3.5 MB |

（使用十进制 kB / MB / GB。）在 400G 出口排空 1 MB 约需 20 μs，在 100G 出口约需 80 μs；如果队列只分到端口的一部分带宽（§9.4），时间会更长。因此微秒级的反应时间，就可能对应数 MB 的积压。**Buffer 越大并不自动越好：** 它能吸收更强的突发，但也允许更深的队列和更长的尾延迟。

### 7.3 为什么需要 Shared Buffer

假设交换机有 32 个端口，每个端口 8 个队列：

```text
32 × 8 = 256 Queues
```

如果每个队列固定独占 2 MB，就需要 `256 × 2 MB = 512 MB`，而其中大部分空间在大多数时间里都是空闲的。**Shared Buffer** 让当前拥塞的队列借用空闲空间，提高总体利用率：

```text
           Shared Packet Memory
         ┌──────────────────────┐
         │   多个队列的数据     │
         └──────────────────────┘
             ↑      ↑      ↑
            Q0     Q1     Q3
```

### 7.4 共享的风险与约束机制

共享也意味着竞争：如果一个严重拥塞的队列占用了 100 MB 共享池中的 90 MB，其他所有队列合计只剩 10 MB。（示意数值，不代表某款交换机的规格。）因此交换机会组合多种约束，避免某个队列占满全部缓冲：

| 机制 | 目的 |
|---|---|
| Minimum Reservation | 保留最低资源，避免被其他流量完全挤占 |
| Maximum Limit | 限制单个端口、PG 或队列的最大占用 |
| Dynamic Threshold | 根据共享池的剩余空间动态决定每个队列的可用额度 |
| Shared Pool | 为不同流量和资源域组织共享空间 |
| Headroom | 为 PFC 暂停发出后仍会到达的数据预留空间 |
| ECN Threshold | 在队列过深之前产生反馈 |
| PFC XOFF / XON | 在受保护资源耗尽前暂停，排空后恢复 |

### 7.5 缓冲布局中的 Headroom

无损的 RoCE 优先级还需要 **Headroom**：交换机发出 PFC 暂停后，为仍在链路上飞行的数据保留的缓冲。

```text
Total Buffer
┌───────────────────────────────┐
│ Shared Buffer：普通队列数据   │
├───────────────────────────────┤
│ RoCE Headroom                 │
└───────────────────────────────┘
```

Headroom 可以是专用空间，也可以是受保护的共享资源；关键是需要时确实可用，不能被普通业务耗尽。如何估算其大小，见 [[roce-congestion-control_zh#9. PFC：逐跳、按优先级的流控|IV.K.05 RoCE 拥塞控制 §9]]。

## 8. 队头阻塞与 VOQ

### 8.1 Ingress Queue 与队头阻塞

Queue 不一定只存在于 Egress。有些架构在 Ingress 侧、进入内部 Switching Fabric 之前也会排队：

```text
Ingress Port → Ingress Buffer / Queue → Switching Fabric → Egress Queue
```

假设一个 FIFO 入口队列中有：

```text
队首  Packet A → Port 8（拥塞）
      Packet B → Port 7（空闲）
      Packet C → Port 6（空闲）
```

A 无法前进，B、C 又不能越过 A，于是发往空闲端口的流量也被堵住。这就是 **HOL（Head-of-Line Blocking，队头阻塞）**。

### 8.2 VOQ：每个出口一个队列

**VOQ（Virtual Output Queue，虚拟输出队列）** 在入口就按未来的出口端口（必要时再按业务类别）分开排队：

```text
Ingress Port 1
  ├─ VOQ → Port 5
  ├─ VOQ → Port 6（可继续）
  ├─ VOQ → Port 7（可继续）
  └─ VOQ → Port 8（阻塞）
```

Port 8 拥塞时，只有对应的 VOQ 等待，其他 VOQ 仍可由内部调度器服务：

```text
没有 VOQ：A 阻塞 → B 阻塞 → C 阻塞
有 VOQ：  Port 8 的队列阻塞；Port 7、Port 6 的队列继续
```

VOQ 让一个出口的拥塞不会轻易阻塞其他无关出口。它不会增加 Port 8 的物理带宽，也不能消除共享缓冲竞争、入口链路本身的拥塞，或 PFC 对整个优先级的暂停。

## 9. Scheduler

### 9.1 为什么一个 Egress Port 有多个 Queue

同一端口上的不同流量进入不同队列，再共同竞争同一个物理出口：

```text
TCP ─────────→ Queue 0 ┐
Storage ─────→ Queue 1 ┤
RoCE ────────→ Queue 3 ┼─→ Scheduler ─→ Egress Port
Management ──→ Queue 7 ┘
```

这样每个队列可以分别设置优先级、Buffer 限制、调度方式、ECN 策略和 PFC 策略。**Scheduler** 决定下一次发送哪个队列、每个队列得到多少服务，以及是否有队列长期得不到发送机会。

### 9.2 Strict Priority

假设调度顺序为 `Queue 7 > Queue 3 > Queue 1 > Queue 0`。只要 Queue 7 中还有包（且没有其他限制），它就总是优先得到服务。优点是高优先级流量延迟很低；风险是低优先级队列可能长期无法发送，形成 **Starvation（饥饿）**。队列编号本身不会自动决定这种顺序，必须配置相应的调度方式。

### 9.3 Weighted Scheduling

通过权重或带宽份额，可以让多个持续有数据的队列都获得服务：

| Queue | 示例份额 |
|---|---:|
| Queue 0 | 20% |
| Queue 1 | 20% |
| Queue 3（RoCE） | 50% |
| Queue 7 | 10% |

RoCE 获得较多带宽，同时普通 TCP 仍然能够发送。常见方法有 WRR（Weighted Round Robin）、DRR（Deficit Round Robin）和 WFQ（Weighted Fair Queuing）；数据中心交换机通常用 **ETS（Enhanced Transmission Selection，IEEE 802.1Qaz）** 来表达这类配置，并常与少数类别的严格优先级结合。它们的轮转、计费和公平性细节不同，效果并不完全相同。在典型的可借用空闲带宽（work-conserving）的调度器中，这些份额描述的是竞争时的分配，并非硬性上限：其他队列空闲时，RoCE 可以使用更多带宽。整形（shaping）和限速（policing）会改变这一点。

### 9.4 Scheduler 决定了拥塞控制看到的容量

如果 400 Gbit/s 端口在竞争时只给 RoCE 队列 50% 的份额，这个队列的排空速率大约只有 200 Gbit/s。此时若有 300 Gbit/s 的 RoCE 流量到达，即使端口标称 400G，RoCE 队列仍会增长。

```text
QoS 分类 → Buffer / Queue 资源 → Scheduler 给出的有效服务速率
                                          ↓
                                  ECN / PFC 的触发条件
                                          ↓
                                  DCQCN 调整发送速率
```

只调 DCQCN 而不检查队列的服务份额，可能无法解决吞吐问题。RoCE 的性能由 QoS、Queue、Buffer、Scheduler、ECN、PFC 和 DCQCN 共同决定。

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

上图是帮助理解的模型。实际设备可能有入口缓冲、出口缓冲、共享内存、VOQ 或多级调度；ECN 的判断位置和 PFC 的计数口径也因芯片而异。PFC 通常依据 **入口** Priority Group / Buffer 的占用触发，而不是 ECN 所观察的出口队列。参考：[NVIDIA Cumulus Linux：Buffer 与队列管理](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-42/Layer-1-and-Switch-Ports/Buffer-and-Queue-Management/)。

## 11. 常见误解

| 容易产生的理解 | 更准确的关系 |
|---|---|
| “DSCP、PCP、TC、Queue 编号天然一样” | 它们是不同的字段和资源，只通过配置的映射关联 |
| “Buffer 越大越能解决拥塞” | 它只吸收短暂突发；长期过载需要减少输入或扩容，深队列还会增加延迟 |
| “所有 Queue 都在 Egress” | 积压可能位于或计入入口、出口或共享内存，取决于芯片 |
| “400G 端口就能给 RoCE 400G” | 竞争时 RoCE 只能得到 Scheduler 分配的份额 |
| “VOQ 能增加带宽” | 它只是让一个拥塞的出口不连带阻塞其他出口 |

## 12. 总结

| 名词 | 含义 | 核心作用 |
|---|---|---|
| ASIC | 交换芯片 | 线速处理 Packet |
| Ingress / Egress | 包进入 / 离开交换机的位置 | 接收 / 发送数据 |
| Switching Fabric | 交换机内部高速通路 | Ingress → Egress |
| Buffer | Packet Memory | 暂存数据 |
| Queue | 逻辑排队结构 | 组织等待发送的 Packet |
| Shared Buffer | 多个 Queue 共享的内存 | 提高 Buffer 利用率 |
| Scheduler | 队列调度器 | 决定谁先发送 |
| Strict Priority | 严格优先级调度 | 高优先级优先 |
| VOQ | 虚拟输出队列 | 减轻 HOL 阻塞 |
| HOL Blocking | 队头阻塞 | 队首被卡住的包阻塞后续的包 |

> **交换机在 Ingress 对每个包进行解析、查表和 QoS 分类，通过内部 Switching Fabric 把它送到对应的 Egress Queue，并用 Shared Buffer 和 Scheduler 决定它何时离开。多个输入同时竞争有限的出口带宽时，就会形成排队。VOQ 用于减轻队头阻塞；ECN、DCQCN 和 PFC 则是建立在这些 Queue 与 Buffer 之上的拥塞控制机制。**
