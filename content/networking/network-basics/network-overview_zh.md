---
title: "IV-A-01 网络总览"
unlisted: true
permalink: network/network_overview_zh
---

[[network-overview_en|IV-A-01 English]] · [[networking/network-basics/index|IV-A 网络基础]]

如果你想弄懂电脑之间怎样通信，从你的笔记本到地球另一边的一个网站，就从这里开始。

这一页是[[networking/index|IV 网络笔记]]的入口。它说明这些笔记讲什么、共用哪些示例地址、哪篇笔记回答哪个问题。它还从头到尾跟踪一次网站访问，并列出每个概念和缩写，链接到讲解它的笔记。每篇笔记都可以单独读：它只讲自己的主题，其他内容都通过链接给出。

## 1. 范围与示例约定

- 这些笔记主要讲 **普通有线本地网络（以太网局域网）上的 IPv4**。IPv4 就是大家熟悉的那种地址，比如 `192.168.1.100`。Wi-Fi 包装数据的方式稍有不同，但地址、子网、网关和路由的道理一样。
- IPv6 是较新的地址，规则不一样：它用邻居发现协议（NDP）代替 ARP，用组播代替广播。别以为这里的每个细节也适用于 IPv6。
- Linux 例子用的是 `ip` 命令（来自 iproute2 软件包）；DNS 笔记把用和不用 systemd-resolved 的系统分开讲。

所有笔记都用同一组示例地址：

| 角色 | 示例地址 |
|---|---|
| 家里的电脑 | `192.168.1.100/24` |
| 同一个局域网里的另一台设备 | `192.168.1.20/24` |
| 默认网关（家用路由器朝向局域网的接口） | `192.168.1.1` |
| 家用路由器的公网地址（虚构） | `203.0.113.27` |
| 远方的网站服务器（虚构） | `198.51.100.80` |
| 家里电脑的无线接口 | `wlan0` |

