---
title: "IV.E.01 主机网络配置：静态地址与 DHCP"
unlisted: true
permalink: network/host_network_configuration_and_dhcp_zh
---

[[host-network-configuration-and-dhcp_en|IV.E.01 English]] · [[networking/site-networks/dhcp/index|IV.E.00 DHCP]] · [[network-overview_zh|IV.B.01 网络总览]]

主机开始通信之前，需要四项配置：地址、前缀、默认网关和 DNS 服务器。本篇说明每一项的作用，以及主机获得它们的两种方式：静态配置和 DHCP。主机发送时怎样使用这些参数，见 [[packet-delivery_zh|IV.B.07 数据包交付]] 和 [[dns-and-name-resolution_zh|IV.H.01 DNS 与名称解析]]；在 Linux 上怎样查看它们，见[[linux-network-troubleshooting_zh#2. 一个只读观察练习|IV.I.01 排障第 2 节]]。

## 1. 四项基本参数

| 参数 | 示例 | 回答的问题 | 详见 |
|---|---|---|---|
| IP Address | `192.168.1.100` | 这个接口使用哪个地址？ | [[ipv4-addresses_zh\|IV.A.01 IPv4 地址]] |
| Prefix / Subnet Mask | `/24` 或 `255.255.255.0` | 本地直连子网的地址范围是什么？ | [[ipv4-subnetting-and-cidr_zh#2. CIDR 写法与前缀长度\|IV.A.02 子网划分 §2]] |
| Default Gateway | `192.168.1.1` | 没有更具体路由时，交给哪个路由器？ | [[routing-tables-and-route-selection_zh#3. 默认路由与默认网关\|IV.B.03 路由表 §3]] |
| DNS Server | `192.168.1.1` | 应向谁查询域名对应的地址？ | [[dns-and-name-resolution_zh#4. 选择 DNS 服务器：resolv.conf 与搜索域\|IV.H.01 DNS §4]] |

DNS 和网关可以使用同一个地址，因为家庭路由器可能兼任 DNS 转发器；也可以完全不同。DNS 服务器甚至可以位于其他子网，只要存在可用路由和访问权限。

## 2. 静态配置

静态配置由管理员明确指定参数。例如计算节点：

```text
IP Address:       10.20.0.10
Prefix:           /24
Default Gateway:  10.20.0.1
DNS Server:       10.10.0.53
```

服务器、路由器接口和交换机管理接口经常需要稳定地址。这里 DNS 位于管理子网，因此计算节点还需要到管理子网的路由和允许 DNS 查询的策略。静态地址与 DHCP 范围怎样错开，属于[[site-network-design_zh#2. HPC 与 AI 集群的地址规划|IV.D.01 地址规划]]的内容。

## 3. DHCP：自动领取配置

DHCP（Dynamic Host Configuration Protocol，动态主机配置协议）让主机自动获得 IP、掩码、网关、DNS 等参数。典型的首次获取过程叫 **DORA**：

```mermaid
sequenceDiagram
    participant C as 客户端
    participant S as DHCP Server
    C->>S: Discover：寻找服务器
    S-->>C: Offer：提供地址及配置
    C->>S: Request：请求使用该配置
    S-->>C: Acknowledge / ACK：确认租约
```

- 客户端刚加入网络、还没有可用地址时，初始发现通常通过广播完成，见[[ipv4-broadcast_zh#4. 依赖广播的协议|IV.A.03 IPv4 广播第 4 节]]。
- 得到的是有期限的 **Lease（租约）**，客户端之后需要续租。
- 续租不一定重新走完整四步，也不是每条 DHCP 消息都必须广播。

每条消息的地址和端口、续租计时器 T1 和 T2，以及为什么一台主机能续租并不证明新客户端能得到服务，见[[dhcp-exchange-relay-and-scopes_zh#2. DORA 交互|IV.E.02 DHCP：交互过程、中继与作用域选择，第 2、3 节]]。

## 4. DHCP 中继

如果 DHCP 服务器在其他子网，通常由 DHCP Relay（中继）把请求转交给服务器。路由器并不是直接把本地广播扩散到所有网络。

```mermaid
flowchart LR
    C["VLAN 20 中的客户端"] -->|"广播 Discover"| R["DHCP 中继"]
    R -->|"单播给服务器"| S["其他子网中的 DHCP 服务器"]
```

中继把自己在客户端所在 VLAN 中的地址写进 `giaddr` 字段，服务器据此选择作用域，见[[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池|IV.E.02 DHCP 第 4 节]]。

## 5. 拿到租约不等于能通信

主机成功拿到地址，只代表配置这一步完成；网关、DNS、路由和防火墙仍可能影响后续通信。排查顺序见[[linux-network-troubleshooting_zh#3. 按顺序缩小故障范围|IV.I.01 排障第 3 节]]。

| 容易误解的说法 | 应如何理解 |
|---|---|
| “拿到 DHCP 地址就一定能上网” | 网关、DNS、路由和防火墙仍可能出问题 |
| “DNS 服务器必须就是网关” | 两者可以是同一地址，也可以不同，甚至位于不同子网 |
