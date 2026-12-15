---
title: "IV-L-04 RoCE 协议与报文格式"
unlisted: true
permalink: infra/rdma_and_roce/roce_protocol_and_packet_format_zh
---

[[roce-protocol-and-packet-format_en|IV-L-04 English]] · [[networking/rdma/index|IV-L 以太网上的 RDMA]] · [[rdma-roce-overview_zh|IV-L-01 RDMA 与 RoCE 总览]]

这一篇讲 RDMA（让一块网卡直接把数据写进另一台电脑的内存）怎样在普通以太网上运行。它讲 RoCE 为什么出现、借用了什么、新加了什么，RoCEv1 和 RoCEv2 跟 InfiniBand、iWARP 比起来怎样，以及一个 RoCEv2 包里面逐字段装着什么。RDMA 操作本身见 [[rdma-programming-model_zh|IV-L-03 RDMA 编程模型]]；交换机怎样处理这些包，见 [[ethernet-switch-internals_zh|IV-K-01 Ethernet 交换机内部]]。

## 1. 为什么会出现 RoCE

InfiniBand 从一开始就是为超级计算（HPC）和 RDMA 设计的：延迟短、速度高、绕过操作系统核心（kernel bypass），CPU 负担也小。

```text
Application → MPI / NCCL → RDMA Verbs → InfiniBand Transport → InfiniBand 网络与交换机 → 远端主机
```

但 InfiniBand 是另一种独立的网络。用它就意味着要装 InfiniBand 网卡（host channel adapter，HCA）、InfiniBand 交换机、一整张 InfiniBand 网络和 InfiniBand 管理工具。

而数据中心早就有以太网网卡和交换机、IP 路由、VLAN、QoS、ECMP、Leaf-Spine 布局、监控，以及一套成熟的运维办法。所以很自然会问：**能不能保留 RDMA 这种快速的通信方式，但让它跑在以太网上？**RoCE 的回答是保留 RDMA 的上层，把底下的网络换掉：

```text
InfiniBand：RDMA → IB Transport → IB 网络层 → IB Link
RoCE：      RDMA → IB Transport 语义 → RoCE 适配 →（UDP/IP →）Ethernet
```

一句话：**InfiniBand 是为 RDMA 建一张网；RoCE 是把 RDMA 装进你已经有的以太网。**就像自己修一条专用铁路，和把一列快车放到现有的铁轨上。两者用同一种方式编写 RDMA 程序，但链路、地址、路由、流控和日常运维都不一样。

## 2. 复用与适配

### 2.1 从 RDMA / InfiniBand 复用

RoCE 没有重新设计 RDMA 的编程方式。它保留了 verbs、queue pair、memory region、completion queue、work request、RDMA READ / WRITE、SEND / RECEIVE、原子操作，以及 IBTA（InfiniBand Trade Association）写的投递规则（传输协议）。NVIDIA 的 RoCE 软件把这套“IBTA Transport Protocol”直接放在 UDP/IP（RoCEv2）或以太网（RoCEv1）上面。

### 2.2 从 Ethernet / IP 复用

RoCE 没有重新发明以太网帧、以太网交换机、IP 路由、VLAN、DSCP、PCP、QoS、ECN、PFC、缓冲区、队列、调度器、ECMP 或 Leaf-Spine。这些数据中心都已经有了；RoCE **用它们来承载和保护 RDMA 流量**。

### 2.3 RoCE 真正新增的适配

1. **以太网上的 RDMA 投递**：最基本的目标，RoCEv1 就已经做到。
2. **包进 UDP/IP（RoCEv2）**，让它能被路由（三层）。
3. **UDP 目的端口 4791**，标明一个包是 RoCEv2。
4. **把 UDP 源端口当作多样性（熵）的来源**，让现有的 ECMP 能把 RoCE 流分散到各条路上。
5. **把 IP 的 ECN 拥塞标记和 RDMA 的“慢下来”消息连起来**：交换机 ECN 标记 → 接收端 → CNP → 发送端。
6. **在发送端控制速度**，比如 DCQCN，由 RDMA 网卡（RNIC）来做。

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