`203.0.113.0/24`、`198.51.100.0/24` 和 `192.0.2.0/24` 是专门留给文档举例用的，所以永远不属于真实的服务器，参见 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737)。`8.8.8.8` 只代表“互联网上的某个地方”。计算集群的例子用的是 [[site-network-design_zh#2. HPC 与 AI 集群的地址规划|IV-G-01 站点网络设计第 2 节]]里基于私有 `10.0.0.0/8` 的规划。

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
| 1 | [[network-building-blocks_zh\|IV-A-02 网络基本组成]] | 网络由什么组成？数据怎样一层层包起来？端口有什么用？ |
| 2 | [[ipv4-addresses_zh\|IV-B-01 IPv4 地址]] | IPv4 地址是什么？哪些地址是公网的、私有的，或者留作特殊用途？ |
| 3 | [[ipv4-subnetting-and-cidr_zh\|IV-B-02 IPv4 子网划分与 CIDR]] | `192.168.10.25/21` 是什么意思？一个网络的第一个和最后一个地址怎么算？ |
| 4 | [[ipv4-broadcast_zh\|IV-B-03 IPv4 广播]] | 发给所有人的消息（广播）用来干什么？能传多远？ |
| 5 | [[routing-tables-and-route-selection_zh\|IV-C-01 路由表与路由选择]] | 电脑怎样读它的路由清单，并挑出一条？ |
| 6 | [[arp-and-neighbor-table_zh\|IV-C-02 ARP 与邻居表]] | 电脑怎样找到路上下一台设备的硬件地址？ |
| 7 | [[ethernet-switching-and-mac-tables_zh\|IV-C-03 以太网交换]] | 交换机怎样决定数据从哪个插口发出去？ |
| 8 | [[packet-delivery_zh\|IV-C-04 本地网络中的数据包交付]] | 路由、ARP 和交换机怎样配合，发出一个包？ |
| 9 | [[ip-forwarding-hop-by-hop_zh\|IV-C-05 IP 逐跳转发]] | 路由器怎样处理一个包？每一步改变了什么？ |
| 10 | [[host-network-configuration-and-dhcp_zh\|IV-D-01 主机配置与 DHCP]] | 一台电脑需要哪些设置？DHCP 怎样把它们发下去？ |
| 11 | [[vlans-and-inter-vlan-routing_zh\|IV-E-01 VLAN 与 VLAN 间路由]] | 怎样把交换机分成几个独立的本地网络？每个网络的网关在哪里？ |
| 12 | [[firewalls-and-dmz_zh\|IV-F-01 防火墙与 DMZ]] | 哪些流量允许通过？为什么有路由不等于允许通过？ |
| 13 | [[site-network-design_zh\|IV-G-01 站点网络设计]] | 管理员怎样规划地址和布局？一个站点按什么顺序搭起来？ |
| 14 | [[public-ip-allocation_zh\|IV-H-01 公网 IP 分配]] | 公网地址从哪里来？ |
| 15 | [[nat-and-pat_zh\|IV-H-02 NAT 与 PAT]] | 私有地址怎样上互联网？回答怎样找回来？ |
| 16 | [[internet-routing-isps-as-and-bgp_zh\|IV-H-03 互联网路由：ISP、AS 与 BGP]] | 成千上万个各自管理的网络，怎样连成一个互联网？ |
| 17 | [[dns-and-name-resolution_zh\|IV-I-01 DNS 与名称解析]] | 在 Linux 上，网站那样的名字怎样变成地址？ |
| 18 | [[linux-network-troubleshooting_zh\|IV-J-01 Linux 网络查看与排障]] | 每一层用哪个命令查？找故障按什么顺序？ |

第一次读，就按顺序来：先弄懂每个概念解决什么问题，再看例子。不用先背缩写；它们都列在第 5 节。

如果你是带着一个具体问题来的，下面这些笔记会直接回答它：

| 如果你想…… | 读 |
|---|---|
| 算出一个子网的地址范围和广播地址 | [[ipv4-subnetting-and-cidr_zh#4. 完整计算一个非整字节前缀\|IV-B-02 子网划分的完整计算]] |
| 弄懂为什么电脑能连上邻居，却上不了互联网 | [[packet-delivery_zh\|IV-C-04 数据包交付]]，然后 [[linux-network-troubleshooting_zh#3. 按顺序缩小故障范围\|IV-J-01 排障第 3 节]] |
| 知道家用路由器到底做了什么 | [[network-building-blocks_zh#1. 网络由什么组成\|IV-A-02 网络基本组成]]、[[host-network-configuration-and-dhcp_zh\|IV-D-01 DHCP]]、[[nat-and-pat_zh\|IV-H-02 NAT 与 PAT]] |
| 为集群规划地址和 VLAN | [[site-network-design_zh\|IV-G-01 站点网络设计]]，然后读它链接的笔记 |
| 查出为什么一个名字变不成地址 | [[dns-and-name-resolution_zh#6. 检查名称解析\|IV-I-01 DNS 第 6 节]] |

其他文件夹里建立在这些笔记之上的笔记：

- [[vlan3032-case-report_zh|IV-E-06 VLAN 3032 案例报告]]：把 VLAN、802.1Q 标签、有几个网络接口时的路由、DHCP 中继和排障，用在一个真实问题上。
- [[ethernet-switch-internals_zh|IV-K-01 Ethernet 交换机内部]]：越过 MAC 表，深入交换机怎样处理、排队和区分流量的轻重缓急（QoS、缓冲区、调度）。
- [[data-center-fabric_zh|IV-K-02 数据中心 Fabric]]：大型数据中心怎样把交换机连起来（Leaf-Spine），怎样把流量分到几条路上（ECMP），以及为什么会堵车（超额订阅、Incast）。
- [[rdma-roce-overview_zh|IV-L-01 RDMA 与 RoCE 总览]]：AI 和超级计算集群里电脑之间用的超快网络，建立在这里讲的以太网和 IP 基础之上。
- [[freeipa-dns-records_zh|VI-E-02 FreeIPA DNS 记录]]：一个 IdM 域需要的 DNS 记录。
- [[ubuntu-dns-resolver-configuration_zh|IV-I-02 Ubuntu 的 DNS 解析配置]]：逐个文件说明 Ubuntu 的解析器设置。

## 3. 一次访问的全过程

电脑 `192.168.1.100/24`（网关 `192.168.1.1`）打开一个网站，网站的地址是 `198.51.100.80`。这是把道理走一遍，不是一台你真能连上的服务器。每一步都链接到讲解它的笔记。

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

1. **查名字。**程序（比如你的浏览器）从缓存里取出网站的地址，或者去问 DNS 这本互联网电话簿。这次 DNS 查询本身也和其他流量一样，要通过网络发出去。→ [[dns-and-name-resolution_zh#1. 名称解析与路由是两件事|IV-I-01 DNS 第 1 节]]
2. **选路。**服务器不在本地网络（`/24`）里，也没有更具体的路由对得上，所以电脑用默认路由：“其他一切都交给网关”。→ [[routing-tables-and-route-selection_zh#3. 默认路由与默认网关|IV-C-01 路由表第 3 节]]
3. **找路上的下一台设备。**电脑需要网关的硬件地址（它的 **MAC 地址**）。它先查邻居表；如果那里没有，就先用一个 ARP 请求问本地网络（“谁是 `192.168.1.1`？”）。→ [[arp-and-neighbor-table_zh#2. ARP 交换过程|IV-C-02 ARP 第 2 节]]
4. **走出第一步。**外面的信封（**帧**）写的是网关的 MAC，里面的信（**IP 包**）写的仍然是 `198.51.100.80`。→ [[packet-delivery_zh#3. 远程通信的第一跳|IV-C-04 数据包交付第 3 节]]
5. **离开家里的网络。**家用路由器把包转发出去，并按它的设置，把私有的发送方地址 `192.168.1.100:50000` 换成它自己的公网地址 `203.0.113.27:62001`。→ [[nat-and-pat_zh#1. 为什么家庭网络常用 NAT|IV-H-02 NAT 与 PAT 第 1 节]]
6. **穿过互联网。**先是你的网络服务商的路由器，然后是其他各自管理的网络（**AS**）里的路由器，每一台都查一下下一步往哪送。它们沿着事先通过 BGP 学到的路径，一步一步把包送到服务器所在的服务商或数据中心。→ [[ip-forwarding-hop-by-hop_zh#1. 路由器怎样处理一个包|IV-C-05 IP 逐跳转发第 1 节]]、[[internet-routing-isps-as-and-bgp_zh#3. BGP 交换的是可达性信息|IV-H-03 互联网路由第 3 节]]
7. **到达服务器。**最后一台路由器把包送进服务器自己的网络；如果那个网络是 IPv4 以太网，就用 ARP 找到服务器的 MAC。服务器的操作系统把数据交给在目的 **端口**（一台机器上某个服务的“房间号”）上等着的程序。→ [[network-building-blocks_zh#4. 端口、TCP 与 UDP|IV-A-02 基本组成第 4 节]]
8. **把回答送回来。**服务器回复给 `203.0.113.27:62001`。回答穿过互联网到达你家的路由器，路由器查一下它的记录（NAT 表），换回 `192.168.1.100:50000`，交给你的电脑。→ [[nat-and-pat_zh#4. NAT 表与返回流量|IV-H-02 NAT 与 PAT 第 4 节]]

真实的一次交流要用很多个包：建立连接、发出请求、送回网页。回答自己找路回来，在互联网上不一定走同一条路，但它必须回到记着 NAT 记录的那台路由器（第 8 步）。即使每条路由都对，请求也还是可能失败：防火墙得放行，服务也得在运行。见 [[firewalls-and-dmz_zh#2. 有路由不等于允许|IV-F-01 防火墙第 2 节]]。

## 4. 概念索引

| 概念 | 作用 | 在哪里讲 |
|---|---|---|
| IP 地址 | 设备上一个网络接口的地址，就像一个门牌地址 | [[ipv4-addresses_zh#1. IP 地址是什么\|IV-B-01 IPv4 地址 §1]] |
| 前缀 / 子网掩码 | 标出一个 IP 网络到哪里为止 | [[ipv4-subnetting-and-cidr_zh#2. CIDR 写法与前缀长度\|IV-B-02 子网划分 §2]] |
| 网络地址 / 前缀 | 一整个 IP 网络的名字；路由清单（包括互联网的）都按它们来组织 | [[ipv4-subnetting-and-cidr_zh#3. 网络地址、主机地址和广播地址\|IV-B-02 子网划分 §3]] |
| 广播地址 | 一次发给子网里的每一台设备 | [[ipv4-subnetting-and-cidr_zh#5. 更多网络地址与广播地址的例子\|IV-B-02 子网划分 §5]]、[[ipv4-broadcast_zh#2. 二层广播与 IPv4 广播\|IV-B-03 广播 §2]] |
| 端口 | 挑出一台机器上的某个服务，就像一个房间号 | [[network-building-blocks_zh#4. 端口、TCP 与 UDP\|IV-A-02 基本组成 §4]] |
| DHCP | 自动发下 IP 地址、前缀、网关和 DNS 设置 | [[host-network-configuration-and-dhcp_zh#3. DHCP：自动领取配置\|IV-D-01 主机配置 §3]] |
| VLAN | 把交换机分成几个独立的本地网络 | [[vlans-and-inter-vlan-routing_zh#1. VLAN 是什么\|IV-E-01 VLAN §1]] |
| DNS / 名称解析 | 回答“这个名字对应哪个地址？” | [[dns-and-name-resolution_zh\|IV-I-01 DNS 与名称解析]] |
| 路由表 | 回答“从哪个接口出去，下一台设备是谁？” | [[routing-tables-and-route-selection_zh\|IV-C-01 路由表]] |
| 默认网关 | 没有更具体的路由对得上时用的路由器：出去的那扇门 | [[routing-tables-and-route-selection_zh#3. 默认路由与默认网关\|IV-C-01 路由表 §3]] |
| ARP | 在本地网络上，为一个 IPv4 地址找到它的硬件（MAC）地址 | [[arp-and-neighbor-table_zh\|IV-C-02 ARP]] |
| MAC 地址 | 硬件地址；只在本地网络上有意义 | [[network-building-blocks_zh#2. 分层\|IV-A-02 基本组成 §2]] |
| 交换机 | 在一个本地网络里按 MAC 地址转发帧 | [[ethernet-switching-and-mac-tables_zh\|IV-C-03 以太网交换]] |
| 路由器 | 按目的 IP 在网络之间转发包，一次一步 | [[ip-forwarding-hop-by-hop_zh\|IV-C-05 IP 逐跳转发]] |
| NAT / PAT | 在私有地址和公网地址（及端口）之间互换 | [[nat-and-pat_zh\|IV-H-02 NAT 与 PAT]] |
| 防火墙 | 决定哪些流量允许通过；和 NAT 是两回事 | [[firewalls-and-dmz_zh\|IV-F-01 防火墙与 DMZ]] |
| ISP | 你的网络服务商，把你的网络连上互联网 | [[internet-routing-isps-as-and-bgp_zh#1. 数据进入 ISP 后会怎样\|IV-H-03 互联网路由 §1]] |
| AS / ASN | 互联网上由一个组织管理的一个网络，以及它的编号 | [[internet-routing-isps-as-and-bgp_zh#2. 自治系统与 ASN\|IV-H-03 互联网路由 §2]] |
| BGP | 这些网络互相告诉对方自己能到达哪些地址；包并不“经过”BGP | [[internet-routing-isps-as-and-bgp_zh#3. BGP 交换的是可达性信息\|IV-H-03 互联网路由 §3]] |

简单来说：

> 管理员规划地址和子网，DHCP（或手工设置）把它们交给每台电脑。电脑查路由表，决定直接送还是交给网关：在本地网络上送达靠 ARP 和交换机，发往别的网络的流量交给路由器。私有 IPv4 地址在出去时通常被换成一个公网地址（NAT）。然后网络服务商和其他网络沿着通过 BGP 学到的路由，一步一步转发这个包，直到它到达目的网络。

## 5. 英文缩写速查

| 缩写 | 英文全称 | 意思 |
|---|---|---|
| IP | Internet Protocol | 网际协议：在网络之间运送包 |
| IPv4 | Internet Protocol Version 4 | 用 32 位地址的 IP，比如 `192.168.1.100` |
| IPv6 | Internet Protocol Version 6 | 用 128 位地址的 IP |
| CIDR | Classless Inter-Domain Routing | 无类别域间路由：“地址/前缀长度”的写法，以及按前缀路由 |
| LPM | Longest Prefix Match | 最长前缀匹配：选路由的办法，最具体的胜出 |
| LAN | Local Area Network | 局域网：家里、办公室的本地网络 |
| WAN | Wide Area Network | 广域网：覆盖更大范围的网络 |
| VLAN | Virtual Local Area Network | 虚拟局域网：在交换机设置里做出来的独立本地网络 |
| AP | Access Point | 无线接入点：把 Wi-Fi 设备接到有线网络上 |
| NIC | Network Interface Card | 网卡：网络适配器硬件 |
| MAC | Media Access Control | 媒体访问控制；MAC 地址是硬件地址（二层） |
| ARP | Address Resolution Protocol | 地址解析协议：在本地网络上为 IPv4 地址找到 MAC 地址 |
| NDP | Neighbor Discovery Protocol | 邻居发现协议：IPv6 用它代替 ARP |
| CAM | Content Addressable Memory | 内容可寻址存储器；交换机的 MAC 表常被叫作 CAM 表 |
| SVI | Switched Virtual Interface | 交换虚拟接口：交换机上一个 VLAN 的路由接口（三层） |
| IPoIB | IP over InfiniBand | 在 InfiniBand 上运送 IP；接口名常为 `ib0` |
| DHCP | Dynamic Host Configuration Protocol | 动态主机配置协议：自动设置电脑的网络参数 |
| DORA | Discover, Offer, Request, Acknowledge | 电脑第一次向 DHCP 申请地址时的四步对话 |
| DNS | Domain Name System | 域名系统：把名字变成地址 |
| NSS | Name Service Switch | Linux（glibc）决定去哪里查名字的机制 |
| mDNS | Multicast DNS | 组播 DNS：在本地网络上找 `.local` 结尾的名字 |
| NXDOMAIN | Non-Existent Domain | DNS 的回答，意思是“这个名字不存在” |
| NAT | Network Address Translation | 网络地址转换：改写经过的包里的地址 |
| PAT | Port Address Translation | 端口地址转换：连端口号也改写的 NAT |
| NAPT | Network Address Port Translation | PAT 的另一个名字 |
| CGNAT | Carrier-Grade Network Address Translation | 运营商级 NAT：网络服务商在客户自己的 NAT 之外再做一层 NAT |
| ISP | Internet Service Provider | 网络服务商：把客户连上互联网 |
| IANA | Internet Assigned Numbers Authority | 互联网号码分配机构：在最高一层分配互联网地址和号码 |
| RIR | Regional Internet Registry | 区域互联网注册机构：为世界上一个地区分配地址和号码 |
| LIR | Local Internet Registry | 本地互联网注册机构：RIR 下面的一级，常常是网络服务商 |
| RIPE NCC | Réseaux IP Européens Network Coordination Centre | 负责欧洲、中东和部分中亚的 RIR |
| APNIC | Asia Pacific Network Information Centre | 负责亚太地区的 RIR |
| ARIN | American Registry for Internet Numbers | 负责美国、加拿大和部分加勒比地区的 RIR |
| LACNIC | Latin American and Caribbean Internet Addresses Registry | 负责拉丁美洲和部分加勒比地区的 RIR |
| AFRINIC | African Network Information Centre | 负责非洲的 RIR |
| AS | Autonomous System | 自治系统：由一个组织按一套路由策略管理的一组网络 |
| ASN | Autonomous System Number | 自治系统编号：标识一个 AS 的号码 |
| BGP | Border Gateway Protocol | 边界网关协议：AS 之间互相告诉对方能到达哪些地址 |
| RIB | Routing Information Base | 路由信息库：路由器学到并选中的所有路由 |
| FIB | Forwarding Information Base | 转发表：每个包都要快速查的那张表 |
| TCP | Transmission Control Protocol | 传输控制协议：可靠、按顺序送达数据 |
| UDP | User Datagram Protocol | 用户数据报协议：发出一条条独立的消息，不保证送到，也不保证顺序 |
| QUIC | QUIC（名称本身，不是缩写） | 一种较新的数据传送方式，建立在 UDP 上，HTTP/3 用它 |
| ICMP | Internet Control Message Protocol | 互联网控制消息协议：错误和控制消息，比如 ping 和“Time Exceeded” |
| TTL | Time To Live | 一个包还能经过多少台路由器；每台路由器减一 |
| MTU | Maximum Transmission Unit | 最大传输单元：一条链路能承载的最大的包 |
| TLS | Transport Layer Security | 传输层安全协议：HTTPS 的加密层 |
| HTTPS | Hypertext Transfer Protocol Secure | 走加密连接的 HTTP |
| SSH | Secure Shell | 安全的远程登录 |
| DMZ | Demilitarized Zone | 一块单独隔开的区域，放外面的人能访问的服务 |
| OSI | Open Systems Interconnection | 教科书里网络的七层模型 |
| L2 | Layer 2 | 数据链路层：本地网络、MAC 地址 |
| L3 | Layer 3 | 网络层：IP 地址、路由 |
| L4 | Layer 4 | 传输层：TCP、UDP、端口 |
| GW | Gateway | 网关：离开本地网络时用的路由器 |
| HPC | High-Performance Computing | 高性能计算：做超大计算的计算机集群（超级计算） |
| RFC | Request for Comments | 定义互联网标准的一系列文档 |
