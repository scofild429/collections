---
title: "IV.K.01 RDMA 与 RoCE 总览：从远程内存访问到 Ethernet Fabric"
unlisted: true
permalink: infra/rdma_and_roce/rdma_roce_overview_zh
---

[[rdma-roce-overview_en|IV.K.01 English]] · [[networking/data-center/rdma/index|IV.K.00 以太网上的 RDMA]]

本页是[[networking/data-center/index|IV.J–K.– 数据中心网络]]中 RDMA 笔记的入口：先说明各篇笔记分别回答什么问题，再给出整体架构（哪一部分在哪一层、负责什么），最后跟随一次 RDMA WRITE，从发送端内存一直走到接收端内存，把所有内容串起来。每篇主题笔记都可以单独阅读，需要其他主题时会给出链接。

## 1. 范围与示例约定

- 笔记以 **RoCEv2**（RDMA over Converged Ethernet 第 2 版）、**RC（Reliable Connected）** QP 和硬件 **RNIC**（支持 RDMA 的网卡）为主线。InfiniBand、其他 QP 类型和其他设备有许多相通之处，但细节可能不同。
- 文中的队列编号、速率、百分比和缓冲大小用于解释机制，不是配置模板；真实阈值取决于交换芯片、网卡和实际测量。
- Linux 示例使用 rdma-core 工具（`ibv_*`、`rdma`、`rping`、perftest）以及使用 `mlx5` 驱动的 NVIDIA ConnectX 网卡。

所有笔记使用同一组示例值：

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

CNP 使用 DSCP 48 / Priority 6、上述 MTU 以及 GID index 的用法是常见的 NVIDIA RoCE 默认值，请在自己的主机和交换机上确认。

## 2. 笔记地图与阅读顺序

| 顺序 | 笔记 | 回答的问题 |
|---|---|---|
| 1 | 本页 | RDMA 网络由哪些部分组成？每一层负责什么？一次 RDMA WRITE 从头到尾发生了什么？ |
| 2 | [[rdma-programming-model_zh\|IV.K.03 RDMA 编程模型]] | 应用怎样读写远端内存？QP、MR、key、CQ 是什么？操作什么时候才算真正“完成”？ |
| 3 | [[roce-protocol-and-packet-format_zh\|IV.K.04 RoCE 协议与报文格式]] | InfiniBand、RoCEv1、RoCEv2 和 iWARP 有什么区别？RoCEv2 报文里有什么？为什么用 UDP？可靠性在哪里？ |
| 4 | [[ethernet-switch-internals_zh\|IV.J.01 Ethernet 交换机内部]] | 数据包进入交换机后发生什么？QoS、Buffer、Queue 和 Scheduler 如何工作？什么是 HOL 阻塞和 VOQ？ |
| 5 | [[data-center-fabric_zh\|IV.J.02 数据中心 Fabric]] | 为什么用 Leaf-Spine？ECMP 如何分担流量？超额订阅、热点和 Incast 对 AI/HPC 意味着什么？ |
| 6 | [[roce-congestion-control_zh\|IV.K.05 RoCE 拥塞控制]] | ECN、CNP 和 DCQCN 如何让发送端减速？PFC 做什么，又有什么代价？Lossless 还是 Lossy？ |
| 7 | [[roce-configuration-and-troubleshooting_zh\|IV.K.06 RoCE 配置、部署验证与排障]] | 哪些配置必须在主机和交换机上保持一致？新环境按什么顺序测试？哪个计数器说明什么？ |

第 2–3 篇讲端点，第 4–5 篇讲网络，第 6 篇讲拥塞时端点与网络如何配合，第 7 篇讲如何落地。第一次阅读建议按顺序进行。

## 3. 整体架构

### 3.1 先区分三个问题

| 层面 | 要解决的问题 | 主要机制 |
|---|---|---|
| RDMA 端点 | 应用如何读写远端内存？谁有权限？操作何时完成？ | Verbs、QP、MR、CQ、RNIC、DMA |
| 网络数据路径 | 数据包如何到达对端？在哪里等待？如何分享带宽？ | Ethernet/IP、查表、QoS、Buffer、Queue、Scheduler、Leaf-Spine、ECMP |
| 拥塞反馈与保护 | 网络来不及发送时，如何减少输入并避免缓冲溢出？ | ECN、CNP、DCQCN、PFC、Headroom |

