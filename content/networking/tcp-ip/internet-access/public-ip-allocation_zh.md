---
title: "IV.C.01 公网 IP 地址分配：IANA、RIR 与 ISP"
unlisted: true
permalink: network/public_ip_allocation_zh
---

[[public-ip-allocation_en|IV.C.01 English]] · [[networking/tcp-ip/internet-access/index|IV.C.00 互联网接入]] · [[network-overview_zh|IV.B.01 网络总览]]

公网 IPv4 地址不能随便选择，需要按照全球互联网地址管理体系分配。本篇说明这条分配链，以及为什么拥有地址不等于别人能访问到它。公网地址与私有、特殊用途地址的区别见 [[ipv4-addresses_zh|IV.A.01 IPv4 地址]]；内部（私有）地址怎样规划见 [[site-network-design_zh|IV.D.01 站点网络设计]]。

## 1. 分配层级

简化关系如下：

```mermaid
flowchart TD
    IANA["IANA：协调全球顶层号码资源"] --> RIR["RIR，区域互联网注册机构"]
    RIR --> ISP["ISP / LIR / 大型组织"]
    ISP --> END["企业、数据中心、普通用户"]
```

- IANA（Internet Assigned Numbers Authority，互联网号码分配机构）协调全球顶层互联网号码资源，包括 IP 地址空间。参见 [IANA 地址资源说明](https://www.iana.org/numbers)。
- RIR（Regional Internet Registry，区域互联网注册机构）负责某个区域的注册与分配体系（第 2 节）。
- LIR（Local Internet Registry）是 RIR 之下的本地互联网注册机构。

实际分配链可能包含国家级注册机构等中间层，不是所有用户都直接向 RIR 申请。

## 2. 五个 RIR

| RIR | 主要服务区域 |
|---|---|
| RIPE NCC | 欧洲、中东和部分中亚地区 |
| ARIN | 美国、加拿大和部分加勒比地区 |
| APNIC | 亚太地区 |
| LACNIC | 拉丁美洲和部分加勒比地区 |
| AFRINIC | 非洲 |

例如，欧洲的 ISP、大学和大型机构通常通过 RIPE NCC 体系获得资源。Deutsche Telekom、Vodafone、O2 等是 ISP（Internet Service Provider，互联网服务提供商）的例子。ISP 可以把自己管理的地址块再分配给客户；用文档地址模拟，就是从 `203.0.113.0/24` 中给一个客户分配 `203.0.113.27`。

## 3. 有地址不等于可达

获得地址使用权与让别人能够到达这个地址是两回事。发往该地址的流量还需要：

| 条件 | 详见 |
|---|---|
| 到运营商的上游连接 | [[internet-routing-isps-as-and-bgp_zh#1. 数据进入 ISP 后会怎样\|IV.C.03 互联网路由第 1 节]] |
| 该前缀的路由通告 | [[internet-routing-isps-as-and-bgp_zh#3. BGP 交换的是可达性信息\|IV.C.03 互联网路由第 3 节]] |
| 沿途正确的转发 | [[ip-forwarding-hop-by-hop_zh\|IV.B.08 IP 逐跳转发]] |

## 4. 易错点

| 容易误解的说法 | 应如何理解 |
|---|---|
| “获得了公网地址块，别人就能访问” | 还需要上游连接、路由通告和正确的转发配置 |
| “每个机构都直接从 RIR 获得地址” | 多数从 ISP 或 LIR 获得；有些分配链还包含国家级注册机构 |
