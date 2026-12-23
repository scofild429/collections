---
title: "IV-C-05 IP 逐跳转发"
unlisted: true
permalink: network/ip_forwarding_hop_by_hop_zh
---

[[ip-forwarding-hop-by-hop_en|IV-C-05 English]] · [[networking/packet-delivery/index|IV-C 数据包转发]] · [[network-overview_zh|IV-A-01 网络总览]]

**路由器**（router）把不同的网络连在一起，把包从一个网络传到下一个，就像邮件分拣中心把信一站站往下传。路由器工作在第 3 层（网络层，IP 地址所在的那一层）。

这一篇讲路由器对每个包做什么、包上的标签（**头部**，header）在每一步（**跳**，hop）会改哪些部分、TTL 是干什么的，以及学习路由和真正转发包有什么不同。主机怎样把包交给第一台路由器，见 [[packet-delivery_zh|IV-C-04 数据包交付]]；互联网中网络之间的路由怎样学习，见 [[internet-routing-isps-as-and-bgp_zh|IV-H-03 互联网路由：ISP、AS 与 BGP]]。

## 1. 路由器怎样处理一个包

路由器收到一个发给它某个接口的帧后，取出里面的 IP 包，查目标 IP 地址，选出下一跳和从哪个接口发出去：

```mermaid
flowchart TD
    A["收到帧并取出 IP 包"] --> B["检查目的 IP，查路由 / 转发表（最长前缀匹配）"]
    B --> C["选择出口接口与下一跳"]
    C --> D["更新 TTL 等必要字段，执行适用的策略"]
    D --> E["按出口链路重新封装并发送"]
```

这次查找和普通电脑一样，用的是“最具体的匹配胜出”规则（最长前缀匹配），见[[routing-tables-and-route-selection_zh#5. 最长前缀匹配|IV-C-01 路由表第 5 节]]。

路由器不需要知道整条路线，只需要知道下一个接手的是谁，就像分拣中心只需要知道把信放上哪辆车。比如去 `8.8.8.8` 的下一跳，可能是服务商网络内部的一个接口 `10.200.1.1`。这个私有的下一跳地址只要在那条内部链路上能到达就行；最终的目标并不会变成私有地址。

```text
Router A → Router B → Router C → 目标网络 → Server
```

每个路由器自己决定下一跳；包里并不带着沿途所有设备的清单。

## 2. 每经过一个路由器，什么会变化

| 信息 | 普通的路由转发时 |
|---|---|
| 发送方 IP、目的 IP | 通常不变：它们标明通信的两端；NAT 这类功能可能改它们（[[nat-and-pat_zh\|IV-H-02 NAT 与 PAT]]） |
| TCP / UDP 端口 | 通常不变；PAT 这类功能可能改它们 |
| Ethernet 发送方 / 目的 MAC | 包每经过一个路由器进入一条新的 Ethernet 链路，就重写一次（每到一个分拣中心换一个新信封） |
| IPv4 TTL | 每个路由器减一；减到零，包就被扔掉，这样包不会永远绕圈子 |
| IPv4 头部校验和 | 重新计算，因为 TTL 等头部字段变了 |

不是每条互联网链路都是 Ethernet；别的链路用自己的方式包装数据。IPv4 转发与 TTL 的规则见 [RFC 1812](https://www.rfc-editor.org/rfc/rfc1812)。

## 3. TTL 与 ICMP 超时

可以把 TTL（Time To Live）想成这个包还能经过多少个路由器。它用完时，路由器通常会送回一条 ICMP（Internet Control Message Protocol）“超时”（Time Exceeded）消息。`traceroute` 这类工具就是靠这些消息画出路径的（见[[linux-network-troubleshooting_zh#4. 读结果时的注意事项|IV-J-01 排障第 4 节]]）。

## 4. 学习路由与转发数据包：RIB 与 FIB

在更深入的资料里你会看到两个词：

- **RIB（Routing Information Base，路由信息库）**：路由器学到并选中的所有路由，像一本公路地图册。
- **FIB（Forwarding Information Base，转发表）**：每个包实际要查的速查表，像贴在分拣台上的小抄。

要把这两件事分开看：

```text
学习路径：BGP 等路由协议交换信息 → 选出路由 → 安装转发表
发送数据：收到普通 IP 包 → 查已有转发表 → 交给下一跳
```

路由是事先学好的（通过路由协议）或手工设好的，之后包就按它们转发；路由协议不会为每个包再跑一遍。

## 5. 易错点

| 常见的误解 | 实际是怎样 |
|---|---|
| “路由器总会改发送方 IP” | 普通路由保持发送方和目的 IP 不变；NAT 是另一个换地址的功能 |
| “路由器知道到目标的整条路” | 它只挑下一跳；每个路由器各自决定 |
| “每个包都要跑一次路由协议” | 路由事先学好；每个包只需要查一下转发表 |