这三个层面相互依赖，但职责不同：增大 Buffer 不会提高链路容量；PFC 不会完成任何内存访问；UDP 也不负责 RC 的可靠交付。

### 3.2 RoCE：复用 + 适配

InfiniBand（IB）早已提供低延迟、硬件卸载的 RDMA，但它是一套独立的网络，需要专门的网卡、交换机和管理体系。与此同时，数据中心已经有成熟的 Ethernet 与 IP：交换机、路由、QoS、ECMP 和运维体系。RoCE 把两者连接起来：**保留 RDMA 编程模型与 IB Transport 语义，让它们运行在 Ethernet 上**；RoCEv2 再加入 UDP/IP，使流量可以在三层 Fabric 中路由。应用继续使用原有软件，例如 `PyTorch → NCCL → RDMA` 或 `MPI → Verbs`。

> **RoCE = RDMA 通信语义 + Ethernet/IP 网络基础设施 + 两者之间很薄的适配层。** InfiniBand 是“为 RDMA 设计网络”；RoCE 是“让 RDMA 适应已有的 Ethernet 网络”。

具体复用了什么、新增了什么，见 [[roce-protocol-and-packet-format_zh|IV.K.04 RoCE 协议与报文格式]]。

### 3.3 完整分层

| 层次 | 代表对象或机制 | 主要职责 |
|---|---|---|
| 应用 | MPI、NCCL、UCX、分布式存储、数据库 | 组织通信和计算 |
| API | `ibv_reg_mr()`、`ibv_create_qp()`、`ibv_post_send()`、`ibv_post_recv()`、`ibv_poll_cq()` | 管理资源、提交操作、获取完成状态 |
| RDMA 对象 | PD、MR、QP、CQ、WQE | 维护权限、队列和连接状态 |
| RDMA Transport | 以 RC 为例：序号、确认、重试、顺序和操作语义 | 在两个端点之间执行 RDMA 操作 |
| RoCEv2 封装 | UDP，目的端口 4791 | 让 RDMA Transport 经过 IP 网络；为流哈希提供熵 |
| IP | IPv4/IPv6、DSCP、ECN、路由 | 路由、业务分类标记和拥塞标记 |
| Ethernet | MAC、可选 VLAN/PCP、可选 PFC | 链路传输与逐跳流控 |
| Fabric | Leaf-Spine、ECMP、交换芯片、Queue、Buffer、Scheduler | 承载、转发流量并分配网络资源 |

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

| RNIC（端点）负责 | 网络（交换机）负责 |
|---|---|
| RDMA 语义：QP、MR、key、READ / WRITE / SEND / Atomic | Ethernet 转发与 IP 路由 |
| 本地 DMA 与远端内存访问 | 分类、Buffer、Queue、调度 |
| 传输状态、可靠性、顺序、完成通知 | ECN 标记与 PFC 逐跳流控 |
| 拥塞反应：生成 CNP、调整速率 | 在 Leaf-Spine 上通过 ECMP 使用多路径 |

交换机正常转发 RoCEv2 时，不需要知道远端地址是否合法、`rkey` 是否正确，也不需要知道这个包属于 READ 还是 WRITE。**让网络继续做网络擅长的事，让 RNIC 完成 RDMA 特有的工作。**

### 3.5 一页纸上的完整路径

A3 海报用具体配置画出了同一套系统：Computer A 通过一台交换机把数据直接写入 Computer B 的内存；RoCE 数据走 DSCP 26 → Priority 3 → Queue 3，CNP 走 DSCP 48 → Priority 6。海报为英文。

![IV.K.02 RoCEv2 RDMA 网络全景（A3 海报，英文）](rdma_network_a3.svg)

打印版：[IV.K.07 rdma_network_a3.pdf](rdma_network_a3.pdf)。海报中的 **S1–S8** 标记必须在每台相关设备上保持一致的配置，数字 **1–13** 是部署验证步骤；两者都在 [[roce-configuration-and-troubleshooting_zh|IV.K.06 RoCE 配置、部署验证与排障]] 中解释。

## 4. 一次 RDMA WRITE 的完整过程

Server A 使用 RC QP，把本地 4096 B 数据写入 Server B 已注册并共享的缓冲区。下列 15 步沿着数据前进；ECN 标记和 PFC 是按条件触发的分支，交换芯片内部的若干动作可能并行执行。

