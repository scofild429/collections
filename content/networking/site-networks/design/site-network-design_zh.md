---
title: "IV.D.01 站点网络设计：地址规划、拓扑与部署顺序"
unlisted: true
permalink: network/site_network_design_zh
---

[[site-network-design_en|IV.D.01 English]] · [[networking/site-networks/design/index|IV.D.00 园区网络设计]] · [[network-overview_zh|IV.B.01 网络总览]]

本篇从管理员的角度看一个完整站点，例如企业网络或 HPC/AI（高性能计算 / 人工智能）集群：内部地址怎样规划，各个部分怎样组成一张拓扑，以及站点按什么顺序上线。它用到的每个组成部分都有自己的笔记：[[vlans-and-inter-vlan-routing_zh|IV.F.01 VLAN]]、[[host-network-configuration-and-dhcp_zh|IV.E.01 主机配置与 DHCP]]、[[firewalls-and-dmz_zh|IV.G.01 防火墙与 DMZ]]、[[nat-and-pat_zh|IV.C.02 NAT]] 和 [[public-ip-allocation_zh|IV.C.01 公网 IP 分配]]。子网计算见 [[ipv4-subnetting-and-cidr_zh|IV.A.02 IPv4 子网划分与 CIDR]]。

## 1. 规划时的四个问题

内部网络中的 IP Allocation（地址规划与分配），首先回答四个问题：

1. 有哪些网络？
2. 每个网络需要多少地址？
3. 哪些网络或设备需要互相隔离？
4. 哪些设备需要访问互联网？

## 2. HPC 与 AI 集群的地址规划

一个集群可以在私有的 `10.0.0.0/8` 中这样预留地址池：

| 用途 | 预留地址块 | 后续可使用的子网例子 |
|---|---|---|
| Management，管理 | `10.10.0.0/16` | `10.10.0.0/24` |
| Compute，计算 | `10.20.0.0/16` | `10.20.0.0/24`、`10.20.1.0/24`、`10.20.2.0/24` |
| Storage，存储 | `10.30.0.0/16` | `10.30.0.0/24` |
| Login / Service，登录与服务 | `10.40.0.0/24` | `10.40.0.0/24` |

一个 `/16` 可以作为多个 `/24` 子网的规划池，不必做成一个很大的广播域。

规划还要记录：

- 网关地址，
- 固定服务器地址，
- DHCP 可分配范围，
- DNS 服务器。

静态地址和 DHCP 地址池应协调，避免把同一个地址分给两台设备，见 [[host-network-configuration-and-dhcp_zh|IV.E.01 主机配置与 DHCP]]。对外服务可以放在单独的 DMZ 中，通过公网地址或地址转换对外提供服务，见[[firewalls-and-dmz_zh#4. DMZ|IV.G.01 防火墙第 4 节]]。

## 3. 拓扑

把地址规划放到企业或集群网络中，可以得到：

```mermaid
flowchart TD
    INET["Global Internet / 其他 AS"] -->|"AS 之间通过 BGP 交换前缀可达性"| ISP["ISP"]
    ISP -->|"出口获得的公网 IP"| EDGE["Edge Router 出口路由器"]
    EDGE --> FW["Firewall / NAT"]
    FW --> DMZ["DMZ：对外 Web / 登录服务"]
    FW -->|"Internal 私有网络"| L3["L3 Switch：SVI 作为各 VLAN 的默认网关"]
    L3 --> V10["VLAN 10 管理 10.10.0.0/24"]
    L3 --> V20["VLAN 20 计算 10.20.0.0/24"]
    L3 --> V30["VLAN 30 存储 10.30.0.0/24"]
    V10 --> A["Admin Nodes 管理节点"]
    V20 --> G["GPU Nodes"]
    V30 --> S["Storage 存储"]
```

| 组成部分 | 在本设计中的作用 | 详见 |
|---|---|---|
| ISP 与其他 AS | 在本站点和互联网其他部分之间传送流量 | [[internet-routing-isps-as-and-bgp_zh\|IV.C.03 互联网路由]] |
| Edge Router 出口路由器 | 把站点连接到外部网络 | [[ip-forwarding-hop-by-hop_zh\|IV.B.08 IP 逐跳转发]] |
| Firewall / NAT | 功能位置示意；可以在同一个设备上，也可以由不同设备承担 | [[firewalls-and-dmz_zh\|IV.G.01 防火墙]]、[[nat-and-pat_zh\|IV.C.02 NAT]] |
| DMZ | 放置对外服务的独立区域 | [[firewalls-and-dmz_zh#4. DMZ\|IV.G.01 防火墙第 4 节]] |
| 带 SVI 的三层交换机 | 在 VLAN 之间路由，并为每个 VLAN 提供网关 | [[vlans-and-inter-vlan-routing_zh#3. VLAN 之间的路由：三层交换机与 SVI\|IV.F.01 VLAN 第 3 节]] |
| VLAN 10 / 20 / 30 | 按常见做法，一个 VLAN 对应一个子网 | [[vlans-and-inter-vlan-routing_zh#2. VLAN 与子网是不同概念\|IV.F.01 VLAN 第 2 节]] |
| 各 VLAN 下的接入交换机 | 按 MAC 转发帧 | [[ethernet-switching-and-mac-tables_zh\|IV.B.06 以太网交换]] |

第 2 节预留的 Compute `/16` 地址池可以继续分给更多计算 VLAN；图中只画出其中一个 `/24`，其他管理和存储地址池同理。

大型 HPC 或 AI 集群的计算网络和存储网络通常建成 Leaf-Spine Fabric；这种 Fabric 怎样把流量分散到多条并行路径上、拥塞从哪里来，见[[data-center-fabric_zh|IV.J.02 数据中心 Fabric]]。

家庭网络可以看成这个设计的简化版：一个盒子同时充当出口路由器、NAT、防火墙、交换机和无线接入点。

## 4. 部署顺序

上面的部分在实际部署中按这个顺序连接：

```mermaid
flowchart TD
    D0["IANA / RIR：分配公网地址资源"] --> D1
    D1["ISP / 大型组织：获得公网 IP 前缀"] --> D2
    D2["确认合法公网资源 / 选择内部私有地址范围"] --> D3
    D3["规划地址池和 Subnet"] --> D4
    D4["划分 VLAN，配置 Switch / Router / L3 Switch"] --> D5
    D5["配置网关、前向与返回路由"] --> D6
    D6["配置 DHCP 或静态地址、DNS"] --> D7
    D7["配置需要的 Firewall、NAT 和上游连接"] --> D8
    D8["主机获得 IP / Prefix / Gateway / DNS"]
```

| 环节 | 由谁负责 | 详见 |
|---|---|---|
| 公网地址资源 | IANA / RIR / ISP 等体系 | [[public-ip-allocation_zh\|IV.C.01 公网 IP 分配]] |
| 内部地址规划、VLAN、路由、DHCP、DNS、防火墙、NAT | 管理员 | 第 1–3 节及其中链接的笔记 |
| 使用这些配置 | 主机；拿到配置后才开始按规则通信 | [[packet-delivery_zh\|IV.B.07 数据包交付]] |
