---
title: "IV-G-01 站点网络设计"
unlisted: true
permalink: network/site_network_design_zh
---

[[site-network-design_en|IV-G-01 English]] · [[networking/site-design/index|IV-G 园区网络设计]] · [[network-overview_zh|IV-A-01 网络总览]]

这一篇从设计者的角度看一个完整的站点，比如一个公司网络，或者一个做超级计算和 AI 的计算机集群（**HPC/AI 集群**）。它讲内部地址怎样规划、各个部分怎样连成一张布局（**拓扑**，topology），以及一个站点按什么顺序上线。

它用到的每个构件都有自己的笔记：[[vlans-and-inter-vlan-routing_zh|IV-E-01 VLAN]]、[[host-network-configuration-and-dhcp_zh|IV-D-01 主机配置与 DHCP]]、[[firewalls-and-dmz_zh|IV-F-01 防火墙与 DMZ]]、[[nat-and-pat_zh|IV-H-02 NAT]] 和 [[public-ip-allocation_zh|IV-H-01 公网 IP 分配]]。子网计算见 [[ipv4-subnetting-and-cidr_zh|IV-B-02 IPv4 子网划分与 CIDR]]。

## 1. 规划时的四个问题

规划内部网络的地址，从四个问题开始：

1. 有哪些网络？
2. 每个网络需要多少地址？
3. 哪些网络或设备必须分开？
4. 哪些设备需要访问互联网？

## 2. HPC 与 AI 集群的地址规划

一个集群可以在私有的 `10.0.0.0/8` 里留出这些地址块：

| 用途 | 留出的地址块 | 从中取用的子网例子 |
|---|---|---|
| Management，管理 | `10.10.0.0/16` | `10.10.0.0/24` |
| Compute，计算 | `10.20.0.0/16` | `10.20.0.0/24`、`10.20.1.0/24`、`10.20.2.0/24` |
| Storage，存储 | `10.30.0.0/16` | `10.30.0.0/24` |
| Login / Service，登录与服务 | `10.40.0.0/24` | `10.40.0.0/24` |

一个 `/16` 可以当作许多 `/24` 子网的储备；它不必变成一个巨大的本地网络。

规划里还要写下：

- 网关地址，
- 固定的服务器地址，
- DHCP 范围，
- DNS 服务器。

让固定地址和 DHCP 范围错开，这样不会有一个地址分给两台设备，见 [[host-network-configuration-and-dhcp_zh|IV-D-01 主机配置与 DHCP]]。公众能访问的服务可以放在单独的 DMZ 里，通过公网地址或 NAT 让外面访问到，见[[firewalls-and-dmz_zh#4. DMZ|IV-F-01 防火墙第 4 节]]。

## 3. 拓扑

把地址规划放进一个公司或集群网络，就得到：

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
| 网络服务商与其他 AS | 在这个站点和互联网其他部分之间传送流量 | [[internet-routing-isps-as-and-bgp_zh\|IV-H-03 互联网路由]] |
| Edge Router 出口路由器 | 把站点连到外部网络 | [[ip-forwarding-hop-by-hop_zh\|IV-C-05 IP 逐跳转发]] |
| Firewall / NAT | 防火墙和 NAT 在这里执行；这两项功能可以在一台设备上，也可以分散在几台上 | [[firewalls-and-dmz_zh\|IV-F-01 防火墙]]、[[nat-and-pat_zh\|IV-H-02 NAT]] |
| DMZ | 一块单独的区域，放公众能访问的服务 | [[firewalls-and-dmz_zh#4. DMZ\|IV-F-01 防火墙第 4 节]] |
| 带 SVI 的路由交换机（L3） | 在 VLAN 之间路由，并给每个 VLAN 提供网关 | [[vlans-and-inter-vlan-routing_zh#3. VLAN 之间的路由：三层交换机与 SVI\|IV-E-01 VLAN 第 3 节]] |
| VLAN 10 / 20 / 30 | 按通常做法，一个子网一个 VLAN | [[vlans-and-inter-vlan-routing_zh#2. VLAN 与子网是不同概念\|IV-E-01 VLAN 第 2 节]] |
| 各 VLAN 下的接入交换机 | 按 MAC 地址转发帧 | [[ethernet-switching-and-mac-tables_zh\|IV-C-03 以太网交换]] |

第 2 节的计算 `/16` 地址块可以再分成更多计算 VLAN；图里只画了一个 `/24`，管理和存储地址块也是同样的做法。

大型 HPC 或 AI 集群的计算网络和存储网络，通常连成 **leaf-spine fabric**（两层交换机，下层的每台交换机都连到上层的每一台）。这种 fabric 怎样把流量分散到许多条并行的路上、拥塞从哪里来，见[[data-center-fabric_zh|IV-K-02 数据中心 Fabric]]。

家庭网络就是这个设计的缩小版：一个盒子同时当出口路由器、NAT、防火墙、交换机和 Wi-Fi 接入点。

## 4. 部署顺序

在真实的搭建中，各个部分按这个顺序拼起来：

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

| 步骤 | 由谁负责 | 详见 |
|---|---|---|
| 公网地址 | IANA / RIR / 网络服务商这套体系 | [[public-ip-allocation_zh\|IV-H-01 公网 IP 分配]] |
| 内部地址规划、VLAN、路由、DHCP、DNS、防火墙、NAT | 管理员 | 第 1–3 节及其中链接的笔记 |
| 使用这些设置 | 电脑；它们拿到设置之后，才开始按这些规则通信 | [[packet-delivery_zh\|IV-C-04 数据包交付]] |