| 步骤 | 执行者 | 发生了什么 | 详见 |
|---|---|---|---|
| 1. 准备内存 | A、B 的应用与驱动 | B 注册允许远程写的 MR；A 注册本地源缓冲 | [[rdma-programming-model_zh#3. 内存注册与访问权限\|IV.K.03 编程模型 §3]] |
| 2. 建立连接 | 两端应用；RDMA_CM 或自定义控制通道 | 创建 PD、CQ、QP，把 RC QP 推进到可发送状态；交换 B 的缓冲地址、长度和 `rkey` | [[rdma-programming-model_zh#6. QP 与连接建立\|IV.K.03 编程模型 §6]] |
| 3. 提交 WRITE | A 的应用 | 调用 `ibv_post_send()`，带上本地 SGE、操作码 `IBV_WR_RDMA_WRITE`、远端地址、长度和 `rkey` | [[rdma-programming-model_zh#4. 操作类型\|IV.K.03 编程模型 §4]] |
| 4. 进入 Send Queue | Verbs provider、A 的 RNIC | 请求变成 Send Queue 中的 WQE；门铃（doorbell）通知 RNIC 有新工作 | [[rdma-programming-model_zh#2. 核心对象\|IV.K.03 编程模型 §2]] |
| 5. 读取本地数据 | A 的 RNIC | 通过 DMA 从 A 的内存读取 Payload，CPU 不搬运数据 | [[rdma-programming-model_zh#1. RDMA 为什么能降低 CPU 开销\|IV.K.03 编程模型 §1]] |
| 6. 构造传输报文 | A 的 RNIC | 生成 IB 传输头（BTH 含 QP 与包序号，RETH 含地址、`rkey` 与长度），按路径 MTU 分段 | [[roce-protocol-and-packet-format_zh#5. RoCEv2：逐字段看数据包\|IV.K.04 协议 §5]] |
| 7. RoCEv2 封装 | A 的 RNIC | 加上 UDP（目的端口 4791）、IP（DSCP 26 + ECT）和 Ethernet 头 | [[roce-protocol-and-packet-format_zh#5. RoCEv2：逐字段看数据包\|IV.K.04 协议 §5]] |
| 8. 进入交换机 | 交换机 Ingress | 解析 Ethernet / IP / UDP 头，查找下一跳 | [[ethernet-switch-internals_zh#3. 解析与两类决策\|IV.J.01 交换机 §3]] |
| 9. 分类与排队 | 交换机 | 信任 DSCP 26 → Priority 3 → Queue 3；缓冲准入；Scheduler 为该队列服务 | [[ethernet-switch-internals_zh#6. QoS：分类、优先级与队列\|IV.J.01 交换机 §6–§9]] |
| 10. 选择路径 | 交换机转发逻辑 | ECMP 对包含 UDP 源端口的五元组做哈希，选择上行链路 / Spine | [[data-center-fabric_zh#3. ECMP：利用并行路径\|IV.J.02 Fabric §3]] |
| 11. 拥塞分支 | 拥塞点（CP） | Queue 3 足够深时，交换机把 ECN 位设为 CE，并照常转发 | [[roce-congestion-control_zh#4. ECN：在丢包之前标记\|IV.K.05 拥塞控制 §4]] |
| 12. 缓冲保护分支 | 发生拥塞的交换机 | 启用 PFC 且达到 XOFF 时，暂停上游链路的 Priority 3；Headroom 接住已经在途的数据 | [[roce-congestion-control_zh#9. PFC：逐跳、按优先级的流控\|IV.K.05 拥塞控制 §9]] |
| 13. 接收 | B 的 RNIC | 剥离 Ethernet / IP / UDP，找到目标 QP，检查包序号 | [[roce-protocol-and-packet-format_zh#5. RoCEv2：逐字段看数据包\|IV.K.04 协议 §5]] |
| 14. 检查并写入 | B 的 RNIC | 检查 MR、`rkey`、权限和地址范围，然后把 Payload DMA 写入 B 的内存；RC 发送确认 | [[rdma-programming-model_zh#3. 内存注册与访问权限\|IV.K.03 编程模型 §3]] |
| 15. 完成 | A 的 RNIC 与应用；B 的应用协议 | A 如果请求了完成通知，就会得到完成记录；普通 WRITE 不会给 B 的应用产生完成记录，需要应用协议通知 B | [[rdma-programming-model_zh#7. 完成语义：操作何时算完成\|IV.K.03 编程模型 §7]] |

第 3 步的工作请求可以这样理解：

```text
Opcode         = RDMA_WRITE
Local Address  = 0xAAAA     （位于 A 已注册的源缓冲内）
Local lkey     = A 的 MR 的 key
Length         = 4096 Bytes
Remote Address = 0xBBBB     （位于 B 已注册的缓冲内）
Remote rkey    = B 共享给 A 的 key
```

地址只是示意；真实访问必须落在有效的注册范围内。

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

三条路径协同工作，但互不替代。数据可以正常到达、正常完成，同时触发 CNP；CNP 不代表这次 WRITE 失败。PFC 暂停也既不是 RDMA 确认，也不是完成通知。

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

图中确认与 CNP 的先后顺序只是示意；二者承担不同功能，实际时序取决于设备。

## 5. 记忆方式

### 5.1 高速公路类比

| 网络概念 | 类比 | 类比的边界 |
|---|---|---|
| Buffer | 临时停车空间 | 空间有限，不能永久容纳超额车流 |
| Queue | 等待通行的车队 | 队伍越长，等待时间越长 |
| QoS | 对车辆分类、分配车道 | 车道仍可能共享同一个出口 |
| Scheduler | 决定各车道的放行顺序与份额 | 一直优先放行某条车道，会让其他车道“饿死” |
| ECN | 前方拥堵预警 | 只是信号，本身不减少车流 |
| CNP | 把预警传回入口匝道 | 传回消息同样需要时间 |
| DCQCN | 入口处的司机主动减速 | 需要在利用率与拥堵之间取得平衡 |
| PFC | 对上一路段的某一类车辆亮红灯 | 暂停的是整类车辆，而不是某个目的地 |
| Headroom | 红灯亮起时已经驶过停车线的车的停车位 | 必须提前预留 |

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

> **RoCE 保留了 RDMA 的 Verbs、QP、Memory Registration、READ/WRITE 操作和 IB Transport 语义，并把它们运行在 Ethernet 上——RoCEv2 进一步通过 UDP/IP 实现可路由。网络继续使用已有的 QoS、Queue、Buffer、ECN、PFC、ECMP 和 Leaf-Spine，而 RNIC 把网络的拥塞信号转换成 CNP 和端点调速。最终得到低 CPU 开销、低延迟、高吞吐，并能在大型三层 Ethernet 数据中心中扩展的 RDMA。**

## 6. 术语表

| 缩写 | 全称 | 含义 | 详见 |
|---|---|---|---|
| RDMA | Remote Direct Memory Access | 远程直接内存访问：网卡在已注册内存之间搬运数据，CPU 不逐字节复制 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| RoCE | RDMA over Converged Ethernet | 在 Ethernet 上承载 RDMA；RoCEv2 经过 UDP/IP | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| IB / IBTA | InfiniBand / InfiniBand Trade Association | 为 RDMA 设计的网络 / 制定其规范的组织 | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| iWARP | Internet Wide Area RDMA Protocol | 基于 TCP/IP 的 RDMA | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| HCA / RNIC | Host Channel Adapter / RDMA-capable NIC | 执行 RDMA 的网卡（IB / Ethernet 中的叫法） | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| Verbs | — | RDMA 资源与操作 API（libibverbs） | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| DMA | Direct Memory Access | 设备自行读写主机内存 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| PD / MR | Protection Domain / Memory Region | 资源保护域 / 带访问权限的注册内存 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| lkey / rkey | Local key / Remote key | 本地 / 远程使用 MR 时的访问标识 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| QP / SQ / RQ | Queue Pair / Send Queue / Receive Queue | 通信端点及其两个工作队列 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| WR / WQE / SGE | Work Request / Work Queue Element / Scatter-Gather Element | 操作请求、其设备形式、一段本地缓冲 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| CQ / CQE / WC | Completion Queue / Completion Queue Entry / Work Completion | 完成队列 / 一条完成记录 / Verbs 中看到的完成信息 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| RC / UC / UD | Reliable Connected / Unreliable Connected / Unreliable Datagram | QP 的传输服务类型 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| RDMA_CM | RDMA Communication Manager | 按 IP 地址建立 RDMA 连接的库（librdmacm） | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| ODP | On-Demand Paging | 按需分页的内存注册，不必预先固定所有页 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| RNR | Receiver Not Ready | SEND 到达时对端没有预先提交接收请求 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| GPUDirect RDMA | — | RNIC 直接读写 GPU 内存 | [[rdma-programming-model_zh\|IV.K.03 编程模型]] |
| GID | Global Identifier | RDMA 端口地址；RoCEv2 中由接口 IP 派生 | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| BTH / RETH | Base Transport Header / RDMA Extended Transport Header | RoCE 报文中的 IB 传输头 | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| PSN | Packet Sequence Number | 为 QP 的报文排序并发现缺失 | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| ICRC / FCS | Invariant CRC / Frame Check Sequence | 端到端 / 逐链路校验 | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| ToS | Type of Service | IPv4 中同时承载 DSCP 与 ECN 的字节 | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| MTU | Maximum Transmission Unit | 链路（或 RDMA 路径）能承载的最大报文 | [[roce-protocol-and-packet-format_zh\|IV.K.04 协议]] |
| ASIC | Application-Specific Integrated Circuit | 交换机中转发数据包的专用芯片 | [[ethernet-switch-internals_zh\|IV.J.01 交换机]] |
| QoS | Quality of Service | 对流量分类，并为每类分配资源 | [[ethernet-switch-internals_zh\|IV.J.01 交换机]] |
| PCP / DSCP | Priority Code Point / Differentiated Services Code Point | 3 bit 的 VLAN 优先级 / 6 bit 的 IP 业务分类 | [[ethernet-switch-internals_zh\|IV.J.01 交换机]] |
| PG / TC | Priority Group / Traffic Class | 入口缓冲资源组 / 出口队列类别 | [[ethernet-switch-internals_zh\|IV.J.01 交换机]] |
| HOL | Head-of-Line Blocking | 队头阻塞：队首的包被卡住，后面的包也走不了 | [[ethernet-switch-internals_zh\|IV.J.01 交换机]] |
| VOQ | Virtual Output Queue | 虚拟输出队列：入口按出口分队列，减轻 HOL | [[ethernet-switch-internals_zh\|IV.J.01 交换机]] |
| WRR / DRR / WFQ | Weighted Round Robin / Deficit Round Robin / Weighted Fair Queuing | 加权调度算法 | [[ethernet-switch-internals_zh\|IV.J.01 交换机]] |
| ETS | Enhanced Transmission Selection | IEEE 802.1Qaz，流量类别之间的带宽分配 | [[ethernet-switch-internals_zh\|IV.J.01 交换机]] |
| ECMP | Equal-Cost Multi-Path | 等成本多路径，把流分散到等价路径上 | [[data-center-fabric_zh\|IV.J.02 Fabric]] |
| Leaf / Spine | — | 连接服务器的交换机 / 连接各 Leaf 的交换机 | [[data-center-fabric_zh\|IV.J.02 Fabric]] |
| Incast | — | 多个发送端同时汇聚到一个接收端 | [[data-center-fabric_zh\|IV.J.02 Fabric]] |
| BDP | Bandwidth-Delay Product | 带宽时延积：填满一条路径所需的在途数据量 | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |
| ECN / ECT / CE | Explicit Congestion Notification / ECN-Capable Transport / Congestion Experienced | IP 拥塞通知及其编码 | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |
| CNP | Congestion Notification Packet | RoCE 中接收端发给发送端的拥塞反馈 | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |
| DCQCN | Data Center Quantized Congestion Notification | 一种面向 RoCE、基于速率的拥塞控制 | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |
| CP / NP / RP | Congestion Point / Notification Point / Reaction Point | DCQCN 中交换机、接收端、发送端的角色 | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |
| Kmin / Kmax | — | ECN 标记阈值：开始标记 / 全部标记 | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |
| PFC | Priority-based Flow Control | 按优先级、逐跳的暂停机制（IEEE 802.1Qbb） | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |
| XOFF / XON | — | PFC 的暂停 / 恢复阈值 | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |
| DCB | Data Center Bridging | 包含 PFC 与 ETS 的 IEEE Ethernet 扩展 | [[roce-congestion-control_zh\|IV.K.05 拥塞控制]] |

---

本组笔记于 2026-12-03 由四篇旧笔记和一张海报重新整理而成：`RoCE.md`、`Switch.md`、`PFC+DCQCN.md`、`RoCE_RDMA.md`（它已把前三篇合并为一篇长文），以及 A3 海报 `rdma_network_a3.svg` / `rdma_network_a3.pdf`。内容按主题拆分，并提供中英文两个版本。
