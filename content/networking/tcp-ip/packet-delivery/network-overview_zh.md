---
title: "IV.B.01 网络总览：从地址规划到互联网通信"
unlisted: true
permalink: network/network_overview_zh
---

[[network-overview_en|IV.B.01 English]] · [[networking/tcp-ip/packet-delivery/index|IV.B.00 数据包转发]]

本页是[[networking/index|IV.–.– 网络笔记]]的入口：先确定讨论范围和所有笔记共用的示例地址，再说明各篇笔记分别回答什么问题，然后把一次完整的网站访问串起来，最后为每个概念和缩写建立索引，并链接到解释它的笔记。每篇主题笔记都可以单独阅读；每个主题只在一篇笔记中讲解，其他内容通过链接给出。

## 1. 范围与示例约定

- 主要讨论 **IPv4 与常见 Ethernet（以太网）局域网**。Wi-Fi 的无线帧格式不同，但 IP 地址、子网、网关和路由的基本思路相同。
- IPv6 的地址规则不同，用邻居发现协议（NDP）代替 ARP，用组播代替广播；不要把这些笔记的所有细节直接套到 IPv6。
- Linux 命令以 iproute2（`ip`）为例；DNS 笔记区分是否使用 systemd-resolved。

所有笔记使用同一组示例地址：

| 角色 | 示例地址 |
|---|---|
| 家里的电脑 | `192.168.1.100/24` |
| 同一局域网中的对端 | `192.168.1.20/24` |
| 默认网关，即家庭路由器的 LAN 接口 | `192.168.1.1` |
| 家庭路由器的公网地址（假想） | `203.0.113.27` |
| 远端网站服务器（假想） | `198.51.100.80` |
| 家里电脑的无线接口 | `wlan0` |

