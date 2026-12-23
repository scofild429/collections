---
title: "IV-E-02 VLAN 标签与端口"
unlisted: true
permalink: vlan/vlan_tagging_and_switch_ports_zh
---

[[vlan-tagging-and-switch-ports_en|IV-E-02 English]] · [[networking/vlans/index|IV-E VLAN]]

VLAN 是一个独立的本地网络（第 2 层），和其他 VLAN 共用交换机硬件。帧在交换机之间走的时候，一个小标签，也就是 **802.1Q 标签**（tag），说明它属于哪个 VLAN。

这一篇讲这个标签放在哪里、交换机怎样把每个 VLAN 的帧分开、为什么直接通信既要同一个 VLAN *又* 要同一个子网、为什么标签在每根线上可以不一样，以及交换机的哪些信息是管理员设置的、哪些是自己学到的。

Linux 主机怎样加入 VLAN，见 [[netplan-vlan-interface_zh|IV-E-04 Netplan VLAN 接口]]；怎样测试两台主机是否在同一个 VLAN，见[[connecting-two-subnets_zh#2. 测试两个子网是否共享二层|IV-E-03 连接两个子网第 2 节]]。一般概念（VLAN 是什么、它和子网有什么不同、VLAN 之间的流量怎样路由）见 [[vlans-and-inter-vlan-routing_zh|IV-E-01 VLAN 与 VLAN 间路由]]。

## 1. 标签位于以太网帧中

**标签在以太网帧里，不在 IP 包里。**IEEE 802.1Q 标准在发送方 MAC 后面塞进 4 个字节：

```text
Untagged:  | Dst MAC (6) | Src MAC (6) | EtherType (2) | IP packet ...                         | FCS (4) |
Tagged:    | Dst MAC (6) | Src MAC (6) | 0x8100 (2) | PCP 3b · DEI 1b · VID 12b | EtherType (2) | IP packet ... | FCS (4) |
                                       └────── 802.1Q tag (4 bytes), VID = 3032 ──────┘
```

| 字段 | 长度 | 含义 |
|---|---|---|
| TPID `0x8100` | 16 位 | 说明“这个帧带着 802.1Q 标签” |
| **PCP** | 3 位 | 优先级（QoS） |
| **DEI** | 1 位 | 标出发生拥塞时可以优先丢弃的帧 |
| **VID** | 12 位 | VLAN 编号：1 到 4094（0 和 4095 保留）。3032 在范围内 |

- **交换机** 读标签和 MAC。**电脑和路由器** 读 IP 地址。
- `tcpdump -e` 会显示标签，例如 `ethertype 802.1Q (0x8100) … vlan 3032, p 0, ethertype ARP`。
- IP 包在帧 *里面* 走。VLAN 和 IP 子网之间只是习惯上配对：一个 VLAN 一个子网。

## 2. 交换机如何在 VLAN 内转发

**在交换机里面**，一切都按 VLAN 分开存放：

```text
MAC address table
VLAN   MAC                 Port
3032   aa:bb:cc:00:00:01   port 5
3032   aa:bb:cc:00:00:02   port 24 (uplink)
30     aa:bb:cc:00:00:09   port 7
```

对每个进来的帧，交换机会：

1. 确定它属于哪个 VLAN。在 **接入端口**（access，接一台普通设备的插口）上，就是这个端口自己的 VLAN。在 **干道**（trunk，一根承载好几个 VLAN 的线，通常连在交换机之间）上，看标签；帧不带标签时，归入 **本征 VLAN**（native VLAN）。
2. **只在这个 VLAN 的表里** 查目的 MAC，并且只把帧发给这个 VLAN 的端口。
3. 广播（ARP、DHCP Discover）**只在这个 VLAN 里** 复制。

第 2、3 步就是[[ethernet-switching-and-mac-tables_zh|IV-C-03 以太网交换]]里普通的学习、转发和泛洪规则，只是一次只对一个 VLAN。

所以一个 VLAN 就像 **共用同一套硬件的一台独立交换机**。只要交换机之间的 trunk 带着它的编号，它就能跨越许多台交换机。**不同的 VLAN 在任何交换机上都看不到彼此的帧。**它们只在路由器那里碰面，这个路由器常常是三层交换机上的 SVI（见[[vlans-and-inter-vlan-routing_zh#3. VLAN 之间的路由：三层交换机与 SVI|IV-E-01 VLAN 间路由第 3 节]]）。

| 通信 | 路径 | 会经过防火墙吗？ |
|---|---|---|
| 同一 VLAN、同一子网 | 直接穿过交换机 | ❌ 不会 |
| 不同 VLAN | 经过路由器（网关） | ✅ 可能 |

## 3. 直接通信需要同一 VLAN 且同一子网

**直接通信需要两件事同时成立：**

| 层 | 条件 | 谁来判断 |
|---|---|---|
| 三层（IP） | 两个 IP 地址在同一个子网 | 电脑：“是本地的 → 不经网关，直接发”（见[[multi-homed-route-selection_zh#2. 最长前缀匹配\|IV-C-06 路由选择第 2 节]]） |
| 二层（VLAN） | 两个端口在同一个 VLAN | 交换机：“同一个 VLAN → 送出这个帧” |

同一个子网、不同的 VLAN，结果就是一片沉默：ARP 请求永远到不了另一台电脑。这正是 [[vlan3032-case-report_zh#5.1 诊断（第 1 至 2 步）|IV-E-06 VLAN 3032 案例]]一开始 `arping` 失败的原因。

## 4. 每个端口以自己的方式承载 VLAN

**“同一个 VLAN”不等于“每根线上的标签都一样”。**两台电脑共有的是这个 VLAN 的 **成员身份**。每个端口用自己的方式承载这个 VLAN，交换机按需要加上或去掉标签：

```mermaid
flowchart LR
    N["node01<br/>网络 C 不带标签<br/>VLAN 3032 带标签"] -- "trunk 端口" --- SW2["交换机 2"]
    SW2 -- "trunk，允许 VLAN 3032" --- SW1["交换机 1"]
    SW1 -- "VLAN 3032 的接入端口（不带标签）" --- S1["server 1"]
```

*（示意图。server 1 的端口类型没有查过。）*

## 5. 端口成员关系由配置决定，而非自动发现

**交换机怎么知道有哪些 VLAN？**它不会自己去找。**管理员手工设置每个端口**：

| 端口类型 | 设置 | 进来的帧归入 |
|---|---|---|
| 接入（access） | “这个端口属于 VLAN 3032” | VLAN 3032（帧到达时不带标签） |
| 干道（trunk） | “允许：30、3032；本征：30” | 标签标明的 VLAN；没有标签时归入本征 VLAN |

带本征 VLAN 的 trunk，就是一根线能同时承载一个不带标签的网络和另一个带标签的 VLAN 的办法，就像[[vlan3032-case-report_zh#5.3 隔离故障（第 7 至 10 步）|IV-E-06 案例第 7 步]]中 node01 的端口那样。

## 6. 交换机如何学习 MAC 地址

交换机 **自己** 学到的是 MAC 地址，规则见[[ethernet-switching-and-mac-tables_zh#1. 学习：源 MAC 对应端口|IV-C-03 以太网交换第 1 节]]。跨过两台交换机和一条 trunk，node01 和 server 1 的第一次接触是这样的：

1. node01 不知道 server 1 的 MAC，于是从 `vlan3032` 发出一个 ARP 广播，贴着 3032 标签。
2. 交换机 2 把它复制到自己所有 VLAN 3032 端口，包括通往交换机 1 的那根线（**上联**，uplink），并记下“node01 的 MAC：VLAN 3032，在这个端口后面”。
3. 交换机 1 在 trunk 上收到它，复制到自己的 VLAN 3032 端口（在接入端口上去掉标签），并记下 node01 的 MAC 在上联后面。
4. server 1 回答。交换机现在知道了两个 MAC，所以回答只往 node01 那边走。
5. 从此以后，帧直接从一个端口到另一个端口，不再复制。

```mermaid
sequenceDiagram
    participant N as node01
    participant S2 as 交换机 2
    participant S1 as 交换机 1
    participant S as server 1
    N->>S2: 1. ARP 广播，带 3032 标签
    Note over S2: 2. 学到 node01 的 MAC（VLAN 3032，本端口）
    S2->>S1: 2. 泛洪到 VLAN 3032 端口，包括上联口
    Note over S1: 3. 学到 node01 的 MAC 在上联口后面
    S1->>S: 3. 泛洪，接入端口上去掉标签
    S->>S1: 4. ARP 回复
    S1->>S2: 4. 只朝 node01 方向转发
    S2->>N: 4. ARP 回复
    Note over N,S: 5. 此后端口到端口转发，不再泛洪
```

## 7. 动态 VLAN 机制

自动的办法是有的，但在数据中心和服务器网络里，VLAN 成员身份几乎总是手工设置的：

- **802.1X** 加自动选 VLAN：设备登录之后，交换机把它放进一个 VLAN。
- **VTP**（Cisco）和 **MVRP/GVRP**：在交换机之间分享 VLAN 的定义。
