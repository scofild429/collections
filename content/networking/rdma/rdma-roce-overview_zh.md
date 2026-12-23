---
title: "IV-L-01 RDMA 与 RoCE 总览"
unlisted: true
permalink: infra/rdma_and_roce/rdma_roce_overview_zh
---

[[rdma-roce-overview_en|IV-L-01 English]] · [[networking/rdma/index|IV-L 以太网上的 RDMA]]

平常一台电脑给另一台发数据时，两边的处理器（CPU）都要做大量复制和记账。**RDMA**（Remote Direct Memory Access，远程直接内存访问）让网卡直接写进另一台电脑的内存，不用麻烦任何一边的 CPU。这让它非常快，所以 AI 和超级计算集群都靠它。**RoCE** 就是跑在普通以太网上的 RDMA。

这一页是 [[networking/index|IV 网络]]里 RDMA 笔记的入口。它指出哪篇笔记回答哪个问题，摆出全貌（哪一部分做什么、在哪一层），然后跟着一次 RDMA WRITE，从发送端的内存一路走到接收端的内存，把所有内容串起来。每篇笔记都可以单独读，需要时会链接到其他笔记。

## 1. 范围与示例约定

- 这些笔记主要讲 **RoCEv2**（RDMA over Converged Ethernet 第 2 版），用 **RC（Reliable Connected）** 连接（queue pair），以及硬件 **RNIC**（能做 RDMA 的网卡）。InfiniBand、其他连接类型和其他设备有许多相通的想法，但细节不同。
- 文中的队列编号、速度、百分比和缓冲区大小是用来解释原理的，不是照抄的设置：真实的上限取决于交换芯片、网卡和实际测量。
- Linux 示例使用 rdma-core 工具（`ibv_*`、`rdma`、`rping`、perftest）以及使用 `mlx5` 驱动的 NVIDIA ConnectX 网卡。

所有笔记都用同一组示例值：

| 项目 | 示例值 |
|---|---|
| 发送端（请求方） | Server A |
| 接收端（响应方） | Server B |
| 链路速率 | 400 Gbit/s；部分示例使用 100 Gbit/s |
| RoCE 数据流量类别 | DSCP 26 → 交换机 Priority 3 → Queue 3；只在 Priority 3 上启用 PFC |
| CNP 流量类别 | DSCP 48 → Priority 6，严格优先级队列 |
| MTU | 主机接口 9000 B，交换机端口 ≥ 9216 B，RDMA 路径 MTU 4096 B |
| 示例操作 | 把 4096 B 从 A 的地址 `0xAAAA` RDMA WRITE 到 B 的地址 `0xBBBB` |
| 示例硬件 | NVIDIA ConnectX 网卡（`mlx5` 驱动）、FS N9550-64D 交换机 |

CNP 用 DSCP 48 / Priority 6、上面的 MTU，以及 GID index 的用法，都是常见的 NVIDIA RoCE 默认值；请在你自己的机器和交换机上核对。

## 2. 笔记地图与阅读顺序

| 顺序 | 笔记 | 回答的问题 |
|---|---|---|
| 1 | 本页 | RDMA 网络由哪些部分组成？每一层负责什么？一次 RDMA WRITE 从头到尾发生了什么？ |
| 2 | [[rdma-programming-model_zh\|IV-L-03 RDMA 编程模型]] | 程序怎样读写另一台电脑的内存？QP、MR、key、CQ 是什么？一个操作什么时候才算真的“完成”？ |
| 3 | [[roce-protocol-and-packet-format_zh\|IV-L-04 RoCE 协议与报文格式]] | InfiniBand、RoCEv1、RoCEv2 和 iWARP 有什么不同？RoCEv2 包里装着什么？为什么用 UDP，可靠性在哪里？ |
| 4 | [[ethernet-switch-internals_zh\|IV-K-01 Ethernet 交换机内部]] | 包在交换机里面经历了什么？QoS、缓冲区、队列和调度器怎样工作？什么是 HOL 阻塞和 VOQ？ |
| 5 | [[data-center-fabric_zh\|IV-K-02 数据中心 Fabric]] | 为什么用 Leaf-Spine？ECMP 怎样分散流量？超额订阅、热点和 Incast 对 AI/HPC 意味着什么？ |
| 6 | [[roce-congestion-control_zh\|IV-L-05 RoCE 拥塞控制]] | ECN、CNP 和 DCQCN 怎样让发送端放慢？PFC 做什么，又有什么代价？无损还是有损？ |
| 7 | [[roce-configuration-and-troubleshooting_zh\|IV-L-06 RoCE 配置、部署验证与排障]] | 哪些设置在主机和交换机上必须一致？新环境按什么顺序测试？哪个计数器说明什么？ |

