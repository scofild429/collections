---
title: "IV-L-03 RDMA 编程"
unlisted: true
permalink: infra/rdma_and_roce/rdma_programming_model_zh
---

[[rdma-programming-model_en|IV-L-03 English]] · [[networking/rdma/index|IV-L 以太网上的 RDMA]] · [[rdma-roce-overview_zh|IV-L-01 RDMA 与 RoCE 总览]]

这一篇从连接的一端看 RDMA：程序要求做什么、它建了哪些对象、RDMA 网卡（**RNIC**）检查并执行什么，以及“完成”到底是什么意思。这些都和底下的网络是 InfiniBand 还是 RoCE 无关。RoCE 怎样承载这些操作，见 [[roce-protocol-and-packet-format_zh|IV-L-04 RoCE 协议与报文格式]]；全貌见 [[rdma-roce-overview_zh|IV-L-01 RDMA 与 RoCE 总览]]。

## 1. RDMA 为什么能降低 CPU 开销

### 1.1 Socket 路径与 RDMA 路径

一个普通的网络程序（用 **socket**）要经过操作系统的核心，也就是 **内核**（kernel）来发送：

```text
Application → Socket → 内核 TCP/IP → NIC
```

在接收端，数据往往先落进内核的内存，再复制到程序的内存里：

```text
NIC → Kernel Buffer → CPU 复制 → Application Buffer
```

RDMA（**Remote Direct Memory Access，远程直接内存访问**）让 RNIC 直接在程序事先注册好的几块内存之间搬运数据：

```text
发送端应用内存 → 本地 DMA → 发送端 RNIC
             → 网络 → 接收端 RNIC → 本地 DMA → 接收端应用内存
```

程序只说 *传什么*；RNIC 自己生成包、遵守投递规则，并自己搬运字节（**DMA**，直接内存访问）。所以 RDMA 带来的不只是“更快的包”，而是一种用内存来说话的方式：“把这 4096 字节写进那边那块已注册的内存。”有点像把对面办公室档案柜的钥匙交给快递员，而不是让每一页纸都经过两边的前台。

普通 TCP 软件也有办法把活交给网卡、省掉复制；这里比较的是典型的路径，并不是说每种 TCP 实现都要复制好几次。

### 1.2 需要区分的三个概念

- **Kernel Bypass（绕过内核）：**一切设置好以后，日常的数据路径不必每次操作都经过内核的网络代码。驱动、创建资源、管理权限和处理错误仍然要用到内核。
- **Zero Copy（零复制）：**CPU 省掉中间的 `memcpy()` 复制。数据照样要移动，经过 DMA、PCIe、内存控制器和网络。
- **低 CPU 开销：**不是零 CPU。组织通信、交出请求、检查“完成”通知以及保持步调一致，仍然要花 CPU 时间。

它们合起来服务于一个目标：高速度、短延迟、少占 CPU，以及更可预测的性能。

### 1.3 RNIC 比普通网卡多做了什么

普通的以太网网卡（NIC）收发帧，并接手一些杂活：校验和、把数据切成小块，以及 DMA。支持 RoCE 的 RNIC 还在硬件里做下面这些：

- 连接（queue pair）和它们的状态；
- 内存注册和访问检查；
- RDMA 投递：生成包、给包编号、确认、重发和保持顺序；
- 对已注册内存的 DMA 读写；
- 报告工作何时完成；
- 应对拥塞：发送和处理 CNP、控制发送的快慢。

RDMA 少占 CPU，很大程度上就来自这里：每个包的处理由 RNIC 完成，而不是由电脑的 CPU 完成。一块速度快的以太网网卡，并不自动具备 RDMA 所需的功能。

## 2. 核心对象

