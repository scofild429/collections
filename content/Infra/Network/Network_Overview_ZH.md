---
title: "网络总览：从地址规划到互联网通信"
---

# 网络总览：从地址规划到互联网通信

English version: [[Network_Overview_EN]]

本页是本文件夹网络笔记的入口：先说明各篇笔记分别回答什么问题，再介绍所有笔记共用的基础（设备、分层、封装、端口），最后把一次完整的网站访问串起来。每篇主题笔记都可以单独阅读，需要其他主题时会给出链接。

## 1. 范围与示例约定

- 主要讨论 **IPv4 与常见 Ethernet（以太网）局域网**。Wi-Fi 的无线帧格式不同，但 IP 地址、子网、网关和路由的基本思路相同。
- IPv6 的地址规则不同，用邻居发现协议（NDP）代替 ARP，用组播代替广播；不要把这些笔记的所有细节直接套到 IPv6。
- Linux 命令以 iproute2（`ip`）为例；DNS 部分区分是否使用 systemd-resolved。

所有笔记使用同一组示例地址：

| 角色 | 示例地址 |
|---|---|
| 家里的电脑 | `192.168.1.100/24` |
| 同一局域网中的对端 | `192.168.1.20/24` |
| 默认网关，即家庭路由器的 LAN 接口 | `192.168.1.1` |
| 家庭路由器的公网地址（假想） | `203.0.113.27` |
| 远端网站服务器（假想） | `198.51.100.80` |

`203.0.113.0/24`、`198.51.100.0/24` 和 `192.0.2.0/24` 是文档专用地址块，不能作为真实公网服务地址使用，参见 [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737)。`8.8.8.8` 只用作“某个公网目标”的例子。

## 2. 笔记地图与阅读顺序

| 顺序 | 笔记 | 回答的问题 |
|---|---|---|
| 1 | 本页 | 网络由哪些部分组成？数据怎样分层封装？一次访问的全过程是怎样的？ |
| 2 | [[IPv4_Addressing_and_Subnetting_ZH\|IPv4 地址、子网划分与广播]] | `192.168.10.25/21` 是什么意思？网络地址和广播地址怎么算？哪些是私有地址？ |
| 3 | [[IP_Allocation_and_Network_Design_ZH\|IP 地址分配与网络设计]] | 公网地址从哪里来？管理员怎样规划子网、VLAN、DHCP、网关和防火墙？ |
| 4 | [[Routing_ARP_and_Switching_ZH\|数据包如何送达：路由表、ARP 与交换]] | 主机怎样决定把包交给谁？ARP、交换机和路由器怎样逐跳交付？ |
| 5 | [[NAT_and_Internet_Routing_ZH\|NAT 与互联网路由]] | 私有地址怎样访问公网？ISP、AS 和 BGP 怎样把包送到全球？ |
| 6 | [[DNS_and_Name_Resolution_ZH\|DNS 与名称解析]] | 名字怎样变成地址？Linux 怎样选择解析来源和 DNS 服务器？ |
| 7 | [[Linux_Network_Troubleshooting_ZH\|Linux 网络查看与排障]] | 每一层用什么命令查看？出问题时按什么顺序排查？ |

第一次阅读可以按顺序学习：先理解每个概念解决什么问题，再看例子，不需要先背缩写。缩写见本页第 7 节。

## 3. 一张网络由什么组成

网络让设备能够交换数据。电脑访问网站、手机访问家里的存储设备、计算节点读取存储服务器，本质上都需要把数据送到另一个设备，再收到回应。

先看一个家庭网络：

```text
电脑 ──┐
       ├── 交换机 / Wi-Fi 接入点 ── 家庭路由器 ── ISP ── Internet ── 服务器
手机 ──┘       本地网络 LAN             │
                                连接外部网络的一侧 WAN
```

| 名称 | 先这样理解 |
|---|---|
| Host，主机 | 发送或接收数据的设备，例如电脑、手机、服务器 |
| Interface，网络接口 | 设备连接网络的入口或出口，例如有线网卡、无线网卡、虚拟接口 |
| NIC，网络接口卡 | 实现网络连接的硬件，日常也叫网卡 |
| LAN，局域网 | 家庭、办公室等本地范围的网络 |
| WAN，广域网 | 连接更大范围网络的网络；家庭设备上的 WAN 口通常朝向运营商 |
| Switch，交换机 | 在同一个二层网络内，根据 MAC 地址转发数据帧（L2） |
| Router，路由器 | 在不同 IP 网络之间，根据目标 IP 和路由表转发数据包（L3） |
| AP，无线接入点 | 让 Wi-Fi 设备接入本地网络 |
| ISP，互联网服务提供商 | 把用户网络连接到互联网的运营商 |
| Internet，互联网 | 大量独立管理的网络互相连接形成的全球网络 |

