---
title: "IV.K.04 RoCE 协议：版本、封装与报文格式"
unlisted: true
permalink: infra/rdma_and_roce/roce_protocol_and_packet_format_zh
---

[[roce-protocol-and-packet-format_en|IV.K.04 English]] · [[networking/data-center/rdma/index|IV.K.00 以太网上的 RDMA]] · [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE 总览]]

本篇解释 RDMA 如何在 Ethernet 上运行：RoCE 为什么出现、复用了什么、新增了什么，RoCEv1 和 RoCEv2 与 InfiniBand、iWARP 有何区别，以及 RoCEv2 报文逐字段包含什么。RDMA 操作本身见 [[rdma-programming-model_zh|IV.K.03 RDMA 编程模型]]；交换机如何处理这些报文见 [[ethernet-switch-internals_zh|IV.J.01 Ethernet 交换机内部]]。

## 1. 为什么会出现 RoCE

InfiniBand 从一开始就是为 HPC 和 RDMA 设计的：低延迟、高吞吐、Kernel Bypass、低 CPU 开销。

```text
Application → MPI / NCCL → RDMA Verbs → InfiniBand Transport → InfiniBand 网络与交换机 → 远端主机
```

问题在于 InfiniBand 是一套独立的网络体系。采用它需要部署 IB HCA、IB Switch、IB Fabric 和 IB 网络管理。

与此同时，数据中心已经拥有 Ethernet 网卡与交换机、IP 路由、VLAN、QoS、ECMP、Leaf-Spine、监控和成熟的运维体系。于是产生了一个自然的问题：**能不能保留 RDMA 的高性能通信模型，但让它运行在 Ethernet 上？** RoCE 的答案是保留 RDMA 上层，替换底层网络：

```text
InfiniBand：RDMA → IB Transport → IB 网络层 → IB Link
RoCE：      RDMA → IB Transport 语义 → RoCE 适配 →（UDP/IP →）Ethernet
```

一句话区别：**InfiniBand 是“为 RDMA 设计网络”；RoCE 是“让 RDMA 适应已有的 Ethernet 网络”。** 两者共享 RDMA 编程模型，但链路、寻址、路由、流控和运维并不相同。

## 2. 复用与适配

### 2.1 从 RDMA / InfiniBand 复用

RoCE 没有重新设计 RDMA 编程模型。它继续使用 Verbs、QP、MR、CQ、Work Request、RDMA READ / WRITE、SEND / RECEIVE、Atomic，以及 IBTA（InfiniBand Trade Association）定义的传输协议。NVIDIA 的 RoCE 协议栈把这一“IBTA Transport Protocol”直接放在 UDP/IP（RoCEv2）或 Ethernet（RoCEv1）之上。

### 2.2 从 Ethernet / IP 复用

RoCE 没有重新发明 Ethernet 帧、Ethernet 交换机、IP 路由、VLAN、DSCP、PCP、QoS、ECN、PFC、Buffer、Queue、Scheduler、ECMP 或 Leaf-Spine。这些都是已有的数据中心机制；RoCE 做的是 **利用它们承载和保护 RDMA 流量**。

### 2.3 RoCE 真正新增的适配

1. **把 RDMA Transport 放到 Ethernet 上**——这是 RoCEv1 就已实现的基本目标。
2. **UDP/IP 封装（RoCEv2）**——由此获得三层路由能力。
3. **UDP 目的端口 4791**——标识 RoCEv2。
4. **用 UDP 源端口提供流熵**——让已有 ECMP 能把 RoCE 流分散到不同路径。
5. **把 IP ECN 接入 RDMA 拥塞反馈**——交换机 ECN 标记 → 接收端 → CNP → 发送端。
6. **在端点执行速率控制**——例如由 RNIC 执行的 DCQCN。

