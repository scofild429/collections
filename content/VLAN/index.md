---
title: "VLAN 3032 Notes · VLAN 3032 笔记"
---

# VLAN 3032 Notes · VLAN 3032 笔记

English · [[#中文|中文在下方]]

## English

How `node01` reached server 1 in network A by joining VLAN 3032 instead of routing through a blocked firewall, and everything learned along the way: how VLANs and switch ports work, how a Linux host picks the interface, how DHCP finds its server, how to configure a VLAN interface with netplan, and how to troubleshoot one that gets no address. Each topic is explained in exactly one note, and other notes link to the section that holds the detail. Every note exists in English (`_EN`) and Chinese (`_ZH`), with a link to the other language at the top.

```mermaid
flowchart LR
    CASE["Case report<br/>(start here)"] --> CONN["Connecting<br/>two subnets"]
    CASE --> NET["Netplan<br/>VLAN interface"]
    CASE --> TS["Troubleshooting<br/>no DHCP address"]
    CONN --> VLAN["VLAN tagging<br/>and switch ports"]
    NET --> ROUTE["Route selection<br/>on a multi-homed host"]
    TS --> DHCP["DHCP exchange,<br/>relay and scopes"]
    TS --> CHEAT["Cheat sheet"]
```

### 1. Start here, the case

The story of the fix: problem, timeline of 13 steps, the unexplained DHCP silence, loose ends, and 14 lessons. Every step links to the method it used. The ✅ / ⚠️ marks used in all notes are defined in [[VLAN3032_Case_Report_EN#1. Case facts|its section 1]].

| Note | What it covers |
|---|---|
| [[VLAN3032_Case_Report_EN\|Case Report: Reaching Network A over VLAN 3032]] | What we saw, what we concluded, what is still unknown, and what we learned |

### 2. Concepts

The background the case relies on, from the Ethernet frame up to DHCP.

| Note | What it covers |
|---|---|
| [[VLAN_Tagging_and_Switch_Ports_EN\|VLAN Tagging and Switch Ports]] | The 802.1Q tag, per-VLAN forwarding, access and trunk ports, MAC learning |
| [[Multi_Homed_Route_Selection_EN\|Route Selection on a Multi-Homed Host]] | Connected routes, longest prefix match, `ip route get`, one default route, `rp_filter` |
| [[DHCP_Exchange_Relay_and_Scopes_EN\|DHCP: Exchange, Relay and Scope Selection]] | DORA, renewals, relays and `giaddr`, scopes and reservations, the lease file |

### 3. Doing it

Deciding how to connect two subnets, then configuring the chosen way.

| Note | What it covers |
|---|---|
| [[Connecting_Two_Subnets_EN\|Connecting Two Subnets]] | Testing whether two hosts share Layer 2, every option, routing versus joining the VLAN |
| [[Netplan_VLAN_Interface_EN\|Netplan VLAN Interface]] | The `vlans:` block key by key, applying without a reboot, verifying, DHCP versus static |

### 4. Troubleshooting and reference

| Note | What it covers |
|---|---|
| [[VLAN_Interface_DHCP_Troubleshooting_EN\|Troubleshooting a VLAN Interface That Gets No DHCP Address]] | Bottom-up method: tagged frames, decoding a Discover, server checks, static test, evidence before rebooting |
| [[VLAN_Networking_Cheat_Sheet_EN\|VLAN and DHCP Cheat Sheet]] | Every command and term on one page, each linked to its explanation |

## 中文

`node01` 如何通过加入 VLAN 3032（而不是经过被防火墙阻断的路由）访问网络 A 中的 server 1，以及过程中学到的一切：VLAN 和交换机端口怎样工作、Linux 主机怎样选择接口、DHCP 怎样找到服务器、怎样用 netplan 配置 VLAN 接口，以及接口拿不到地址时怎样排查。每个主题只在一篇笔记中讲解，其他笔记链接到包含细节的章节。每篇笔记都有英文版（`_EN`）和中文版（`_ZH`），顶部互相链接。

```mermaid
flowchart LR
    CASE["案例报告<br/>（从这里开始）"] --> CONN["连接<br/>两个子网"]
    CASE --> NET["Netplan<br/>VLAN 接口"]
    CASE --> TS["排查<br/>拿不到 DHCP 地址"]
    CONN --> VLAN["VLAN 标签<br/>与交换机端口"]
    NET --> ROUTE["多宿主主机的<br/>路由选择"]
    TS --> DHCP["DHCP 交互、<br/>中继与作用域"]
    TS --> CHEAT["速查表"]
```

### 1. 从这里开始：案例

修复的全过程：问题、13 个步骤的时间线、尚未解释的 DHCP 沉默、遗留事项和 14 条经验。每一步都链接到所用的方法。所有笔记中使用的 ✅ / ⚠️ 标记在[[VLAN3032_Case_Report_ZH#1. 案例概况|其第 1 节]]中定义。

| 笔记 | 内容 |
|---|---|
| [[VLAN3032_Case_Report_ZH\|案例报告：经由 VLAN 3032 访问网络 A]] | 看到了什么、得出了什么结论、还有什么未知、学到了什么 |

### 2. 概念

案例所依赖的背景知识，从以太网帧一直到 DHCP。

| 笔记 | 内容 |
|---|---|
| [[VLAN_Tagging_and_Switch_Ports_ZH\|VLAN 标签与交换机端口]] | 802.1Q 标签、按 VLAN 转发、接入端口与干道端口、MAC 学习 |
| [[Multi_Homed_Route_Selection_ZH\|多宿主主机的路由选择]] | 直连路由、最长前缀匹配、`ip route get`、一条默认路由、`rp_filter` |
| [[DHCP_Exchange_Relay_and_Scopes_ZH\|DHCP：交互过程、中继与作用域选择]] | DORA、续租、中继与 `giaddr`、作用域与保留、租约文件 |

### 3. 动手实施

决定如何连接两个子网，然后配置选定的方案。

| 笔记 | 内容 |
|---|---|
| [[Connecting_Two_Subnets_ZH\|连接两个子网]] | 测试两台主机是否共享二层、所有方案、走路由还是加入 VLAN |
| [[Netplan_VLAN_Interface_ZH\|Netplan VLAN 接口]] | 逐键解释 `vlans:` 配置块、不重启即应用、验证、DHCP 与静态地址 |

### 4. 排查与参考

| 笔记 | 内容 |
|---|---|
| [[VLAN_Interface_DHCP_Troubleshooting_ZH\|排查拿不到 DHCP 地址的 VLAN 接口]] | 自下而上的方法：带标签的帧、解读 Discover、检查服务器、静态测试、重启前先取证 |
| [[VLAN_Networking_Cheat_Sheet_ZH\|VLAN 与 DHCP 速查表]] | 所有命令和术语汇总一页，每项都链接到讲解 |