家里的“无线路由器”经常把路由器、交换机、无线接入点、DHCP、NAT 和防火墙装在一个盒子里。因此，**物理上是同一个设备，不代表这些功能是同一个概念**。各项功能分别在对应的笔记中解释。

## 4. 分层、封装与端口

### 4.1 分层

分层让不同协议各自处理一部分问题。先认识下面几层即可，不必背完整的 OSI 七层模型：

| 层次 | 主要信息 | 数据单位 / 作用 |
|---|---|---|
| 应用层 | 网站请求、DNS 查询等 | 应用要表达的内容 |
| 传输层，L4 | TCP / UDP、源端口、目的端口 | TCP Segment（段）或 UDP Datagram（数据报） |
| 网络层，L3 | 源 IP、目的 IP | IP Packet（数据包），用于跨网络寻址 |
| 数据链路层，L2 | 源 MAC、目的 MAC | Ethernet Frame（帧），用于当前二层网络中的交付 |
| 物理层，L1 | 电信号、光信号、无线信号等 | 把比特传到下一设备 |

MAC（Media Access Control）地址是 Ethernet 等二层网络使用的地址，常写成 `02:00:00:00:00:20` 这样的六组十六进制数字。IP 地址见 [[IPv4_Addressing_and_Subnetting_ZH|IPv4 地址、子网划分与广播]]。

### 4.2 封装

发送时，应用数据自上而下逐层加上各层的头部；接收端再逐层解析，把数据交给应用。以 TCP 为例：

```text
Ethernet Frame
┌──────────────────────────────────────────────┐
│ Source MAC / Destination MAC                 │
│  ┌────────────────────────────────────────┐  │
│  │ IP Packet: Source IP / Destination IP  │  │
│  │  ┌──────────────────────────────────┐  │  │
│  │  │ TCP: Source Port / Dest Port     │  │  │
│  │  │ Application Data                 │  │  │
│  │  └──────────────────────────────────┘  │  │
│  └────────────────────────────────────────┘  │
└──────────────────────────────────────────────┘
```

笔记中提到“包”时通常指 IP 包，“帧”指 Ethernet 帧；两者属于不同层。**IP 地址表示端到端的目的地，MAC 地址只表示当前这段二层链路上的下一跳。** 这就是路由器要逐跳重新封装的原因，见 [[Routing_ARP_and_Switching_ZH|数据包如何送达]]。

### 4.3 IP 与端口

IP 帮助找到目标网络接口，TCP/UDP Port（端口）帮助操作系统把数据交给相应服务或通信端点。一台机器可以同时运行多个应用：

| 地址与端口示例 | 常见含义 |
|---|---|
| `192.168.1.20:22`，TCP | SSH 远程登录服务 |
| `192.168.1.20:443`，TCP | HTTPS 网站服务 |
| `192.168.1.1:53`，UDP 或 TCP | DNS 服务 |

冒号后的数字是端口号，不是 IP 地址的一部分。TCP 和 UDP 各有自己的端口空间；客户端也有源端口，通常由系统临时选择。端口用途可以自定义，上表是常见约定。

TCP（Transmission Control Protocol）提供可靠、有序的字节流传输。UDP（User Datagram Protocol）以数据报方式发送，协议本身不保证可靠到达或顺序。HTTPS 也可以通过使用 UDP 的 QUIC 传输；这些笔记中的 HTTPS 例子统一按 TCP 理解即可。

## 5. 全景：从地址规划到一次网站访问

### 5.1 通信之前：地址和网络怎样准备好

```text
IANA / RIR：分配公网地址资源
    ↓
ISP / 大型组织：获得公网 IP 前缀
    ↓
管理员：规划内部地址池、子网和 VLAN
    ↓
管理员：配置 Router / L3 Switch、网关、DHCP、DNS、Firewall、NAT
    ↓
主机：通过 DHCP 或静态配置获得 IP、前缀、网关、DNS
```

详见 [[IP_Allocation_and_Network_Design_ZH|IP 地址分配与网络设计]]。

### 5.2 一张总图

```text
                  Global Internet / 其他 AS
                             │          AS 之间通过 BGP 交换前缀可达性
                            ISP
                             │          出口获得的公网 IP
                  ┌──────────┴──────────┐
                  │     Edge Router     │
                  │    NAT / Firewall   │
                  └──────────┬──────────┘
                             │          私有网络
                  ┌──────────┴──────────┐
                  │      L3 Switch      │      SVI 作为各 VLAN 的默认网关
                  └─────┬──────────┬────┘
                     VLAN 10    VLAN 20         通常一个 VLAN 对应一个子网
                        │          │
                     Switch     Switch          按 MAC 转发帧
                      │   │      │   │
                     PC  Server Node Node
```

这是企业或集群网络的结构。家庭网络可以看成它的简化版：一个盒子同时充当 Edge Router、NAT、Firewall、Switch 和 AP。

