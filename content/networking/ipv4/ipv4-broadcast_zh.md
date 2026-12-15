---
title: "IV-B-03 IPv4 广播"
unlisted: true
permalink: network/ipv4_broadcast_zh
---

[[ipv4-broadcast_en|IV-B-03 English]] · [[networking/ipv4/index|IV-B IPv4 编址]] · [[network-overview_zh|IV-A-01 网络总览]]

**广播**（broadcast）是一条同时发给本地网络上所有设备的消息，就像办公室喇叭里的通知。这一篇讲广播用来做什么、硬件层（第 2 层）广播和 IPv4 广播有什么不同、广播能传多远，以及哪些协议靠它。子网广播地址的计算见[[ipv4-subnetting-and-cidr_zh#5. 更多网络地址与广播地址的例子|IV-B-02 子网划分第 5 节]]。IPv6 没有广播；它改用组播（发给一组人的消息）。

## 1. 广播解决什么问题

| 交付方式 | 发给谁 |
|---|---|
| Unicast（单播） | 一个目的地，像打一个电话 |
| Multicast（组播） | 报了名的一组接收者，像一个邮件列表 |
| Broadcast（广播） | **广播域**（广播能传到的范围）里的每一个人，像喇叭里的通知 |

广播通常用于“我还不知道该问谁，所以先问问附近的每一个人”。

广播发给整个范围，但 **不保证每台设备都会收到、读它或回答**。协议、设备的状态、隔离设置和防火墙都会起作用。

## 2. 二层广播与 IPv4 广播

| 类型 | 目的地址例子 | 含义 |
|---|---|---|
| Ethernet 广播，L2 | `ff:ff:ff:ff:ff:ff` | 发给整个本地网络的帧，通常只在一个 VLAN 里 |
| IPv4 定向（子网）广播，L3 | `192.168.1.255`，对应 `/24` | 发给某一个 IPv4 子网的广播 |
| IPv4 有限广播，L3 | `255.255.255.255` | 只在本地网络上的广播；路由器永远不转发它 |

在 Linux 上，`ip -4 addr` 在 `brd` 后面显示一个接口的子网广播地址，见[[linux-network-troubleshooting_zh#2. 一个只读观察练习|IV-J-01 排障第 2 节]]。

## 3. 广播能传多远

```mermaid
flowchart LR
    subgraph V10["VLAN 10：一个广播域"]
        H1["主机"] --- S1["交换机"] --- H2["主机"]
    end
    subgraph V20["VLAN 20：另一个广播域"]
        H3["主机"] --- S2["交换机"] --- H4["主机"]
    end
    S1 --- R["路由器 / 三层交换机"] --- S2
    R -.->|广播到此为止| X["其他网络、互联网"]
```

- Ethernet 广播会被复制到每个端口，但只在它自己的 VLAN 里，见 [[vlans-and-inter-vlan-routing_zh#1. VLAN 是什么|IV-G-01 VLAN 第 1 节]]和[[ethernet-switching-and-mac-tables_zh#3. 转发与泛洪|IV-C-04 交换第 3 节]]。
- 普通的 IP 路由不会把一个 VLAN 的 Ethernet 广播带进另一个 VLAN。
- 默认情况下，路由器不应该转发 IPv4 子网广播，除非有人专门设置让它转发；有限广播则永远不转发。

所以，广播从来不是“发给整个互联网”。参见 [RFC 919](https://www.rfc-editor.org/rfc/rfc919) 和 [RFC 2644](https://www.rfc-editor.org/rfc/rfc2644)。

## 4. 依赖广播的协议

| 协议 | 为什么要广播 | 广播类型 | 详见 |
|---|---|---|---|
| ARP | 电脑知道下一台设备的 IPv4 地址，但不知道它的硬件（MAC）地址 | Ethernet 广播；不是 IPv4 包 | [[arp-and-neighbor-table_zh#3. ARP 的作用范围\|IV-C-03 ARP 第 3 节]] |
| DHCP 发现 | 一台刚接入网络的电脑还没有地址，得先在附近找一台 DHCP 服务器 | 第一声“有人在吗？”以广播发出 | [[host-network-configuration-and-dhcp_zh#3. DHCP：自动领取配置\|IV-F-01 主机配置第 3 节]] |

因为广播只留在本地，在另一个子网里的 DHCP 服务器需要一个中间人（**中继**，relay），见 [[host-network-configuration-and-dhcp_zh#4. DHCP 中继|IV-F-01 DHCP 中继]]。

## 5. 易错点

| 常见的误解 | 实际是怎样 |
|---|---|
| “广播会传到整个网络，甚至互联网” | 广播只留在本地广播域里；路由器默认不转发广播 |
| “每台收到广播的设备都会回答” | 只有这条消息要找的设备才回答；设置和防火墙也可能把它挡住 |
