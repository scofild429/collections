---
title: "IV-A-02 网络基本组成"
unlisted: true
permalink: network/network_building_blocks_zh
---

[[network-building-blocks_en|IV-A-02 English]] · [[networking/network-basics/index|IV-A 网络基础]] · [[network-overview_zh|IV-A-01 网络总览]]

[[networking/index|IV 网络笔记]]里的每一篇都要用到几项基础知识：网络由哪些设备组成，数据怎样分层，每一层怎样把上一层包起来（像信封套信封），以及端口怎样在一台机器上选中正确的程序。这一篇把这些基础讲一遍。示例地址遵循[[network-overview_zh#1. 范围与示例约定|IV-A-01 共用示例约定]]。

## 1. 网络由什么组成

网络让设备能互相交换数据。电脑打开一个网站、手机连上家里的存储盒、集群里的计算机从存储服务器读数据：每件事都要把数据送到另一台设备，再收到回复。

一个家庭网络：

```mermaid
flowchart LR
    L["电脑"] --- SW["交换机 / Wi-Fi 接入点"]
    P["手机"] --- SW
    SW --- R["家庭路由器"]
    R --- ISP["ISP"] --- I["Internet"] --- S["服务器"]
    subgraph LAN["本地网络 LAN"]
        L
        P
        SW
    end
```

路由器朝向你的网络服务商的那一侧，叫 WAN 侧。

| 名称 | 可以把它想成 | 详见 |
|---|---|---|
| Host，主机 | 发送或接收数据的设备：电脑、手机或服务器 | |
| Interface，网络接口 | 设备连到网络的一个接口：一个网线插口、一块 Wi-Fi 网卡，或者用软件做出来的虚拟接口 | |
| NIC（Network Interface Card），网卡 | 提供网络连接的硬件 | |
| LAN（Local Area Network），局域网 | 家里、办公室或类似小范围里的网络 | |
| WAN（Wide Area Network），广域网 | 覆盖更大范围的网络；家用路由器的 WAN 口通常连到网络服务商 | |
| Switch，交换机 | 在一个本地网络里按硬件（MAC）地址传数据（第 2 层，L2） | [[ethernet-switching-and-mac-tables_zh\|IV-C-04 以太网交换]] |
| Router，路由器 | 在不同 IP 网络之间传数据，依据是目标 IP 地址和它的路由清单（第 3 层，L3） | [[ip-forwarding-hop-by-hop_zh\|IV-C-06 IP 逐跳转发]] |
| AP（Access Point），无线接入点 | 让 Wi-Fi 设备接入本地网络 | |
| ISP（Internet Service Provider），网络服务商 | 把你的网络连到互联网的服务商 | [[internet-routing-isps-as-and-bgp_zh\|IV-D-03 互联网路由]] |
| Internet，互联网 | 由许多各自运营的网络连在一起组成的全球网络 | [[internet-routing-isps-as-and-bgp_zh#2. 自治系统与 ASN\|IV-D-03 自治系统]] |

家里的“无线路由器”通常把路由器、交换机、Wi-Fi 接入点、DHCP、NAT 和防火墙塞进一个盒子。**装在一个盒子里不代表它们是同一样东西**：它们是不同的工作，各有各的笔记：[[host-network-configuration-and-dhcp_zh|IV-F-01 DHCP]]、[[nat-and-pat_zh|IV-D-02 NAT]]、[[firewalls-and-dmz_zh|IV-H-01 防火墙]]。

## 2. 分层

网络被分成几层，这样每一套规则（每个 **协议**，protocol）只需要处理问题的一部分。想想邮政系统：信的内容、信封上的地址和送信的卡车是互不相干的几件事。下面这五层就够用了；你不必去学完整的 OSI 七层模型：

| 层次 | 主要信息 | 数据单位 / 作用 |
|---|---|---|
| 应用层 | 网页请求、DNS 查询…… | 程序想说的话 |
| 传输层，L4 | TCP / UDP、发送方和接收方端口 | TCP Segment（段）或 UDP Datagram（数据报） |
| 网络层，L3 | 发送方和接收方 IP 地址 | IP Packet（数据包），可以跨网络寄到任何地方 |
| 数据链路层，L2 | 发送方和接收方 MAC 地址 | Ethernet Frame（帧），只在当前这个本地网络里送 |
| 物理层，L1 | 电、光或无线电信号 | 把原始的比特送到下一台设备 |

MAC（Media Access Control）地址是 Ethernet 及类似本地网络用的硬件地址。它写成六对十六进制数字，比如 `02:00:00:00:00:20`。IP 地址见 [[ipv4-addresses_zh|IV-B-01 IPv4 地址]]。

## 3. 封装

**封装**（encapsulation）就是打包。发出去时，每一层给数据加一个 **头部**（header，一张写着它的地址和说明的标签），把数据装进自己的信封。接收方一层层拆开信封，把数据交给程序。以 TCP 为例：

```text
Ethernet Frame
┌──────────────────────────────────────────────┐
│ Source MAC / Destination MAC                 │
│  ┌────────────────────────────────────────┐  │
│  │ IP Packet: Source IP / Destination IP  │  │
│  │  ┌──────────────────────────────────┐  │  │
│  │  │ TCP: Source Port / Dest Port     │  │  │
│  │  │ Application Data                 │  │  │
│  │  └──────────────────────────────────┘  │  │
│  └────────────────────────────────────────┘  │
└──────────────────────────────────────────────┘
```

这些笔记里，“包”通常指 IP 包，“帧”指 Ethernet 帧；它们属于不同的层。IP 头部写着最终目的地，而 Ethernet 头部只写路上的下一台设备。所以路由器每一步（**跳**，hop）都要做一个新帧，就像每到一个分拣中心就把信装进一个新信封。规则见 [[packet-delivery_zh#3. 远程通信的第一跳|IV-C-05 数据包交付第 3 节]]，路由器改写哪些字段见 [[ip-forwarding-hop-by-hop_zh#2. 每经过一个路由器，什么会变化|IV-C-06 IP 逐跳转发第 2 节]]。

## 4. 端口、TCP 与 UDP

IP 地址用来找到正确的机器（严格说，是机器上正确的网络接口）。TCP/UDP **端口**（port）告诉操作系统，这台机器上哪个程序收这些数据。如果 IP 地址是一栋楼的门牌号，端口就是房间号。一台机器可以同时运行许多程序：

| 地址与端口 | 常见含义 |
|---|---|
| `192.168.1.20:22`，TCP | SSH 远程登录 |
| `192.168.1.20:443`，TCP | 安全网站（HTTPS） |
| `192.168.1.1:53`，UDP 或 TCP | DNS（查名字） |

- 冒号后面的数字是端口，不是 IP 地址的一部分。
- TCP 和 UDP 各有自己一套独立的端口号。
- 发起对话的那台机器也用一个端口，通常是系统临时挑的。正是端口让 NAT 能让许多设备共用一个公网地址，见 [[nat-and-pat_zh#3. PAT：多台主机共享一个地址|IV-D-02 PAT]]。
- 端口可以改；上表是通常的选择。

| 协议 | 提供什么 |
|---|---|
| TCP（Transmission Control Protocol） | 可靠的连接：所有东西都按顺序送到，像打电话 |
| UDP（User Datagram Protocol） | 一条条独立的消息，像明信片：UDP 本身既不保证送到，也不保证按顺序 |

HTTPS 也可以跑在使用 UDP 的 QUIC 上；这些笔记里的 HTTPS 例子都按 TCP 来理解。要看哪个程序在监听哪个端口，用 `ss`，见 [[linux-network-troubleshooting_zh#1. 按层次的常用命令|IV-J-01 排障第 1 节]]。找到并停掉占着某个端口的程序，见[[linux-processes-and-ports_zh#2. 哪个进程占用了端口|VII-E-04 进程与端口第 2 节]]。