第 2–3 篇讲两端的电脑，第 4–5 篇讲中间的网络，第 6 篇讲堵车时它们怎样配合，第 7 篇讲怎样付诸实践。第一次读，就按顺序来。

## 3. 整体架构

### 3.1 先区分三个问题

| 方面 | 回答什么问题 | 主要机制 |
|---|---|---|
| 两端的电脑 | 程序怎样读写另一台电脑的内存？谁能访问什么？一个操作什么时候算完？ | Verbs、QP、MR、CQ、RNIC、DMA |
| 中间的网络 | 包怎样到达对面？在哪里等？带宽怎样分享？ | Ethernet/IP、查表、QoS、缓冲区、队列、调度器、Leaf-Spine、ECMP |
| 堵车时的警告和保护 | 网络跟不上时，发送端怎样放慢，内存溢出怎样避免？ | ECN、CNP、DCQCN、PFC、headroom |

这三者互相依赖，但各有分工：更大的缓冲区不会增加链路容量，PFC 不碰内存，UDP 也不提供 RC 的可靠性。

### 3.2 RoCE：复用 + 适配

InfiniBand（IB）早就提供延迟短、由硬件完成工作的 RDMA，但它是另一种独立的网络，有自己的网卡、交换机和管理。而数据中心早已在用以太网和 IP，有久经考验的交换机、路由、QoS、ECMP 和运维办法。RoCE 把两者连起来：它 **保留 RDMA 的编程方式和 InfiniBand 投递数据的规则，让它们跑在以太网上**。RoCEv2 再加上 UDP/IP，让流量能在路由式（三层）网络里被路由。程序照旧用同样的软件（`PyTorch → NCCL → RDMA`，或 `MPI → Verbs`）。

> **RoCE = RDMA 的通信方式 + 以太网/IP 网络 + 两者之间一层很薄的适配。**InfiniBand 是为 RDMA 建一张网；RoCE 是把 RDMA 装进你已经有的以太网。

到底借用了什么、新加了什么，见 [[roce-protocol-and-packet-format_zh|IV-L-04 RoCE 协议与报文格式]]。

### 3.3 完整分层

| 层 | 代表性的对象或机制 | 主要工作 |
|---|---|---|
| 应用 | MPI、NCCL、UCX、共享存储、数据库 | 组织通信和计算 |
| 编程接口（API） | `ibv_reg_mr()`、`ibv_create_qp()`、`ibv_post_send()`、`ibv_post_recv()`、`ibv_poll_cq()` | 完成设置、提交工作、收集“完成”通知 |
| RDMA 对象 | PD、MR、QP、CQ、WQE | 保存权限、队列和连接状态 |
| RDMA 传输 | 以 RC 为例：序号、确认、重发、顺序、每种操作的含义 | 在两端之间执行 RDMA 操作 |
| RoCEv2 包装 | UDP，目的端口 4791 | 让 RDMA 经过 IP 运送；为选路用的哈希提供多样性（熵） |
| IP | IPv4/IPv6、DSCP、ECN、路由 | 路由、标出流量类别、标出拥塞 |
| Ethernet | MAC、可选的 VLAN/PCP、可选的 PFC | 在每条链路上送达，以及逐条链路暂停 |
| Fabric | Leaf-Spine、ECMP、交换芯片、队列、缓冲区、调度器 | 承载并转发流量；分配网络 |

```mermaid
flowchart TB
    A["应用：NCCL / MPI / Storage / DB"] --> B["RDMA Verbs：MR / QP / CQ"]
    B --> C["发送端 RNIC：DMA + RDMA Transport"]
    C --> D["RoCEv2：UDP / IP / Ethernet"]
    D --> E["Ethernet Fabric：转发 + QoS + Queue / Buffer + Scheduler"]
    E --> F["接收端 RNIC：权限检查 + DMA"]
    F --> G["远端注册内存"]
    E -. "ECN CE 随数据包到达" .-> F
    F -. "CNP：端到端反馈" .-> C
    E -. "PFC：暂停相邻上游的指定 Priority" .-> H["相邻上游 RNIC 或交换机"]
```

### 3.4 谁负责什么