| 对象 | 全称 | 意思和关系 |
|---|---|---|
| RNIC | RDMA-capable Network Interface Card | 做 DMA、保存连接状态、生成包、遵守投递规则、报告“完成”并应对拥塞 |
| PD | Protection Domain | 把 QP、MR 等资源归成一组；它们只能在同一个 PD 里一起用，就像只有同一栋楼的钥匙才能开的几个房间 |
| MR | Memory Region | 向 RNIC 注册过的一块内存，带有地址范围和访问权限 |
| `lkey` | Local Key | 本地请求（它的 SGE）指向一个 MR 时，用来指明这个 MR |
| `rkey` | Remote Key | 让另一端能使用一个 MR；和地址范围、权限一起检查 |
| QP | Queue Pair | 连接的一端；通常是一个发送队列加一个接收队列 |
| SQ / RQ | Send Queue / Receive Queue | SQ 接收 SEND、READ、WRITE 和原子操作请求；RQ 放着为进来的消息预留的内存 |
| WR | Work Request | 程序提交的请求：操作、本地内存、远端地址、长度、key |
| WQE | Work Queue Element | WR 在队列里的网卡自用版本；格式由网卡和它的驱动决定 |
| SGE | Scatter/Gather Element | 一段本地内存：地址、长度、`lkey` |
| CQ | Completion Queue | 收集“完成”通知；可以为一个或多个 QP 的队列服务 |
| CQE / WC | Completion Queue Entry / Work Completion | 网卡的“完成”记录，以及程序通过 verbs 读到的内容，包括成没成功 |

这里的“队列”指的是一份 **待做工作** 的清单（SQ、RQ），或者一份 **“完成”通知** 的清单（CQ）。它和交换机里的包队列毫无关系。

```text
应用创建 PD
  ├─ 注册 MR → 获得 lkey / rkey
  └─ 创建 QP → SQ / RQ → 关联 CQ

应用提交 WR → provider / 设备形成 WQE → RNIC 执行
                                         ↓
                              按完成规则产生 CQE
                                         ↓
                              应用轮询 CQ 或等待事件
```

