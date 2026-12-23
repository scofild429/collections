---
title: "IV-E-01 VLAN 与路由"
unlisted: true
permalink: network/vlans_and_inter_vlan_routing_zh
---

[[vlans-and-inter-vlan-routing_en|IV-E-01 English]] · [[networking/vlans/index|IV-E VLAN]] · [[network-overview_zh|IV-A-01 网络总览]]

**VLAN** 让一组交换机变成好几个互相独立的本地网络，就像在开放式办公室里加上隔断。

这一篇讲 VLAN 怎样把交换机分开、VLAN 和 IP 子网有什么不同，以及带 SVI 的路由交换机（三层交换机）怎样在 VLAN 之间传流量，并充当每个 VLAN 的默认网关。VLAN 在整个站点中的位置见[[site-network-design_zh#3. 拓扑|IV-G-01 站点网络设计第 3 节]]；交换机怎样在一个 VLAN 内转发帧见 [[ethernet-switching-and-mac-tables_zh|IV-C-03 以太网交换]]。

## 1. VLAN 是什么

VLAN（Virtual Local Area Network，虚拟局域网）把一台或多台物理交换机分成几个用软件设定的、互相独立的本地网络。每个 VLAN 是自己的广播域：一个 VLAN 里的广播永远到不了另一个 VLAN（见[[ipv4-broadcast_zh#3. 广播能传多远|IV-B-03 IPv4 广播第 3 节]]）。所以插在同一台交换机上的设备，不会只因为离得近就直接互相通信。

```text
交换机
├── VLAN 10 → Management → 10.10.0.0/24
├── VLAN 20 → Compute    → 10.20.0.0/24
└── VLAN 30 → Storage    → 10.30.0.0/24
```

帧怎样在交换机之间带着自己的 VLAN 编号（802.1Q 标签），以及接入端口和干道端口怎样设置，见 [[vlan-tagging-and-switch-ports_zh|IV-E-02 VLAN 标签与交换机端口]]。

## 2. VLAN 与子网是不同概念

| 概念 | 所在层次 | 定义的边界 |
|---|---|---|
| VLAN | L2，本地网络 | 帧能交换多远、广播能传多远 |
| Subnet，子网 | L3，IP 网络 | 哪些地址属于同一个 IP 范围（前缀） |

网络常常设计成 **一个 VLAN 对应一个 IP 子网**，但它们是不同的东西，也没有什么强制它们一一对应。两台电脑只有在两样都相同时才直接通信：同一个 VLAN *并且* 同一个子网；如果只有一样相同，会出什么问题，见[[vlan-tagging-and-switch-ports_zh#3. 直接通信需要同一 VLAN 且同一子网|IV-E-02 VLAN 标签第 3 节]]。

## 3. VLAN 之间的路由：三层交换机与 SVI

VLAN 之间的 IP 流量通常需要一个路由器或一台三层交换机。

L3 Switch（Layer 3 Switch，三层交换机）是一种也能做 IP 路由的交换机，比如在 VLAN 10 和 VLAN 20 之间转发 IP 包。

**SVI**（Switched Virtual Interface，交换虚拟接口）是这种交换机上一个 VLAN 的虚拟路由接口：交换机通往那个 VLAN 的“门”，有自己的 IP 地址。一台三层交换机可以这样设置：

```text
VLAN 10 的 SVI：10.10.0.1/24
VLAN 20 的 SVI：10.20.0.1/24
VLAN 30 的 SVI：10.30.0.1/24
```

这样 VLAN 20 里的计算机器就可以把 `10.20.0.1` 当作默认网关。一个网关地址可以属于普通路由器，也可以属于三层交换机上的 SVI；它不一定是一台单独的盒子。默认网关对一台主机意味着什么，见[[routing-tables-and-route-selection_zh#3. 默认路由与默认网关|IV-C-01 路由表第 3 节]]。

## 4. SVI 之外的路由

三层交换机还需要通往其他网络的路由，比如一条指向出口路由器的默认路由；再往上游的设备也需要知道回到这些内部子网的路。光在电脑上设好网关，并不能让整条路通起来。

```mermaid
flowchart LR
    N["计算节点 10.20.0.10"] -->|"默认网关"| SVI["三层交换机上的 SVI 10.20.0.1"]
    SVI -->|"通向出口的默认路由"| E["出口路由器"]
    E -->|"返回 10.20.0.0/24 的路由"| SVI
```

## 5. VLAN 不是访问控制

分开的 VLAN 让本地流量互不相干。但三层交换机在 VLAN 之间路由之后，哪些电脑可以互相通信，建 VLAN 本身并不会定下规则。那是防火墙的事，见[[firewalls-and-dmz_zh#5. 子网和 VLAN 本身不提供隔离|IV-F-01 防火墙第 5 节]]。

## 6. 易错点

| 常见的误解 | 实际是怎样 |
|---|---|
| “VLAN 就是子网” | VLAN 是一个独立的本地网络（第 2 层），子网是一段 IP 地址（第 3 层）；它们常常一一配对，但是不同的东西 |
| “电脑设了网关，整条路就通了” | 网关还需要往前走的路由，上游设备也需要回来的路由 |
| “网关总是一台单独的路由器” | 它也可以是三层交换机上的 SVI |