| 两端的 RDMA 网卡（RNIC）负责 | 网络（交换机）负责 |
|---|---|
| RDMA 的含义：QP、MR、key、READ / WRITE / SEND / 原子操作 | 以太网转发和 IP 路由 |
| 直接读写内存（DMA），包括本地请求和对端发来的请求 | 流量分类、缓冲区、队列和调度 |
| 连接状态、可靠性、顺序、“完成”通知 | ECN 标记，以及逐条链路的 PFC 暂停 |
| 应对拥塞：发 CNP、放慢 | 在 Leaf-Spine 布局上用好几条路（ECMP） |

转发 RoCEv2 的交换机不需要知道一个内存地址是否有效、`rkey` 对不对，也不需要知道一个包属于 READ 还是 WRITE。**网络继续做网络擅长的事；RNIC 负责 RDMA 特有的工作。**

### 3.5 一页纸上的完整路径

A3 海报用真实的设置画出了同一套系统：Computer A 经过一台交换机把数据写进 Computer B 的内存，RoCE 数据走 DSCP 26 → Priority 3 → Queue 3，CNP 走 DSCP 48 → Priority 6。海报是英文的。

![IV-L-02 RoCEv2 RDMA 网络全景（A3 海报，英文）](rdma_network_a3.svg)

打印版：[IV-L-07 rdma_network_a3.pdf](rdma_network_a3.pdf)。标签 **S1–S8** 标出在每台有这些设置的设备上都必须一致的设置，数字 **1–13** 是让新环境跑起来的检查项；两者都在 [[roce-configuration-and-troubleshooting_zh|IV-L-06 RoCE 配置、部署验证与排障]] 中解释。

## 4. 一次 RDMA WRITE 的完整过程

Server A 用一个可靠连接（一个 RC queue pair），把自己内存里的 4096 字节写进 Server B 注册并分享出来的一块内存。下面 15 步跟着数据走；ECN 标记和 PFC 只在拥塞时才发生，而交换芯片里的几个动作可能同时进行。

