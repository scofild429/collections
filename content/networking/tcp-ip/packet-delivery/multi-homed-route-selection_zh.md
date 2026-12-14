---
title: "IV.B.04 多宿主主机的路由选择"
unlisted: true
permalink: vlan/multi_homed_route_selection_zh
---

[[multi-homed-route-selection_en|IV.B.04 English]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 数据包转发]] · [[networking/site-networks/vlans/index|IV.F.00 VLAN 3032 笔记]]

当一台主机连着不止一个网络时（这里是主接口 `enp1s0f0np0` 加 VLAN 接口 `vlan3032`），内核会为每个数据包决定从哪个接口发出。本篇说明自动生成的直连路由、最长前缀匹配、怎样向内核询问它的决定，以及为什么额外的网络不能带来第二条默认路由。VLAN 接口的配置见 [[netplan-vlan-interface_zh|IV.F.05 Netplan VLAN 接口]]；帧随后怎样穿过交换机见 [[vlan-tagging-and-switch-ports_zh|IV.F.03 VLAN 标签与交换机端口]]。适用于任何主机的一般规则，即直连路由与默认路由、最长前缀匹配和策略路由，见 [[routing-tables-and-route-selection_zh|IV.B.03 Linux 路由表与路由选择]]。

## 1. 直连路由自动出现

当 `vlan3032` 获得 `10.107.32.57/24`（示例）时，内核会**自动**为该子网添加一条直连路由。netplan 中的 `use-routes: false`（见 [[netplan-vlan-interface_zh#3. vlans 配置块|IV.F.05 Netplan 第 3 节]]）只丢弃 DHCP 提供的*额外*路由（网关）；这一条会保留：

```text
$ ip route                                         (example values)
default via 10.107.30.1 dev enp1s0f0np0                  ← main interface's DHCP
10.107.30.0/24 dev enp1s0f0np0 src 10.107.30.20          ← main network, automatic
10.107.32.0/24 dev vlan3032    src 10.107.32.57          ← VLAN network, automatic
```

（示例值。三行依次是：主接口 DHCP 给的默认路由；主网络的自动直连路由；VLAN 网络的自动直连路由。）

## 2. 最长前缀匹配

对每个数据包，Linux 选择**最具体的匹配路由**（*最长前缀匹配*，详见[[routing-tables-and-route-selection_zh#5. 最长前缀匹配|IV.B.03 路由表第 5 节]]）。位于直连子网内的目的地址是**直连（on-link）**的：不经网关，通过 ARP 解析其 MAC。

| 目的地址 | 匹配的路由 | 选中 | 结果 |
|---|---|---|---|
| `10.107.32.10`（在 VLAN 3032 中） | `/24` 和 `default` | `10.107.32.0/24` | 从 `vlan3032` 发出，带 3032 标签，源地址 `10.107.32.57`，ARP 解析 MAC，**不经路由器** |
| `8.8.8.8` | 只有 `default` | `default` | 和以前一样，从主接口发往网关 |

```mermaid
flowchart TD
    P["发往目的地址 D 的数据包"] --> Q{"D 是否在<br/>10.107.32.0/24 内？"}
    Q -- "是（/24 胜过 /0）" --> V["dev vlan3032，无 via：<br/>ARP 解析 D，直接发送"]
    Q -- "否" --> G["default via 网关，<br/>dev enp1s0f0np0"]
```

## 3. 用 ip route get 询问内核

不发送任何数据，直接询问内核：

```bash
ip route get 10.107.32.10    # 10.107.32.10 dev vlan3032 src 10.107.32.57          ← direct
ip route get 8.8.8.8         # 8.8.8.8 via 10.107.30.1 dev enp1s0f0np0 src …       ← via gateway
```

（第一行：直连；第二行：经网关。）`dev vlan3032` 且没有 `via` 表示：直接、直连、不经路由器、不经防火墙。要测试某个特定源地址下的决定，加上它：`ip route get IP from SRC_IP`。

## 4. 从 DHCP 租约到交换机的自动链条

完整的自动链条：

```mermaid
flowchart LR
    A["DHCP 给 vlan3032<br/>分配 IP"] --> B["内核添加<br/>“网络 A 在 vlan3032<br/>上直连”"]
    B --> C["发往任何<br/>网络 A 地址的流量<br/>都走 vlan3032"]
    C --> D["内核加上<br/>3032 标签"]
    D --> E["交换机在<br/>VLAN 3032 内投递"]
```

## 5. 只保留一条默认路由

**为什么只能有一条默认路由：** 如果 VLAN 的 DHCP 也装上一条默认路由，Linux 对“其他所有流量”就有两个候选出口。流量（包括 SSH 回复）可能从错误的接口离开，造成非对称路径、`rp_filter` 丢包（[[#6. 反向路径过滤|IV.B.04 第 6 节]]）和会话中断。额外的网络应当只通过它的直连路由访问。

**对额外的网络，只要地址，不要网关**（`use-routes: false`）。用 `ip route` 检查：必须恰好只有一行 `default via`。

## 6. 反向路径过滤

`net.ipv4.conf.all.rp_filter=1`（严格模式）会悄悄丢弃这样的数据包：它到达的接口不是 Linux 回复时会使用的那个接口。这是多宿主主机上非对称路径的典型现象。通常的解决办法是设为 `2`（宽松模式）。

## 7. 使用对端在共享子网中的地址

只有共享子网内的目的地址才走直连路由。对端的任何其他 IP（例如它在另一个网络中的地址）只能匹配默认路由，又会经过网关及其防火墙。因此主机名、`/etc/hosts` 条目和应用配置都必须指向对端**在共享子网中**的地址；案例中的具体做法见[[vlan3032-case-report_zh#7. 遗留事项|IV.F.02 案例报告第 7 节]]。
