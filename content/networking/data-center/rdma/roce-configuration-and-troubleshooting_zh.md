---
title: "IV.K.06 RoCE 配置、部署验证与排障"
unlisted: true
permalink: infra/rdma_and_roce/roce_configuration_and_troubleshooting_zh
---

[[roce-configuration-and-troubleshooting_en|IV.K.06 English]] · [[networking/data-center/rdma/index|IV.K.00 以太网上的 RDMA]] · [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE 总览]]

本篇把概念落到实践：一个无损 RoCE 类别的参考配置、主机和交换机两侧必须一致的设置、自下而上的部署验证阶梯，以及出问题时应先看哪里。示例使用 NVIDIA ConnectX 网卡（`mlx5` 驱动）和 FS N9550-64D 交换机，与 A3 海报（[IV.K.07 rdma_network_a3.pdf](rdma_network_a3.pdf)）一致，海报中的标签 S1–S8 和检查项 1–13 与下文表格一一对应。命令、计数器名称，以及 CNP DSCP 48 / Priority 6、MTU 9000 / 9216 和 GID Index 等取值，是常见的 NVIDIA RoCE 默认设置；请按自己的驱动版本、网卡和交换机确认。

## 1. 参考设计

| 项目 | 取值 |
|---|---|
| RoCE 数据 | DSCP 26（ToS 104）→ Priority 3 → Queue 3；只在 Priority 3 上启用 ECN 标记和 PFC |
| CNP | DSCP 48 → Priority 6 → 严格优先级队列 |
| 其他流量 | 默认的有损类别 |
| MTU | 主机接口 9000 → RDMA Active MTU 4096；交换机端口 ≥ 9216 |
| 拥塞控制 | ECN + DCQCN 先起作用（软刹车）；PFC 是最后手段（紧急刹车） |
| 设计规则 | 对 Queue 3 / Priority 3：`Kmin < Kmax < XOFF` |