```mermaid
flowchart TB
    subgraph RDMA["已有 RDMA / InfiniBand 技术"]
        A[RDMA Verbs]
        B[QP / CQ / MR]
        C[RDMA READ / WRITE]
        D[IB Transport 语义]
    end
    subgraph ROCE["RoCE 适配层"]
        E[Ethernet 封装]
        F[UDP/IP 封装]
        G[UDP 4791]
        H[ECMP 流熵]
        I[ECN 到 CNP]
        J[端点速率控制]
    end
    subgraph ETH["已有 Ethernet / IP 技术"]
        K[Ethernet]
        L[IP 路由]
        M[QoS]
        N[Queue / Buffer]
        O[ECN]
        P[PFC]
        Q[ECMP]
        R[Leaf-Spine]
    end
    RDMA --> ROCE
    ROCE --> ETH
```

### 2.4 每一部分来自哪里

| 层次 | 使用的技术 | 来源 | 在 RoCE 中的作用 |
|---|---|---|---|
| 应用 | NCCL、MPI 等 | HPC / AI | 发起通信 |
| API | RDMA Verbs | RDMA / IB | 提交 RDMA 操作 |
| RDMA 状态 | QP / CQ / MR | RDMA / IB | 管理连接、内存和完成状态 |
| 传输 | IB Transport 语义 | InfiniBand | 可靠性、顺序、RDMA 操作 |
| 适配 | RoCE | RoCE | 把 RDMA Transport 搬到 Ethernet 上 |
| 封装 | UDP / IP | Internet 协议栈 | 实现三层路由 |
| 标识 | UDP 4791 | RoCEv2 | 标识 RoCEv2 |
| 多路径 | UDP 源端口熵 + ECMP | RoCEv2 + IP | 利用多条网络路径 |
| QoS | DSCP / PCP | IP / Ethernet | 把 RoCE 流量放入专门的优先级 |
| Queue 与 Buffer | 交换芯片 | Ethernet 交换机 | 暂存和调度 RoCE 报文 |
| 拥塞信号 | ECN | IP | 提前标记拥塞 |
| RDMA 反馈 | CNP | RoCE 拥塞管理 | 把拥塞消息送回发送端 |
| 速率控制 | DCQCN 等 | RoCE 生态 | RNIC 主动减速 |
| 紧急流控 | PFC | Ethernet（DCB） | 严重拥塞时暂停某个优先级 |
| 拓扑 | Leaf-Spine | 数据中心设计 | 构建大规模网络 |
| 路由 | ECMP | IP | 用多条路径分担流量 |
| 目的端 | RNIC + DMA | RDMA | 直接访问远端内存 |

这种设计之所以成功，是因为它没有要求数据中心重新建设一种网络：已有的 Ethernet/IP 基础设施继续负责转发、路由、多路径、QoS 和拥塞信号；RNIC 负责 RDMA 语义、内存访问、传输状态、可靠性和拥塞反应。

## 3. InfiniBand、RoCEv1、RoCEv2 与 iWARP

| 技术 | 协议路径 | 网络范围与基础设施 | 可靠性与流控的位置 |
|---|---|---|---|
| InfiniBand | RDMA → IB Transport → IB 网络 / 链路 | 专用 IB HCA、交换机、Fabric 与管理体系 | 传输服务提供可靠性；链路采用基于 credit 的流控 |
| RoCEv1 | RDMA → IB Transport → Ethernet（EtherType `0x8915`） | 原生 RoCEv1 局限于同一个二层域 | RDMA Transport 语义；Ethernet 侧可部署 PFC |
| RoCEv2 | RDMA → IB Transport → UDP/IP → Ethernet | 可经 IPv4/IPv6 路由，适合三层 Leaf-Spine | RC 可靠性由 RNIC 提供；拥塞控制可采用 ECN / CNP / DCQCN |
| iWARP | RDMAP → DDP → MPA → TCP → IP → Ethernet | 另一条在 IP 与 Ethernet 上实现 RDMA 的路线 | 由 TCP 提供可靠性与拥塞控制，并结合 RDMA 卸载 |

