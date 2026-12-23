---
title: "IV-C-06 多宿主路由选择"
unlisted: true
permalink: vlan/multi_homed_route_selection_zh
---

[[multi-homed-route-selection_en|IV-C-06 English]] · [[networking/packet-delivery/index|IV-C 数据包转发]] · [[networking/vlans/index|IV-E VLAN 3032 笔记]]

一台电脑连着不止一个网络时（这里是主接口 `enp1s0f0np0` 加上 VLAN 接口 `vlan3032`），Linux 要为每个包决定从哪个接口出去。这样的电脑叫 **多宿主**（multi-homed）。

这一篇讲 Linux 自己加上的那条路由、“最具体的匹配胜出”规则、怎样问 Linux 它会选哪条路，以及为什么额外的网络绝不能带来第二条默认路由。

VLAN 接口的配置见 [[netplan-vlan-interface_zh|IV-E-04 Netplan VLAN 接口]]；帧随后怎样穿过交换机，见 [[vlan-tagging-and-switch-ports_zh|IV-E-02 VLAN 标签与交换机端口]]。适用于任何电脑的一般规则（直连路由和默认路由、最具体匹配规则、策略路由）见 [[routing-tables-and-route-selection_zh|IV-C-01 Linux 路由表与路由选择]]。

## 1. 直连路由自动出现

当 `vlan3032` 拿到 `10.107.32.57/24`（示例）时，Linux 会 **自动** 为这个子网加一条路由，也就是 **直连路由**（connected route）。netplan 里的 `use-routes: false`（见 [[netplan-vlan-interface_zh#3. vlans 配置块|IV-E-04 Netplan 第 3 节]]）只扔掉 DHCP 提供的 *额外* 路由（网关）；这一条会留下：

```text
$ ip route                                         (example values)
default via 10.107.30.1 dev enp1s0f0np0                  ← main interface's DHCP
10.107.30.0/24 dev enp1s0f0np0 src 10.107.30.20          ← main network, automatic
10.107.32.0/24 dev vlan3032    src 10.107.32.57          ← VLAN network, automatic
```

（示例值。三行依次是：主接口 DHCP 给的默认路由；主网络的自动直连路由；VLAN 网络的自动直连路由。）

## 2. 最长前缀匹配

对每个包，Linux 挑 **匹配的路由中最具体的那一条**（*最长前缀匹配*，详见[[routing-tables-and-route-selection_zh#5. 最长前缀匹配|IV-C-01 路由表第 5 节]]）。一个在直连子网里的目的地址是 **直连**（on-link）的：直接送达，不经过网关，它的硬件（MAC）地址靠 ARP 得到。

| 目的地址 | 匹配的路由 | 选中 | 结果 |
|---|---|---|---|
| `10.107.32.10`（在 VLAN 3032 中） | `/24` 和 `default` | `10.107.32.0/24` | 从 `vlan3032` 发出，贴上 3032 标签，发送方是 `10.107.32.57`，用 ARP 找 MAC，**不经过路由器** |
| `8.8.8.8` | 只有 `default` | `default` | 和以前一样，从主接口发给网关 |

```mermaid
flowchart TD
    P["发往目的地址 D 的数据包"] --> Q{"D 是否在<br/>10.107.32.0/24 内？"}
    Q -- "是（/24 胜过 /0）" --> V["dev vlan3032，无 via：<br/>ARP 解析 D，直接发送"]
    Q -- "否" --> G["default via 网关，<br/>dev enp1s0f0np0"]
```

## 3. 用 ip route get 询问内核

你可以问 Linux 它会走哪条路，什么都不用发：

```bash
ip route get 10.107.32.10    # 10.107.32.10 dev vlan3032 src 10.107.32.57          ← direct
ip route get 8.8.8.8         # 8.8.8.8 via 10.107.30.1 dev enp1s0f0np0 src …       ← via gateway
```

（第一行：直连；第二行：经网关。）`dev vlan3032` 后面没有 `via`，意思是直接在本地网络上发送，中间没有路由器，所以也没有防火墙。要测试某个特定发送方地址下的选择，把它加上：`ip route get IP from SRC_IP`。

## 4. 从 DHCP 租约到交换机的自动链条

整条链上没有一步需要手工操作：

```mermaid
flowchart LR
    A["DHCP 给 vlan3032<br/>分配 IP"] --> B["内核添加<br/>“网络 A 在 vlan3032<br/>上直连”"]
    B --> C["发往任何<br/>网络 A 地址的流量<br/>都走 vlan3032"]
    C --> D["内核加上<br/>3032 标签"]
    D --> E["交换机在<br/>VLAN 3032 内投递"]
```

## 5. 只保留一条默认路由

**为什么只能有一条默认路由：**如果 VLAN 的 DHCP 也加了一条默认路由，Linux 对“其他所有流量”就有两个候选。流量，包括对 SSH 登录的回复，可能从错误的接口出去。于是请求从一条路出去，回复从另一条路回来（**非对称路径**），包被 `rp_filter` 丢掉（[[#6. 反向路径过滤|IV-C-06 第 6 节]]），连接断掉。额外的网络应该只通过它的直连路由访问。

**对额外的网络，要地址，不要网关**（`use-routes: false`）。用 `ip route` 检查：必须恰好只有一行 `default via`。

## 6. 反向路径过滤

反向路径过滤是一道安全检查，防的是伪造的发送方地址。设了 `net.ipv4.conf.all.rp_filter=1`（严格模式）时，如果一个包到达的接口和 Linux 回复时会用的接口不一样，Linux 会悄悄把它扔掉。多宿主电脑上的非对称路径正是这样。通常的解决办法是设成 `2`（宽松模式）。

## 7. 使用对端在共享子网中的地址

只有共享子网里的目的地址才走直连路由。另一台机器的任何其他 IP 地址（比如它在另一个网络里的地址）只能匹配默认路由，所以发给它的流量又会经过网关和网关的防火墙。因此主机名、`/etc/hosts` 条目和程序设置都必须指向另一台机器 **在共享子网里** 的地址；这个案例里的做法见[[vlan3032-case-report_zh#7. 遗留事项|IV-E-06 案例报告第 7 节]]。
