---
title: "IV-D-01 公网 IP 地址分配"
unlisted: true
permalink: network/public_ip_allocation_zh
---

[[public-ip-allocation_en|IV-D-01 English]] · [[networking/internet-access/index|IV-D 互联网接入]] · [[network-overview_zh|IV-A-01 网络总览]]

你不能自己随便挑公网 IPv4 地址。它们通过一套遍布全球的注册机构发下来，有点像电话号码。这一篇讲这条链，以及为什么拥有一个地址不等于别人能通过它找到你。公网地址与私有、特殊用途地址的区别见 [[ipv4-addresses_zh|IV-B-01 IPv4 地址]]；内部（私有）地址怎样规划见 [[site-network-design_zh|IV-E-01 站点网络设计]]。

## 1. 分配层级

简化来看：

```mermaid
flowchart TD
    IANA["IANA：协调全球顶层号码资源"] --> RIR["RIR，区域互联网注册机构"]
    RIR --> ISP["ISP / LIR / 大型组织"]
    ISP --> END["企业、数据中心、普通用户"]
```

- IANA（Internet Assigned Numbers Authority，互联网号码分配机构）在全球最顶层管理互联网的各种号码，包括 IP 地址。参见 [IANA 地址资源说明](https://www.iana.org/numbers)。
- RIR（Regional Internet Registry，区域互联网注册机构）为世界上的一个区域登记和分发地址（第 2 节）。
- LIR（Local Internet Registry，本地互联网注册机构）是 RIR 下面的本地注册机构，常常就是一家网络服务商。

真实的链条中间可能还有别的层，比如国家级注册机构；大多数用户从来不直接和 RIR 打交道。

## 2. 五个 RIR

| RIR | 主要服务区域 |
|---|---|
| RIPE NCC | 欧洲、中东和部分中亚地区 |
| ARIN | 美国、加拿大和部分加勒比地区 |
| APNIC | 亚太地区 |
| LACNIC | 拉丁美洲和部分加勒比地区 |
| AFRINIC | 非洲 |

比如，欧洲的网络服务商、大学和大型机构通常通过 RIPE NCC 拿到地址。Deutsche Telekom、Vodafone 和 O2 都是网络服务商（ISP，Internet Service Provider）的例子。服务商可以把自己手里的地址块分一部分给客户；用示例地址来说，就是从 `203.0.113.0/24` 里给一个客户 `203.0.113.27`。

## 3. 有地址不等于可达

有权使用一个地址，和别人能通过它找到你，是两回事，就像有了电话号码，线路没接通也没用。发往这个地址的流量还需要：

| 条件 | 详见 |
|---|---|
| 一条通往网络服务商的连接 | [[internet-routing-isps-as-and-bgp_zh#1. 数据进入 ISP 后会怎样\|IV-D-03 互联网路由第 1 节]] |
| 向互联网上其他地方宣布：这个地址块可以从这里到达 | [[internet-routing-isps-as-and-bgp_zh#3. BGP 交换的是可达性信息\|IV-D-03 互联网路由第 3 节]] |
| 沿路的每个路由器都正确地把流量传下去 | [[ip-forwarding-hop-by-hop_zh\|IV-C-06 IP 逐跳转发]] |

## 4. 易错点

| 常见的误解 | 实际是怎样 |
|---|---|
| “只要拥有一个公网地址块，别人就能访问它” | 还需要一条通往服务商的连接、路由通告，以及沿路正确的转发 |
| “每个机构都直接从 RIR 拿地址” | 大多数从网络服务商或 LIR 拿；有些链条里还有国家级注册机构 |
