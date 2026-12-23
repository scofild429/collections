---
title: "IV-J-01 Linux 网络排查"
unlisted: true
permalink: network/linux_network_troubleshooting_zh
---

[[linux-network-troubleshooting_en|IV-J-01 English]] · [[networking/network-troubleshooting/index|IV-J 网络排障]] · [[network-overview_zh|IV-A-01 网络总览]]

“网络不通”的时候，诀窍是一次查一层，从网线一路查到程序，就像修车师傅照着清单一项项检查。这一篇列出检查每一层的 Linux 命令，带你做一个只看不动的练习，给出一个找故障的顺序，并说明每项测试能证明什么、不能证明什么。每条命令背后的道理，见第 1 节表格里那一行链接的笔记。

例子用的是电脑 `192.168.1.100/24`、邻居 `192.168.1.20`、网关 `192.168.1.1` 和 Wi-Fi 接口 `wlan0`。你看到的内容取决于你的机器；这里的接口名和地址只是例子。

## 1. 按层次的常用命令

| 层次 | 命令 | 用来检查什么 | 概念 |
|---|---|---|---|
| 接口 | `ip link` | 接口名、MAC、状态、MTU…… | [[network-building-blocks_zh#1. 网络由什么组成\|IV-A-02 基本组成]] |
| 物理链路 | `ethtool IFACE`（有线） | 网线另一头是否接上了（`Link detected: yes`），以及速率和双工模式 | [[network-building-blocks_zh#1. 网络由什么组成\|IV-A-02 基本组成]] |
| 地址 | `ip addr`、`ip -4 addr`、`ip -brief address` | 每个接口的 IP 地址和前缀、IPv4 广播地址…… | [[ipv4-subnetting-and-cidr_zh\|IV-B-02 子网划分]] |
| 策略路由 | `ip rule show` | 哪些规则挑出哪张路由表 | [[routing-tables-and-route-selection_zh#6. 策略路由：ip rule\|IV-C-01 路由表 §6]] |
| 路由 | `ip route`、`ip -6 route` | IPv4 / IPv6 主路由表，包括直连和默认路由 | [[routing-tables-and-route-selection_zh\|IV-C-01 路由表]] |
| 路由决定 | `ip route get 目标IP` | Linux 为某个目的地挑出的下一跳、接口和发送方地址 | [[routing-tables-and-route-selection_zh#7. 先查路由，再决定直接交付还是交给网关\|IV-C-01 路由表 §7]] |
| 邻居 | `ip neigh` | 邻居表；对 IPv4 来说就是 ARP 记录和它们的状态 | [[arp-and-neighbor-table_zh#4. 读懂邻居表\|IV-C-02 ARP §4]] |
| 查名字 | `getent ahosts 名称`、`dig 名称` | 系统（通过 NSS）查到什么；光问 DNS 得到什么 | [[dns-and-name-resolution_zh#6. 检查名称解析\|IV-I-01 DNS §6]] |
| DNS 设置 | `resolvectl status` | 在用 systemd-resolved 的系统上，每个接口的 DNS 设置 | [[dns-and-name-resolution_zh#5. systemd-resolved\|IV-I-01 DNS §5]] |
| 能连上吗？ | `ping -c 3 目标IP` | 一次 ping（ICMP Echo）有没有回答 | 第 4 节 |
| 路径 | `traceroute 目标IP`、`tracepath 目标IP` | 沿路路由器的大致清单；`tracepath` 还能帮你找出这条路允许的最大包大小（路径 MTU） | [[ip-forwarding-hop-by-hop_zh#3. TTL 与 ICMP 超时\|IV-C-05 IP 逐跳转发 §3]] |
| 服务 | `sudo ss -ltnp`（在服务器上运行） | 哪些程序在监听哪些 TCP 端口 | [[network-building-blocks_zh#4. 端口、TCP 与 UDP\|IV-A-02 基本组成 §4]] |

MTU（Maximum Transmission Unit，最大传输单元）是一条链路能承载的最大的包。现在只需要知道：并不是任意大小的数据都能装进一个包，走完整条路。

不是每个 Linux 系统都有 `resolvectl`；没有 systemd-resolved 时，查看那个系统的网络设置工具和 `/etc/resolv.conf`。`traceroute`、`tracepath` 和 `dig` 可能需要另外安装。

## 2. 一个只读观察练习

先只看看当前的设置；这里没有任何东西会改动接口或路由：

```bash
ip -4 addr
ip route
ip route get 8.8.8.8
ip neigh
```

如果你的机器恰好和例子一样，`ip -4 addr` 可能显示：

```text
inet 192.168.1.100/24 brd 192.168.1.255 scope global wlan0
```

接口的地址是 `.100/24`，`brd` 是广播地址 `.255`。`scope global` 只是 Linux 给地址作用范围贴的标签；**它不表示 `192.168.1.100` 变成了公网地址。**

接着比较：

```bash
# 将这里的本地对端地址替换为你自己网络中的地址
ip route get 192.168.1.20
ip route get 8.8.8.8
```

按例子的设置，关键部分大致是这样；你的系统可能多显示几个字段：

```text
192.168.1.20 dev wlan0 src 192.168.1.100
8.8.8.8 via 192.168.1.1 dev wlan0 src 192.168.1.100
```

第一条直接送达；第二条经过（`via`）网关。`ip route get` 后面要写一个真实的 IP 地址，不能写名字。

最后，`ip neigh` 列出网关的 MAC 和这条记录的状态；状态怎么读，见[[arp-and-neighbor-table_zh#4. 读懂邻居表|IV-C-02 ARP 第 4 节]]。

## 3. 按顺序缩小故障范围

```mermaid
flowchart TD
    S1["1. 接口与接入"] --> S2["2. 地址与前缀"] --> S3["3. 路由"] --> S4["4. 本地下一跳"]
    S4 --> S5["5. 远端 IP 路径"] --> S6["6. 名称解析"] --> S7["7. 应用服务"]
```

| 步骤 | 查看或测试 | 要判断什么 |
|---|---|---|
| 1. 接口 | `ip link`，网线用 `ethtool IFACE`，Wi-Fi 状态 | 接口打开了吗？插着网线或连上 Wi-Fi 了吗？ |
| 2. 地址和前缀 | `ip -4 addr` | 预期的地址在吗？前缀对吗？ |
| 3. 路由 | `ip rule show`、`ip route`、`ip route get 目标IP` | 有没有匹配的路由？接口和下一跳符合预期吗？ |
| 4. 路上的下一台设备 | `ip neigh`；需要时 `ping -c 3 网关IP` | 能找到网关的 MAC 吗？它回答吗？目的地在本地时，改查那台设备 |
| 5. 通往远方 IP 的路 | `ping -c 3 8.8.8.8`、`traceroute` 或 `tracepath` | 问题是不是出在本地网络之外？ |
| 6. 查名字 | `getent ahosts 名称`、`dig 名称`，有的话再用 `resolvectl query 名称` | 名字能变成地址吗？DNS 服务器连得上吗？ |
| 7. 服务本身 | 浏览器或程序自己的客户端；服务器上的 `sudo ss -ltnp` | 服务在正确的端口上监听吗？防火墙放行吗？ |

- 如果一个已知的 IP 地址能用，名字却不行，先查 DNS。
- 如果路由和 ARP 看起来都没问题，程序却还是失败，就接着查防火墙、NAT、回来的路由，以及服务是否在运行，见[[firewalls-and-dmz_zh#2. 有路由不等于允许|IV-F-01 防火墙第 2 节]]。
- 如果一个接口始终从 DHCP 拿不到地址，按[[vlan-interface-dhcp-troubleshooting_zh|IV-E-05 排查拿不到 DHCP 地址的 VLAN 接口]]里自下而上的方法查：先看带标签的帧，再看 DHCP 对话，然后用固定地址测试。

## 4. 读结果时的注意事项

- `ip route get` 只显示 Linux 挑中的路由；它 **不** 测试包能不能到、防火墙、服务端口开没开，也不测加密（TLS）。
- `ping` 用的是 ICMP Echo。没回答可能只是某台设备挡住了 ping，`traceroute` 里的一个 `*` 也可能只是某个路由器不回答这类测试。两者都不能证明你要的服务停止了。
- 反过来，ping 得通也不代表 TCP 443 或其他程序的端口就能用。
- `getent ahosts` 和 `dig` 结果不一样时，见[[dns-and-name-resolution_zh#6. 检查名称解析|IV-I-01 DNS 第 6 节]]。
