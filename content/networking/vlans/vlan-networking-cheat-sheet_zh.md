---
title: "IV-E-07 VLAN 与 DHCP 速查表"
unlisted: true
permalink: vlan/vlan_networking_cheat_sheet_zh
---

[[vlan-networking-cheat-sheet_en|IV-E-07 English]] · [[networking/vlans/index|IV-E VLAN]]

这是一页清单，列出这些 VLAN 笔记里用到的命令和术语，方便快速查找。每一行都链接到讲解它的那一节；解释在那里，不在这里。

接口名字来自 VLAN 3032 案例：真正的网卡 `enp1s0f0np0` 和 VLAN 接口 `vlan3032`。命令里，`IFACE` 代表 `vlan3032` 这样的接口，`PARENT` 代表它底下那块真正的网卡，`IP` 和 `SRC_IP` 代表地址，`PREFIX_LEN` 代表 `24` 这样的前缀长度。

## 1. 命令

| 用途 | 命令 | 在哪里讲 |
|---|---|---|
| 接口和地址 | `ip -br link`、`ip -br addr`、`ip -d link show vlan3032` | [[netplan-vlan-interface_zh#9. 验证结果\|IV-E-04 Netplan §9]] |
| 路由，以及对某个目的地挑哪条路 | `ip route`、`ip route get IP`、`ip route get IP from SRC_IP` | [[multi-homed-route-selection_zh#3. 用 ip route get 询问内核\|IV-C-06 路由选择 §3]] |
| 邻居 / ARP 缓存 | `ip neigh show` | [[vlan-tagging-and-switch-ports_zh#6. 交换机如何学习 MAC 地址\|IV-E-02 VLAN 标签 §6]] |
| 在同一个本地网络（L2）上吗？ | `sudo arping -I IFACE -c 3 IP` | [[connecting-two-subnets_zh#2. 测试两个子网是否共享二层\|IV-E-03 连接子网 §2]] |
| 这个 IP 空着吗？（有没有人已经在用？） | `sudo arping -D -I IFACE -c 3 IP`（没有回答 = 空着） | [[vlan-interface-dhcp-troubleshooting_zh#7. 静态 IP 隔离测试\|IV-E-05 排查 §7]] |
| 父接口上的 VLAN 帧 | `sudo tcpdump -i enp1s0f0np0 -e -n vlan 3032` | [[vlan-interface-dhcp-troubleshooting_zh#3. 检查带标签的帧是否到达\|IV-E-05 排查 §3]] |
| DHCP 对话 | `sudo tcpdump -i vlan3032 -n -v port 67 or port 68` | [[vlan-interface-dhcp-troubleshooting_zh#4. 观察 DHCP 交互\|IV-E-05 排查 §4]] |
| 父接口上的 DHCP，带标签 + 不带标签 | `sudo tcpdump -i PARENT -e -n '(port 67 or port 68) or (vlan and (port 67 or port 68))'` | [[vlan-interface-dhcp-troubleshooting_zh#9.2 在父接口上寻找 Offer\|IV-E-05 排查 §9.2]] |
| 直接问 DHCP 服务器（用一个编出来的 MAC） | `sudo nmap --script broadcast-dhcp-discover -e vlan3032` | [[vlan-interface-dhcp-troubleshooting_zh#8. 从客户端探测 DHCP 服务器\|IV-E-05 排查 §8]] |
| 租约详情 | `sudo cat /run/systemd/netif/leases/*` | [[dhcp-exchange-relay-and-scopes_zh#7. 客户端知道什么、收到什么\|IV-D-02 DHCP §7]] |
| networkd 状态和日志 | `networkctl status IFACE`、`journalctl -u systemd-networkd -b` | [[vlan-interface-dhcp-troubleshooting_zh#2. 读取接口状态\|IV-E-05 排查 §2]] |
| 重新试一次 DHCP | `sudo networkctl reconfigure IFACE` | [[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置\|IV-E-05 排查 §9.3]] |
| netplan 文件 | `ls -l /etc/netplan/`、`sudo netplan get` | [[netplan-vlan-interface_zh#1. 查找并备份配置\|IV-E-04 Netplan §1]] |
| netplan 检查 / 应用 | `sudo netplan generate`、`sudo netplan try`、`sudo netplan apply` | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV-E-04 Netplan §8]] |
| 临时地址（重启后消失） | `sudo ip addr add IP/PREFIX_LEN dev IFACE` / `sudo ip addr del …` | [[vlan-interface-dhcp-troubleshooting_zh#7. 静态 IP 隔离测试\|IV-E-05 排查 §7]] |
| 重建 VLAN 接口 | `sudo ip link delete vlan3032 && sudo netplan apply` | [[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置\|IV-E-05 排查 §9.3]] |
| Linux 版本 / 网络工具 | `cat /etc/os-release`、`nmcli connection show`、`networkctl` | [[netplan-vlan-interface_zh#2. 没有 netplan 的系统\|IV-E-04 Netplan §2]] |

## 2. 术语表

| 术语 | 意思 | 在哪里讲 |
|---|---|---|
| **VLAN / 802.1Q** | 共用交换机上的一个独立本地网络，用每个帧上一个 4 字节标签里的 12 位编号来区分 | [[vlan-tagging-and-switch-ports_zh#1. 标签位于以太网帧中\|IV-E-02 VLAN 标签 §1]] |
| **接入端口（access port）** | 只属于一个 VLAN 的交换机插口；帧到达时不带标签 | [[vlan-tagging-and-switch-ports_zh#5. 端口成员关系由配置决定，而非自动发现\|IV-E-02 VLAN 标签 §5]] |
| **干道端口（trunk port）** | 承载好几个 VLAN 的交换机插口，帧带标签；不带标签的帧属于本征 VLAN | [[vlan-tagging-and-switch-ports_zh#5. 端口成员关系由配置决定，而非自动发现\|IV-E-02 VLAN 标签 §5]] |
| **本征 VLAN（native VLAN）** | trunk 上不带标签的帧所属的 VLAN | [[vlan-tagging-and-switch-ports_zh#2. 交换机如何在 VLAN 内转发\|IV-E-02 VLAN 标签 §2]] |
| **SVI** | 交换机虚拟接口（Switch Virtual Interface）：一台能路由的交换机在某个 VLAN 里的 IP 地址，通常就是网关 | [[connecting-two-subnets_zh#3. 连接两个子网的方案\|IV-E-03 连接子网 §3]] |
| **直连（on-link）** | 目的地在你自己的某个子网里：不经网关，它的 MAC 从 ARP 得到 | [[multi-homed-route-selection_zh#2. 最长前缀匹配\|IV-C-06 路由选择 §2]] |
| **最长前缀匹配** | Linux 在匹配的路由中选最具体的那一条 | [[multi-homed-route-selection_zh#2. 最长前缀匹配\|IV-C-06 路由选择 §2]] |
| **DORA** | Discover、Offer、Request、Ack：DHCP 对话 | [[dhcp-exchange-relay-and-scopes_zh#2. DORA 交互\|IV-D-02 DHCP §2]] |
| **作用域 / 地址池 / 保留** | 一个子网的 DHCP 设置 / 要分出去的地址范围 / 绑定到固定 IP 的 MAC | [[dhcp-exchange-relay-and-scopes_zh#5. 多台服务器、多个作用域和地址池\|IV-D-02 DHCP §5]]、[[dhcp-exchange-relay-and-scopes_zh#6. 保留地址\|IV-D-02 §6]] |
| **DHCP 中继、`giaddr`** | 把 DHCP 广播转交给别处服务器的路由器；`giaddr` 告诉服务器请求来自哪个子网 | [[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池\|IV-D-02 DHCP §4]] |
| **DHCP Snooping、IP Source Guard** | 交换机功能：只接受来自受信任端口的 DHCP 回答，只允许电脑使用 DHCP 给的 IP | [[netplan-vlan-interface_zh#10.3 DHCP Snooping 与 IP Source Guard\|IV-E-04 Netplan §10.3]] |
