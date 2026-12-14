---
title: "IV.F.07 VLAN 与 DHCP 速查表：命令与术语"
unlisted: true
permalink: vlan/vlan_networking_cheat_sheet_zh
---

[[vlan-networking-cheat-sheet_en|IV.F.07 English]] · [[networking/site-networks/vlans/index|IV.F.00 VLAN]]

这些笔记中用到的命令和术语汇总在这一页。每一行都链接到讲解它的章节；详细解释在那里，不在这里。接口名称取自 VLAN 3032 案例：父接口 `enp1s0f0np0`，VLAN 接口 `vlan3032`。命令中的 `IFACE` 代表 `vlan3032` 这样的接口，`PARENT` 代表它的父网卡，`IP` 和 `SRC_IP` 代表地址，`PREFIX_LEN` 代表 `24` 这样的前缀长度。

## 1. 命令

| 用途 | 命令 | 讲解位置 |
|---|---|---|
| 接口和地址 | `ip -br link`、`ip -br addr`、`ip -d link show vlan3032` | [[netplan-vlan-interface_zh#9. 验证结果\|IV.F.05 Netplan §9]] |
| 路由，以及对某个目的地址的选路决定 | `ip route`、`ip route get IP`、`ip route get IP from SRC_IP` | [[multi-homed-route-selection_zh#3. 用 ip route get 询问内核\|IV.B.04 路由选择 §3]] |
| 邻居 / ARP 缓存 | `ip neigh show` | [[vlan-tagging-and-switch-ports_zh#6. 交换机如何学习 MAC 地址\|IV.F.03 VLAN 标签 §6]] |
| 二层可达性 | `sudo arping -I IFACE -c 3 IP` | [[connecting-two-subnets_zh#2. 测试两个子网是否共享二层\|IV.F.04 连接子网 §2]] |
| IP 是否空闲？（重复地址检测） | `sudo arping -D -I IFACE -c 3 IP`（无回复 = 空闲） | [[vlan-interface-dhcp-troubleshooting_zh#7. 静态 IP 隔离测试\|IV.F.06 排查 §7]] |
| 父接口上的 VLAN 帧 | `sudo tcpdump -i enp1s0f0np0 -e -n vlan 3032` | [[vlan-interface-dhcp-troubleshooting_zh#3. 检查带标签的帧是否到达\|IV.F.06 排查 §3]] |
| DHCP 交互 | `sudo tcpdump -i vlan3032 -n -v port 67 or port 68` | [[vlan-interface-dhcp-troubleshooting_zh#4. 观察 DHCP 交互\|IV.F.06 排查 §4]] |
| 父接口上的 DHCP，带标签 + 不带标签 | `sudo tcpdump -i PARENT -e -n '(port 67 or port 68) or (vlan and (port 67 or port 68))'` | [[vlan-interface-dhcp-troubleshooting_zh#9.2 在父接口上寻找 Offer\|IV.F.06 排查 §9.2]] |
| 主动 DHCP 探测（伪造 MAC） | `sudo nmap --script broadcast-dhcp-discover -e vlan3032` | [[vlan-interface-dhcp-troubleshooting_zh#8. 从客户端探测 DHCP 服务器\|IV.F.06 排查 §8]] |
| 租约详情 | `sudo cat /run/systemd/netif/leases/*` | [[dhcp-exchange-relay-and-scopes_zh#7. 客户端知道什么、收到什么\|IV.E.02 DHCP §7]] |
| networkd 状态和日志 | `networkctl status IFACE`、`journalctl -u systemd-networkd -b` | [[vlan-interface-dhcp-troubleshooting_zh#2. 读取接口状态\|IV.F.06 排查 §2]] |
| 新的 DHCP 尝试 | `sudo networkctl reconfigure IFACE` | [[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置\|IV.F.06 排查 §9.3]] |
| netplan 文件 | `ls -l /etc/netplan/`、`sudo netplan get` | [[netplan-vlan-interface_zh#1. 查找并备份配置\|IV.F.05 Netplan §1]] |
| netplan 检查 / 应用 | `sudo netplan generate`、`sudo netplan try`、`sudo netplan apply` | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV.F.05 Netplan §8]] |
| 临时地址 | `sudo ip addr add IP/PREFIX_LEN dev IFACE` / `sudo ip addr del …` | [[vlan-interface-dhcp-troubleshooting_zh#7. 静态 IP 隔离测试\|IV.F.06 排查 §7]] |
| 重建 VLAN 接口 | `sudo ip link delete vlan3032 && sudo netplan apply` | [[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置\|IV.F.06 排查 §9.3]] |
| 操作系统 / 网络管理工具 | `cat /etc/os-release`、`nmcli connection show`、`networkctl` | [[netplan-vlan-interface_zh#2. 没有 netplan 的系统\|IV.F.05 Netplan §2]] |

## 2. 术语表

| 术语 | 含义 | 讲解位置 |
|---|---|---|
| **VLAN / 802.1Q** | 共用交换机上的一个独立二层网络，用 4 字节帧标签中的 12 位 ID 标识 | [[vlan-tagging-and-switch-ports_zh#1. 标签位于以太网帧中\|IV.F.03 VLAN 标签 §1]] |
| **接入端口（access port）** | 只属于一个 VLAN 的交换机端口；帧到达时不带标签 | [[vlan-tagging-and-switch-ports_zh#5. 端口成员关系由配置决定，而非自动发现\|IV.F.03 VLAN 标签 §5]] |
| **干道端口（trunk port）** | 承载多个 VLAN 的交换机端口，帧带标签；不带标签的帧属于本征 VLAN | [[vlan-tagging-and-switch-ports_zh#5. 端口成员关系由配置决定，而非自动发现\|IV.F.03 VLAN 标签 §5]] |
| **本征 VLAN（native VLAN）** | trunk 上不带标签的帧所属的 VLAN | [[vlan-tagging-and-switch-ports_zh#2. 交换机如何在 VLAN 内转发\|IV.F.03 VLAN 标签 §2]] |
| **SVI** | 交换机虚拟接口（Switch Virtual Interface）：三层交换机在某个 VLAN 中的 IP 接口，通常充当网关 | [[connecting-two-subnets_zh#3. 连接两个子网的方案\|IV.F.04 连接子网 §3]] |
| **直连（on-link）** | 目的地址位于直接相连的子网中：不经网关，通过 ARP 解析 | [[multi-homed-route-selection_zh#2. 最长前缀匹配\|IV.B.04 路由选择 §2]] |
| **最长前缀匹配** | Linux 使用最具体的匹配路由 | [[multi-homed-route-selection_zh#2. 最长前缀匹配\|IV.B.04 路由选择 §2]] |
| **DORA** | Discover、Offer、Request、Ack：DHCP 交互过程 | [[dhcp-exchange-relay-and-scopes_zh#2. DORA 交互\|IV.E.02 DHCP §2]] |
| **作用域 / 地址池 / 保留** | 每个子网的 DHCP 配置 / 动态地址范围 / MAC → 固定 IP | [[dhcp-exchange-relay-and-scopes_zh#5. 多台服务器、多个作用域和地址池\|IV.E.02 DHCP §5]]、[[dhcp-exchange-relay-and-scopes_zh#6. 保留地址\|IV.E.02 §6]] |
| **DHCP 中继、`giaddr`** | 把 DHCP 广播转发给远程服务器的路由器；`giaddr` 告诉服务器请求来自哪个子网 | [[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池\|IV.E.02 DHCP §4]] |
| **DHCP Snooping、IP Source Guard** | 交换机功能：只允许来自受信任端口的 DHCP 应答，只允许客户端使用 DHCP 分配的 IP | [[netplan-vlan-interface_zh#10.3 DHCP Snooping 与 IP Source Guard\|IV.F.05 Netplan §10.3]] |
