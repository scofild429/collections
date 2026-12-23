---
title: "IV-C-02 ARP 与邻居表"
unlisted: true
permalink: network/arp_and_neighbor_table_zh
---

[[arp-and-neighbor-table_en|IV-C-02 English]] · [[networking/packet-delivery/index|IV-C 数据包转发]] · [[network-overview_zh|IV-A-01 网络总览]]

电脑选好了下一个要交给的设备（**下一跳**，next hop）之后，还得知道这个设备的硬件地址，也就是它的 **MAC 地址**，才能把数据送上线路。这就像知道一位同事的名字，却不知道这位同事坐在哪张桌子。**ARP** 就是电脑用来打听这个地址的办法。

这一篇讲 ARP 怎样找到这个地址、它的作用范围有多大，以及怎样在 Linux 上读已知邻居的清单（**邻居表**，neighbor table）。选择下一跳见 [[routing-tables-and-route-selection_zh|IV-C-01 路由表与路由选择]]；完整的发送顺序见 [[packet-delivery_zh|IV-C-04 数据包交付]]。IPv6 用邻居发现协议（NDP）代替 ARP，本篇以 IPv4 为准。

## 1. 确定下一跳后，还需要 MAC

Ethernet 要发一个帧，需要目的 MAC 地址；光知道 IP 地址不够。在常见的 IPv4 网络上，电脑先查路由，再到它的邻居表（IPv4 里常叫 ARP 表）里找 **下一跳的 IP → MAC 对应关系**。

| 选中的路由 | 需要哪个下一跳的 MAC |
|---|---|
| 目标就在本地网络上（直连路由） | 目标电脑本身 |
| 要经过网关 | 网关，而不是远处的目标 |

## 2. ARP 交换过程

如果电脑手里还没有一条能用的记录，它就发一个 ARP（Address Resolution Protocol，地址解析协议）请求：“谁有这个 IP 地址？”一旦有了记录，它就不会每发一个包都再问一遍。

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

- ARP 请求通常是发给整个本地网络的广播（目的 MAC `ff:ff:ff:ff:ff:ff`），交换机把它复制到同一个 VLAN 里所有其他端口。
- 正常情况下只有拥有这个 IP 地址的设备回答；不过在代理 ARP 这类特殊设置下，也可能由别的设备替它回答。
- ARP 回答通常直接发回给提问的那一方。
- **ARP 请求直接装在 Ethernet 帧里传送；它不是发往子网广播地址（比如 `192.168.1.255`）的 IPv4 包。** 两种广播的对比见[[ipv4-broadcast_zh#2. 二层广播与 IPv4 广播|IV-B-03 IPv4 广播第 2 节]]。
- ARP 只在本地网络里起作用：**它从不跨越互联网去查一台远方服务器的 MAC。**

## 4. 读懂邻居表

```bash
ip neigh
```

一条典型记录：

```text
192.168.1.1 dev wlan0 lladdr 02:00:00:00:00:01 REACHABLE
```

`lladdr` 后面的值就是硬件（MAC）地址。

| 状态 | 含义 |
|---|---|
| `REACHABLE` | 这个对应关系最近确认过 |
| `STALE` | 这条记录下次用到时要再确认一下；不等于网络断了 |
| `INCOMPLETE` 或 `FAILED` | ARP 请求还没得到回答，或者根本没人回答 |

如果最近没有通信，你期待的那条记录可能根本就不在表里。

## 5. 易错点

| 常见的误解 | 实际是怎样 |
|---|---|
| “ARP 去查远方网站的 MAC” | ARP 找的是本地网络上的下一跳；对远方的目标，通常就是网关 |
| “ARP 广播就是发往子网广播地址的 IP 包” | ARP 用的是本地网络的广播帧，不装在 IPv4 里 |
| “STALE 表示邻居连不上” | 它只表示这条记录要再确认一下 |
| “电脑每发一个包之前都要广播一次 ARP” | 存着的记录还有效时，会直接拿来用 |
