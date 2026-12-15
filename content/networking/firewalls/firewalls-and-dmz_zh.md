---
title: "IV-H-01 防火墙与 DMZ"
unlisted: true
permalink: network/firewalls_and_dmz_zh
---

[[firewalls-and-dmz_en|IV-H-01 English]] · [[networking/firewalls/index|IV-H 防火墙]] · [[network-overview_zh|IV-A-01 网络总览]]

路由决定一个包 *能* 去哪里；**防火墙**（firewall）决定它 *可不可以* 去。想想道路和保安：有路通到大楼，不等于保安会放你进去。这一篇讲防火墙规则、为什么路由通了不等于允许、为什么 NAT 不是访问控制、DMZ 是什么，以及为什么光靠子网和 VLAN 隔不开任何东西。这些功能在站点中的位置见[[site-network-design_zh#3. 拓扑|IV-E-01 站点网络设计第 3 节]]。

## 1. 防火墙决定什么

防火墙决定哪些流量放行、哪些挡住。它的规则（叫作 **策略**，policy）可以组合源地址和目的地址、协议、端口、这条流量是否属于一个已有的连接，以及其他条件。

| 流量方向 | 示例策略 |
|---|---|
| Management → Compute | 允许批准过的管理机远程登录（SSH，TCP 22） |
| Internet → Compute | 挡住直接访问 |
| Internet → DMZ Web Server | 允许安全的网页流量（HTTPS，TCP 443） |

同样的决定也可以在每台 Linux 机器上做；在那里用 UFW 或 firewalld 开关端口，见[[linux-firewall-ufw-and-firewalld_zh|IV-H-02 防火墙：UFW 或 firewalld]]。

## 2. 有路由不等于允许

两台机器要通信，通常需要下面这些同时成立：

| 条件 | 详见 |
|---|---|
| 去和回的路由都通 | [[routing-tables-and-route-selection_zh\|IV-C-01 路由表]]、[[vlans-and-inter-vlan-routing_zh#4. SVI 之外的路由\|IV-G-01 VLAN §4]] |
| 路上的下一台设备能把包送到 | [[arp-and-neighbor-table_zh\|IV-C-03 ARP]]、[[packet-delivery_zh\|IV-C-05 数据包交付]] |
| 规则允许 | 第 1 节 |
| 一个正在运行并监听着的服务 | [[network-building-blocks_zh#4. 端口、TCP 与 UDP\|IV-A-02 基本组成 §4]] |

所以光是路由正确，并不代表程序就能用。

## 3. NAT 不是访问控制

NAT 换地址和端口；防火墙执行访问规则。**它们是不同的工作**，哪怕由同一个盒子来做。光换地址算不上真正的访问控制：从外面进来的连接既需要一条 NAT 记录（比如端口转发），也需要一条允许它的防火墙规则，见[[nat-and-pat_zh#5. 入站连接与端口转发|IV-D-02 NAT 与 PAT 第 5 节]]。

## 4. DMZ

**DMZ**（Demilitarized Zone，隔离区）是网络里单独的一块，放公众能访问的服务，比如公共网站服务器或登录机。规则限制它能对内部网络做什么，就像商店的前台：顾客够得着，但它没有通往后面办公室的门。

DMZ 并不意味着“每台机器都直接用公网 IP”；服务也可以通过 NAT 让外面访问到。

## 5. 子网和 VLAN 本身不提供隔离

建子网或 VLAN 不会产生任何访问规则。子网把地址分开（[[ipv4-subnetting-and-cidr_zh#1. 为什么需要子网|IV-B-02 子网划分第 1 节]]），VLAN 把本地网络分成独立的几块（[[vlans-and-inter-vlan-routing_zh#1. VLAN 是什么|IV-G-01 VLAN 第 1 节]]）；要把它们隔开，还需要路由和防火墙设置。比如“管理网络可以访问计算机器，但计算机器不能随便访问管理服务”是一条防火墙规则（第 1 节表格的第一行，再加一条反方向的禁止规则），不是 VLAN 能做的事。

## 6. 易错点

| 常见的误解 | 实际是怎样 |
|---|---|
| “NAT 就是防火墙” | NAT 换地址 / 端口；防火墙执行访问规则 |
| “建了子网或 VLAN，它们就隔开了” | 访问控制需要另外设置路由和防火墙规则 |
| “DMZ 里的机器都直接用公网 IP” | DMZ 是一块用规则隔开的区域；它的服务也可以通过 NAT 访问 |
| “路由对了，程序就能用” | 还需要允许它的规则、回来的路由、能送到下一台设备，以及一个在运行的服务 |
