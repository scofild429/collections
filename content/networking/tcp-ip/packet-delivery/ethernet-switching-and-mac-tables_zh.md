---
title: "IV.B.06 以太网交换与 MAC 地址表"
unlisted: true
permalink: network/ethernet_switching_and_mac_tables_zh
---

[[ethernet-switching-and-mac-tables_en|IV.B.06 English]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 数据包转发]] · [[network-overview_zh|IV.B.01 网络总览]]

普通 Ethernet 交换机主要工作在 L2（数据链路层），根据 MAC 地址转发帧。本篇说明交换机怎样学习每个 MAC 所在的位置、怎样转发和泛洪帧，以及它与路由器有什么不同。VLAN 怎样划分交换机见 [[vlans-and-inter-vlan-routing_zh|IV.F.01 VLAN 与 VLAN 间路由]]；主机怎样得到要写进帧里的 MAC 见 [[arp-and-neighbor-table_zh|IV.B.05 ARP 与邻居表]]。

## 1. 学习：源 MAC 对应端口

交换机根据帧的 **Source MAC（源 MAC）**学习“哪个地址位于哪个入口端口”，形成 MAC Address Table，也常称 CAM Table（CAM = Content Addressable Memory，内容可寻址存储器）：

```text
VLAN 10，MAC 02:00:00:00:00:10 → Port 1
VLAN 10，MAC 02:00:00:00:00:20 → Port 5
```

帧的 VLAN 由它进入的端口决定，在 trunk 上则由它的 802.1Q 标签决定，见[[vlan-tagging-and-switch-ports_zh#2. 交换机如何在 VLAN 内转发|IV.F.03 VLAN 标签第 2 节]]。

## 2. 按目的 MAC 转发

转发时则查看 **Destination MAC（目的 MAC）**：

```mermaid
flowchart LR
    F["目的 MAC"] --> L["查询对应 VLAN 的 MAC 表"]
    L --> P["选择出口端口"] --> O["转发帧"]
```

这次查表是交换机对每个数据包所做的两类决策之一。另一类是 QoS 分类；两者背后的处理流水线、缓冲和队列见[[ethernet-switch-internals_zh#3. 解析与两类决策|IV.J.01 Ethernet 交换机内部第 3 节]]。

## 3. 转发与泛洪

| 目的 MAC | 交换机的处理 |
|---|---|
| 已在该 VLAN 的 MAC 表中 | 通常只发到相应端口 |
| 广播（`ff:ff:ff:ff:ff:ff`） | 向同一 VLAN 的其他转发端口泛洪 |
| 未知单播 | 向同一 VLAN 的其他转发端口泛洪 |

泛洪只在 VLAN 内进行；正因如此，一个 VLAN 才是一个广播域（[[ipv4-broadcast_zh#3. 广播能传多远|IV.A.03 IPv4 广播第 3 节]]）。

## 4. MAC 表与 ARP 表

MAC 表不是靠为每个 IP 查询 ARP 建立的。ARP 表在主机和路由器上，记录 IP → MAC；MAC 表在交换机上，记录 VLAN + MAC → 端口。两者解决不同的问题；发送一个包要用到的三张表对比见[[packet-delivery_zh#1. 三个问题，三张表|IV.B.07 数据包交付第 1 节]]。

经过普通二层交换机时，源、目的 MAC 不会被改写；路由器才会改写（见[[ip-forwarding-hop-by-hop_zh#2. 每经过一个路由器，什么会变化|IV.B.08 IP 逐跳转发第 2 节]]）。

## 5. 交换机与路由器

```text
Switch → MAC → L2 → 在同一个 LAN / VLAN 中转发 Ethernet Frame
Router → IP  → L3 → 在不同 IP 网络之间转发 Packet
```

## 6. 易错点

| 容易误解的说法 | 应如何理解 |
|---|---|
| “交换机的 ARP 表决定所有二层转发” | 普通二层转发依赖 MAC 表，ARP 表负责 IP 到 MAC 的映射 |
| “交换机像路由器一样改写 MAC 地址” | 普通二层交换机原样转发帧 |