### 5.3 每次发送：主机怎样决定第一步

```text
目标 IP（如果给的是名字，先通过 DNS 得到）
   ↓
查路由表（最长前缀匹配）
   ├── 直连 On-Link：ARP 查目标的 MAC → 交换机 → 目标主机
   └── 经网关 via： ARP 查网关的 MAC → 路由器 → 必要时 NAT → ISP → … → 目标网络
```

完整的流程图见 [[Routing_ARP_and_Switching_ZH#9. 主机发送流程总结|数据包如何送达 · 主机发送流程总结]]。

### 5.4 从电脑访问一个网站

本机配置为 `192.168.1.100/24`，网关为 `192.168.1.1`，网站解析结果用文档地址 `198.51.100.80` 表示。以下是概念演示，不是可实际访问的服务器：

1. **查名字。** 应用从缓存或 DNS 获得网站地址。必要的 DNS 查询本身也走路由和本地交付流程。→ [[DNS_and_Name_Resolution_ZH|DNS 与名称解析]]
2. **选路。** 系统查路由，发现服务器不匹配本地 `/24`，也没有更具体的远程路由，于是使用默认网关。→ [[Routing_ARP_and_Switching_ZH|数据包如何送达]]
3. **找本地下一跳。** 从邻居表得到网关 MAC；若没有可用记录，先 ARP 查询网关。
4. **发出第一跳。** 网卡发送帧，目的 MAC 是网关，内部 IP 包的目的地址仍是 `198.51.100.80`。交换机或 AP 把帧交给网关。
5. **经过出口。** 路由器转发，并按配置把源 `192.168.1.100:50000` 转换为 `203.0.113.27:62001`。→ [[NAT_and_Internet_Routing_ZH|NAT 与互联网路由]]
6. **穿越网络。** ISP 和其他网络逐跳查转发表，沿已学习到的路径把包送往目标网络。
7. **交给服务器。** 最后一台路由器在目标链路上完成交付；若该链路使用 IPv4 Ethernet，必要时也通过 ARP 找服务器 MAC。服务器的协议栈把数据交给相应端口的服务。
8. **返回响应。** 服务器向 `203.0.113.27:62001` 回包，经互联网到达家庭出口，再根据 NAT 映射还原为 `192.168.1.100:50000`，交给电脑上的应用。

实际使用 TCP 时，建立连接、发送请求和返回内容会涉及多个包。响应方向也要独立进行路由选择，互联网中的往返路径不一定相同；本例中的回复必须回到持有相应 NAT 状态的出口才能完成反向转换。即使路由都正确，防火墙策略和目标服务是否在监听，也决定访问能否成功。

## 6. 核心概念关系

| 概念 | 作用 |
|---|---|
| IP 地址 | 标识一个网络接口 |
| 前缀 / 子网掩码 | 定义一个 IP 网络的边界 |
| 网络地址 / 前缀 | 表示一整个 IP 网络；路由表和互联网路由都按前缀组织 |
| 广播地址 | 表示该子网内的所有主机 |
| DHCP | 自动配置 IP、前缀、网关、DNS |
| VLAN | 在交换机上划分彼此隔离的二层广播域 |
| DNS / 名称解析 | 回答“目标是哪个地址？” |
| 路由表 | 回答“从哪个接口发出，下一跳是谁？” |
| 默认网关 | 没有更具体路由时使用的下一跳路由器 |
| ARP | 在本地链路上把下一跳的 IPv4 地址解析为 MAC |
| MAC 地址 | 二层地址，只在当前链路上有意义 |
| 交换机 | 根据 MAC 在同一个二层网络内转发帧 |
| 路由器 | 根据目标 IP 在不同网络之间逐跳转发包 |
| NAT / PAT | 在私有地址与公网地址（及端口）之间转换 |
| 防火墙 | 决定哪些流量允许通过；与 NAT 是不同功能 |
| ISP | 把用户网络连接到互联网 |
| AS / ASN | 互联网中一个独立管理的网络，及其编号 |
| BGP | 在 AS 之间交换前缀可达性；不是数据包要经过的一站 |

一句话总结：

> 管理员先规划地址和子网，DHCP 或静态配置把地址交给主机；主机查路由表，决定直接交付还是交给网关——本地交付靠 ARP 和交换机，跨网通信交给路由器；私有 IPv4 访问公网通常经过 NAT，再由 ISP 和其他网络按照经 BGP 学到的前缀路由，把包一跳一跳送到目标网络。

## 7. 英文缩写速查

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

---

本组笔记于 2026-12-03 由四篇旧笔记合并重组而成：`networking_from_zero_to_internet.md`、`ip_allocation_to_internet_complete_guide.md`、`ipv4-broadcast-ip-route-summary.md` 和 `Network.md`。内容按主题拆分，并提供中英文两个版本。
