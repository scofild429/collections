---
title: "IV.A.03 IPv4 广播与广播域"
unlisted: true
permalink: network/ipv4_broadcast_zh
---

[[ipv4-broadcast_en|IV.A.03 English]] · [[networking/tcp-ip/ipv4/index|IV.A.00 IPv4 编址]] · [[network-overview_zh|IV.B.01 网络总览]]

本篇说明广播用来做什么、二层广播与 IPv4 广播的区别、广播能传多远，以及哪些协议依赖广播。子网广播地址的计算见[[ipv4-subnetting-and-cidr_zh#5. 更多网络地址与广播地址的例子|IV.A.02 子网划分第 5 节]]。IPv6 没有广播，改用组播。

## 1. 广播解决什么问题

| 交付方式 | 发给谁 |
|---|---|
| Unicast（单播） | 单个目的地址 |
| Multicast（组播） | 某个接收组 |
| Broadcast（广播） | 一个广播域内的所有接收者 |

广播常用于“我还不知道具体应该找谁，先在本地询问”。

广播意味着向整个范围发送，**不保证所有设备都会收到、处理或回应**。协议、设备状态、隔离策略和防火墙都会影响结果。

## 2. 二层广播与 IPv4 广播

| 类型 | 目的地址例子 | 含义 |
|---|---|---|
| Ethernet 广播，L2 | `ff:ff:ff:ff:ff:ff` | 向同一二层广播域发送帧，通常局限于同一 VLAN |
| IPv4 子网定向广播，L3 | `192.168.1.255`，对应 `/24` | 向指定 IPv4 子网广播 |
| IPv4 有限广播，L3 | `255.255.255.255` | 向本地链路广播，路由器不转发 |

在 Linux 上，`ip -4 addr` 输出中 `brd` 后面就是接口的子网定向广播地址，见[[linux-network-troubleshooting_zh#2. 一个只读观察练习|IV.I.01 排障第 2 节]]。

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

- Ethernet 广播只在自己的 VLAN 内泛洪，见 [[vlans-and-inter-vlan-routing_zh#1. VLAN 是什么|IV.F.01 VLAN 第 1 节]]和[[ethernet-switching-and-mac-tables_zh#3. 转发与泛洪|IV.B.06 交换第 3 节]]。
- 普通 IP 路由不会把一个 VLAN 的 Ethernet 广播原样转发到另一个 VLAN。
- IPv4 子网定向广播在路由器上应默认禁止转发，除非明确配置允许；有限广播则永远不转发。

因此，广播不是“向整个互联网发送”。参见 [RFC 919](https://www.rfc-editor.org/rfc/rfc919) 和 [RFC 2644](https://www.rfc-editor.org/rfc/rfc2644)。

## 4. 依赖广播的协议

| 协议 | 为什么要广播 | 广播类型 | 详见 |
|---|---|---|---|
| ARP | 主机知道下一跳的 IPv4 地址，但不知道它的 MAC | Ethernet 广播，不是 IPv4 包 | [[arp-and-neighbor-table_zh#3. ARP 的作用范围\|IV.B.05 ARP 第 3 节]] |
| DHCP 发现 | 主机刚接入网络、还没有地址，需要先在本地寻找 DHCP 服务器 | 初始发现使用广播 | [[host-network-configuration-and-dhcp_zh#3. DHCP：自动领取配置\|IV.E.01 主机配置第 3 节]] |

由于广播只在本地，DHCP 服务器位于其他子网时需要中继，见 [[host-network-configuration-and-dhcp_zh#4. DHCP 中继|IV.E.01 DHCP 中继]]。

## 5. 易错点

| 容易误解的说法 | 应如何理解 |
|---|---|
| “广播会发到整个网络甚至互联网” | 广播局限于本地广播域；路由器默认不转发广播 |
| “收到广播的设备都会回应” | 只有协议适用的设备才回应；策略和防火墙也可能抑制回应 |
