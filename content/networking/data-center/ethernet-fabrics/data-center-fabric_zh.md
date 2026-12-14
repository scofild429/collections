---
title: "IV.J.02 数据中心 Fabric：Leaf-Spine、ECMP、超额订阅与 Incast"
unlisted: true
permalink: infra/rdma_and_roce/data_center_fabric_zh
---

[[data-center-fabric_en|IV.J.02 English]] · [[networking/data-center/ethernet-fabrics/index|IV.J.00 以太网交换网络]] · [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE 总览]]

本篇从单台交换机扩展到整个网络：AI/HPC 集群如何用 Leaf-Spine Fabric 连接大量服务器，ECMP 如何把流量分散到多条路径上，以及拥塞从哪里来——超额订阅、热点和 Incast。单台交换机如何排队，见 [[ethernet-switch-internals_zh|IV.J.01 Ethernet 交换机内部]]；网络如何对拥塞作出反应，见 [[roce-congestion-control_zh|IV.K.05 RoCE 拥塞控制]]。站点网络的其余部分（地址、VLAN、网关和防火墙）怎样规划，见[[site-network-design_zh|IV.D.01 站点网络设计]]。

## 1. 南北向与东西向流量

| 类型 | 方向 | 典型流量 |
|---|---|---|
| 南北向（North-South） | 数据中心与外部之间 | Internet 用户访问服务 |
| 东西向（East-West） | 数据中心内部服务器之间 | GPU 间通信、梯度同步、参数交换、分布式存储、RDMA 传输 |

```text
南北向：Internet 用户 → 数据中心 → 服务器
东西向：服务器 A ↔ 服务器 B，GPU A ↔ GPU B
```

AI/HPC 集群以东西向流量为主：AllReduce、AllGather、ReduceScatter 等集合通信（例如 NCCL 中的实现）会在 GPU 之间搬运大量数据。因此内部带宽、路径是否被均匀使用以及尾延迟，都会直接影响计算效率。

## 2. Leaf-Spine 拓扑

- **Leaf** 交换机直接连接服务器或 GPU 节点。
- **Spine** 交换机连接各台 Leaf。
- 在典型的两层 Clos 设计中，每台 Leaf 都连接到每台 Spine，从而形成大量等价路径。

```mermaid
flowchart TB
    S1["Spine 1"] --- L1["Leaf A"]
    S1 --- L2["Leaf B"]
    S1 --- L3["Leaf C"]
    S2["Spine 2"] --- L1
    S2 --- L2
    S2 --- L3
    L1 --- A["Server / GPU A"]
    L2 --- B["Server / GPU B"]
    L3 --- C["Server / GPU C"]
```

不同 Leaf 下的服务器之间按 `Server A → Leaf A → Spine → Leaf B → Server B` 通信。任意这样一对服务器之间的跳数都相同，因此基础路径延迟可预期（排队仍会叠加额外延迟）。同一 Leaf 下的服务器之间通信根本不需要经过 Spine。多台 Spine 提供了并行路径。

Leaf-Spine 不是 RoCE 技术，它回答的是“如何构建可扩展的数据中心网络”。由于 RoCEv2 是可路由的 IP 流量，它可以直接利用这种结构；**运行在三层 Leaf-Spine Fabric 上的 RoCEv2** 是大型 Ethernet AI 集群的常见基础。

## 3. ECMP：利用并行路径

**ECMP（Equal-Cost Multi-Path，等价多路径）** 把流量分散到多个等价的下一跳。如果 Leaf A 经过四台 Spine 都能到达 Leaf B，流量就不必全部挤在一台 Spine 上：

```text
Flow A → Spine 1
Flow B → Spine 2
Flow C → Spine 3
Flow D → Spine 4
```

