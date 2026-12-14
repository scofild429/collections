---
title: "IV.K.03 RDMA 编程模型：Verbs、内存注册与完成语义"
unlisted: true
permalink: infra/rdma_and_roce/rdma_programming_model_zh
---

[[rdma-programming-model_en|IV.K.03 English]] · [[networking/data-center/rdma/index|IV.K.00 以太网上的 RDMA]] · [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE 总览]]

本篇从端点的角度看 RDMA：应用请求什么、创建哪些对象、RNIC 检查并执行什么，以及“完成”究竟意味着什么。这些内容与底层网络是 InfiniBand 还是 RoCE 无关。RoCE 如何承载这些操作，见 [[roce-protocol-and-packet-format_zh|IV.K.04 RoCE 协议与报文格式]]；整体架构见 [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE 总览]]。

## 1. RDMA 为什么能降低 CPU 开销

### 1.1 Socket 路径与 RDMA 路径

传统网络程序通过内核发送数据：

```text
Application → Socket → 内核 TCP/IP → NIC
```

接收端的数据往往先进入内核缓冲，再复制到应用缓冲：

```text
NIC → Kernel Buffer → CPU 复制 → Application Buffer
```

RDMA（**Remote Direct Memory Access，远程直接内存访问**）让 RNIC 在应用事先注册好的内存之间直接搬运数据：

```text
发送端应用内存 → 本地 DMA → 发送端 RNIC
             → 网络 → 接收端 RNIC → 本地 DMA → 接收端应用内存
```

应用只描述“要传什么”；RNIC 负责生成报文、运行传输协议，并通过 DMA 搬运数据。因此 RDMA 带到网络上的不只是“更快的 Packet”，而是 **内存语义**：“把这 4096 字节写进远端那块已注册的缓冲区。”

传统 TCP 也有卸载和零复制优化；这里比较的是两者的典型工作路径，而不是断言所有 TCP 实现都必须多次复制。

### 1.2 需要区分的三个概念

- **Kernel Bypass：** 资源建立好以后，常用数据路径不必每次都经过内核网络协议栈；驱动、资源创建、权限管理和异常处理仍然需要内核。
- **Zero Copy：** 尽量减少中间的 CPU `memcpy()`；数据仍要经过 DMA、PCIe、内存控制器和网络，并不是物理上不移动。
- **低 CPU Overhead：** 不等于零 CPU。组织通信、提交工作请求、轮询完成和同步仍有开销。

这些特点服务于同一个目标：高吞吐、低延迟、低 CPU 开销以及更可预测的性能。

### 1.3 RNIC 比普通网卡多做了什么

普通 Ethernet 网卡负责收发帧，并卸载校验和、分段与 DMA。支持 RoCE 的 RNIC 还在硬件中实现：

- QP 及其状态；
- 内存注册与访问检查；
- RDMA Transport：生成报文、序号、确认、重传和顺序；
- 对已注册内存的 DMA 读写；
- 完成通知；
- 拥塞反应：生成和处理 CNP、控制发送速率。

RDMA 能保持低 CPU 开销，很大程度上正是因为这些逐包工作由 RNIC 硬件完成，而不是交给主机 CPU。高带宽 Ethernet 网卡并不自动等于具备所需 RDMA 功能的 RNIC。

## 2. 核心对象

| 对象 | 全称 | 含义与关系 |
|---|---|---|
| RNIC | RDMA-capable Network Interface Card | 执行 DMA、QP 状态管理、报文生成、传输协议、完成通知与拥塞反应 |
| PD | Protection Domain | 把 QP、MR 等资源放入一个保护域；只有同一 PD 内的资源才能配合使用 |
| MR | Memory Region | 注册给 RNIC、带有地址范围和访问权限的内存区域 |
| `lkey` | Local Key | 本地工作请求（其 SGE）引用 MR 时使用的标识 |
| `rkey` | Remote Key | 远端访问 MR 时使用的标识，与地址范围和权限一起检查 |
| QP | Queue Pair | 通信端点，通常包含一个 Send Queue 和一个 Receive Queue |
| SQ / RQ | Send Queue / Receive Queue | SQ 接收 SEND、READ、WRITE、Atomic 等请求；RQ 存放预先提交的接收缓冲 |
| WR | Work Request | 应用提交的操作描述：操作码、本地缓冲、远端地址、长度、key |
| WQE | Work Queue Element | WR 在工作队列中的设备形式；具体格式由设备 / provider 决定 |
| SGE | Scatter/Gather Element | 一段本地内存：地址、长度、`lkey` |
| CQ | Completion Queue | 存放完成记录，可服务一个或多个 QP 的工作队列 |
| CQE / WC | Completion Queue Entry / Work Completion | 硬件完成记录，以及应用通过 Verbs 读到的完成信息（含成功或错误状态） |

