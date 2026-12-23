---
title: "IV-C-03 以太网交换"
unlisted: true
permalink: network/ethernet_switching_and_mac_tables_zh
---

[[ethernet-switching-and-mac-tables_en|IV-C-03 English]] · [[networking/packet-delivery/index|IV-C 数据包转发]] · [[network-overview_zh|IV-A-01 网络总览]]

**交换机**（switch）就是那个有许多插口、把本地网络里的设备连在一起的盒子。普通的 Ethernet 交换机工作在第 2 层（本地网络这一层），按硬件（MAC）地址转发数据。

这一篇讲交换机怎样学会哪个设备在哪个插口（**端口**，port）后面、它怎样转发或复制（**泛洪**，flood）帧，以及它和路由器有什么不同。VLAN 怎样划分交换机见 [[vlans-and-inter-vlan-routing_zh|IV-E-01 VLAN 与 VLAN 间路由]]；主机怎样得到要写进帧里的 MAC 见 [[arp-and-neighbor-table_zh|IV-C-02 ARP 与邻居表]]。

## 1. 学习：源 MAC 对应端口

交换机记下每个进来的帧的 **发送方 MAC**（源 MAC），由此学会“哪个地址在哪个端口后面”，就像前台记住每个人是从哪间办公室走出来的。结果就是 MAC 地址表，也常叫 CAM 表（CAM = Content Addressable Memory，内容可寻址存储器）：

```text
VLAN 10，MAC 02:00:00:00:00:10 → Port 1
VLAN 10，MAC 02:00:00:00:00:20 → Port 5
```

帧属于哪个 VLAN，由它进来的端口决定；在承载多个 VLAN 的链路（**trunk**）上，则由它的 802.1Q 标签（tag）决定，见[[vlan-tagging-and-switch-ports_zh#2. 交换机如何在 VLAN 内转发|IV-E-02 VLAN 标签第 2 节]]。

## 2. 按目的 MAC 转发

要把帧转发出去，交换机看的是 **目的 MAC**：

```mermaid
flowchart LR
    F["目的 MAC"] --> L["查询对应 VLAN 的 MAC 表"]
    L --> P["选择出口端口"] --> O["转发帧"]
```

这次查表是交换机对每个包做的两个决定之一。另一个是 QoS 分类（决定它的优先级）。这两个决定，以及它们背后的处理步骤、缓冲和队列，见[[ethernet-switch-internals_zh#3. 解析与两类决策|IV-K-01 Ethernet 交换机内部第 3 节]]。

## 3. 转发与泛洪

| 目的 MAC | 交换机怎么做 |
|---|---|
| 已在这个 VLAN 的 MAC 表里 | 通常只从那一个端口发出去 |
| 广播（`ff:ff:ff:ff:ff:ff`） | 复制到这个 VLAN 的所有其他端口（泛洪） |
| 一个它还没学到的单一地址 | 复制到这个 VLAN 的所有其他端口（泛洪） |

泛洪只在 VLAN 里面进行；正因为这样，一个 VLAN 才是一个广播域（[[ipv4-broadcast_zh#3. 广播能传多远|IV-B-03 IPv4 广播第 3 节]]）。

## 4. MAC 表与 ARP 表

MAC 表不是靠对每个 IP 地址跑一遍 ARP 建起来的。ARP 表在电脑和路由器上，把 IP 对上 MAC；MAC 表在交换机上，把 VLAN + MAC 对上端口。它们解决的是不同的问题。发一个包要用到的三张表对比见[[packet-delivery_zh#1. 三个问题，三张表|IV-C-04 数据包交付第 1 节]]。

经过普通交换机时，发送方和目的 MAC 都不会变；路由器才会改它们（见[[ip-forwarding-hop-by-hop_zh#2. 每经过一个路由器，什么会变化|IV-C-05 IP 逐跳转发第 2 节]]）。

## 5. 交换机与路由器

```text
Switch → MAC → L2 → 在同一个 LAN / VLAN 中转发 Ethernet Frame
Router → IP  → L3 → 在不同 IP 网络之间转发 Packet
```

## 6. 易错点

| 常见的误解 | 实际是怎样 |
|---|---|
| “交换机靠 ARP 表转发帧” | 普通交换机用的是 MAC 表；ARP 表是把 IP 地址和 MAC 对起来的 |
| “交换机像路由器一样改写 MAC 地址” | 普通交换机把帧原样转发出去 |
