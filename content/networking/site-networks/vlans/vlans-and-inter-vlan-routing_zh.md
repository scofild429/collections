---
title: "IV.F.01 VLAN 与 VLAN 间路由：三层交换机与 SVI"
unlisted: true
permalink: network/vlans_and_inter_vlan_routing_zh
---

[[vlans-and-inter-vlan-routing_en|IV.F.01 English]] · [[networking/site-networks/vlans/index|IV.F.00 VLAN]] · [[network-overview_zh|IV.B.01 网络总览]]

本篇说明 VLAN 怎样把交换机划分成彼此独立的二层网络，VLAN 与 IP 子网有什么区别，以及带 SVI 的三层交换机怎样在 VLAN 之间路由并充当每个 VLAN 的默认网关。VLAN 在整个站点中的位置见[[site-network-design_zh#3. 拓扑|IV.D.01 站点网络设计第 3 节]]；交换机怎样在一个 VLAN 内转发帧见 [[ethernet-switching-and-mac-tables_zh|IV.B.06 以太网交换]]。

## 1. VLAN 是什么

VLAN（Virtual Local Area Network，虚拟局域网）在一台或多台物理交换机上划分逻辑上的二层网络。每个 VLAN 是一个独立的广播域（见[[ipv4-broadcast_zh#3. 广播能传多远|IV.A.03 IPv4 广播第 3 节]]）：即使设备接在同一台交换机上，也不会仅因物理位置接近就直接互通。

```text
交换机
├── VLAN 10 → Management → 10.10.0.0/24
├── VLAN 20 → Compute    → 10.20.0.0/24
└── VLAN 30 → Storage    → 10.30.0.0/24
```

帧怎样在交换机之间携带自己的 VLAN（802.1Q 标签），以及接入端口和干道端口怎样配置，见 [[vlan-tagging-and-switch-ports_zh|IV.F.03 VLAN 标签与交换机端口]]。

## 2. VLAN 与子网是不同概念

| 概念 | 所在层次 | 定义的边界 |
|---|---|---|
| VLAN | L2，数据链路层 | Ethernet 交换与广播的范围 |
| Subnet，子网 | L3，网络层 | IP 地址前缀的范围 |

实际设计经常采用 **一个 VLAN 对应一个 IP 子网**，但它们不是同一个概念，也不是协议强制的一一对应关系。两台主机只有在两者都相同时才能直接通信：同一 VLAN *且* 同一子网；只满足其一时会出什么问题，见[[vlan-tagging-and-switch-ports_zh#3. 直接通信需要同一 VLAN 且同一子网|IV.F.03 VLAN 标签第 3 节]]。

## 3. VLAN 之间的路由：三层交换机与 SVI

跨 VLAN 的 IP 通信通常需要路由器或三层交换机。

L3 Switch（Layer 3 Switch，三层交换机）既能做二层交换，也能进行 IP 路由，例如在 VLAN 10 与 VLAN 20 之间转发 IP 包。

SVI（Switched Virtual Interface，交换虚拟接口）是 VLAN 对应的三层逻辑接口。可以给三层交换机配置：

```text
VLAN 10 的 SVI：10.10.0.1/24
VLAN 20 的 SVI：10.20.0.1/24
VLAN 30 的 SVI：10.30.0.1/24
```

于是 VLAN 20 的计算节点可以把 `10.20.0.1` 设为默认网关。网关地址可以属于普通路由器接口，也可以属于三层交换机的 SVI；它不一定是一台独立小盒子的地址。默认网关对主机意味着什么，见[[routing-tables-and-route-selection_zh#3. 默认路由与默认网关|IV.B.03 路由表第 3 节]]。

## 4. SVI 之外的路由

三层交换机还需要到其他网络的适当路由，例如通向出口的默认路由；上游也需要知道如何返回这些内部子网。只有主机设置了网关，不能自动保证整个路径已经打通。

```mermaid
flowchart LR
    N["计算节点 10.20.0.10"] -->|"默认网关"| SVI["三层交换机上的 SVI 10.20.0.1"]
    SVI -->|"通向出口的默认路由"| E["出口路由器"]
    E -->|"返回 10.20.0.0/24 的路由"| SVI
```

## 5. VLAN 不是访问控制

不同 VLAN 在二层上彼此分开，但划分 VLAN 并不会产生任何规则，来决定三层交换机在它们之间路由后哪些主机可以互通。那是防火墙策略的工作，见[[firewalls-and-dmz_zh#5. 子网和 VLAN 本身不提供隔离|IV.G.01 防火墙第 5 节]]。

## 6. 易错点

| 容易误解的说法 | 应如何理解 |
|---|---|
| “VLAN 就是子网” | VLAN 是二层广播域，子网是三层地址范围；设计上常一一对应，但不是同一个概念 |
| “主机配置了网关，整条路径就通了” | 网关还需要到其他网络的路由，上游也需要返回路由 |
| “网关一定是一台独立的路由器” | 它也可以是三层交换机上的 SVI |