这些选择背后的原因：QoS 映射见 [[ethernet-switch-internals_zh|IV.J.01 Ethernet 交换机内部]]，阈值见 [[roce-congestion-control_zh|IV.K.05 RoCE 拥塞控制]]，MTU 与 GID 见 [[roce-protocol-and-packet-format_zh#8. 寻址与 MTU|IV.K.04 RoCE 协议 §8]]。

## 2. 主机协议栈逐层看

```text
应用 — NCCL / MPI / UCX                         “把这块 Buffer 写进 Server B 的内存”
RDMA API — libibverbs / librdmacm               向 QP 提交 RDMA WRITE：本地 Buffer + B 的地址 + rkey
Linux RDMA core                                 设备 mlx5_0 ↔ 对应的 netdev；GID 表（RoCEv2 GID = netdev 的 IP）
netdev（Ethernet 接口）                         IP 地址 · MTU 9000 · VLAN
NVIDIA mlx5 驱动（mlx5_core + mlx5_ib）         用 mlnx_qos 配置 QoS · DCQCN 参数在 sysfs …/ecn/roce_np、…/ecn/roce_rp
PCIe                                            主机内存与网卡之间的 Doorbell + DMA
ConnectX 网卡                                   一张卡，两种身份：RNIC + Ethernet 网卡
```

在发送端，网卡通过 DMA 读取 Buffer，构造 RoCEv2 包，标记 DSCP 26 + ECT，控制发送节奏（它是 DCQCN 的 Reaction Point），并遵守 Priority 3 上的 PFC。在接收端，同类网卡解析数据包（Ethernet → IP / UDP 4791 → BTH + RETH），检查 QP、包序号和 `rkey`，把 Payload 通过 DMA 写入已注册的 Buffer；作为 DCQCN 的 Notification Point，它在看到 CE 标记时向发送端返回 CNP。任何检查失败，它都会回复 NAK，并且不写入任何数据。对单边 WRITE 而言，B 的 CPU 不需要为每个包执行任何代码。

同一张卡也承载普通的 Linux 网络路径：内核 Socket、ARP 和路由。**`ping` 和 `iperf3` 测试的是这条 TCP/IP 路径，而不是 RDMA。** 它们仍然是验证阶梯中有用的低层台阶（§5），因为 RoCEv2 依赖同样的 IP 地址、路由、VLAN 和 MTU。

## 3. RoCE 数据包在交换机中的流水线

```text
Ethernet 入端口     链路 up · 速率 / FEC · MTU ≥ 9216                           S1、S3
VLAN                端口属于 RoCE VLAN                                          S2
DSCP 分类           Trust DSCP → 从 IP Header 读出 26                           S4
本地 Priority 3     DSCP 26 → Priority 3（无损）；CNP 的 DSCP 48 → Priority 6   S5
Queue 3             包在这里等待；超过 Kmin 时 ECN 标记 CE                      S6
Buffer              Priority 3 的份额逐渐占满；达到 XOFF 时发出 PFC PAUSE       S7
Scheduler           ETS / 严格优先级选出下一个要发送的队列                      S8
Ethernet 出端口     → Computer B
```

PFC PAUSE 只针对 Priority 3 发回 A——其他类别继续发送——直到队列排空到 XON。从 B 发往 A 的 CNP 以 DSCP 48 / Priority 6 穿过交换机，并被优先发送。

## 4. 必须一致的配置

每项设置都分布在不止一台设备上。任何一处不一致，都会悄无声息地打断 DSCP → Priority → Queue → ECN / PFC 这条链，通常不会有任何错误提示。

| 标签 | 设置 | 主机侧（A 与 B） | 交换机侧 | 不一致时 | 检查项 |
|---|---|---|---|---|---|
| S1 | 链路 | 速率 / FEC、线缆 | 端口速率 / FEC / Breakout | 链路 down、CRC 错误、速率低 | 2 |
| S2 | VLAN + IP | netdev 上的 IP 地址和子网；端口带 Tag 时使用 VLAN 子接口 | 端口在同一个 VLAN 中（Access 或 Trunk） | Ping 不通 → 没有 RoCEv2 GID；RDMA_CM 无法到达 B | 3、6 |
| S3 | MTU | netdev MTU 9000 → RDMA Active MTU 4096 | 端口 MTU ≥ 9216 | 小包能通过，大包被丢弃 → RDMA 卡住 | 4、5 |
| S4 | DSCP 标记 + Trust | `mlnx_qos -i IFACE --trust dscp`；RoCE ToS 104（= DSCP 26） | 入口 Trust DSCP | RoCE 落入默认的有损队列 | 9 |
| S5 | DSCP → Priority → Queue | DSCP 26 → Priority 3（默认映射：Priority = DSCP ÷ 8，所以 26 → 3、48 → 6） | DSCP 26 → Priority 3 → Queue 3 | ECN 和 PFC 守着 Queue 3，RoCE 却在别的队列里 | 10 |
| S6 | ECN ⇄ DCQCN | 在 Priority 3 上启用 DCQCN：`roce_np`（接收侧）和 `roce_rp`（发送侧） | Queue 3 上启用 ECN 标记（Kmin / Kmax） | 没有 CE → 没有 CNP → 只能靠 PFC 让队列停下 | 11、12 |
| S7 | PFC（无损） | `mlnx_qos -i IFACE --pfc 0,0,0,1,0,0,0,0` = 只在 Priority 3 上启用 PFC | Priority 3 上启用 PFC，并预留 Buffer Headroom | 一侧忽略 PAUSE → 丢包、重传、吞吐崩溃 | 13 |
| S8 | CNP 类别（典型） | CNP 以 DSCP 48 / Priority 6 发出（`cnp_dscp`） | DSCP 48 → 严格优先级队列 | CNP 排在数据后面 → DCQCN 反应变慢 | 12 |

NVIDIA 驱动栈的主机侧示例（不同驱动版本的路径和工具可能不同）。`IFACE` 是网卡的网络接口（netdev）：

```bash
# S4：按 DSCP 而不是 PCP 分类
mlnx_qos -i IFACE --trust dscp

# S7：只在 Priority 3 上启用 PFC
mlnx_qos -i IFACE --pfc 0,0,0,1,0,0,0,0

# S6：在 Priority 3 上启用 DCQCN——通知点（接收端）和反应点（发送端）
echo 1 > /sys/class/net/IFACE/ecn/roce_np/enable/3
echo 1 > /sys/class/net/IFACE/ecn/roce_rp/enable/3

# S8：发出的 CNP 所用的 DSCP
cat /sys/class/net/IFACE/ecn/roce_np/cnp_dscp
```

关于 S4：通过 RDMA_CM 建立的连接从每个设备的默认值获取 ToS——可以用 NVIDIA 的 `cma_roce_tos` 工具，或内核 rdma_cm configfs 中的 `default_roce_tos` 来设置；直接创建 QP 的应用则在自己的代码中设置 Traffic Class。交换机侧使用其 QoS 或 RoCE 配置（很多网络操作系统提供 Lossless RoCE 配置模板）；无论用哪种方法，结果都必须与上表的交换机侧一致。

## 5. 部署验证阶梯：自下而上测试

每一级台阶修好之后再往上走。检查项 11–13 需要真实的拥塞，例如用 `ib_write_bw` 让两个发送端同时写同一个接收端。命令中的 `B_IP` 是服务器 B 的 IP 地址，`GID_INDEX` 是其 RoCE v2 GID 的索引（检查项 6），`RDMA_DEV` 是 RDMA 设备，例如 `mlx5_0`。

| # | 分组 | 问题 | 命令 | 预期结果 |
|---|---|---|---|---|
| 1 | 链路 | 硬件在吗？ | `lspci \| grep -i mellanox` | 列出 ConnectX；PCIe 速率和宽度符合预期（`lspci -vv`） |
| 2 | 链路 | Ethernet 链路 up 了吗？ | `ethtool IFACE` | `Link detected: yes`，速率正确 |
| 3 | IP | IP 是否配置好且可达？ | `ip addr`、`ping B_IP` | 有回复；没有的话用 `tcpdump` 看 ARP / ICMP |
| 4 | IP | 巨型帧是否可用？ | `ping -M do -s 8972 B_IP`、`iperf3` | 9000 字节的包不分片即可通过；普通 TCP/IP 速度正常 |
| 5 | RDMA | RDMA 能看到网卡吗？ | `rdma link`、`ibv_devinfo` | `PORT_ACTIVE`，`active_mtu 4096` |
| 6 | RDMA | RoCEv2 地址正确吗？ | `show_gids` | 有一个 IP 正确的 RoCE v2 GID；它的 Index 就是 `-x` 需要的值 |
| 7 | RDMA | 能建立 RDMA 连接吗？ | B 上运行 `rping -s`，A 上运行 `rping -c -a B_IP` | Ping-Pong 正常完成 |
| 8 | RDMA | RDMA 数据路径够快吗？ | B 上运行 `ib_write_bw -x GID_INDEX`，A 上运行 `ib_write_bw -x GID_INDEX B_IP` | 接近线速 |
| 9 | QoS | RoCE 分类正确吗？ | 交换机的 RoCE / QoS 统计、`ethtool -S IFACE` | DSCP 26 被计入 Priority 3；主机的 `tx_prio3_*` 计数器在增长 |
| 10 | QoS | 真的使用了 Queue 3 吗？ | 交换机队列计数器 | 包被计入 Queue 3 |
| 11 | 拥塞 | 交换机会发出警告（ECN）吗？ | 交换机 ECN 计数器；B 上的 `np_ecn_marked_roce_packets` | 被标记的包有计数 |
| 12 | 拥塞 | B 会反馈、A 会响应（DCQCN）吗？ | CNP 计数器：B 上的 `np_cnp_sent`，A 上的 `rp_cnp_handled` | 拥塞时两者都在增长 |
| 13 | 拥塞 | 紧急刹车（PFC）会起作用吗？ | `ethtool -S IFACE \| grep prio3_pause` | 暂停计数器有变化——理想情况下只在强突发时变化 |

关于验证阶梯的说明：

- `8972 = 9000 − 20（IPv4 Header）− 8（ICMP Header）`；`-M do` 禁止分片。
- `show_gids` 随 NVIDIA 驱动包提供。没有它时，`ibv_devinfo -v` 会列出 GID，`/sys/class/infiniband/RDMA_DEV/ports/1/gids/N` 和 `.../gid_attrs/types/N` 分别显示每个条目及其类型。
- 检查项 11–12 用到的 RNIC 计数器位于 `/sys/class/infiniband/RDMA_DEV/ports/1/hw_counters/`。
- perftest 工具还支持 `-d RDMA_DEV` 选择 RDMA 设备，`-R` 通过 RDMA_CM 建立连接；两端必须使用匹配的参数。

## 6. 分层验证

| 层次 | 检查什么 | 为什么 |
|---|---|---|
| 端点能力 | RNIC、驱动和固件，RDMA 设备与 netdev 的对应关系 | 确认实际使用的是预期的 RDMA 接口 |
| 寻址与连接 | IP、GID、RoCE 版本、VLAN、路由、邻居解析、QP 状态 | 确认两端能建立正确的数据路径 |
| 包大小 | 主机、路径和 RDMA 设置之间的 MTU 兼容性 | 避免尺寸不匹配；Ethernet MTU 和 RDMA MTU 是不同的数值 |
| QoS | DSCP / PCP Trust；Priority、PG、TC 和 Queue 的映射 | 确认数据进入预期的资源和策略 |
| 控制闭环 | ECN 标记、CNP 的生成与接收、RP 的速率响应 | 证明信号真的改变了发送行为 |
| 逐跳保护 | PFC TX / RX、暂停时长、XOFF / XON、Headroom、Watchdog | 证明暂停方向正确，并且保护了 Buffer |
| 真实负载 | 多流、Incast、混合流量、不同消息大小、集合通信 | 单条链路上的完美结果并不能预测整个集群 |

GID 必须与实际使用的 IP 地址、网络设备和 RoCE 类型相匹配；使用 RDMA_CM 的应用和直接管理 QP 的应用，在寻址细节上有所不同。连接测试成功，并不能证明拥塞配置正确。

## 7. 调优之前的设计问题

| 维度 | 问题 |
|---|---|
| 容量与拓扑 | 超额订阅比、内部带宽和接收端容量是否与业务匹配？ |
| 路径共享 | ECMP 熵是否足够？大象流冲突或链路故障是否会造成热点？ |
| 分类与调度 | RoCE 数据、CNP、普通 TCP 和管理流量是否各自得到合理的服务？ |
| Buffer 与阈值 | 共享池能否吸收突发？ECN 是否足够早地开始？PFC Headroom 是否充足？ |
| 端点 | RNIC 的恢复能力、速率控制、队列大小、DMA 以及主机能力是否满足需求？ |
| 应用 | 通信阶段是否为同步突发？分块、调度或更好的集合通信算法能否降低压力？ |

不存在“RoCE Queue = 3、ECN = 40 %、PFC = 80 %”这样的通用配方。这类数字有助于解释机制；生产环境的取值，应来自设备的真实计数单位和实际测量。

## 8. 症状与优先检查方向

以下检查起点是从机制推导出来的；单凭一个症状不能证明根本原因。

| 症状 | 优先检查 |
|---|---|
| 无法建立连接，或完全没有数据 | RNIC / 接口选择、IP / GID、RoCE 版本、路由 / VLAN、QP 状态、路径上的过滤、MTU |
| 单条流很慢，但几乎没有排队，也没有 ECN / PFC | 消息大小、提交深度、CQ 处理、PCIe / NUMA、内存或 GPU 路径、应用中的串行依赖 |
| 多条流时，部分路径繁忙、部分空闲 | ECMP 分布、UDP 源端口熵、大象流冲突 |
| ECN 标记很多，但发送端没有降速 | 接收端是否发出 CNP、反向路径、发送端的 CNP 计数、RP 配置 |
| PFC 很多，ECN / CNP 很少 | 分类错误、ECN 未启用或阈值太晚——或者突发快于反馈闭环 |
| PFC 很多，ECN / CNP 也很多 | 持续的容量不足、强烈的 Incast、反馈延迟、速率恢复过于激进、Scheduler 份额太小 |
| 几乎不丢包，但尾延迟很高 | 深队列、长时间的 PFC 暂停、HOL 阻塞、拥塞扩散、Scheduler 饥饿 |
| PFC 触发了仍然丢包 | Headroom、共享池竞争、优先级映射、上游是否遵守 PFC、Watchdog 或其他丢包原因 |
| 没有链路跑满，训练仍然很慢 | 同步等待、集合通信算法、跨 NUMA / GPU 路径、少数慢节点、应用瓶颈 |
| 接收错误或 RNR 错误 | 应用是否及时提交和补充 Receive；接收资源与负载是否匹配 |

## 9. PFC 频繁触发时

PFC 频繁触发是需要调查的信号，并不能证明某一个特定参数错了。应把计数器、队列水位、暂停时长、吞吐和应用尾延迟关联起来分析。

| 方向 | 需要回答的问题 |
|---|---|
| ECN | 是否在正确的队列上启用？阈值是否太晚？CE 标记是否有计数？ |
| NP / CNP | 接收端 RNIC 是否发送 CNP？反向路径是否可达、是否足够快？ |
| RP / DCQCN | 发送端 RNIC 是否收到反馈并真正降速？恢复是否太快？ |
| QoS | DSCP / PCP、PG、TC、Queue 和 PFC Priority 是否一致？ |
| Buffer / Headroom | 是否存在资源竞争？对线缆长度或速率的假设是否错误？暂停 Headroom 是否太小？ |
| Scheduler | RoCE 实际获得的服务份额是否低于预期？是否存在饥饿？ |
| 拓扑与负载 | 是否存在长期超额订阅、ECMP 热点、强烈的 Incast 或同步突发？ |

如果 PFC 计数器持续上升，通常的解决方向是让 ECN / DCQCN 更早地响应——例如降低 Kmin，或调整 DCQCN 参数——而不是依靠 PAUSE 帧维持运行。

## 10. 需要观察的指标

- **链路与队列：** 每个端口、每个队列的吞吐，队列占用，峰值水位，Buffer 池使用情况，丢包原因。
- **ECN / CNP：** 被标记的包数和标记比例，接收端发出的 CNP（`np_cnp_sent`），发送端处理的 CNP（`rp_cnp_handled`），以及由此产生的速率变化。
- **PFC：** 每个优先级的 TX / RX 帧（`tx_prio3_pause`、`rx_prio3_pause`），暂停时长或占空比（`*_prio3_pause_duration`），Headroom 使用情况，Watchdog 事件。
- **端点与应用：** 重试和超时，QP / CQ 错误，RNR，CPU / GPU 利用率，吞吐，平均延迟和 p99 / p99.9 延迟，作业完成时间。

**PFC TX** 表示本设备要求邻居暂停；**PFC RX** 表示邻居要求本设备暂停。要按接口和数据方向来解读。只统计 PAUSE 帧的数量，会掩盖刷新频率和暂停时长上的差异。

## 11. 用 perftest 做基准测试

[perftest](https://github.com/linux-rdma/perftest) 提供 `ib_write_bw`、`ib_read_bw`、`ib_send_bw` 以及对应的 `*_lat` 延迟测试工具。先用它们建立主机内存 RDMA 的性能基线，再逐步增加复杂度：

1. 两台主机之间的单条流——带宽和延迟接近线速；
2. 跨 Leaf 的多个 QP / 多条流——ECMP 分布；
3. 两个或更多发送端对一个接收端——Incast，用来检验 ECN、CNP 和 PFC（检查项 11–13）；
4. 真实的 GPU / 应用负载。

`ib_` 前缀并不表示只适用于 InfiniBand：链路类型由设备及其配置决定。两端需要使用匹配的参数。