| 层 | 技术 | 来自哪里 | 在 RoCE 里的作用 |
|---|---|---|---|
| 应用 | NCCL、MPI…… | HPC / AI | 发起通信 |
| 编程接口（API） | RDMA verbs | RDMA / IB | 交出 RDMA 操作 |
| RDMA 状态 | QP / CQ / MR | RDMA / IB | 连接、内存和“完成”通知 |
| 投递规则 | InfiniBand 传输规则 | InfiniBand | 可靠性、顺序、RDMA 操作 |
| 适配 | RoCE | RoCE | 把 RDMA 投递搬到以太网上 |
| 包装 | UDP / IP | 互联网协议 | 路由（三层） |
| 标签 | UDP 端口 4791 | RoCEv2 | 标明一个包是 RoCEv2 |
| 多条路 | UDP 源端口的多样性 + ECMP | RoCEv2 + IP | 用上好几条网络路径 |
| QoS | DSCP / PCP | IP / 以太网 | 把 RoCE 流量放进它专用的优先级 |
| 队列和缓冲区 | 交换芯片 | 以太网交换机 | 暂存 RoCE 包，决定它们什么时候走 |
| 拥塞警告 | ECN | IP | 提早标出拥塞 |
| RDMA 反馈 | CNP | RoCE 拥塞管理 | 把警告带回发送端 |
| 速度控制 | DCQCN 等 | RoCE 生态 | 让 RNIC 放慢发送 |
| 紧急刹车 | PFC | 以太网（DCB） | 拥塞严重时暂停一个优先级 |
| 布局 | Leaf-Spine | 数据中心设计 | 搭一张大网 |
| 路由 | ECMP | IP | 把流量分散到各条路上 |
| 目的端 | RNIC + DMA | RDMA | 直接读写另一台机器的内存 |

这个设计行得通，是因为它没要求数据中心再建一种新网络。以太网/IP 网络照样负责转发、路由、多条路径、QoS 和拥塞警告，而 RNIC 负责 RDMA 操作的含义、内存访问、连接状态、可靠性和应对拥塞。

## 3. InfiniBand、RoCEv1、RoCEv2 与 iWARP

| 技术 | 协议路径 | 网络范围和设备 | 可靠性和流控在哪里 |
|---|---|---|---|
| InfiniBand | RDMA → IB Transport → IB 网络 / 链路 | 自己一套 InfiniBand 网卡、交换机、网络和管理 | 投递规则提供可靠性；每条链路只在对端有空位时才发（基于 credit 的流控） |
| RoCEv1 | RDMA → IB Transport → Ethernet（EtherType `0x8915`） | 纯 RoCEv1 只能待在一个本地网络（二层）里 | RDMA 的投递规则；以太网这边可以用 PFC |
| RoCEv2 | RDMA → IB Transport → UDP/IP → Ethernet | 可以经过 IPv4/IPv6 路由；适合路由式的 Leaf-Spine 网络 | RC 的可靠性在 RNIC 里；拥塞控制可以用 ECN / CNP / DCQCN |
| iWARP | RDMAP → DDP → MPA → TCP → IP → Ethernet | 在 IP 和以太网上跑 RDMA 的另一条路 | TCP 提供可靠性和拥塞控制，网卡负责 RDMA 相关的工作 |

