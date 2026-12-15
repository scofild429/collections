---
title: "IV-F-01 主机网络配置"
unlisted: true
permalink: network/host_network_configuration_and_dhcp_zh
---

[[host-network-configuration-and-dhcp_en|IV-F-01 English]] · [[networking/dhcp/index|IV-F DHCP]] · [[network-overview_zh|IV-A-01 网络总览]]

一台电脑要在网络上通信，先得有四项设置：地址、前缀、默认网关和 DNS 服务器。这一篇讲每一项是干什么的，以及电脑拿到它们的两种方式：手工填进去（**静态**），或者由 **DHCP** 自动发下来。主机发送时怎样使用它们，见 [[packet-delivery_zh|IV-C-05 数据包交付]] 和 [[dns-and-name-resolution_zh|IV-I-01 DNS 与名称解析]]；在 Linux 上怎样查看它们，见[[linux-network-troubleshooting_zh#2. 一个只读观察练习|IV-J-01 排障第 2 节]]。

## 1. 四项基本参数

| 参数 | 示例 | 回答的问题 | 详见 |
|---|---|---|---|
| IP Address | `192.168.1.100` | 我在这个接口上的地址是什么？ | [[ipv4-addresses_zh\|IV-B-01 IPv4 地址]] |
| Prefix / Subnet Mask | `/24` 或 `255.255.255.0` | 哪些地址在我自己的本地网络上？ | [[ipv4-subnetting-and-cidr_zh#2. CIDR 写法与前缀长度\|IV-B-02 子网划分 §2]] |
| Default Gateway | `192.168.1.1` | 没有更具体的路由对得上时，我把东西交给哪个路由器（出去的路）？ | [[routing-tables-and-route-selection_zh#3. 默认路由与默认网关\|IV-C-01 路由表 §3]] |
| DNS Server | `192.168.1.1` | 要把一个名字变成地址，我该问谁？ | [[dns-and-name-resolution_zh#4. 选择 DNS 服务器：resolv.conf 与搜索域\|IV-I-01 DNS §4]] |

DNS 服务器和网关可以是同一个地址，因为家用路由器常常也顺便转发 DNS 问题；也可以完全不同。DNS 服务器甚至可以在另一个子网里，只要有路由通到它，并且允许访问。

## 2. 静态配置

静态配置时，管理员手工填好每一项设置。比如一台集群里的计算机：

```text
IP Address:       10.20.0.10
Prefix:           /24
Default Gateway:  10.20.0.1
DNS Server:       10.10.0.53
```

服务器、路由器以及交换机的管理接口，常常需要永远不变的地址。这里 DNS 服务器在管理子网里，所以这台计算机还需要一条通往那个子网的路由，并且规则必须允许 DNS 查询。固定地址和 DHCP 范围怎样错开，属于[[site-network-design_zh#2. HPC 与 AI 集群的地址规划|IV-E-01 地址规划]]的内容。

## 3. DHCP：自动领取配置

DHCP（Dynamic Host Configuration Protocol，动态主机配置协议）让电脑自动拿到 IP 地址、掩码、网关、DNS 和其他设置，就像酒店前台发房卡。通常的第一次对话叫 **DORA**，取自它四个步骤的首字母：

```mermaid
sequenceDiagram
    participant C as 客户端
    participant S as DHCP Server
    C->>S: Discover：寻找服务器
    S-->>C: Offer：提供地址及配置
    C->>S: Request：请求使用该配置
    S-->>C: Acknowledge / ACK：确认租约
```

- 一台刚加入网络的电脑还没有地址，所以它的第一声“有人在吗？”通常以广播发给所有人，见[[ipv4-broadcast_zh#4. 依赖广播的协议|IV-B-03 IPv4 广播第 4 节]]。
- 它拿到的是一份 **租约**（lease）：地址是借给它一段时间的，之后要续借。
- 续租不一定重走全部四步，也不是每条 DHCP 消息都是广播。

每条消息带的地址和端口、续租计时器 T1 和 T2，以及为什么一台电脑能续租并不能证明新来的能得到回答，见[[dhcp-exchange-relay-and-scopes_zh#2. DORA 交互|IV-F-02 DHCP：交互过程、中继与作用域选择，第 2、3 节]]。

## 4. DHCP 中继

如果 DHCP 服务器在另一个子网里，通常由一个叫 **DHCP 中继**（DHCP relay）的中间人把请求转给它。路由器不会简单地把本地广播复制到每个网络。

```mermaid
flowchart LR
    C["VLAN 20 中的客户端"] -->|"广播 Discover"| R["DHCP 中继"]
    R -->|"单播给服务器"| S["其他子网中的 DHCP 服务器"]
```

中继把自己在这台电脑所在 VLAN 里的地址写进 `giaddr` 字段，服务器用它挑出正确的那组地址（**作用域**，scope），见[[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池|IV-F-02 DHCP 第 4 节]]。

## 5. 拿到租约不等于能通信

拿到地址只说明设置这一步成功了；之后网关、DNS、路由和防火墙仍然可能挡路。检查它们的顺序见[[linux-network-troubleshooting_zh#3. 按顺序缩小故障范围|IV-J-01 排障第 3 节]]。

| 常见的误解 | 实际是怎样 |
|---|---|
| “拿到 DHCP 租约就说明能上网” | 网关、DNS、路由和防火墙仍可能出问题 |
| “DNS 服务器必须就是网关” | 它们可以是同一个地址，也可以不同，甚至在不同子网里 |
