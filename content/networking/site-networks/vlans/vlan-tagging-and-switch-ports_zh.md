---
title: "IV.F.03 VLAN 标签与交换机端口：802.1Q 如何工作"
unlisted: true
permalink: vlan/vlan_tagging_and_switch_ports_zh
---

[[vlan-tagging-and-switch-ports_en|IV.F.03 English]] · [[networking/site-networks/vlans/index|IV.F.00 VLAN]]

VLAN 是与其他 VLAN 共用交换机硬件的一个独立二层网络。本篇说明 802.1Q 标签位于何处、交换机怎样按 VLAN 转发帧、为什么直接通信既需要同一 VLAN *又* 需要同一子网、标签为何在不同端口上可以不同，以及交换机哪些靠配置、哪些靠学习。Linux 主机怎样加入 VLAN 见 [[netplan-vlan-interface_zh|IV.F.05 Netplan VLAN 接口]]；怎样测试两台主机是否在同一 VLAN 见[[connecting-two-subnets_zh#2. 测试两个子网是否共享二层|IV.F.04 连接两个子网第 2 节]]。一般概念，即 VLAN 是什么、它与子网有何不同、VLAN 之间的流量怎样路由，见 [[vlans-and-inter-vlan-routing_zh|IV.F.01 VLAN 与 VLAN 间路由]]。

## 1. 标签位于以太网帧中

**标签在以太网帧里，而不在 IP 包里。** IEEE 802.1Q 在源 MAC 之后插入 4 个字节：

```text
Untagged:  | Dst MAC (6) | Src MAC (6) | EtherType (2) | IP packet ...                         | FCS (4) |
Tagged:    | Dst MAC (6) | Src MAC (6) | 0x8100 (2) | PCP 3b · DEI 1b · VID 12b | EtherType (2) | IP packet ... | FCS (4) |
                                       └────── 802.1Q tag (4 bytes), VID = 3032 ──────┘
```

| 字段 | 长度 | 含义 |
|---|---|---|
| TPID `0x8100` | 16 位 | 表明这是带 802.1Q 标签的帧 |
| **PCP** | 3 位 | 优先级（QoS） |
| **DEI** | 1 位 | 标记拥塞时可优先丢弃的帧 |
| **VID** | 12 位 | VLAN ID：1 到 4094（0 和 4095 保留）。3032 在范围内 |

- **交换机**读取标签和 MAC 地址。**主机和路由器**读取 IP 地址。
- `tcpdump -e` 会显示标签，例如 `ethertype 802.1Q (0x8100) … vlan 3032, p 0, ethertype ARP`。
- IP 包装在帧*里面*传输。VLAN 与 IP 子网之间只有约定俗成的对应关系：每个 VLAN 一个子网。

## 2. 交换机如何在 VLAN 内转发

**在交换机内部**，一切都按 VLAN 分开保存：

```text
MAC address table
VLAN   MAC                 Port
3032   aa:bb:cc:00:00:01   port 5
3032   aa:bb:cc:00:00:02   port 24 (uplink)
30     aa:bb:cc:00:00:09   port 7
```

对每个进入的帧，交换机：

1. 确定 VLAN。在**接入端口（access）**上就是该端口所属的 VLAN。在**干道端口（trunk）**上看标签；帧不带标签时归入**本征 VLAN（native VLAN）**。
2. **只在该 VLAN 的表中**查找目的 MAC，并且只转发到该 VLAN 的成员端口。
3. 广播（ARP、DHCP Discover）**只在该 VLAN 内**泛洪。

第 2、3 步就是[[ethernet-switching-and-mac-tables_zh|IV.B.06 以太网交换]]中普通的学习、转发和泛洪规则，只是每次只在一个 VLAN 内进行。

因此，一个 VLAN 的行为就像**共用同一硬件的一台独立交换机**。只要中间的 trunk 允许它的 ID，它就可以跨越多台交换机。**不同 VLAN 在二层上互相看不见，在任何交换机上都是如此。** 它们只在路由器处相遇，这个路由器常常是三层交换机上的 SVI（见[[vlans-and-inter-vlan-routing_zh#3. VLAN 之间的路由：三层交换机与 SVI|IV.F.01 VLAN 间路由第 3 节]]）。

| 通信 | 路径 | 会经过防火墙吗？ |
|---|---|---|
| 同一 VLAN、同一子网 | 直接经过交换机 | ❌ 不会 |
| 不同 VLAN | 经过路由器（网关） | ✅ 可能 |

## 3. 直接通信需要同一 VLAN 且同一子网

**直接通信需要同时满足两个条件：**

| 层 | 条件 | 由谁判断 |
|---|---|---|
| 三层（IP） | 两个 IP 在同一子网 | 主机：“直连（on-link）→ 不经网关，直接发送”（见[[multi-homed-route-selection_zh#2. 最长前缀匹配\|IV.B.04 路由选择第 2 节]]） |
| 二层（VLAN） | 两个端口在同一 VLAN | 交换机：“同一 VLAN → 投递该帧” |

同一子网但不同 VLAN，结果就是一片沉默：ARP 请求永远到不了对方。这正是 [[vlan3032-case-report_zh#5.1 诊断（第 1 至 2 步）|IV.F.02 VLAN 3032 案例]]一开始 `arping` 失败的原因。

## 4. 每个端口以自己的方式承载 VLAN

**“同一 VLAN”并不意味着“每根线上的标签都一样”。** 两台主机共享的是 VLAN **成员关系**。每个端口以自己的方式承载该 VLAN，由交换机添加和去除标签：

```mermaid
flowchart LR
    N["node01<br/>网络 C 不带标签<br/>VLAN 3032 带标签"] -- "trunk 端口" --- SW2["交换机 2"]
    SW2 -- "trunk，允许 VLAN 3032" --- SW1["交换机 1"]
    SW1 -- "VLAN 3032 的接入端口（不带标签）" --- S1["server 1"]
```

*（示意图。server 1 的端口类型未经核实。）*

## 5. 端口成员关系由配置决定，而非自动发现

**交换机怎么知道有哪些 VLAN？** 它不会自己发现。**管理员为每个端口静态配置**：

| 端口类型 | 配置 | 进入的帧归入 |
|---|---|---|
| 接入（access） | “此端口属于 VLAN 3032” | VLAN 3032（帧到达时不带标签） |
| 干道（trunk） | “允许：30、3032；本征：30” | 标签所示的 VLAN；不带标签时归入本征 VLAN |

带本征 VLAN 的 trunk，正是一根线能同时承载一个不带标签的网络和另一个带标签 VLAN 的方式，就像[[vlan3032-case-report_zh#5.3 隔离故障（第 7 至 10 步）|IV.F.02 案例第 7 步]]中 node01 的端口那样。

## 6. 交换机如何学习 MAC 地址

交换机自动**学习**的是 MAC 地址，规则见[[ethernet-switching-and-mac-tables_zh#1. 学习：源 MAC 对应端口|IV.B.06 以太网交换第 1 节]]。跨越两台交换机和一条 trunk 时，node01 与 server 1 的第一次接触过程如下：

1. node01 不知道 server 1 的 MAC，于是从 `vlan3032` 发出一个带 3032 标签的 ARP 广播。
2. 交换机 2 把它泛洪到自己所有 VLAN 3032 端口（包括上联口），并学到“node01 的 MAC：VLAN 3032，在这个端口后面”。
3. 交换机 1 在 trunk 上收到它，泛洪到自己的 VLAN 3032 端口（在接入端口上去掉标签），并学到 node01 的 MAC 在上联口后面。
4. server 1 回复。此时交换机已知道两个 MAC，回复只会朝 node01 的方向转发。
5. 此后，帧在端口之间点对点转发，不再泛洪。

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

动态机制是存在的，但在数据中心和服务器网络中，VLAN 成员关系几乎总是静态配置：

- **802.1X** 动态 VLAN 分配：设备认证通过后，交换机把它放入某个 VLAN。
- **VTP**（Cisco）和 **MVRP/GVRP**：在交换机之间传播 VLAN 定义。