常见做法是对 Header 字段——源 IP、目的 IP、源端口、目的端口、协议号——做 Hash，再用结果选择路径。同一条流的所有包 Hash 结果相同，所以一条流通常固定走一条路径，包不会乱序；大量流合在一起才会用到多条路径。RoCEv2 通过把流的熵放进 UDP 源端口来配合这一机制，见 [[roce-protocol-and-packet-format_zh#6. UDP 源端口：为 ECMP 提供熵|IV.K.04 RoCE 协议 §6]]。

**ECMP 是路径选择机制，不是拥塞反馈控制器。** 它不保证每一时刻都分布均匀，也不会通知发送端降速。

## 4. 哈希冲突、热点、大象流与老鼠流

不同的流可能被 Hash 到同一条路径——比如流 A、B、C 都经过 Spine 1，只有 D 经过 Spine 2：

```text
Spine 1 █████████████   拥塞
Spine 2 ███
Spine 3 ██
Spine 4 ███
```

这就是 **ECMP Hash 冲突**，它会形成 **热点（Hotspot）**：一条链路或一个队列过载，而网络的其他部分仍有余量。**总容量很大，并不意味着每条流所走的路径都有空闲容量。**

| 流类型 | 典型特征 | 示例与影响 |
|---|---|---|
| 老鼠流（Mice Flow） | 数据量小，通常持续时间短 | RPC、控制消息、小规模交互；最关心完成时间 |
| 大象流（Elephant Flow） | 数据量大，通常持续时间长 | 大 Tensor 传输；少数几条大象流冲突就可能长时间占满一条链路 |

交互式 SSH 消息是典型的小流，尽管一个 SSH 会话可能持续数小时——应按实际流量特征来划分流。AI/HPC 流量中有大量大象流，几条大象流被 Hash 到同一条链路时，很快就会形成热点：

```text
Elephant A ─┐
Elephant B ─┼──→ 同一条链路
Elephant C ─┘
```

每条路径上的流数量相同，不等于每条路径上的字节数相同。使用更多的 QP 或流，可以给 Hash 更多分散负载的机会，但这并非没有代价，也不保证一定有效。

## 5. 超额订阅与无阻塞网络

在 Leaf（接入）层，超额订阅比（Oversubscription Ratio）通常定义为：

```text
超额订阅比 = 面向服务器的下行总带宽 : 可用上行总带宽
```

| 示例 | 下行总带宽 | 上行总带宽 | 比例 |
|---|---:|---:|---:|
| 8 × 100G 服务器，2 × 100G 上行 | 800G | 200G | 4:1 |
| 8 × 400G GPU 节点，4 × 400G 上行 | 3.2 Tbit/s | 1.6 Tbit/s | 2:1 |
| 8 × 100G 服务器，8 × 100G 上行 | 800G | 800G | 1:1 |

在 4:1 时，服务器理论上可以产生上行链路承载能力四倍的流量。如果它们同时跨 Leaf 发送，800G 的需求就会遇到 200G 的上行容量：出口队列增长，ECN → CNP → DCQCN 让发送端分摊瓶颈带宽，强烈的突发还可能触发 PFC。2:1 时，如果 GPU 同时跨 Leaf 通信，也会发生同样的情况。

1:1 设计在该层消除了静态的超额订阅，是实现（近似）**无阻塞（Non-blocking）** 网络的重要条件——即拓扑本身不会因为上行链路不足而限制所有服务器之间的通信。真正的无阻塞还取决于其他层级、交换机内部容量、路由、故障情况和流量矩阵。即使是 1:1 的 Fabric，也可能在接收端出现 Incast，或出现 ECMP 热点。

超额订阅描述的是容量关系，并不代表持续拥塞：如果大部分流量留在同一 Leaf 内，或者各节点在不同时间发送，上行需求可能永远不会超过容量。

## 6. Incast

Incast 指多个发送端同时汇聚到同一个接收端：

```text
Node 1 ─┐
Node 2 ─┤
  ...   ├─→ 同一个出口端口 ─→ Node X
Node 8 ─┘
```

如果八个节点各以 400G 发往一个只有单个 400G 端口的接收端，3.2 Tbit/s 的瞬时需求就会遇到 400G 的出口。即使 Fabric 完全没有超额订阅，最后一跳也会积压：队列以 2.8 Tbit/s 的速率增长，大约每 10 μs 增加 3.5 MB（队列模型见 [[ethernet-switch-internals_zh#7. Buffer 与 Queue|IV.J.01 Ethernet 交换机内部 §7]]）。

```text
多条流 → 同一个出口端口 → 出口队列积压
```

Incast 常见于 AI 参数同步、集合通信的某些阶段、分布式存储和大规模 RDMA 汇聚。是否真正形成汇聚，取决于算法及其调度方式：例如 Ring AllReduce 并不是“所有节点同时发给一个节点”。

## 7. 三类拥塞来源

| 来源 | 根本原因 | 主要关注点 |
|---|---|---|
| 超额订阅（Oversubscription） | 某一层的总容量小于潜在需求 | 容量规划、流量局部性、有效带宽 |
| Incast | 多条流同时竞争同一个接收端或最终出口 | 同步突发、接收端容量、反馈速度 |
| ECMP 热点 | 流量在路径之间分布不均 | 熵、流大小、Hash 与路径利用率 |

三者都会让队列增长，但需要不同的解决办法：增加 Spine 无法解决接收端的 Incast，加大 Buffer 也无法弥补长期的容量不足。

## 8. AI/HPC 为什么需要低超额订阅

分布式训练在计算与梯度、参数、Tensor 的交换之间交替进行。如果 GPU 计算很快，跨节点通信却受到 4:1 超额订阅、Incast、热点或长尾延迟的限制，节点就会在同步点等待最慢的参与者：

```text
GPU 利用率 ↓   训练时间 ↑
```

因此大型 AI 集群追求 1:1 或接近 1:1 的高容量 Fabric，同时控制尾延迟。AllReduce、AllGather、ReduceScatter、参数同步和分布式存储会产生不同的流量模式，测试应使用真实的工作负载。

## 9. 从 Fabric 拥塞到队列增长

三类来源最终都落到同一个结果：在某台交换机内，到达的流量超过某个出口能发出的流量。

```text
流量需求 > 某个出口的容量
   → 队列和缓冲占用增长
   → ECN 标记 → CNP → DCQCN 降低发送端速率
   → 如果增长太快：PFC 在上游链路上暂停该优先级
```

这些机制如何工作、如何调优，见 [[roce-congestion-control_zh|IV.K.05 RoCE 拥塞控制]]。

## 10. 常见误解

| 容易产生的理解 | 更准确的理解 |
|---|---|
| “1:1 的 Leaf-Spine 永远不会拥塞” | 接收端 Incast、ECMP 热点、Scheduler 竞争以及故障后的容量下降依然会发生 |
| “ECMP 让每条流都能使用所有路径” | 按流 Hash 会把一条流固定在一条路径上；只有大量流才能分摊负载 |
| “空闲带宽很多，我的流就没问题” | 一条流只能看到自己的路径；全网空闲时也可能存在热点 |
| “增加 Spine 就能解决 Incast” | Incast 受限于接收端的最后一跳 |

## 11. 总结

| 名词 | 含义 | 作用 |
|---|---|---|
| Leaf | 连接服务器的交换机 | 接入层 |
| Spine | 连接 Leaf 的交换机 | Fabric 骨干 |
| ECMP | 等价多路径 | 利用并行路径 |
| Oversubscription | 下行容量大于上行容量 | 产生带宽竞争 |
| Hotspot | 局部拥塞点 | 某条链路或某个队列过载 |
| Incast | 多个发送端 → 一个接收端 | 严重的出口拥塞 |
| Elephant / Mice Flow | 大流 / 小流 | 大象流会造成长时间热点 |

> **Leaf-Spine 为每一对服务器提供多条等价路径，ECMP 通过对 Header 做 Hash 把流分散到这些路径上——RoCEv2 的 UDP 源端口提供了所需的熵。凡是需求遇到更窄的瓶颈，拥塞仍会出现：超额订阅的上行链路、遭遇 Incast 的接收端，或是聚集了过多大象流的路径。因此 AI/HPC Fabric 追求低超额订阅、良好的路径均衡和快速的拥塞控制。**