PD、key 和接收请求的更多定义，见 [NVIDIA RDMA Aware Networks Programming Guide](https://networking-docs.nvidia.com/doca/archive/3-5-0/rdma-aware-networks-programming-guide)。

## 3. 内存注册与访问权限

注册的基本形式是：

```c
ibv_reg_mr(pd, address, length, access_flags);
```

它把一块内存和一个保护域绑在一起，告诉 RNIC 怎样找到它，并记下允许哪些操作。传统的注册会把内存页钉在原地（**pin**），让它们不能挪动；有了 **ODP（On-Demand Paging，按需分页）**，页面可以在需要时才调进来，所以不是每个 MR 都永远锁在物理内存里。

几个单独的开关（访问标志）分别允许本地写、远程读、远程写和远程原子操作。对一次普通的 RDMA WRITE：

- **发送端** 需要它要发出去的那块内存和它的 `lkey`，还需要接收端分享出来的远端地址、可以写多少，以及 `rkey`；
- **接收端的 RNIC** 检查 MR 是否有效、访问是否在范围之内、`rkey` 是否对得上，以及是否允许远程写。任何一项不通过，就什么都不写，操作失败（在 RC 下，会把错误发回给发送端）。

两点提醒：

- `rkey` 是一个访问号码，不是加密密钥。它代替不了可信的连接建立过程，也代替不了程序自己的权限检查。
- 如果一个还没完成的操作可能还会访问某块内存，就不要释放它、注销它，也不要把它挪作他用。

参考：[`ibv_reg_mr`](https://man7.org/linux/man-pages/man3/ibv_reg_mr.3.html)。

## 4. 操作类型

以常见的 RC 为例：

| 操作 | 数据往哪边走 | 另一端必须先准备好一个接收请求吗？ | 另一端的程序看到什么 |
|---|---|---|---|
| RDMA WRITE | 本地内存 → 发送方挑的一个远端地址（地址 + `rkey`） | 不需要 | 什么也没有：没有“完成”通知 |
| RDMA READ | 一个远端地址 → 本地内存 | 不需要 | 什么也没有 |
| SEND / RECEIVE | 数据落进接收方事先预留的内存；放在哪里由接收方决定 | 需要 | 一条“已收到”通知 |
| WRITE WITH IMMEDIATE | 数据写到指定的远端地址，同时还带着一个 32 bit 的小数值 | 需要，用来送达通知；数据仍然写进 MR | 一条带着这个小数值的“已收到”通知 |
| Atomic | 在一个支持它的远端位置上做 Compare-and-Swap 或 Fetch-and-Add | 不需要 | 什么也没有；发送方拿回原来的值 |

**单边**（one-sided）操作（READ、WRITE、原子操作）：一旦另一端注册好内存并分享了 key，它就不用参与每次传输，就像一个共享文件夹，你往里放文件，主人什么都不用做。**双边**（two-sided）操作（SEND/RECEIVE）：两端都要交出请求，就像一封信，得有人拆开。能用哪些操作，取决于 QP 类型和网卡。参考：[NVIDIA RDMA Aware Networks Programming User Manual](https://docs.nvidia.com/rdma-aware-networks-programming-user-manual-1-7.pdf)。

## 5. 传输服务类型

| 类型 | 连接 | 可靠性 | 典型操作 |
|---|---|---|---|
| RC — Reliable Connected | 一个 QP 只和另一端的一个 QP 通信 | 确认、重发、按顺序送达；出错会报告 | SEND、WRITE、READ、原子操作 |
| UC — Unreliable Connected | 一对一 | 不确认、不重发；丢一个包就丢了整条消息 | SEND、WRITE |
| UD — Unreliable Datagram | 一个 QP 可以和许多个 QP 通信 | 不确认；每条消息必须装进一个包 | 只有 SEND |

还有别的类型（比如 XRC，或 NVIDIA 的 Dynamically Connected）。这些笔记默认用 RC。可靠性来自 RC 这种类型本身，并不是所有 RDMA 流量都有。

## 6. QP 与连接建立

### 6.1 QP 状态

QP 不只是两个队列：它还保存连接状态，也就是另一端的 QP 号、包序号、路径和投递设置。一个 RC QP 要经过几个状态才能开始传数据：

```text
RESET → INIT → RTR（Ready to Receive）→ RTS（Ready to Send）
```

一出错，它就进入错误状态；然后得重置，再重新连接。

### 6.2 控制路径与数据路径

程序用 RDMA_CM（librdmacm，它查 IP 地址并交换连接细节）来建立连接，或者走自己的通道，比如一个 TCP socket。这里涉及三类信息：

- **连接细节：**网卡、地址、QP 号、路径、商定好的状态。
- **程序内存的细节：**远端内存地址、长度和 `rkey`。通常由程序自己的消息来交换；建立连接并不会自动分享每个 MR。
- **数据本身：**连接和内存都准备好以后，RNIC 一遍又一遍地执行 RDMA 操作。

“CM”可能指两样东西：**RDMA_CM** 是 RDMA 的连接管理器，而 RoCE 的 **congestion management**（拥塞管理）是毫不相干的另一回事。

### 6.3 典型调用顺序

```text
ibv_get_device_list / ibv_open_device   选择 RDMA 设备，例如 mlx5_0
ibv_alloc_pd                            保护域
ibv_reg_mr                              注册缓冲 → lkey / rkey
ibv_create_cq                           完成队列
ibv_create_qp                           创建 QP，并关联 CQ
ibv_modify_qp：RESET→INIT→RTR→RTS       填入对端 QP 号、PSN 和路径（或交给 RDMA_CM 完成）
交换地址 + 长度 + rkey                    由应用自己的协议完成
ibv_post_recv                           供 SEND / WRITE WITH IMMEDIATE 使用
ibv_post_send                           WRITE / READ / SEND / Atomic
ibv_poll_cq                             获取完成记录并检查状态
```

## 7. 完成语义：操作何时算完成

`ibv_post_send()` 成功只说明请求被收下了，就像包裹在柜台交了出去。程序用 `ibv_poll_cq()` 查看 CQ（或者等一个“完成”事件）来知道结果，而且必须检查每一条是否成功。

- 发送方会不会收到“完成”通知，取决于 QP 的设置，以及 WR 有没有要求（*signaled*）。没要求的请求（unsignaled）不会各自产生一条成功通知（CQE）。
- 通知到来之前，被发送的那块内存必须保持有效、不被改动，除非数据是 *inline* 发送的：那样它已经被复制进 WQE，内存可以马上再用。参考：[`ibv_post_send`](https://man7.org/linux/man-pages/man3/ibv_post_send.3.html)。

有三件不同的事都可能叫“完成”：

1. **本地操作完成了**，按投递规则来算，而且成功了。
2. **另一端的程序知道新数据到了。**普通 WRITE 不会给接收端任何通知；要用 WRITE WITH IMMEDIATE、SEND，或者两边程序约定好的消息来告诉它。
3. **另一端已经用掉或安全存好了数据。**一条“完成”通知不能证明另一端读了数据、算完了 GPU 计算，或者存进了磁盘。

所以 WRITE 并不是“两端在同一刻都完成”。

## 8. RNR：接收端未就绪

SEND 或 WRITE WITH IMMEDIATE 需要另一端已经有一个接收请求在等着。如果没有，另一端就回复一个 **RNR（Receiver Not Ready）**，表示还没准备好；发送方停一下再试，RNR 重试次数用完后，操作失败。RNR 表示接收程序预留的接收位置不够，就像一个塞满了的信箱。它不是 PFC，加大交换机缓冲区也解决不了。程序必须提前交出接收请求，并不断补充。

## 9. GPUDirect RDMA

普通 RDMA 的数据是在电脑主内存之间来回。**GPUDirect RDMA** 让一块支持它的 RNIC 直接读写显卡（GPU）的内存，而不用先在主内存停一站。InfiniBand 和 RoCE 都能用。

```text
经过主机内存中转：GPU Memory ↔ Host Memory ↔ RNIC ↔ Network
GPUDirect RDMA：  GPU Memory ↔ RNIC ↔ Network
```

这条直接的路能不能走通，取决于 GPU、RNIC、驱动、内存怎样注册，以及机器里面各块卡怎样连接（PCIe 布局）。一次传输完成，也不代表 GPU 已经看到新数据，或者已经完成了它的计算；这些仍然要好好保持同步。参考：[NVIDIA GPUDirect RDMA](https://docs.nvidia.com/cuda/gpudirect-rdma/)。

## 10. 端点瓶颈：交换机不是唯一的瓶颈

在任何交换机队列堆起来之前，RDMA 的速度就可能被两端卡住：

- 程序交出工作的速度、消息大小、成批处理的方式、QP 的数量和没做完的请求数量；
- 查看 CQ 或处理事件，以及接收请求补充得是否及时；
- RNIC 能做什么、PCIe 带宽、内存带宽，以及内存属于哪个处理器（NUMA）；
- GPU 和 RNIC 之间的 PCIe 路径，以及能否直接 DMA；
- 接收端自己的处理、互相等待，以及程序里必须一步接一步做的环节。

这类问题通常看起来是“很慢，但没有排队、没有 ECN、也没有 PFC”。网络这边的原因见 [[roce-congestion-control_zh|IV-L-05 RoCE 拥塞控制]]；症状排查表见 [[roce-configuration-and-troubleshooting_zh|IV-L-06 RoCE 配置、部署验证与排障]]。

## 11. 常见误解

| 常见的误解 | 实际是怎样 |
|---|---|
| “绕过内核就是没有内核、也没有 CPU” | 它只是每次操作跳过内核；设置、控制和程序自己的工作都还在 |
| “RDMA 的队列就是交换机的队列” | SQ 和 RQ 放的是待做的工作，CQ 放的是“完成”通知；交换机的队列放的是包 |
| “普通 WRITE 会给两边程序都发一条‘完成’通知” | 接收端一条都收不到；必须用 WRITE WITH IMMEDIATE、SEND 或程序自己的消息告诉它 |
| “交出了 WR，传输就完成了” | 交出只是把请求排进队列；要检查“完成”通知，以及它成没成功 |
| “`rkey` 是一把秘密钥匙” | 它是一个访问号码，和范围、权限一起检查；它不是加密 |
| “RDMA 总是可靠的” | RC 可靠；UC 和 UD 不可靠，即使是 RC，重试用完后也会失败 |