这里的“Queue”指 **工作描述**（SQ、RQ）或 **完成记录**（CQ）的队列，与交换机里排队的 Packet Queue 毫无关系。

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

PD、key 与接收请求的更多定义可参阅 [NVIDIA RDMA Aware Networks Programming Guide](https://networking-docs.nvidia.com/doca/archive/3-5-0/rdma-aware-networks-programming-guide)。

## 3. 内存注册与访问权限

注册内存的基本形式为：

```c
ibv_reg_mr(pd, address, length, access_flags);
```

注册把一段内存与保护域关联起来，为 RNIC 建立地址转换，并记录允许的操作。传统注册会固定（pin）内存页；支持 **ODP（On-Demand Paging，按需分页）** 的实现可以按需调入页面，因此不能把所有 MR 都理解为永久固定的物理页。

访问权限可以分别允许本地写、远程读、远程写和远程原子操作。对普通 RDMA WRITE：

- **发送端** 需要本地源缓冲及其 `lkey`，还需要接收端共享的远端地址、可写长度和 `rkey`；
- **接收端 RNIC** 检查 MR 是否有效、访问是否越界、`rkey` 是否匹配、是否允许远程写。任何一项检查失败，都不会写入数据，操作失败（RC 下会把错误报告给发送端）。

两点提醒：

- `rkey` 是访问控制标识，不是加密密钥，也不能代替可信的连接建立和应用层授权。
- 在未完成的操作仍可能访问某块缓冲时，不能释放、注销它，也不能把它挪作他用。

参考：[`ibv_reg_mr`](https://man7.org/linux/man-pages/man3/ibv_reg_mr.3.html)。

## 4. 操作类型

以常见的 RC 为例：

| 操作 | 数据方向与目标 | 对端是否需要预先提交接收请求 | 对端应用能看到什么 |
|---|---|---|---|
| RDMA WRITE | 本地内存 → 发起端指定的远端地址（地址 + `rkey`） | 不需要 | 什么也没有：不产生完成记录 |
| RDMA READ | 指定的远端地址 → 本地内存 | 不需要 | 什么也没有 |
| SEND / RECEIVE | 数据进入接收端预先提交的接收缓冲；由接收端决定放在哪里 | 需要 | 一条接收完成记录 |
| WRITE WITH IMMEDIATE | 数据写入指定远端地址，同时携带 32 bit 的 immediate 值 | 需要，用于投递通知；数据仍写入 MR | 一条带 immediate 值的接收完成记录 |
| Atomic | 对受支持的远端位置执行 Compare-and-Swap 或 Fetch-and-Add | 不需要 | 什么也没有；发起端拿到原值 |

**One-sided（单边）** 操作（READ、WRITE、Atomic）：远端注册好内存并共享 key 以后，不必参与每一次传输。**Two-sided（双边）** 操作（SEND/RECEIVE）：两端都要提交工作请求。支持哪些操作取决于 QP 类型与设备能力。参考：[NVIDIA RDMA Aware Networks Programming User Manual](https://docs.nvidia.com/rdma-aware-networks-programming-user-manual-1-7.pdf)。

## 5. 传输服务类型

| 类型 | 连接方式 | 可靠性 | 典型操作 |
|---|---|---|---|
| RC — Reliable Connected | 一个 QP 只与一个远端 QP 通信 | 确认、重传、按序交付；出错时报告错误 | SEND、WRITE、READ、Atomic |
| UC — Unreliable Connected | 一对一 | 无确认、无重传；丢一个包就丢掉整条消息 | SEND、WRITE |
| UD — Unreliable Datagram | 一个 QP 可与多个对端通信 | 无确认；每条消息必须放进一个报文 | 只有 SEND |

还有其他类型（例如 XRC，以及 NVIDIA 的 Dynamically Connected）。本组笔记默认使用 RC。RC 提供的可靠性是 RC 传输服务的属性，而不是所有 RDMA 流量的属性。

## 6. QP 与连接建立

### 6.1 QP 状态

QP 并非只有两个队列，它还保存连接状态：远端 QP 号、包序号、路径和传输参数。RC QP 要经过几个状态才能开始传输数据：

```text
RESET → INIT → RTR（Ready to Receive）→ RTS（Ready to Send）
```

出错后 QP 进入错误状态，需要重置并重新建立连接。

### 6.2 控制路径与数据路径

应用可以用 RDMA_CM（librdmacm，负责解析 IP 地址并交换连接参数）建立通信上下文，也可以通过自己的通道（例如一个 TCP socket）交换参数。这里涉及三类信息：

- **连接参数：** 设备、地址、QP 号、路径与协商状态。
- **应用内存元数据：** 远端缓冲地址、长度、`rkey`。通常由应用自己的协议交换；建立连接并不会自动发布所有 MR。
- **数据路径：** 连接和内存准备好以后，RNIC 反复执行大量 RDMA 操作。

“CM”有歧义：**RDMA_CM** 是 RDMA 通信（连接）管理器，而 RoCE 的 **Congestion Management** 指拥塞管理，两者毫无关系。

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

`ibv_post_send()` 成功只表示请求已被接受，并不表示数据已经传完。应用通过 `ibv_poll_cq()` 轮询 CQ（或等待完成事件）获知结果，并且必须检查每条完成记录的状态。

- 发送侧是否产生完成记录，取决于 QP 配置以及 WR 是否设置了 *signaled*。未请求逐条完成的 WR，不会各自对应一个成功的 CQE。
- 完成之前，非 inline 的源缓冲必须保持有效且不被修改。以 *inline* 方式提交的数据会被复制进 WQE，因此其缓冲可以立即复用。参考：[`ibv_post_send`](https://man7.org/linux/man-pages/man3/ibv_post_send.3.html)。

有三件不同的事都可能被称为“完成”：

1. **本地操作完成：** 按所用传输与操作的完成语义判断，并且状态为成功。
2. **远端应用知道新数据已到：** 普通 WRITE 不会在目标端产生完成记录，需要 WRITE WITH IMMEDIATE、SEND 通知或明确的应用层同步协议。
3. **远端已经处理或持久化数据：** 传输完成并不能证明对端已消费数据、完成 GPU 计算或写入持久介质。

因此不能把 WRITE 画成“两端在同一时刻同时完成”。

## 8. RNR：接收端未就绪

SEND 或 WRITE WITH IMMEDIATE 需要目标端预先提交接收请求。如果没有可用的接收请求，目标端回复 **RNR（Receiver Not Ready）** 否定确认；发送端延迟后重试，重试次数用尽后操作失败。RNR 属于端点的接收工作资源不足——它不是 PFC，也不能靠增大交换机 Buffer 解决。应用必须提前提交接收请求，并持续补充。

## 9. GPUDirect RDMA

普通 RDMA 的端点是已注册的主机内存。**GPUDirect RDMA** 允许受支持的 RNIC 直接读写 GPU 内存，而不必经过主机内存中转；它可用于 InfiniBand，也可用于 RoCE。

```text
经过主机内存中转：GPU Memory ↔ Host Memory ↔ RNIC ↔ Network
GPUDirect RDMA：  GPU Memory ↔ RNIC ↔ Network
```

能否走直接路径，取决于 GPU、RNIC、驱动、内存注册方式和 PCIe 拓扑。数据传输完成也不能代替正确的 GPU 内存可见性与执行同步。参考：[NVIDIA GPUDirect RDMA](https://docs.nvidia.com/cuda/gpudirect-rdma/)。

## 10. 端点瓶颈：交换机不是唯一的瓶颈

在任何交换机队列堆积之前，端到端 RDMA 吞吐就可能受限于：

- 应用提交工作的速度、消息大小、批量策略、QP 数量和未完成请求的深度；
- CQ 轮询或事件处理，以及接收请求是否及时补充；
- RNIC 能力、PCIe 带宽、内存带宽和 NUMA 访问路径；
- GPU 与 RNIC 之间的 PCIe 路径，以及能否直接 DMA；
- 接收端处理能力、同步方式和应用层串行依赖。

这类问题通常表现为“很慢，但没有排队、没有 ECN、也没有 PFC”。网络侧原因见 [[roce-congestion-control_zh|IV.K.05 RoCE 拥塞控制]]；症状排查表见 [[roce-configuration-and-troubleshooting_zh|IV.K.06 RoCE 配置、部署验证与排障]]。

## 11. 常见误解

| 容易产生的理解 | 更准确的关系 |
|---|---|
| “Kernel Bypass 表示完全没有内核和 CPU” | 绕过的是逐次操作的数据路径；资源建立、控制和应用工作仍然存在 |
| “RDMA 的 Queue 就是交换机的 Queue” | SQ/RQ 存放工作描述，CQ 存放完成记录；交换机 Queue 排的是网络包 |
| “普通 WRITE 让两端应用都收到完成记录” | 目标端没有完成记录，需要 WRITE WITH IMMEDIATE、SEND 或应用协议来通知 |
| “提交了 WR 就等于传输完成” | 提交只是把请求排进队列；要检查完成记录及其状态 |
| “`rkey` 是一把密钥” | 它是访问标识，与地址范围和权限一起检查，不是加密 |
| “RDMA 总是可靠的” | RC 可靠；UC 和 UD 不可靠，RC 在重试用尽后同样会失败 |