| 步骤 | 谁 | 发生了什么 | 在哪里讲 |
|---|---|---|---|
| 1. 准备内存 | A 和 B：程序、驱动 | B 注册一块别人可以写的 memory region（MR）；A 注册它要发出数据的那块内存 | [[rdma-programming-model_zh#3. 内存注册与访问权限\|IV-L-03 编程模型 §3]] |
| 2. 建立连接 | 两边的程序；RDMA_CM 或它们自己的通道 | 创建 PD、CQ 和 QP；让 RC QP 准备好发送；交换 B 的内存地址、长度和 `rkey`（它的访问钥匙） | [[rdma-programming-model_zh#6. QP 与连接建立\|IV-L-03 编程模型 §6]] |
| 3. 交出 WRITE | A 的程序 | 调用 `ibv_post_send()`，带上本地 SGE、操作码 `IBV_WR_RDMA_WRITE`、远端地址、长度和 `rkey` | [[rdma-programming-model_zh#4. 操作类型\|IV-L-03 编程模型 §4]] |
| 4. 进入发送队列 | verbs 库、A 的 RNIC | 请求变成发送队列里的一个 WQE；“门铃”（doorbell）告诉 RNIC 有新工作了 | [[rdma-programming-model_zh#2. 核心对象\|IV-L-03 编程模型 §2]] |
| 5. 读本地数据 | A 的 RNIC | 直接从 A 的内存读数据（DMA）；CPU 不复制它 | [[rdma-programming-model_zh#1. RDMA 为什么能降低 CPU 开销\|IV-L-03 编程模型 §1]] |
| 6. 生成包 | A 的 RNIC | 生成 InfiniBand 头（BTH 带 QP 和包序号，RETH 带地址、`rkey` 和长度），并按路径 MTU 切开消息 | [[roce-protocol-and-packet-format_zh#5. RoCEv2：逐字段看数据包\|IV-L-04 协议 §5]] |
| 7. RoCEv2 包装 | A 的 RNIC | 加上 UDP（目的端口 4791）、IP（DSCP 26 + ECT）和 Ethernet 头 | [[roce-protocol-and-packet-format_zh#5. RoCEv2：逐字段看数据包\|IV-L-04 协议 §5]] |
| 8. 进入交换机 | 交换机入口 | 读 Ethernet / IP / UDP 头，查下一跳 | [[ethernet-switch-internals_zh#3. 解析与两类决策\|IV-K-01 交换机 §3]] |
| 9. 分类和排队 | 交换机 | 信任 DSCP 26 → Priority 3 → Queue 3；检查有没有内存给它；调度器为这个队列服务 | [[ethernet-switch-internals_zh#6. QoS：分类、优先级与队列\|IV-K-01 交换机 §6–§9]] |
| 10. 挑一条路 | 交换机转发 | ECMP 对地址和端口这些细节（包括 UDP 源端口）做哈希，挑一条上行链路 / 一台 Spine | [[data-center-fabric_zh#3. ECMP：利用并行路径\|IV-K-02 Fabric §3]] |
| 11. 如果堵了：警告 | 拥塞点（CP） | 如果 Queue 3 够长，交换机把 ECN 位设成 CE（“遇到了拥塞”），照样把包发出去 | [[roce-congestion-control_zh#4. ECN：在丢包之前标记\|IV-L-05 拥塞控制 §4]] |
| 12. 如果内存不够了：暂停 | 堵住的那台交换机 | 如果开了 PFC 且到了 XOFF，它就暂停来路链路上的 Priority 3；headroom 接住已经在路上的字节 | [[roce-congestion-control_zh#9. PFC：逐跳、按优先级的流控\|IV-L-05 拥塞控制 §9]] |
| 13. 接收 | B 的 RNIC | 去掉 Ethernet / IP / UDP，找到目的 QP，检查包的顺序 | [[roce-protocol-and-packet-format_zh#5. RoCEv2：逐字段看数据包\|IV-L-04 协议 §5]] |
| 14. 检查并写入 | B 的 RNIC | 检查 MR、`rkey`、权限和地址范围，然后把数据直接写进 B 的内存（DMA）；RC 发一个确认 | [[rdma-programming-model_zh#3. 内存注册与访问权限\|IV-L-03 编程模型 §3]] |
| 15. 完成 | A 的 RNIC 和程序；B 的程序逻辑 | 如果 A 要求了通知，它会收到一条“完成”通知；普通 WRITE 不给 B 的程序任何通知，所以两边程序得另外约定办法告诉 B | [[rdma-programming-model_zh#7. 完成语义：操作何时算完成\|IV-L-03 编程模型 §7]] |

第 3 步的请求内容如下：

```text
Opcode         = RDMA_WRITE
Local Address  = 0xAAAA     （位于 A 已注册的源缓冲内）
Local lkey     = A 的 MR 的 key
Length         = 4096 Bytes
Remote Address = 0xBBBB     （位于 B 已注册的缓冲内）
Remote rkey    = B 共享给 A 的 key
```

地址只是例子；真实的访问必须落在一段已注册的内存范围里。

### 4.1 三条路径：数据、反馈与暂停

```text
数据路径：
A Memory → A RNIC → RoCEv2 → Leaf / Spine → B RNIC → B Memory

端到端反馈：
拥塞 Queue → 数据包被标记 CE → B RNIC → CNP → A RNIC → 降低发送速率

逐跳保护：
受保护缓冲逼近上限 → PFC → 相邻上游暂停指定 Priority
                                ↓
                   Headroom 容纳已经在途的数据
```

三条路一起工作，但谁也代替不了谁。一个包可以正常到达、正常完成，同时还触发一个 CNP；CNP 不代表 WRITE 失败了。PFC 暂停既不是 RDMA 确认，也不是“完成”通知。

### 4.2 用时序图串起来

```mermaid
sequenceDiagram
    participant AppA as A 应用
    participant NA as A RNIC（RP）
    participant SW as Fabric（CP）
    participant NB as B RNIC（NP）
    participant MemB as B 注册内存
    AppA->>NA: 提交 WRITE 工作请求（地址、长度、key）
    NA->>NA: DMA 读取 A 的内存，构造并封装报文
    NA->>SW: RoCEv2 DATA
    opt 队列符合 ECN 标记条件
        SW->>SW: ECN 设为 CE
    end
    SW->>NB: DATA（可能带 CE）
    NB->>NB: 检查 QP、序号、rkey、地址范围
    NB->>MemB: DMA 写入
    NB-->>NA: RC 确认（简化）
    opt 看到 CE 且 CNP 规则允许
        NB-->>NA: CNP
        NA->>NA: 降低后续报文的速率
    end
    NA-->>AppA: 若请求了完成通知，则产生完成记录
    Note over NB,MemB: 普通 WRITE 不会给 B 的应用产生完成记录
```

确认和 CNP 的先后顺序只是一个例子；它们的作用不同，时间先后取决于设备。

## 5. 记忆方式

### 5.1 高速公路类比

| 网络概念 | 类比 | 类比在哪里不灵 |
|---|---|---|
| Buffer | 临时停车位 | 有限；不能永远装下多出来的车流 |
| Queue | 等着通过的车 | 队越长，等得越久 |
| QoS | 把车分到不同的车道 | 几条车道可能仍然共用一个出口 |
| Scheduler | 决定下一个放哪条车道、多久放一次 | 总是偏向一条车道，其他车道就一直卡着 |
| ECN | 一块“前方拥堵”的牌子 | 只是警告；它自己不会减少车流 |
| CNP | 把警告传回入口匝道 | 传消息也要时间 |
| DCQCN | 入口处的司机放慢 | 得在把路用足和造成堵车之间找平衡 |
| PFC | 给前一段路上某一类车亮红灯 | 停下的是这一类的全部车辆，不只是开往堵点的那些 |
| Headroom | 给红灯亮起时已经开过停车线的车留的位置 | 必须事先留好 |

### 5.2 整条链路

```text
应用需要远程内存操作
  → Verbs + QP / MR / CQ
  → RNIC 执行 RDMA Transport 与 DMA
  → RoCEv2 用 UDP / IP / Ethernet 承载
  → Leaf-Spine + ECMP 提供路径
  → QoS 将包映射到 Buffer / Queue，Scheduler 分配出口能力
  → 输入超过服务速率时形成积压
      ├─ ECN → CNP → DCQCN → 发送端减速
      └─ 必要时 PFC → 相邻上游暂停，Headroom 接住剩余数据
  → 接收端 RNIC 检查权限并写入目标内存
  → 按操作语义报告完成，应用继续同步和业务处理
```

### 5.3 一句话总结

> **RoCE 保留了 RDMA 的编程接口（verbs）、queue pair、内存注册、READ/WRITE 操作和 InfiniBand 的投递规则，把它们放到以太网上运送，在 RoCEv2 里还经过 UDP/IP 来路由。网络继续用它惯常的 QoS、队列、缓冲区、ECN、PFC、ECMP 和 Leaf-Spine 设计，而 RDMA 网卡把网络的拥塞警告变成 CNP，让发送端放慢。结果就是一种几乎不用 CPU、延迟短、速度高，又能跨越大型路由式以太网数据中心的 RDMA。**

## 6. 术语表

| 缩写 | 全称 | 意思 | 在哪里讲 |
|---|---|---|---|
| RDMA | Remote Direct Memory Access | 远程直接内存访问：网卡在已注册内存之间搬运数据，CPU 不逐字节复制 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| RoCE | RDMA over Converged Ethernet | 在 Ethernet 上承载 RDMA；RoCEv2 经过 UDP/IP | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| IB / IBTA | InfiniBand / InfiniBand Trade Association | 为 RDMA 设计的网络 / 制定其规范的组织 | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| iWARP | Internet Wide Area RDMA Protocol | 基于 TCP/IP 的 RDMA | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| HCA / RNIC | Host Channel Adapter / RDMA-capable NIC | 执行 RDMA 的网卡（IB / Ethernet 中的叫法） | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| Verbs | — | 用来完成设置、执行操作的 RDMA 编程接口（libibverbs） | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| DMA | Direct Memory Access | 设备自己读写电脑的内存 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| PD / MR | Protection Domain / Memory Region | 一组资源 / 带访问权限的已注册内存 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| lkey / rkey | Local key / Remote key | 在本地 / 从对面使用一个 MR 的访问钥匙 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| QP / SQ / RQ | Queue Pair / Send Queue / Receive Queue | 连接的一端，以及它的两个工作队列 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| WR / WQE / SGE | Work Request / Work Queue Element / Scatter-Gather Element | 一个请求、它在网卡里的版本、一段本地内存 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| CQ / CQE / WC | Completion Queue / Completion Queue Entry / Work Completion | 存放“完成”通知的队列 / 一条通知 / 程序读到的通知内容 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| RC / UC / UD | Reliable Connected / Unreliable Connected / Unreliable Datagram | queue pair 连接的几种类型 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| RDMA_CM | RDMA Communication Manager | 按 IP 地址建立 RDMA 连接的库（librdmacm） | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| ODP | On-Demand Paging | 注册内存时不必先把每一页都钉在原地 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| RNR | Receiver Not Ready | 一个 SEND 到了，但没有接收请求在等着 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| GPUDirect RDMA | — | RNIC 直接读写 GPU 内存 | [[rdma-programming-model_zh\|IV-L-03 编程模型]] |
| GID | Global Identifier | RDMA 端口的地址；在 RoCEv2 里来自接口的 IP | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| BTH / RETH | Base Transport Header / RDMA Extended Transport Header | RoCE 包里的 InfiniBand 头 | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| PSN | Packet Sequence Number | 给一个 QP 的包排好顺序，并发现少了哪个 | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| ICRC / FCS | Invariant CRC / Frame Check Sequence | 整趟路的校验 / 每条链路的校验 | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| ToS | Type of Service | IPv4 中同时承载 DSCP 与 ECN 的字节 | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| MTU | Maximum Transmission Unit | 一条链路（或 RDMA 路径）能承载的最大的包 | [[roce-protocol-and-packet-format_zh\|IV-L-04 协议]] |
| ASIC | Application-Specific Integrated Circuit | 交换机里负责转发包的芯片 | [[ethernet-switch-internals_zh\|IV-K-01 交换机]] |
| QoS | Quality of Service | 给流量分类，给每一类它自己的资源 | [[ethernet-switch-internals_zh\|IV-K-01 交换机]] |
| PCP / DSCP | Priority Code Point / Differentiated Services Code Point | 3 bit 的 VLAN 优先级 / 6 bit 的 IP 流量类别 | [[ethernet-switch-internals_zh\|IV-K-01 交换机]] |
| PG / TC | Priority Group / Traffic Class | 入口处的内存分组 / 出口处的队列类别 | [[ethernet-switch-internals_zh\|IV-K-01 交换机]] |
| HOL | Head-of-Line Blocking | 队头阻塞：队首的包被卡住，后面的包也走不了 | [[ethernet-switch-internals_zh\|IV-K-01 交换机]] |
| VOQ | Virtual Output Queue | 虚拟输出队列：在入口就按出口各排一队，避免 HOL 阻塞 | [[ethernet-switch-internals_zh\|IV-K-01 交换机]] |
| WRR / DRR / WFQ | Weighted Round Robin / Deficit Round Robin / Weighted Fair Queuing | 按权重轮流的几种办法 | [[ethernet-switch-internals_zh\|IV-K-01 交换机]] |
| ETS | Enhanced Transmission Selection | IEEE 802.1Qaz，流量类别之间的带宽分配 | [[ethernet-switch-internals_zh\|IV-K-01 交换机]] |
| ECMP | Equal-Cost Multi-Path | 等价多路径：把流分散到同样好的几条路上 | [[data-center-fabric_zh\|IV-K-02 Fabric]] |
| Leaf / Spine | — | 连接服务器的交换机 / 连接各 Leaf 的交换机 | [[data-center-fabric_zh\|IV-K-02 Fabric]] |
| Incast | — | 许多发送端同时发给一个接收端 | [[data-center-fabric_zh\|IV-K-02 Fabric]] |
| BDP | Bandwidth-Delay Product | 带宽时延积：要让一条路保持忙碌，同时得有多少数据在路上 | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |
| ECN / ECT / CE | Explicit Congestion Notification / ECN-Capable Transport / Congestion Experienced | IP 的拥塞标记和它们的取值 | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |
| CNP | Congestion Notification Packet | RoCE 里接收端发给发送端的“慢下来”消息 | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |
| DCQCN | Data Center Quantized Congestion Notification | RoCE 发送端按拥塞调整速度的一种办法 | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |
| CP / NP / RP | Congestion Point / Notification Point / Reaction Point | DCQCN 中交换机、接收端、发送端的角色 | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |
| Kmin / Kmax | — | ECN 标记的界线：开始标记 / 每个包都标记 | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |
| PFC | Priority-based Flow Control | 逐条链路暂停一个优先级（IEEE 802.1Qbb） | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |
| XOFF / XON | — | PFC 的暂停 / 恢复水位线 | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |
| DCB | Data Center Bridging | IEEE 对以太网的一组补充，包括 PFC 和 ETS | [[roce-congestion-control_zh\|IV-L-05 拥塞控制]] |

<!-- 这些笔记在 2026-12-03 由四篇早先的笔记（`RoCE.md`、`Switch.md`、`PFC+DCQCN.md` 和 `RoCE_RDMA.md`，最后一篇已经把前三篇合成了一篇长文）和 A3 海报 `rdma_network_a3.svg` / `rdma_network_a3.pdf` 重新整理而成。内容按主题拆开，有英文和中文两个版本。 -->
