---
title: "IV-L-06 RoCE 配置与排障"
unlisted: true
permalink: infra/rdma_and_roce/roce_configuration_and_troubleshooting_zh
---

[[roce-configuration-and-troubleshooting_en|IV-L-06 English]] · [[networking/rdma/index|IV-L 以太网上的 RDMA]] · [[rdma-roce-overview_zh|IV-L-01 RDMA 与 RoCE 总览]]

这一篇是动手的部分：一个永不丢包（**无损**，lossless）的 RoCE 流量类别的参考设置、服务器和交换机两边必须一致的设置、一个给新环境一步步测试的验证阶梯，以及出问题时先看哪里。

例子用的是 NVIDIA ConnectX 网卡（`mlx5` 驱动）和 FS N9550-64D 交换机，和 A3 海报（[IV-L-07 rdma_network_a3.pdf](rdma_network_a3.pdf)）一样。海报上的标签 S1–S8 和检查项 1–13 与下面的表格一一对应。命令、计数器名字，以及 CNP DSCP 48 / Priority 6、MTU 9000 / 9216 和 GID Index 这些取值，是常见的 NVIDIA RoCE 默认设置；请按你自己的驱动版本、网卡和交换机核对。

## 1. 参考设计

| 项目 | 取值 |
|---|---|
| RoCE 数据 | DSCP 26（ToS 104）→ Priority 3 → Queue 3；只在 Priority 3 上启用 ECN 标记和 PFC |
| CNP | DSCP 48 → Priority 6 → 严格优先级队列 |
| 其他流量 | 默认类别，在那里包可能被丢掉 |
| MTU | 服务器接口 9000 → 实际用的 RDMA MTU 4096；交换机端口 ≥ 9216 |
| 拥塞控制 | ECN + DCQCN 先起作用（轻踩刹车）；PFC 是最后手段（紧急刹车） |
| 设计规则 | 对 Queue 3 / Priority 3：`Kmin < Kmax < XOFF` |

