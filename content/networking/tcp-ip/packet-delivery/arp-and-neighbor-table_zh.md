---
title: "IV.B.05 ARP 与邻居表"
unlisted: true
permalink: network/arp_and_neighbor_table_zh
---

[[arp-and-neighbor-table_en|IV.B.05 English]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 数据包转发]] · [[network-overview_zh|IV.B.01 网络总览]]

路由表选出下一跳之后，主机还要知道这个下一跳的 MAC 地址，才能发送 Ethernet 帧。本篇说明 ARP 怎样找到它、ARP 能作用多远，以及怎样在 Linux 上读邻居表。选择下一跳见 [[routing-tables-and-route-selection_zh|IV.B.03 路由表与路由选择]]；完整的发送顺序见 [[packet-delivery_zh|IV.B.07 数据包交付]]。IPv6 用邻居发现协议（NDP）代替 ARP，本篇以 IPv4 为准。

## 1. 确定下一跳后，还需要 MAC

Ethernet 真正发送帧时需要目的 MAC 地址，仅知道 IP 还不够。在常见 IPv4 Ethernet 网络上，系统先查路由，再查询 Neighbor Table（邻居表，IPv4 中常称 ARP 表），找到**本地下一跳的 IP → MAC 映射**。

| 选中的路由 | 需要谁的 MAC |
|---|---|
| 直连（On-Link）路由 | 目标主机本身 |
| 经网关 | 网关，而不是远端目标 |

## 2. ARP 交换过程

若缓存没有可用记录，就发送 ARP（Address Resolution Protocol，地址解析协议）请求；若已有可用记录，通常不必为每个包重新广播。

```mermaid
sequenceDiagram
    participant PC as 电脑 192.168.1.100
    participant ALL as 同一 VLAN 中的所有设备
    participant PEER as 对端 192.168.1.20
    PC->>ALL: 谁拥有 192.168.1.20？（发往 ff:ff:ff:ff:ff:ff）
    PEER-->>PC: 192.168.1.20 的 MAC 是 02:00:00:00:00:20（单播）
    Note over PC: 记录写入邻居表
```

## 3. ARP 的作用范围

- ARP Request 通常用二层广播（目的 MAC `ff:ff:ff:ff:ff:ff`），交换机把它扩散到同一 VLAN 的其他转发端口。
- 正常情况下只有拥有该 IP 的设备回答，代理 ARP 等特殊配置下也可能由其他设备代答。
- ARP Reply 通常单播回复请求者。
- **ARP Request 直接封装在 Ethernet 帧中，不是发往子网广播地址（例如 `192.168.1.255`）的 IPv4 包。** 两种广播的区别见[[ipv4-broadcast_zh#2. 二层广播与 IPv4 广播|IV.A.03 IPv4 广播第 2 节]]。
- ARP 的作用范围是本地二层网络，**不是跨互联网查询远程服务器的 MAC**。

## 4. 读懂邻居表

```bash
ip neigh
```

一条典型记录：

```text
192.168.1.1 dev wlan0 lladdr 02:00:00:00:00:01 REACHABLE
```

`lladdr` 后面是二层地址。

| 状态 | 含义 |
|---|---|
| `REACHABLE` | 映射最近得到过确认 |
| `STALE` | 缓存需要重新确认，不等于已经断网 |
| `INCOMPLETE` 或 `FAILED` | 邻居解析尚未完成或失败 |

没有近期通信时，邻居表也可能没有你期待的条目。

## 5. 易错点

| 容易误解的说法 | 应如何理解 |
|---|---|
| “ARP 查询远程网站的 MAC” | ARP 查询的是本地下一跳；远程访问时通常查询网关 MAC |
| “ARP 广播就是向子网广播地址发 IP 包” | ARP 直接使用二层广播帧，不封装为 IPv4 包 |
| “STALE 表示邻居不可达” | 它只表示这条记录需要重新确认 |
| “每发一个包都要先广播 ARP” | 已有可用缓存时会直接使用 |