iWARP 说明“RDMA over Ethernet”并不只有 RoCE 一种实现。参考：[NVIDIA：RoCEv2](https://networking-docs.nvidia.com/winofdocumentation/55052000/rocev2)、[IETF RFC 5040：RDMA 协议（RDMAP）](https://www.rfc-editor.org/info/rfc5040/)。

## 4. RoCEv1：在二层上运行 RDMA

RoCEv1 把 IB Transport 直接放进 Ethernet 帧，用 EtherType `0x8915` 标识：

```text
RDMA → IB Transport → RoCEv1 → Ethernet
```

这样，同一台 Ethernet 交换机下的两台服务器就可以进行 RDMA。但 RoCEv1 局限在同一个二层广播域，而现代数据中心通常是三层路由的 Fabric：

```text
Server → Leaf → Spine → Leaf → Server
```

如果 RDMA 只能停留在一个二层域内，就无法随 Fabric 扩展。这正是 RoCEv2 出现的原因。

## 5. RoCEv2：逐字段看数据包

### 5.1 报文中的各层

RoCEv2 保留 RDMA Transport，并把它封装进 UDP 和 IP：

```text
┌──────────────────────────────────────────────────┐
│ Ethernet Header：目的 / 源 MAC                   │
│ 可选 VLAN Tag：VLAN ID、PCP                      │
├──────────────────────────────────────────────────┤
│ IPv4 / IPv6：源 / 目的 IP、DSCP、ECN             │
├──────────────────────────────────────────────────┤
│ UDP：源端口 = 流熵；目的端口 = 4791              │
├──────────────────────────────────────────────────┤
│ IB BTH：操作码、目标 QP、PSN 等                  │
│ 按需携带扩展头，例如 RETH：地址、rkey、长度      │
├──────────────────────────────────────────────────┤
│ Payload：本报文承载的数据                        │
├──────────────────────────────────────────────────┤
│ ICRC（端到端）· FCS（逐链路）                    │
└──────────────────────────────────────────────────┘
```

由于普通 IP 路由器就能转发它，RoCEv2 把“二层 RDMA”升级为 **可路由的三层 RDMA**，能够经过 IP 路由器和 Leaf-Spine Fabric。Red Hat 和 NVIDIA 的文档都把 RoCEv2 描述为基于 IPv4 或 IPv6 的 UDP 封装，目的端口为 4791。

### 5.2 谁使用哪个字段

| 字段 | 携带的信息 | 谁使用它 |
|---|---|---|
| Ethernet | 下一跳的目的 / 源 MAC（通过 ARP 学到） | 每个交换机端口：二层转发 |
| VLAN Tag | VLAN ID 与 PCP（802.1Q），端口带 Tag 时才有 | 交换机：VLAN 归属，必要时用于二层优先级 |
| IPv4 / IPv6 | 源 / 目的 IP（即 RoCEv2 的 GID）；ToS / Traffic Class 字节中的 DSCP 26 与 ECN 位 | 交换机：路由、按 DSCP 分类，RoCE 队列很深时设置 CE |
| UDP | 源端口 = 流熵；目的端口 4791 = RoCEv2 | 交换机：ECMP 哈希。接收网卡：识别“这是 RoCE” |
| IB BTH（Base Transport Header） | 操作码（例如 RDMA WRITE）、目标 QP、PSN（包序号） | 接收 RNIC：属于哪个 QP？顺序对吗？ |
| RETH（RDMA Extended Transport Header） | 远端虚拟地址、`rkey`、DMA 长度 | 接收 RNIC：是否允许？DMA 写到哪里？ |
| Payload | 每个报文最多为 RDMA 路径 MTU，例如 4096 B | DMA 写入接收端内存 |
| ICRC（Invariant CRC） | 对传输途中不变的字段做的校验 | 接收 RNIC：端到端完整性 |
| FCS（Frame Check Sequence） | Ethernet 校验 | 每一跳：逐链路完整性 |

这是一张逻辑图，省略了填充和部分头部字段。大的 WRITE 会被分成多个报文：只有第一个（或唯一一个）报文携带 RETH，其余报文只带 BTH 和 Payload；其他操作携带各自的扩展头。ICRC 会跳过交换机可以合法修改的字段，例如 TTL 和 ECN 位，所以交换机标记 CE 不会破坏端到端校验。

### 5.3 ToS 字节：DSCP 与 ECN 放在一起

IPv4 的 ToS 字节（IPv6 中为 Traffic Class）**高 6 位是 DSCP，低 2 位是 ECN**：

```text
ToS = DSCP × 4 + ECN

DSCP 26，ECN 00（不支持 ECN）       → ToS 104（0x68）
DSCP 26，ECN 10（ECT(0)，由网卡设置）→ ToS 106（0x6A）
DSCP 26，ECN 11（CE，由交换机设置）  → ToS 107（0x6B）
```

配置工具常要求填写“RoCE ToS”；104 即表示 DSCP 26。启用 ECN 后由网卡设置 ECT 位，发生拥塞的交换机再把它改写为 CE。DSCP 如何映射到交换机队列，见 [[ethernet-switch-internals_zh#6. QoS：分类、优先级与队列|IV.J.01 Ethernet 交换机内部 §6]]；CE 标记会触发什么，见 [[roce-congestion-control_zh|IV.K.05 RoCE 拥塞控制]]。

### 5.4 为什么用 UDP，而不用 TCP

RoCEv2 并不是“RDMA over TCP”。RDMA Transport 已经有自己的可靠性和顺序语义，因此 RoCE 不需要 TCP 的字节流、确认或拥塞窗口。UDP 是轻量、无连接的封装层：IP 提供路由，UDP 端口用于识别协议并帮助分担路径。可以把 UDP 理解为 **把 RoCE 带进 IP 世界的运输外壳，而不是 RoCE 的可靠性层**。

### 5.5 可靠性在哪里

```text
Application → RDMA Transport（可靠性、顺序）→ UDP → IP
```

**UDP 不可靠，不代表 UDP 上承载的所有协议都不可靠。** 对 RC 而言，序号、确认、重传和错误处理由端点上的 RDMA Transport 实现；NVIDIA 将 RoCEv2 描述为在 UDP 上运行 IB Transport 协议，而 IB Transport 自带端到端可靠交付。UC、UD 的保证更弱，因此不能把 RC 的可靠性推广到所有 RDMA 流量。

可靠也不意味着“丢包没有代价”。重试、超时和恢复会增加延迟；重试用尽后，操作或连接会失败。某款 RNIC 对丢包和乱序的恢复能力取决于其实现。这就是 RoCE 部署要在丢包之前控制拥塞的原因，见 [[roce-congestion-control_zh|IV.K.05 RoCE 拥塞控制]]。

## 6. UDP 源端口：为 ECMP 提供熵

Leaf-Spine 网络用 ECMP（Equal-Cost Multi-Path，等成本多路径）分担流量，通常对五元组做哈希：

```text
源 IP + 目的 IP + 源端口 + 目的端口 + IP 协议
```

所有 RoCEv2 报文的目的端口都是 4791，因此由 **源端口** 携带不透明的流标识（opaque flow identifier）。即使许多 RDMA 流都在同一对主机之间，网络也有机会把它们映射到不同路径，而无需解析 QP 或内存操作：

```text
IP + UDP 头 → ECMP Hash → 选择 Spine
```

同一条有序流应保持相同的哈希输入，以免包乱序。源端口如何产生、QP 与流如何对应由设备实现决定：不能假设源端口就是 QP 编号，也不能认为一个 QP 会自动占满所有 ECMP 路径。参考：[NVIDIA：RoCEv2 流标识](https://networking-docs.nvidia.com/winofdocumentation/55052000/rocev2)。ECMP 在 Fabric 中的表现——哈希冲突、热点、大象流——见 [[data-center-fabric_zh|IV.J.02 数据中心 Fabric]]。

这体现了 RoCE 的重要设计思想：**尽量让已有的 Ethernet/IP 交换机不需要理解 RDMA 本身。**

## 7. 交换机看到什么、不需要看到什么

转发 RoCEv2 的交换机读取 Ethernet、IP、UDP 头以及 DSCP 和 ECN。它通常不需要理解 RDMA WRITE 还是 READ、QP、远端地址、`rkey` 或 MR——这些信息位于只有 RNIC 才解析的 BTH / RETH 中：

```text
                     RDMA 知识
发送端 RNIC ─────────────────────────── 接收端 RNIC
     │                                       │
     └──────────── Ethernet 网络 ────────────┘
               交换机只需要理解
             Ethernet / IP / UDP / QoS
```

部分设备提供更深入的协议识别或遥测功能，但这不是基本转发的前提。正是这种分工，让 RoCE 能够使用标准的数据中心网络。

## 8. 寻址与 MTU

### 8.1 GID：RoCE 的地址

RDMA 用 GID（Global Identifier，128 bit）标识端口。在 RoCE 端口上，RDMA 设备维护一张 **GID 表**，表项由其 Ethernet 接口（netdev）的 IP 地址派生：IPv4 地址以 IPv4 映射形式出现，例如 `::ffff:10.0.0.1`，每个表项还有类型，RoCE v1 或 RoCE v2。RoCEv2 的 GID 实际上就是接口的 IP 地址。

- 直接创建 QP 的应用必须选择一个类型为 RoCE v2、地址为目标 IP（及 VLAN）的 **GID index**；perftest 用 `-x` 指定它。
- RDMA_CM 会根据 IP 地址自动选择 GID。
- 接口上没有 IP 地址，或 VLAN 不对，就没有可用的 RoCEv2 GID。

### 8.2 两个不同的 MTU

| MTU | 可能的取值 | 示例 |
|---|---|---|
| 接口（netdev）的 Ethernet MTU | 链路支持的任意大小 | 9000 B（巨型帧） |
| RDMA 路径 MTU | 256、512、1024、2048 或 4096 B | 4096 B |
| 交换机端口 MTU | 不超过交换机的最大值 | ≥ 9216 B |

RDMA 路径 MTU 是每个报文中 RDMA Payload 的最大长度，它连同所有头部必须能放进 Ethernet MTU：接口 MTU 为 9000 时，有效 RDMA MTU 为 4096；为 1500 时则是 1024。路径上的每个交换机端口都必须能接受由此产生的帧。只要某处 MTU 过小，小包能通过，大包被丢弃——ping 仍然正常，RDMA 却会卡住。两个 MTU 是不同的数值，不能互相替代。

## 9. 常见误解

| 容易产生的理解 | 更准确的关系 |
|---|---|
| “RoCE 就是 RDMA” | RDMA 是通信能力与编程模型，RoCE 是在网络上承载它的一种方式 |
| “RoCEv2 是普通的 UDP Socket 通信” | 它使用 UDP 封装，但数据路径和传输语义由 RNIC 执行 |
| “UDP 不可靠，所以 RoCE 不可靠” | RC 的可靠性来自 RDMA Transport；保证取决于服务类型 |
| “交换机必须理解远端内存地址” | 转发依赖 Ethernet / IP / UDP / QoS；内存权限检查由 RNIC 执行 |
| “Ethernet MTU 与 RDMA MTU 是同一个数” | RDMA 路径 MTU（最大 4096）连同头部必须能放进 Ethernet MTU |

## 10. 总结

> **RoCE 并没有重新设计一个网络。它保留 RDMA/InfiniBand 的 Verbs、QP、内存注册、READ/WRITE 操作和传输语义，把它们放进 Ethernet 帧——RoCEv2 中还封装进 UDP/IP，使用目的端口 4791，并用源端口为 ECMP 提供熵——从而运行在已有的 Ethernet/IP Fabric 上。交换机只需要理解 Ethernet、IP 和 UDP；所有 RDMA 特有的工作都由 RNIC 完成。**