为什么这样选：QoS 映射见 [[ethernet-switch-internals_zh|IV-K-01 Ethernet 交换机内部]]，阈值见 [[roce-congestion-control_zh|IV-L-05 RoCE 拥塞控制]]，MTU 与 GID 见 [[roce-protocol-and-packet-format_zh#8. 寻址与 MTU|IV-L-04 RoCE 协议 §8]]。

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

- **在发送端**，网卡直接从内存读数据（DMA），生成 RoCEv2 包，打上 DSCP 26 + ECT。它控制发送节奏（它是 DCQCN 的“Reaction Point”），并遵守 Priority 3 上的 PFC 暂停。
- **在接收端**，同样的网卡把包拆开（Ethernet → IP / UDP 4791 → BTH + RETH），检查 QP、包的顺序和 `rkey`，再把数据直接写进已注册的内存。作为 DCQCN 的“Notification Point”，它看到 CE 标记时就把 CNP 发回去。任何一项检查不通过，它就回复一个 NAK（否定确认），什么都不写。

对单边 WRITE 来说，B 的 CPU 不用为每个包做任何事。

同一块网卡也负责普通的 Linux 网络：内核的 socket、ARP 和路由。**`ping` 和 `iperf3` 测的是这条普通的 TCP/IP 路，不是 RDMA。**它们仍然是验证阶梯里有用的低层台阶（§5），因为 RoCEv2 靠的是同样的 IP 地址、路由、VLAN 和 MTU。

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

PFC PAUSE 只为 Priority 3 发回给 A（其他类别照常流动），直到队列排空到 XON。从 B 发往 A 的 CNP 以 DSCP 48 / Priority 6 穿过交换机，并且先走。

## 4. 必须一致的配置

每项设置都放在不止一台设备上。只要有一处不一致，就会悄悄打断 DSCP → Priority → Queue → ECN / PFC 这条链，通常连一条错误信息都没有。就像接力赛里有一个人跑错了路线：没人喊，接力棒就是永远到不了。

| 标签 | 设置 | 主机这边（A 和 B） | 交换机这边 | 不一致时 | 检查项 |
|---|---|---|---|---|---|
| S1 | 链路 | 速率 / FEC（纠错）、线缆 | 端口速率 / FEC / Breakout | 链路断开、CRC 错误、很慢 | 2 |
| S2 | VLAN + IP | netdev 上的 IP 地址和子网；端口用标签时，用一个 VLAN 子接口 | 端口在同一个 VLAN 里（Access 或 Trunk） | ping 不通 → 没有 RoCEv2 GID；RDMA_CM 连不到 B | 3、6 |
| S3 | MTU | netdev MTU 9000 → 实际用的 RDMA MTU 4096 | 端口 MTU ≥ 9216 | 小包能过，大包被丢 → RDMA 卡住 | 4、5 |
| S4 | DSCP 标记 + Trust | `mlnx_qos -i IFACE --trust dscp`；RoCE ToS 104（= DSCP 26） | 进来时 Trust DSCP | RoCE 落进默认队列，在那里包可能被丢 | 9 |
| S5 | DSCP → Priority → Queue | DSCP 26 → Priority 3（默认规则：Priority = DSCP ÷ 8，所以 26 → 3、48 → 6） | DSCP 26 → Priority 3 → Queue 3 | ECN 和 PFC 守着 Queue 3，RoCE 却待在别处 | 10 |
| S6 | ECN ⇄ DCQCN | 为 Priority 3 打开 DCQCN：`roce_np`（接收端）和 `roce_rp`（发送端） | Queue 3 上的 ECN 标记（Kmin / Kmax） | 没有 CE → 没有 CNP → 只有 PFC 能让队列停下 | 11、12 |
| S7 | PFC（无损） | `mlnx_qos -i IFACE --pfc 0,0,0,1,0,0,0,0` = 只在 Priority 3 上开 PFC | Priority 3 上开 PFC，外加缓冲区余量（headroom） | 一边不理 PAUSE → 丢包、重发、速度暴跌 | 13 |
| S8 | CNP 类别（典型） | CNP 以 DSCP 48 / Priority 6 发出（`cnp_dscp`） | DSCP 48 → 严格优先级队列 | CNP 排在数据后面 → DCQCN 反应晚了 | 12 |

NVIDIA 驱动软件在服务器这边的例子（不同驱动版本的路径和工具不一样）。`IFACE` 是网卡在 Linux 里的接口名（它的 netdev）：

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

关于 S4：通过 RDMA_CM 建立的连接，使用每个设备默认的 ToS（用 NVIDIA 的 `cma_roce_tos` 工具，或内核 rdma_cm configfs 里的 `default_roce_tos` 来设）；直接建 QP 的程序则在自己的代码里设 Traffic Class。交换机这边，用它的 QoS 或 RoCE 设置（很多交换机操作系统提供现成的无损 RoCE 模板）；不管怎么做，结果都必须和上表交换机那一栏一致。

## 5. 部署验证阶梯：自下而上测试

每一级台阶修好再往上爬，就像先查插头，再怪电视。检查项 11–13 需要真的堵车，比如用 `ib_write_bw` 让两个发送端同时写一个接收端。命令里，`B_IP` 是服务器 B 的 IP 地址，`GID_INDEX` 是它的 RoCE v2 GID 的编号（检查项 6），`RDMA_DEV` 是 RDMA 设备，比如 `mlx5_0`。

| # | 分组 | 问题 | 命令 | 预期结果 |
|---|---|---|---|---|
| 1 | 链路 | 硬件在吗？ | `lspci \| grep -i mellanox` | 列出 ConnectX；PCIe 速率和通道数符合预期（`lspci -vv`） |
| 2 | 链路 | 以太网链路通了吗？ | `ethtool IFACE` | `Link detected: yes`，速率正确 |
| 3 | IP | IP 设好了、能连上吗？ | `ip addr`、`ping B_IP` | 有回答；没有的话，用 `tcpdump` 看 ARP / ICMP |
| 4 | IP | 大包（巨型帧）能用吗？ | `ping -M do -s 8972 B_IP`、`iperf3` | 9000 字节的包不被切开就能通过；普通 TCP/IP 很快 |
| 5 | RDMA | RDMA 能看到网卡吗？ | `rdma link`、`ibv_devinfo` | `PORT_ACTIVE`，`active_mtu 4096` |
| 6 | RDMA | RoCEv2 地址对吗？ | `show_gids` | 有一个 IP 正确的 RoCE v2 GID；它的编号就是 `-x` 要的值 |
| 7 | RDMA | 能建立 RDMA 连接吗？ | B 上运行 `rping -s`，A 上运行 `rping -c -a B_IP` | 一来一回顺利完成 |
| 8 | RDMA | RDMA 数据够快吗？ | B 上运行 `ib_write_bw -x GID_INDEX`，A 上运行 `ib_write_bw -x GID_INDEX B_IP` | 接近链路满速 |
| 9 | QoS | RoCE 分进了正确的类别吗？ | 交换机的 RoCE / QoS 统计、`ethtool -S IFACE` | DSCP 26 被算作 Priority 3；服务器的 `tx_prio3_*` 计数器在增长 |
| 10 | QoS | 真的用了 Queue 3 吗？ | 交换机队列计数器 | 包被算进 Queue 3 |
| 11 | 拥塞 | 交换机会发警告（ECN）吗？ | 交换机 ECN 计数器；B 上的 `np_ecn_marked_roce_packets` | 被标记的包有计数 |
| 12 | 拥塞 | B 会发反馈、A 会反应（DCQCN）吗？ | CNP 计数器：B 上的 `np_cnp_sent`，A 上的 `rp_cnp_handled` | 堵车时两个都在增长 |
| 13 | 拥塞 | 紧急刹车（PFC）管用吗？ | `ethtool -S IFACE \| grep prio3_pause` | 暂停计数器在动，最好只在强烈突发时动 |

关于验证阶梯：

- `8972 = 9000 − 20（IPv4 Header）− 8（ICMP Header）`；`-M do` 不允许把包切开。
- `show_gids` 随 NVIDIA 驱动包提供。没有它时，`ibv_devinfo -v` 会列出 GID，`/sys/class/infiniband/RDMA_DEV/ports/1/gids/N` 和 `.../gid_attrs/types/N` 显示每一项和它的类型。
- 检查项 11–12 用到的 RDMA 网卡计数器在 `/sys/class/infiniband/RDMA_DEV/ports/1/hw_counters/` 下面。
- perftest 工具还能用 `-d RDMA_DEV` 选 RDMA 设备，用 `-R` 通过 RDMA_CM 建立连接；两端必须用匹配的选项。

## 6. 分层验证

| 层 | 检查什么 | 为什么 |
|---|---|---|
| 两端能做什么 | RDMA 网卡、驱动和固件，哪个 RDMA 设备属于哪个 netdev | 确认实际在用的 RDMA 接口就是你想用的那个 |
| 地址和连接 | IP、GID、RoCE 版本、VLAN、路由、找邻居（ARP）、QP 状态 | 确认两端之间能建立正确的路径 |
| 包大小 | 服务器上、路径上和 RDMA 设置里的 MTU 互相匹配 | 避免大小不匹配；以太网 MTU 和 RDMA MTU 是不同的数字 |
| QoS | DSCP / PCP 的 Trust；Priority、PG、TC 和 Queue 的对应 | 确认数据进了为它准备的内存和规则 |
| 反馈闭环 | ECN 标记、CNP 的发出和收到、发送端放慢 | 证明这些信号真的改变了发送端发得多快 |
| 逐条链路的保护 | PFC TX / RX、暂停时间、XOFF / XON、Headroom、Watchdog | 证明暂停的方向对，而且保护了缓冲区 |
| 真实负载 | 许多条流、Incast、混合流量、不同的消息大小、集体操作 | 一条链路上的完美结果，说明不了整个集群表现如何 |

GID 必须和实际用的 IP 地址、网络设备和 RoCE 类型对得上；用 RDMA_CM 的程序和自己管 QP 的程序，在细节上有所不同。连接测试成功，并不能证明拥塞设置是对的。

## 7. 调优之前的设计问题

| 方面 | 问题 |
|---|---|
| 容量和布局 | 超额订阅比、内部带宽和接收端容量配得上工作负载吗？ |
| 共用路径 | ECMP 的多样性（熵）够吗？大流撞车或断掉的链路会造成热点吗？ |
| 分类和轮流 | RoCE 数据、CNP、普通 TCP 和管理流量，各自都得到合理的对待了吗？ |
| 缓冲区和水位线 | 共享池能吸收突发吗？ECN 开始得够早吗？PFC headroom 够吗？ |
| 两端 | RDMA 网卡的恢复能力、速度控制、队列大小、DMA 和服务器的能力够用吗？ |
| 应用 | 是不是所有人都在同一刻集中发送？把数据切块、安排好时间，或者换个更好的集体算法，能不能减轻压力？ |

没有“RoCE queue = 3、ECN = 40 %、PFC = 80 %”这种放之四海皆准的配方。这类数字有助于解释原理；实际的取值要来自设备真正用的单位和实际测量。

## 8. 症状与优先检查方向

下面这些起点是从原理推出来的；单凭一个症状，证明不了原因。

| 症状 | 先查 |
|---|---|
| 连不上，或者完全没有数据 | 用的是哪块 RDMA 网卡 / 哪个接口、IP / GID、RoCE 版本、路由 / VLAN、QP 状态、路上的过滤、MTU |
| 一条流很慢，几乎没有排队，也没有 ECN / PFC | 消息大小、排着队的请求有多少、“完成”通知（CQ）的处理、PCIe / NUMA、内存或 GPU 路径、程序里必须互相等的步骤 |
| 流很多时，有的路很忙，有的路很闲 | ECMP 的分布、UDP 源端口的多样性、大流撞车 |
| ECN 标记很多，发送端却不放慢 | 接收端发出的 CNP、回去的路、发送端收到的 CNP 计数、发送端（RP）的设置 |
| PFC 很多，ECN / CNP 很少 | 流量分错了类别、ECN 没开或开始得太晚，或者突发比反馈闭环还快 |
| PFC 很多，ECN / CNP 也很多 | 长期容量不足、强烈的 Incast、反馈慢、提速太急、调度器给的份额太小 |
| 几乎不丢包，但最坏情况的延迟很长 | 长队列、长时间的 PFC 暂停、HOL 阻塞、拥塞扩散、被调度器晾在一边的队列 |
| PFC 起作用了还是丢包 | Headroom、争抢共享池、优先级对应、前一台设备是否遵守 PFC、Watchdog 或别的丢包原因 |
| 没有一条链路跑满，训练还是很慢 | 在汇合点等待、集体算法、跨 NUMA / GPU 的路径、几台慢机器、程序里的瓶颈 |
| 接收错误或 RNR 错误 | 程序是否及时交出和补充接收请求；接收位置和负载比起来够不够 |

## 9. PFC 频繁触发时

PFC 频繁触发是一个该仔细查的理由，不能证明某个特定设置错了。把计数器、最高队列水位、暂停时间、速度和程序最坏情况的延迟放在一起比较。

| 方向 | 要回答的问题 |
|---|---|
| ECN | 开在正确的队列上了吗？开始得太晚了吗？CE 标记有计数吗？ |
| NP / CNP | 接收端的 RDMA 网卡发 CNP 吗？回去的路通吗、够快吗？ |
| RP / DCQCN | 发送端网卡收到反馈、真的放慢了吗？又提速得太快了吗？ |
| QoS | DSCP / PCP、PG、TC、Queue 和 PFC Priority 全都对得上吗？ |
| Buffer / Headroom | 有没有争抢内存？对线缆长度或速率的估计错了吗？暂停用的 headroom 太少了吗？ |
| Scheduler | RoCE 实际得到的份额比预期低吗？有没有哪个队列一直被晾着？ |
| 布局和负载 | 是长期超额订阅、ECMP 热点、强烈的 Incast，还是所有人同时爆发？ |

如果 PFC 计数器一直往上涨，常见的办法是让 ECN / DCQCN 更早反应（比如调低 Kmin，或者调整 DCQCN），而不是一直靠 PAUSE 帧撑着。

## 10. 需要观察的指标

- **链路和队列：**每个端口、每个队列的速度，队列有多满，最高水位，缓冲池的使用，丢包原因。
- **ECN / CNP：**被标记的包和被标记的比例，接收端发出的 CNP（`np_cnp_sent`），发送端处理的 CNP（`rp_cnp_handled`），以及由此得到的速度。
- **PFC：**每个优先级发出 / 收到（TX / RX）的帧（`tx_prio3_pause`、`rx_prio3_pause`），链路暂停了多久、占了多少时间（`*_prio3_pause_duration`），headroom 的使用，Watchdog 事件。
- **两端和程序：**重试和超时，QP / CQ 错误，RNR，CPU / GPU 使用率，速度，平均延迟和 p99 / p99.9 延迟（最慢的 1 % / 0.1 %），作业要花多久。

**PFC TX** 表示这台设备要求邻居暂停；**PFC RX** 表示邻居要求这台设备暂停。要按接口和数据的方向来读。只数 PAUSE 帧的个数，会掩盖暂停被延长了多少次、每次持续多久。

## 11. 用 perftest 做基准测试

[perftest](https://github.com/linux-rdma/perftest) 提供 `ib_write_bw`、`ib_read_bw`、`ib_send_bw`，以及对应的 `*_lat` 延迟工具。先用它们给服务器主内存之间的 RDMA 测一个起点，再一步一步加复杂度：

1. 两台服务器之间的一条流：带宽和延迟接近链路满速；
2. 跨 Leaf 的许多个 QP / 许多条流：ECMP 怎么把它们分开；
3. 两个或更多发送端对一个接收端：Incast，用来检验 ECN、CNP 和 PFC（检查项 11–13）；
4. 真实的 GPU / 应用负载。

`ib_` 前缀不表示只适用于 InfiniBand：链路类型由设备和它的设置决定。两端要用匹配的选项。
