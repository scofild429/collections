---
title: "IV.I.01 Linux 网络查看与排障"
unlisted: true
permalink: network/linux_network_troubleshooting_zh
---

[[linux-network-troubleshooting_en|IV.I.01 English]] · [[networking/site-networks/troubleshooting/index|IV.I.00 网络排障]] · [[network-overview_zh|IV.B.01 网络总览]]

本篇按层次列出 Linux 上查看网络状态的命令，给出一个只读的观察练习，说明出现故障时按什么顺序缩小范围，以及每种探测能证明什么、不能证明什么。每条命令背后的概念，见第 1 节表格中该行链接的笔记。

示例沿用：电脑 `192.168.1.100/24`、本地对端 `192.168.1.20`、网关 `192.168.1.1`、无线接口 `wlan0`。输出取决于你的机器，文中的接口名和地址只是例子。

## 1. 按层次的常用命令

| 层次 | 命令 | 用来检查什么 | 概念 |
|---|---|---|---|
| 接口 | `ip link` | 接口名称、MAC、接口状态、MTU 等 | [[network-building-blocks_zh#1. 网络由什么组成\|IV.B.02 基本组成]] |
| 物理链路 | `ethtool IFACE`（有线） | 是否检测到网线链路（`Link detected: yes`），以及速率和双工模式 | [[network-building-blocks_zh#1. 网络由什么组成\|IV.B.02 基本组成]] |
| 地址 | `ip addr`、`ip -4 addr`、`ip -brief address` | 接口的 IP、前缀及 IPv4 广播地址等 | [[ipv4-subnetting-and-cidr_zh\|IV.A.02 子网划分]] |
| 策略路由 | `ip rule show` | 哪些规则决定使用哪张路由表 | [[routing-tables-and-route-selection_zh#6. 策略路由：ip rule\|IV.B.03 路由表 §6]] |
| 路由 | `ip route`、`ip -6 route` | IPv4 / IPv6 主路由表，包括直连和默认路由 | [[routing-tables-and-route-selection_zh\|IV.B.03 路由表]] |
| 路由决定 | `ip route get 目标IP` | 内核对具体目标选择的下一跳、接口和源地址 | [[routing-tables-and-route-selection_zh#7. 先查路由，再决定直接交付还是交给网关\|IV.B.03 路由表 §7]] |
| 邻居 | `ip neigh` | 邻居表；IPv4 中可查看 ARP 映射及状态 | [[arp-and-neighbor-table_zh#4. 读懂邻居表\|IV.B.05 ARP §4]] |
| 名称解析 | `getent ahosts 名称`、`dig 名称` | 系统 NSS 的结果；单纯的 DNS 结果 | [[dns-and-name-resolution_zh#6. 检查名称解析\|IV.H.01 DNS §6]] |
| DNS 配置 | `resolvectl status` | 使用 systemd-resolved 的系统上，各接口的 DNS 配置 | [[dns-and-name-resolution_zh#5. systemd-resolved\|IV.H.01 DNS §5]] |
| 连通性 | `ping -c 3 目标IP` | ICMP Echo 是否有回应 | 第 4 节 |
| 路径 | `traceroute 目标IP`、`tracepath 目标IP` | 通过探测估计经过的路由跳点；`tracepath` 也可帮助观察路径 MTU | [[ip-forwarding-hop-by-hop_zh#3. TTL 与 ICMP 超时\|IV.B.08 IP 逐跳转发 §3]] |
| 服务 | `sudo ss -ltnp`（在服务器上运行） | 哪些进程在监听哪些 TCP 端口 | [[network-building-blocks_zh#4. 端口、TCP 与 UDP\|IV.B.02 基本组成 §4]] |

MTU（Maximum Transmission Unit，最大传输单元）描述链路可承载的网络层数据包大小上限。初学时先知道：不是任意大小的数据都能直接装进一个包跨越整条路径。

`resolvectl` 不适用于所有 Linux 系统；不用 systemd-resolved 时，应查看该系统的网络管理工具和 `/etc/resolv.conf`。`traceroute`、`tracepath` 和 `dig` 也可能需要另行安装。

## 2. 一个只读观察练习

先查看当前配置，不需要修改网卡或路由：

```bash
ip -4 addr
ip route
ip route get 8.8.8.8
ip neigh
```

如果本机配置恰好与示例相同，`ip -4 addr` 中可能看到：

```text
inet 192.168.1.100/24 brd 192.168.1.255 scope global wlan0
```

这表示接口地址为 `.100/24`，`brd` 是广播地址 `.255`。这里的 `scope global` 是 Linux 的地址作用域分类，**不代表 `192.168.1.100` 变成了公网地址**。

进一步比较：

```bash
# 将这里的本地对端地址替换为你自己网络中的地址
ip route get 192.168.1.20
ip route get 8.8.8.8
```

示例假设下的关键输出大致如下，系统可能附带其他字段：

```text
192.168.1.20 dev wlan0 src 192.168.1.100
8.8.8.8 via 192.168.1.1 dev wlan0 src 192.168.1.100
```

第一条直接交付，第二条有 `via` 网关。`ip route get` 要用真实的、已经解析出的目标地址，而不是主机名。

最后，`ip neigh` 会列出网关的 MAC 及该记录的状态；各状态的含义见[[arp-and-neighbor-table_zh#4. 读懂邻居表|IV.B.05 ARP 第 4 节]]。

## 3. 按顺序缩小故障范围

```mermaid
flowchart TD
    S1["1. 接口与接入"] --> S2["2. 地址与前缀"] --> S3["3. 路由"] --> S4["4. 本地下一跳"]
    S4 --> S5["5. 远端 IP 路径"] --> S6["6. 名称解析"] --> S7["7. 应用服务"]
```

| 检查顺序 | 查看或探测 | 重点判断 |
|---|---|---|
| 1. 接口与接入 | `ip link`，有线链路用 `ethtool IFACE`，Wi-Fi 状态 | 接口是否启用，是否有实际链路或无线关联？ |
| 2. 地址与前缀 | `ip -4 addr` | 有没有预期的地址，前缀是否正确？ |
| 3. 路由 | `ip rule show`、`ip route`、`ip route get 目标IP` | 有没有匹配路由，出口和下一跳是否符合预期？ |
| 4. 本地下一跳 | `ip neigh`，必要时 `ping -c 3 网关IP` | 能否解析并联系网关？目标在本地时改查目标设备 |
| 5. 远端 IP 路径 | `ping -c 3 8.8.8.8`、`traceroute` 或 `tracepath` | 问题是否出现在本地链路以外？ |
| 6. 名称解析 | `getent ahosts 名称`、`dig 名称`，适用系统上的 `resolvectl query 名称` | 能否解析域名？DNS 服务器是否可达？ |
| 7. 应用服务 | 浏览器或对应协议的客户端；服务器上的 `sudo ss -ltnp` | 服务是否监听正确端口，防火墙是否允许？ |

- 若能访问已知 IP，却无法正常使用域名，优先检查 DNS。
- 若路由和 ARP 看起来正常但应用仍失败，则继续检查防火墙、NAT、返回路由和服务状态，见[[firewalls-and-dmz_zh#2. 有路由不等于允许|IV.G.01 防火墙第 2 节]]。
- 若接口始终拿不到 DHCP 地址，按[[vlan-interface-dhcp-troubleshooting_zh|IV.F.06 排查拿不到 DHCP 地址的 VLAN 接口]]中自下而上的方法排查：带标签的帧、DHCP 交互，然后做静态测试。

## 4. 读结果时的注意事项

- `ip route get` 只显示内核选中的路由，**不**测试包能否送达，也不测试防火墙策略、服务端口是否开放或 TLS 是否正常。
- `ping` 使用 ICMP Echo。超时可能只是设备过滤了 ICMP；`traceroute` 中的 `*` 也可能只是某一跳不回复探测。它们都不能单独证明目标服务不可用。
- 反过来，能 ping 通也不代表 TCP 443 或其他应用端口一定可用。
- `getent ahosts` 与 `dig` 结果不同时，见[[dns-and-name-resolution_zh#6. 检查名称解析|IV.H.01 DNS 第 6 节]]。