`203.0.113.0/24`、`198.51.100.0/24` 和 `192.0.2.0/24` 是文档专用地址块，不能作为真实公网服务地址使用，参见 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737)。`8.8.8.8` 只用作“某个公网目标”的例子。集群示例使用 [[site-network-design_zh#2. HPC 与 AI 集群的地址规划|IV.D.01 站点网络设计第 2 节]]中基于私有 `10.0.0.0/8` 的地址规划。

## 2. 笔记地图与阅读顺序

```mermaid
flowchart LR
    BB["基本组成"]
    subgraph ADDR["地址"]
        A1["IPv4 地址"] --> A2["子网划分与 CIDR"] --> A3["广播"]
    end
    subgraph MOVE["数据包怎样移动"]
        M1["路由表"] --> M2["ARP"] --> M3["交换"] --> M4["数据包交付"] --> M5["IP 逐跳转发"]
    end
    subgraph SITE["搭建站点网络"]
        S1["主机配置与 DHCP"] --> S2["VLAN"] --> S3["防火墙与 DMZ"] --> S4["站点设计"]
    end
    subgraph NET["连接互联网"]
        N1["公网 IP 分配"] --> N2["NAT 与 PAT"] --> N3["ISP、AS 与 BGP"]
    end
    DNS["DNS"]
    TS["排障"]
    BB --> ADDR --> MOVE --> SITE --> NET --> DNS --> TS
```

| 顺序 | 笔记 | 回答的问题 |
|---|---|---|
| 1 | [[network-building-blocks_zh\|IV.B.02 网络基本组成]] | 网络由哪些部分组成？数据怎样分层封装？端口有什么用？ |
| 2 | [[ipv4-addresses_zh\|IV.A.01 IPv4 地址]] | IPv4 地址是什么？哪些地址是公网、私有或特殊用途地址？ |
| 3 | [[ipv4-subnetting-and-cidr_zh\|IV.A.02 IPv4 子网划分与 CIDR]] | `192.168.10.25/21` 是什么意思？网络地址和广播地址怎么算？ |
| 4 | [[ipv4-broadcast_zh\|IV.A.03 IPv4 广播]] | 广播用来做什么？能传多远？ |
| 5 | [[routing-tables-and-route-selection_zh\|IV.B.03 路由表与路由选择]] | 主机怎样读路由表、选择路由？ |
| 6 | [[arp-and-neighbor-table_zh\|IV.B.05 ARP 与邻居表]] | 主机怎样找到下一跳的 MAC 地址？ |
| 7 | [[ethernet-switching-and-mac-tables_zh\|IV.B.06 以太网交换]] | 交换机怎样决定帧从哪个端口发出？ |
| 8 | [[packet-delivery_zh\|IV.B.07 本地网络中的数据包交付]] | 路由、ARP 和交换怎样配合发出一个包？ |
| 9 | [[ip-forwarding-hop-by-hop_zh\|IV.B.08 IP 逐跳转发]] | 路由器怎样处理一个包？每一跳会改变什么？ |
| 10 | [[host-network-configuration-and-dhcp_zh\|IV.E.01 主机配置与 DHCP]] | 主机需要哪些配置？DHCP 怎样分发它们？ |
| 11 | [[vlans-and-inter-vlan-routing_zh\|IV.F.01 VLAN 与 VLAN 间路由]] | 交换机怎样划分二层网络？VLAN 的网关在哪里？ |
| 12 | [[firewalls-and-dmz_zh\|IV.G.01 防火墙与 DMZ]] | 哪些流量允许通过？为什么有路由不等于允许？ |
| 13 | [[site-network-design_zh\|IV.D.01 站点网络设计]] | 管理员怎样规划地址和拓扑？站点按什么顺序搭建？ |
| 14 | [[public-ip-allocation_zh\|IV.C.01 公网 IP 分配]] | 公网地址从哪里来？ |
| 15 | [[nat-and-pat_zh\|IV.C.02 NAT 与 PAT]] | 私有地址怎样访问公网？回包怎样找回原来的主机？ |
| 16 | [[internet-routing-isps-as-and-bgp_zh\|IV.C.03 互联网路由：ISP、AS 与 BGP]] | 各自独立管理的网络怎样让整个互联网彼此可达？ |
| 17 | [[dns-and-name-resolution_zh\|IV.H.01 DNS 与名称解析]] | Linux 上名字怎样变成地址？ |
| 18 | [[linux-network-troubleshooting_zh\|IV.I.01 Linux 网络查看与排障]] | 每一层用什么命令查看？出问题时按什么顺序排查？ |

第一次阅读可以按顺序学习：先理解每个概念解决什么问题，再看例子，不需要先背缩写。缩写见本页第 5 节。

如果你带着一个具体问题而来，可以直接读这些笔记：

| 如果你想… | 阅读 |
|---|---|
| 算出一个子网的地址范围和广播地址 | [[ipv4-subnetting-and-cidr_zh#4. 完整计算一个非整字节前缀\|IV.A.02 子网划分的完整计算]] |
| 弄清为什么主机能访问邻居，却上不了互联网 | [[packet-delivery_zh\|IV.B.07 数据包交付]]，然后 [[linux-network-troubleshooting_zh#3. 按顺序缩小故障范围\|IV.I.01 排障第 3 节]] |
| 了解家用路由器实际做了什么 | [[network-building-blocks_zh#1. 网络由什么组成\|IV.B.02 网络基本组成]]、[[host-network-configuration-and-dhcp_zh\|IV.E.01 DHCP]]、[[nat-and-pat_zh\|IV.C.02 NAT 与 PAT]] |
| 为集群规划地址和 VLAN | [[site-network-design_zh\|IV.D.01 站点网络设计]]，然后读它链接的笔记 |
| 查明某个名字为什么解析不了 | [[dns-and-name-resolution_zh#6. 检查名称解析\|IV.H.01 DNS 第 6 节]] |

其他文件夹中以这些笔记为基础的笔记：

- [[vlan3032-case-report_zh|IV.F.02 VLAN 3032 案例报告]]：把 VLAN、802.1Q 标签、多宿主路由、DHCP 中继和排障用在一个真实问题上。
- [[ethernet-switch-internals_zh|IV.J.01 Ethernet 交换机内部]]：越过 MAC 地址表，深入交换机的处理流水线、QoS、缓冲与调度。
- [[data-center-fabric_zh|IV.J.02 数据中心 Fabric]]：Leaf-Spine 拓扑、ECMP、超额订阅与 Incast。
- [[rdma-roce-overview_zh|IV.K.01 RDMA 与 RoCE 总览]]：面向 RDMA 的数据中心 Fabric，建立在这里的 Ethernet 与 IP 基础之上。
- [[freeipa-dns-records_zh|VI.E.02 FreeIPA DNS 记录]]：一个 IdM 域需要的 DNS 记录。
- [[ubuntu-dns-resolver-configuration_zh|IV.H.02 Ubuntu 的 DNS 解析配置]]：逐个文件说明 Ubuntu 的解析器配置。

## 3. 一次访问的全过程

电脑 `192.168.1.100/24`（网关 `192.168.1.1`）访问一个网站，网站解析结果用文档地址 `198.51.100.80` 表示。以下是概念演示，不是可实际访问的服务器；每一步都链接到解释它的笔记。

```mermaid
sequenceDiagram
    participant PC as 电脑 192.168.1.100
    participant DNS as DNS 解析器
    participant GW as 家庭路由器（网关、NAT）
    participant NET as ISP 与其他 AS
    participant SRV as 服务器 198.51.100.80
    PC->>DNS: 网站名称对应哪个地址？
    DNS-->>PC: 198.51.100.80
    Note over PC: 查路由选中默认网关，ARP 得到网关 MAC
    PC->>GW: 帧发往网关 MAC，IP 包的目的地址是 198.51.100.80
    Note over GW: 源 192.168.1.100:50000 转换为 203.0.113.27:62001
    GW->>NET: 来自 203.0.113.27:62001 的包
    NET->>SRV: 逐跳转发
    SRV-->>NET: 回复发往 203.0.113.27:62001
    NET-->>GW: 回复到达出口
    Note over GW: 按 NAT 表还原为 192.168.1.100:50000
    GW-->>PC: 在局域网内交付回复
```

1. **查名字。** 应用从缓存或 DNS 获得网站地址。必要的 DNS 查询本身也走路由和本地交付流程。→ [[dns-and-name-resolution_zh#1. 名称解析与路由是两件事|IV.H.01 DNS 第 1 节]]
2. **选路。** 服务器不匹配本地 `/24`，也没有更具体的远程路由，于是使用默认路由。→ [[routing-tables-and-route-selection_zh#3. 默认路由与默认网关|IV.B.03 路由表第 3 节]]
3. **找本地下一跳。** 从邻居表得到网关 MAC；若没有可用记录，先 ARP 查询网关。→ [[arp-and-neighbor-table_zh#2. ARP 交换过程|IV.B.05 ARP 第 2 节]]
4. **发出第一跳。** 帧发往网关的 MAC，内部 IP 包的目的地址仍是 `198.51.100.80`。→ [[packet-delivery_zh#3. 远程通信的第一跳|IV.B.07 数据包交付第 3 节]]
5. **经过出口。** 路由器转发，并按配置把源 `192.168.1.100:50000` 转换为 `203.0.113.27:62001`。→ [[nat-and-pat_zh#1. 为什么家庭网络常用 NAT|IV.C.02 NAT 与 PAT 第 1 节]]
6. **穿越网络。** ISP 接入路由器、ISP 骨干和其他 AS 逐跳查转发表，沿事先经 BGP 学到的路径，把包送到目标 ISP 或数据中心。→ [[ip-forwarding-hop-by-hop_zh#1. 路由器怎样处理一个包|IV.B.08 IP 逐跳转发第 1 节]]、[[internet-routing-isps-as-and-bgp_zh#3. BGP 交换的是可达性信息|IV.C.03 互联网路由第 3 节]]
7. **交给服务器。** 目标网络的最后一台路由器把包交付到服务器所在子网；若该链路使用 IPv4 Ethernet，必要时通过 ARP 找服务器 MAC。服务器的协议栈把数据交给目的端口上的服务。→ [[network-building-blocks_zh#4. 端口、TCP 与 UDP|IV.B.02 基本组成第 4 节]]
8. **返回响应。** 服务器向 `203.0.113.27:62001` 回包，经互联网到达家庭出口，出口根据 NAT 映射还原为 `192.168.1.100:50000`，交给电脑。→ [[nat-and-pat_zh#4. NAT 表与返回流量|IV.C.02 NAT 与 PAT 第 4 节]]

实际使用 TCP 时，建立连接、发送请求和返回内容会涉及多个包。响应方向也要独立进行路由选择，互联网中的往返路径不一定相同，但回复必须回到持有 NAT 状态的出口（第 8 步）。即使路由都正确，防火墙策略和目标服务是否在监听，也决定访问能否成功，见 [[firewalls-and-dmz_zh#2. 有路由不等于允许|IV.G.01 防火墙第 2 节]]。

## 4. 概念索引

| 概念 | 作用 | 详见 |
|---|---|---|
| IP 地址 | 标识一个网络接口 | [[ipv4-addresses_zh#1. IP 地址是什么\|IV.A.01 IPv4 地址 §1]] |
| 前缀 / 子网掩码 | 定义一个 IP 网络的边界 | [[ipv4-subnetting-and-cidr_zh#2. CIDR 写法与前缀长度\|IV.A.02 子网划分 §2]] |
| 网络地址 / 前缀 | 表示一整个 IP 网络；路由表和互联网路由都按前缀组织 | [[ipv4-subnetting-and-cidr_zh#3. 网络地址、主机地址和广播地址\|IV.A.02 子网划分 §3]] |
| 广播地址 | 表示该子网内的所有主机 | [[ipv4-subnetting-and-cidr_zh#5. 更多网络地址与广播地址的例子\|IV.A.02 子网划分 §5]]、[[ipv4-broadcast_zh#2. 二层广播与 IPv4 广播\|IV.A.03 广播 §2]] |
| 端口 | 选择主机上的服务或通信端点 | [[network-building-blocks_zh#4. 端口、TCP 与 UDP\|IV.B.02 基本组成 §4]] |
| DHCP | 自动配置 IP、前缀、网关、DNS | [[host-network-configuration-and-dhcp_zh#3. DHCP：自动领取配置\|IV.E.01 主机配置 §3]] |
| VLAN | 在交换机上划分彼此隔离的二层广播域 | [[vlans-and-inter-vlan-routing_zh#1. VLAN 是什么\|IV.F.01 VLAN §1]] |
| DNS / 名称解析 | 回答“目标是哪个地址？” | [[dns-and-name-resolution_zh\|IV.H.01 DNS 与名称解析]] |
| 路由表 | 回答“从哪个接口发出，下一跳是谁？” | [[routing-tables-and-route-selection_zh\|IV.B.03 路由表]] |
| 默认网关 | 没有更具体路由时使用的下一跳路由器 | [[routing-tables-and-route-selection_zh#3. 默认路由与默认网关\|IV.B.03 路由表 §3]] |
| ARP | 在本地链路上把下一跳的 IPv4 地址解析为 MAC | [[arp-and-neighbor-table_zh\|IV.B.05 ARP]] |
| MAC 地址 | 二层地址，只在当前链路上有意义 | [[network-building-blocks_zh#2. 分层\|IV.B.02 基本组成 §2]] |
| 交换机 | 根据 MAC 在同一个二层网络内转发帧 | [[ethernet-switching-and-mac-tables_zh\|IV.B.06 以太网交换]] |
| 路由器 | 根据目标 IP 在不同网络之间逐跳转发包 | [[ip-forwarding-hop-by-hop_zh\|IV.B.08 IP 逐跳转发]] |
| NAT / PAT | 在私有地址与公网地址（及端口）之间转换 | [[nat-and-pat_zh\|IV.C.02 NAT 与 PAT]] |
| 防火墙 | 决定哪些流量允许通过；与 NAT 是不同功能 | [[firewalls-and-dmz_zh\|IV.G.01 防火墙与 DMZ]] |
| ISP | 把用户网络连接到互联网 | [[internet-routing-isps-as-and-bgp_zh#1. 数据进入 ISP 后会怎样\|IV.C.03 互联网路由 §1]] |
| AS / ASN | 互联网中一个独立管理的网络，及其编号 | [[internet-routing-isps-as-and-bgp_zh#2. 自治系统与 ASN\|IV.C.03 互联网路由 §2]] |
| BGP | 在 AS 之间交换前缀可达性；不是数据包要经过的一站 | [[internet-routing-isps-as-and-bgp_zh#3. BGP 交换的是可达性信息\|IV.C.03 互联网路由 §3]] |

一句话总结：

> 管理员先规划地址和子网，DHCP 或静态配置把地址交给主机；主机查路由表，决定直接交付还是交给网关——本地交付靠 ARP 和交换机，跨网通信交给路由器；私有 IPv4 访问公网通常经过 NAT，再由 ISP 和其他网络按照经 BGP 学到的前缀路由，把包一跳一跳送到目标网络。

## 5. 英文缩写速查

| 缩写 | 英文全称 | 中文解释 |
|---|---|---|
| IP | Internet Protocol | 网际协议 |
| IPv4 | Internet Protocol Version 4 | 第四版 IP 协议 |
| IPv6 | Internet Protocol Version 6 | 第六版 IP 协议 |
| CIDR | Classless Inter-Domain Routing | 无类别域间路由 |
| LPM | Longest Prefix Match | 最长前缀匹配 |
| LAN | Local Area Network | 局域网 |
| WAN | Wide Area Network | 广域网 |
| VLAN | Virtual Local Area Network | 虚拟局域网 |
| AP | Access Point | 无线接入点 |
| NIC | Network Interface Card | 网络接口卡 |
| MAC | Media Access Control | 媒体访问控制；MAC 地址是二层地址 |
| ARP | Address Resolution Protocol | 地址解析协议 |
| NDP | Neighbor Discovery Protocol | 邻居发现协议；IPv6 中代替 ARP |
| CAM | Content Addressable Memory | 内容可寻址存储器；MAC 表常称 CAM 表 |
| SVI | Switched Virtual Interface | 交换虚拟接口 |
| IPoIB | IP over InfiniBand | 在 InfiniBand 上承载 IP，接口名常为 `ib0` |
| DHCP | Dynamic Host Configuration Protocol | 动态主机配置协议 |
| DORA | Discover, Offer, Request, Acknowledge | DHCP 典型初始获取过程 |
| DNS | Domain Name System | 域名系统 |
| NSS | Name Service Switch | 名称服务切换；glibc 选择解析来源的机制 |
| mDNS | Multicast DNS | 组播 DNS，用于 `.local` 名称 |
| NXDOMAIN | Non-Existent Domain | DNS 回答：所查询的名称不存在 |
| NAT | Network Address Translation | 网络地址转换 |
| PAT | Port Address Translation | 端口地址转换 |
| NAPT | Network Address Port Translation | 网络地址与端口转换 |
| CGNAT | Carrier-Grade Network Address Translation | 运营商级网络地址转换 |
| ISP | Internet Service Provider | 互联网服务提供商 |
| IANA | Internet Assigned Numbers Authority | 互联网号码分配机构 |
| RIR | Regional Internet Registry | 区域互联网注册机构 |
| LIR | Local Internet Registry | 本地互联网注册机构 |
| RIPE NCC | Réseaux IP Européens Network Coordination Centre | RIPE 网络协调中心，区域互联网注册机构之一 |
| APNIC | Asia Pacific Network Information Centre | 亚太网络信息中心 |
| ARIN | American Registry for Internet Numbers | 美洲互联网号码注册机构 |
| LACNIC | Latin American and Caribbean Internet Addresses Registry | 拉丁美洲和加勒比地区互联网地址注册机构 |
| AFRINIC | African Network Information Centre | 非洲网络信息中心 |
| AS | Autonomous System | 自治系统 |
| ASN | Autonomous System Number | 自治系统编号 |
| BGP | Border Gateway Protocol | 边界网关协议 |
| RIB | Routing Information Base | 路由信息库 |
| FIB | Forwarding Information Base | 转发表 |
| TCP | Transmission Control Protocol | 传输控制协议 |
| UDP | User Datagram Protocol | 用户数据报协议 |
| QUIC | QUIC（名称本身，不是缩写） | 基于 UDP 的传输协议，HTTP/3 使用它 |
| ICMP | Internet Control Message Protocol | 互联网控制消息协议 |
| TTL | Time To Live | IP 包生存时间；转发时递减 |
| MTU | Maximum Transmission Unit | 最大传输单元 |
| TLS | Transport Layer Security | 传输层安全协议；HTTPS 的加密层 |
| HTTPS | Hypertext Transfer Protocol Secure | 使用加密传输的 HTTP |
| SSH | Secure Shell | 安全远程登录协议 |
| DMZ | Demilitarized Zone | 用于隔离对外服务的网络区域 |
| OSI | Open Systems Interconnection | 开放系统互连参考模型 |
| L2 | Layer 2 | 数据链路层 |
| L3 | Layer 3 | 网络层 |
| L4 | Layer 4 | 传输层 |
| GW | Gateway | 网关 |
| HPC | High-Performance Computing | 高性能计算 |
| RFC | Request for Comments | 互联网标准与技术文档系列 |
