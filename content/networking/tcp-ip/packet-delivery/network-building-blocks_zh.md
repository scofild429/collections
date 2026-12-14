---
title: "IV.B.02 网络基本组成：设备、分层、封装与端口"
unlisted: true
permalink: network/network_building_blocks_zh
---

[[network-building-blocks_en|IV.B.02 English]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 数据包转发]] · [[network-overview_zh|IV.B.01 网络总览]]

[[networking/index|IV.–.– 网络笔记]]中的其他篇目都依赖几项基础知识：网络由哪些设备组成，数据怎样分层，每一层怎样封装上一层的数据，端口怎样选中主机上的应用。本篇把这些基础集中讲一遍。示例地址遵循[[network-overview_zh#1. 范围与示例约定|IV.B.01 共用示例约定]]。

## 1. 网络由什么组成

网络让设备能够交换数据。电脑访问网站、手机访问家里的存储设备、计算节点读取存储服务器，本质上都需要把数据送到另一个设备，再收到回应。

先看一个家庭网络：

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

路由器朝向运营商的一侧是 WAN 侧。

| 名称 | 先这样理解 | 详见 |
|---|---|---|
| Host，主机 | 发送或接收数据的设备，例如电脑、手机、服务器 | |
| Interface，网络接口 | 设备连接网络的入口或出口，例如有线网卡、无线网卡、虚拟接口 | |
| NIC，网络接口卡 | 实现网络连接的硬件，日常也叫网卡 | |
| LAN，局域网 | 家庭、办公室等本地范围的网络 | |
| WAN，广域网 | 连接更大范围网络的网络；家庭设备上的 WAN 口通常朝向运营商 | |
| Switch，交换机 | 在同一个二层网络内，根据 MAC 地址转发数据帧（L2） | [[ethernet-switching-and-mac-tables_zh\|IV.B.06 以太网交换]] |
| Router，路由器 | 在不同 IP 网络之间，根据目标 IP 和路由表转发数据包（L3） | [[ip-forwarding-hop-by-hop_zh\|IV.B.08 IP 逐跳转发]] |
| AP，无线接入点 | 让 Wi-Fi 设备接入本地网络 | |
| ISP，互联网服务提供商 | 把用户网络连接到互联网的运营商 | [[internet-routing-isps-as-and-bgp_zh\|IV.C.03 互联网路由]] |
| Internet，互联网 | 大量独立管理的网络互相连接形成的全球网络 | [[internet-routing-isps-as-and-bgp_zh#2. 自治系统与 ASN\|IV.C.03 自治系统]] |

家里的“无线路由器”经常把路由器、交换机、无线接入点、DHCP、NAT 和防火墙装在一个盒子里。**物理上是同一个设备，不代表这些功能是同一个概念**；每项功能都有自己的笔记：[[host-network-configuration-and-dhcp_zh|IV.E.01 DHCP]]、[[nat-and-pat_zh|IV.C.02 NAT]]、[[firewalls-and-dmz_zh|IV.G.01 防火墙]]。

## 2. 分层

分层让不同协议各自处理一部分问题。先认识下面几层即可，不必背完整的 OSI 七层模型：

| 层次 | 主要信息 | 数据单位 / 作用 |
|---|---|---|
| 应用层 | 网站请求、DNS 查询等 | 应用要表达的内容 |
| 传输层，L4 | TCP / UDP、源端口、目的端口 | TCP Segment（段）或 UDP Datagram（数据报） |
| 网络层，L3 | 源 IP、目的 IP | IP Packet（数据包），用于跨网络寻址 |
| 数据链路层，L2 | 源 MAC、目的 MAC | Ethernet Frame（帧），用于当前二层网络中的交付 |
| 物理层，L1 | 电信号、光信号、无线信号等 | 把比特传到下一设备 |

MAC（Media Access Control）地址是 Ethernet 等二层网络使用的地址，常写成 `02:00:00:00:00:20` 这样的六组十六进制数字。IP 地址见 [[ipv4-addresses_zh|IV.A.01 IPv4 地址]]。

## 3. 封装

发送时，应用数据自上而下逐层加上各层的头部；接收端再逐层解析，把数据交给应用。以 TCP 为例：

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

笔记中提到“包”时通常指 IP 包，“帧”指 Ethernet 帧；两者属于不同层。IP 头部和 Ethernet 头部中的“目的地”含义不同，这正是路由器在每一跳都要重新封装帧的原因：规则见 [[packet-delivery_zh#3. 远程通信的第一跳|IV.B.07 数据包交付第 3 节]]，路由器改写哪些字段见 [[ip-forwarding-hop-by-hop_zh#2. 每经过一个路由器，什么会变化|IV.B.08 IP 逐跳转发第 2 节]]。

## 4. 端口、TCP 与 UDP

IP 帮助找到目标网络接口，TCP/UDP Port（端口）帮助操作系统把数据交给相应服务或通信端点。一台机器可以同时运行多个应用：

| 地址与端口示例 | 常见含义 |
|---|---|
| `192.168.1.20:22`，TCP | SSH 远程登录服务 |
| `192.168.1.20:443`，TCP | HTTPS 网站服务 |
| `192.168.1.1:53`，UDP 或 TCP | DNS 服务 |

- 冒号后的数字是端口号，不是 IP 地址的一部分。
- TCP 和 UDP 各有自己的端口空间。
- 客户端也有源端口，通常由系统临时选择。正是端口让 NAT 能让许多主机共享一个公网地址，见 [[nat-and-pat_zh#3. PAT：多台主机共享一个地址|IV.C.02 PAT]]。
- 端口用途可以自定义，上表是常见约定。

| 协议 | 提供什么 |
|---|---|
| TCP（Transmission Control Protocol） | 可靠、有序的字节流 |
| UDP（User Datagram Protocol） | 以数据报方式发送；协议本身不保证可靠到达或顺序 |

HTTPS 也可以通过使用 UDP 的 QUIC 传输；这些笔记中的 HTTPS 例子统一按 TCP 理解即可。查看哪个进程在监听哪个端口用 `ss`，见 [[linux-network-troubleshooting_zh#1. 按层次的常用命令|IV.I.01 排障第 1 节]]。找到并结束占用端口的进程，见[[linux-processes-and-ports_zh#2. 哪个进程占用了端口|VII.E.04 进程与端口第 2 节]]。
