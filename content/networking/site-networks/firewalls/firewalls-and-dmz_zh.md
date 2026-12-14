---
title: "IV.G.01 防火墙与 DMZ：决定哪些流量允许通过"
unlisted: true
permalink: network/firewalls_and_dmz_zh
---

[[firewalls-and-dmz_en|IV.G.01 English]] · [[networking/site-networks/firewalls/index|IV.G.00 防火墙]] · [[network-overview_zh|IV.B.01 网络总览]]

路由决定包能去哪里，防火墙决定它是否被允许。本篇说明防火墙策略、为什么路由可用不等于允许、为什么 NAT 不是访问控制、DMZ 是什么，以及为什么仅靠子网和 VLAN 不能实现隔离。这些功能在站点中的位置见[[site-network-design_zh#3. 拓扑|IV.D.01 站点网络设计第 3 节]]。

## 1. 防火墙决定什么

Firewall（防火墙）决定哪些流量允许通过、哪些禁止通过。策略可以结合源和目的地址、协议、端口、连接状态等条件。

| 流量方向 | 示例策略 |
|---|---|
| Management → Compute | 允许授权管理机使用 SSH，TCP 22 |
| Internet → Compute | 禁止直接访问 |
| Internet → DMZ Web Server | 允许 HTTPS，TCP 443 |

同样的决策也可以在每台 Linux 主机上做；在主机上用 UFW 或 firewalld 开关端口，见[[linux-firewall-ufw-and-firewalld_zh|IV.G.02 防火墙：UFW 或 firewalld]]。

## 2. 有路由不等于允许

通信通常需要同时满足：

| 条件 | 详见 |
|---|---|
| 有可用的前向和返回路由 | [[routing-tables-and-route-selection_zh\|IV.B.03 路由表]]、[[vlans-and-inter-vlan-routing_zh#4. SVI 之外的路由\|IV.F.01 VLAN §4]] |
| 下一跳能交付 | [[arp-and-neighbor-table_zh\|IV.B.05 ARP]]、[[packet-delivery_zh\|IV.B.07 数据包交付]] |
| 策略允许 | 第 1 节 |
| 目标服务正在监听 | [[network-building-blocks_zh#4. 端口、TCP 与 UDP\|IV.B.02 基本组成 §4]] |

路由正确不等于应用一定可用。

## 3. NAT 不是访问控制

NAT 修改地址和端口；防火墙执行访问策略。**两者是不同功能**，即使由同一个盒子完成。仅靠地址转换不等于完整的访问控制：入站连接既需要 NAT 映射（例如端口转发），也需要允许它的防火墙规则，见[[nat-and-pat_zh#5. 入站连接与端口转发|IV.C.02 NAT 与 PAT 第 5 节]]。

## 4. DMZ

DMZ（Demilitarized Zone，隔离区）是用于放置对外服务（例如公共 Web 服务器或登录节点）的独立网络区域，通过策略限制它与内部网络的通信。

它不等于“所有机器都直接使用公网 IP”；也可以通过 NAT 对外提供服务。

## 5. 子网和 VLAN 本身不提供隔离

划分子网或 VLAN 不会自动生成访问规则。子网划分的是地址空间（[[ipv4-subnetting-and-cidr_zh#1. 为什么需要子网|IV.A.02 子网划分第 1 节]]），VLAN 划分的是二层广播域（[[vlans-and-inter-vlan-routing_zh#1. VLAN 是什么|IV.F.01 VLAN 第 1 节]]）；隔离还需要路由和防火墙配置。例如“管理网络能访问计算节点，但计算节点不能随意访问管理服务”是一条防火墙策略（第 1 节表格的第一行，加上反方向的禁止规则），而不是 VLAN 能做到的事。

## 6. 易错点

| 容易误解的说法 | 应如何理解 |
|---|---|
| “NAT 就是防火墙” | NAT 修改地址 / 端口；防火墙执行访问策略 |
| “划分了子网或 VLAN 就实现了隔离” | 访问控制需要另行配置路由和防火墙策略 |
| “DMZ 里的机器都直接使用公网 IP” | DMZ 是按策略隔离的区域，也可以通过 NAT 对外提供服务 |
| “路由对了，应用就能用” | 还需要策略允许、返回路由、下一跳能交付、服务正在监听 |