iWARP 说明“以太网上的 RDMA”不只有 RoCE 一种。参考：[NVIDIA：RoCEv2](https://networking-docs.nvidia.com/winofdocumentation/55052000/rocev2)、[IETF RFC 5040：RDMA 协议（RDMAP）](https://www.rfc-editor.org/info/rfc5040/)。

## 4. RoCEv1：在二层上运行 RDMA

RoCEv1 把 InfiniBand 的投递层直接放进以太网帧，贴上 EtherType `0x8915` 的标签：

```text
RDMA → IB Transport → RoCEv1 → Ethernet
```

这样，接在同一台以太网交换机上的两台服务器就能做 RDMA。但 RoCEv1 出不了一个本地网络（一个二层广播域），而现代数据中心都是路由式（三层）网络：

```text
Server → Leaf → Spine → Leaf → Server
```

如果 RDMA 只能待在一个本地网络里，它就没法随着数据中心一起扩展。这就是 RoCEv2 出现的原因。

## 5. RoCEv2：逐字段看数据包

### 5.1 报文中的各层

RoCEv2 保留 RDMA 的投递层，把它包进 UDP 和 IP，就像把一封信放进邮政系统本来就知道怎么投递的信封里：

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

因为普通 IP 路由器就能转发它，RoCEv2 把“只在一个本地网络里的 RDMA”变成了 **可路由的 RDMA**，能穿过 IP 路由器和 Leaf-Spine 网络。Red Hat 和 NVIDIA 都把 RoCEv2 描述为跑在 IPv4 或 IPv6 上的 UDP，目的端口 4791。

### 5.2 谁使用哪个字段

| 字段 | 装着什么 | 谁用它 |
|---|---|---|
| Ethernet | 下一步的目的 / 源 MAC（通过 ARP 得到） | 每个交换机端口：本地（二层）转发 |
| VLAN Tag | VLAN ID 和 PCP（802.1Q），端口用标签时才有 | 交换机：属于哪个 VLAN，也可以当本地优先级 |
| IPv4 / IPv6 | 源 / 目的 IP（也就是 RoCEv2 的 GID）；ToS / Traffic Class 字节里的 DSCP 26 和 ECN 位 | 交换机：路由、按 DSCP 分类、RoCE 队列太长时打上 CE |
| UDP | 源端口 = 挑路用的多样性；目的端口 4791 = RoCEv2 | 交换机：ECMP 哈希。接收网卡：“这是 RoCE” |
| IB BTH（Base Transport Header） | 操作（比如 RDMA WRITE）、目的 QP、PSN（包序号） | 接收 RNIC：哪个 QP？顺序对吗？ |
| RETH（RDMA Extended Transport Header） | 远端内存地址、`rkey`、DMA 长度 | 接收 RNIC：允许吗？写到哪里？ |
| Payload | 每个包最多一个 RDMA 路径 MTU，比如 4096 B | 直接写进接收端的内存 |
| ICRC（Invariant CRC） | 对一路上不会变的字段做的校验 | 接收 RNIC：整趟路上什么都没变 |
| FCS（Frame Check Sequence） | 以太网校验 | 每一步：这条链路上没出错 |

这是简化过的样子，省掉了填充和部分头部字段。一个大的 WRITE 会被切成好几个包：只有第一个（或唯一一个）包带 RETH，其余的只带 BTH 和数据。其他操作带的是别的额外头部。ICRC 跳过交换机可以改的字段，比如 TTL 和 ECN 位，所以交换机打上 CE 也不会破坏整趟路的校验。

### 5.3 ToS 字节：DSCP 与 ECN 放在一起

在 IPv4 里，ToS 字节（IPv6 里叫 Traffic Class）**高 6 位放 DSCP，低 2 位放 ECN**：

```text
ToS = DSCP × 4 + ECN

DSCP 26，ECN 00（不支持 ECN）       → ToS 104（0x68）
DSCP 26，ECN 10（ECT(0)，由网卡设置）→ ToS 106（0x6A）
DSCP 26，ECN 11（CE，由交换机设置）  → ToS 107（0x6B）
```

设置工具常常要你填“RoCE ToS”；104 就是 DSCP 26。打开 ECN 后，网卡设置 ECT 位（“我能处理拥塞标记”），堵住的交换机再把它改成 CE（“遇到了拥塞”）。DSCP 怎样对应到交换机队列，见 [[ethernet-switch-internals_zh#6. QoS：分类、优先级与队列|IV-K-01 Ethernet 交换机内部 §6]]；CE 标记会触发什么，见 [[roce-congestion-control_zh|IV-L-05 RoCE 拥塞控制]]。

### 5.4 为什么用 UDP，而不用 TCP

RoCEv2 不是“跑在 TCP 上的 RDMA”。RDMA 的投递层已经有自己的可靠性和顺序规则，所以 RoCE 不需要 TCP 的连续字节流、确认或发送限额。UDP 是一层很轻、不用建立连接的包装：IP 负责路由，UDP 端口标明协议，并帮着把流量分到各条路上。可以把 UDP 想成 **把 RoCE 带进 IP 世界的信封，而不是让 RoCE 可靠的那个东西**。

### 5.5 可靠性在哪里

```text
Application → RDMA Transport（可靠性、顺序）→ UDP → IP
```

**UDP 不可靠，不等于用 UDP 运的一切都不可靠。**对 RC 来说，编号、确认、重发和错误处理都由两端的 RDMA 投递层来做；NVIDIA 把 RoCEv2 描述为在 UDP 上运行 InfiniBand 的投递规则，这套规则自带从一端到另一端的可靠投递。就像寄挂号信：信封本身什么都不保证，但跟踪记录能保证。UC 和 UD 承诺得更少，所以 RC 的可靠性并不适用于所有 RDMA 流量。

可靠也不意味着“丢包没有代价”。重试、超时和恢复都会增加延迟，重试用完后，操作或连接就会失败。一块 RNIC 应付丢包或乱序的能力有多强，取决于它的实现。所以 RoCE 的部署要在丢包之前就把拥塞控制住，见 [[roce-congestion-control_zh|IV-L-05 RoCE 拥塞控制]]。

## 6. UDP 源端口：为 ECMP 提供熵

Leaf-Spine 网络用 ECMP（Equal-Cost Multi-Path，等价多路径）分散流量，通常是把包头里的五个字段（**五元组**）搅成一个数字，也就是一个 **哈希**（hash），用它来挑路：

```text
源 IP + 目的 IP + 源端口 + 目的端口 + IP 协议
```

所有 RoCEv2 包的目的端口都是 4791，所以由 **源端口** 携带一个本身没有含义的流标签。即使许多条 RDMA 流都在同样两台机器之间，网络也能把它们放到不同的路上，而不用去看 QP 或内存操作：

```text
IP + UDP 头 → ECMP Hash → 选择 Spine
```

同一条流的包必须保持顺序，所以应该保持同样的哈希输入，免得被打乱。源端口怎么选、QP 怎么对应到流，由网卡决定：不要以为源端口就是 QP 号，也不要以为一个 QP 会自动分散到所有 ECMP 路径上。参考：[NVIDIA：RoCEv2 流标识](https://networking-docs.nvidia.com/winofdocumentation/55052000/rocev2)。ECMP 在真实网络里的表现（冲突、热点、大象流）见 [[data-center-fabric_zh|IV-K-02 数据中心 Fabric]]。

这体现了 RoCE 背后的一个关键想法：**现有的以太网/IP 交换机不应该需要懂 RDMA。**

## 7. 交换机看到什么、不需要看到什么

转发 RoCEv2 的交换机读以太网、IP 和 UDP 头，以及 DSCP 和 ECN。它通常不需要懂 RDMA WRITE 和 READ 的区别、queue pair、内存地址、`rkey` 或 memory region；这些都在只有 RNIC 才读的 BTH / RETH 里，有点像邮递员只看信封，从来不看信：

```text
                     RDMA 知识
发送端 RNIC ─────────────────────────── 接收端 RNIC
     │                                       │
     └──────────── Ethernet 网络 ────────────┘
               交换机只需要理解
             Ethernet / IP / UDP / QoS
```

有些设备能看得更深，或者报告更多统计数据，但基本的转发并不依赖这些。正是这种分工，让 RoCE 能用标准的数据中心网络。

## 8. 寻址与 MTU

### 8.1 GID：RoCE 的地址

RDMA 用 GID（Global Identifier，128 bit）来给端口起名。在 RoCE 端口上，RDMA 设备保存一张 **GID 表**，表里的内容来自它所在以太网接口（netdev）的 IP 地址。IPv4 地址会以补全后的形式出现，比如 `::ffff:10.0.0.1`，每一项还有类型，RoCE v1 或 RoCE v2。RoCEv2 的 GID 其实就是接口的 IP 地址。

- 直接建 QP 的程序必须挑一个 **GID index**（表里的一行），它的类型是 RoCE v2，地址是要用的那个 IP（和 VLAN）；perftest 用 `-x` 来指定它。
- RDMA_CM 会自己根据 IP 地址挑 GID。
- 接口上没有 IP 地址，或者 VLAN 不对，就没有可用的 RoCEv2 GID。

### 8.2 两个不同的 MTU

| MTU | 可能的值 | 例子 |
|---|---|---|
| 接口（netdev）的以太网 MTU | 链路支持的任何大小 | 9000 B（巨型帧） |
| RDMA 路径 MTU | 256、512、1024、2048 或 4096 B | 4096 B |
| 交换机端口 MTU | 最大到交换机的上限 | ≥ 9216 B |

**MTU** 是允许的最大包。RDMA 路径 MTU 是每个包里最多能装的 RDMA 数据，它连同所有头部都必须装得进以太网 MTU：接口 MTU 是 9000 时，实际用的 RDMA MTU 是 4096；是 1500 时，就是 1024。路上的每个交换机端口都必须接受这样产生的帧。只要某处 MTU 太小，小包能过，大包被丢，于是 ping 照样通，RDMA 却卡住了。这两个 MTU 是不同的数字，不能拿一个顶替另一个。

## 9. 常见误解

| 常见的误解 | 实际是怎样 |
|---|---|
| “RoCE 就是 RDMA” | RDMA 是这种能力和编写它的方式；RoCE 是在网络上承载它的一种办法 |
| “RoCEv2 就是普通的 UDP socket 流量” | 它包在 UDP 里，但数据处理和投递规则都在 RNIC 里运行 |
| “UDP 不可靠，所以 RoCE 不可靠” | RC 的可靠性来自 RDMA 的投递层；承诺什么取决于连接类型 |
| “交换机必须懂远端内存地址” | 转发靠的是 Ethernet / IP / UDP / QoS；内存权限检查在 RNIC 里做 |
| “以太网 MTU 和 RDMA MTU 是同一个数” | RDMA 路径 MTU（最大 4096）连同头部必须装得进以太网 MTU |

## 10. 总结

> **RoCE 没有设计一张新网络。它保留 RDMA/InfiniBand 的 verbs、queue pair、内存注册、READ/WRITE 操作和投递规则，把它们装进以太网帧（RoCEv2 里还包进 UDP/IP，目的端口 4791，源端口给 ECMP 提供多样性），这样它们就能跑在数据中心已有的以太网/IP 网络上。交换机只需要懂以太网、IP 和 UDP；RDMA 特有的一切都由 RNIC 处理。**
