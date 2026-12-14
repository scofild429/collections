---
title: "IV.B.08 IP 逐跳转发：路由器做什么"
unlisted: true
permalink: network/ip_forwarding_hop_by_hop_zh
---

[[ip-forwarding-hop-by-hop_en|IV.B.08 English]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 数据包转发]] · [[network-overview_zh|IV.B.01 网络总览]]

路由器主要工作在 L3（网络层）。本篇说明路由器怎样处理每个包、每一跳会改变哪些头部字段、TTL 有什么作用，以及“学习路由”与“转发数据包”有什么区别。主机怎样把包交给第一台路由器，见 [[packet-delivery_zh|IV.B.07 数据包交付]]；互联网中网络之间的路由怎样学习，见 [[internet-routing-isps-as-and-bgp_zh|IV.C.03 互联网路由：ISP、AS 与 BGP]]。

## 1. 路由器怎样处理一个包

路由器收到发给自己接口的帧后，取出 IP 包，根据目标 IP 查路由，决定下一跳和出口：

```mermaid
flowchart TD
    A["收到帧并取出 IP 包"] --> B["检查目的 IP，查路由 / 转发表（最长前缀匹配）"]
    B --> C["选择出口接口与下一跳"]
    C --> D["更新 TTL 等必要字段，执行适用的策略"]
    D --> E["按出口链路重新封装并发送"]
```

这里的查找与主机一样使用最长前缀匹配，见[[routing-tables-and-route-selection_zh#5. 最长前缀匹配|IV.B.03 路由表第 5 节]]。

路由器不需要知道完整的最终路径，只需要知道“下一步交给谁”。例如到 `8.8.8.8` 的下一跳可能是运营商内部某个接口 `10.200.1.1`。这个私有下一跳地址只需在该内部链路中可达，不表示最终目标变成了私有地址。

```text
Router A → Router B → Router C → 目标网络 → Server
```

每个路由器都作自己的下一跳决定，不需要在每个数据包中携带完整的设备路径。

## 2. 每经过一个路由器，什么会变化

| 信息 | 普通路由转发时的情况 |
|---|---|
| 源 IP、目的 IP | 通常保持不变，表示端到端通信；NAT 等功能可能修改它们（[[nat-and-pat_zh\|IV.C.02 NAT 与 PAT]]） |
| TCP / UDP 端口 | 通常保持不变；PAT 等功能可能修改它们 |
| Ethernet 源 / 目的 MAC | 跨越路由器进入新的 Ethernet 链路时，重新封装为该链路的地址 |
| IPv4 TTL | 转发时递减，耗尽则丢弃，避免包无休止地循环 |
| IPv4 头部校验和 | 因 TTL 等头部字段改变而更新 |

不是所有互联网链路都是 Ethernet，其他链路会使用相应的封装。IPv4 转发与 TTL 的规则见 [RFC 1812](https://www.rfc-editor.org/rfc/rfc1812)。

## 3. TTL 与 ICMP 超时

TTL（Time To Live）可以先理解为数据包剩余的跳数预算。它耗尽时通常会触发 ICMP（Internet Control Message Protocol）超时消息（Time Exceeded）；`traceroute` 一类工具利用这类反馈探测路径（见[[linux-network-troubleshooting_zh#4. 读结果时的注意事项|IV.I.01 排障第 4 节]]）。

## 4. 学习路由与转发数据包：RIB 与 FIB

进阶资料中会出现两个名字：

- **RIB（Routing Information Base，路由信息库）**：维护学习到和选择的路由信息。
- **FIB（Forwarding Information Base，转发表）**：供实际转发查找使用的信息。

要区分两个过程：

```text
学习路径：BGP 等路由协议交换信息 → 选出路由 → 安装转发表
发送数据：收到普通 IP 包 → 查已有转发表 → 交给下一跳
```

通过路由协议学习或配置得到可用路径，再据此逐包转发；不是每收到一个包都重新运行一次路由协议。

## 5. 易错点

| 容易误解的说法 | 应如何理解 |
|---|---|
| “路由器一定修改源 IP” | 普通路由通常保持源、目的 IP；NAT 是单独的转换功能 |
| “路由器知道到目标的完整路径” | 它只选择下一跳；每个路由器各自决定 |
| “每个包都要运行一次路由协议” | 路由事先学好；每个包只查转发表 |
