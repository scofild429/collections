---
title: "IV.F.02 案例报告：经由 VLAN 3032 访问网络 A"
unlisted: true
permalink: vlan/vlan3032_case_report_zh
---

[[vlan3032-case-report_en|IV.F.02 English]] · [[networking/site-networks/vlans/index|IV.F.00 VLAN]]

2026 年 12 月 7–8 日，`node01` 无法访问网络 A 中的 server 1，因为路由器上的防火墙/ACL 阻断了路由路径。我们的解决办法是：在网络 A 的 VLAN 3032 *内部*给 node01 一个自己的接口。本篇讲述整个过程：每一步看到了什么、得出了什么结论、还有什么没能解释、学到了什么。操作细节在所链接的主题笔记中：[[connecting-two-subnets_zh|IV.F.04 连接两个子网]]、[[netplan-vlan-interface_zh|IV.F.05 Netplan VLAN 接口]]和[[vlan-interface-dhcp-troubleshooting_zh|IV.F.06 排查 VLAN 接口]]；概念见 [[vlan-tagging-and-switch-ports_zh|IV.F.03 VLAN 标签]]、[[multi-homed-route-selection_zh|IV.B.04 路由选择]]和 [[dhcp-exchange-relay-and-scopes_zh|IV.E.02 DHCP]]。

## 1. 案例概况

| 项目 | 详情 |
|---|---|
| 时间 | 2026 年 12 月 7–8 日 |
| 主机 | `node01`（对话中称为“server 2”）。Ubuntu，netplan + systemd-networkd，网卡 `enp1s0f0np0`，MAC `7c:c2:55:42:72:98` |
| 目标 | server 1，使用它在网络 A 中的地址（`10.107.32.x`，VLAN 3032） |
| 相关笔记 | `Ceph_Kubernetes_Network_Discussion_2026-12-07_08.md`（Ceph 网络角色、路由、端口测试；不在本文件夹中） |
| 状态 | ✅ 已解决。node01 经 VLAN 3032 直接访问 server 1，并通过 DHCP 获得地址。重启前 DHCP 为何一直没有应答，**尚未查明**（见[[#6. 为什么重启前 DHCP 一直没有应答\|IV.F.02 第 6 节]]） |

> **图例。** ✅ = 在我们的系统上经测试确认。⚠️ = 推断得出，未直接观察到。`192.168.x.x`、`10.107.30.x`、`10.107.32.1` 等地址是用于说明的**示例**，不是实测值。本案例的所有笔记都使用同样的标记。

## 2. 问题与约束

node01 必须与 **server 1** 通信。

- node01 只有一条上联 `enp1s0f0np0`，地址位于**网络 C**。
- server 1 的地址位于**网络 A**（`10.107.32.x`）。网络 A 承载在 **VLAN 3032** 上。⚠️ 它看起来是 Ceph/存储网络：另一台节点的 VLAN 3032 配置使用了 DNS 搜索域 `ceph.example.com`。
- 网络 C 和网络 A 是**不同的 VLAN、不同的 IP 子网**。二者之间唯一的路径要经过一台**路由器/网关**，而**该路由器上的防火墙/ACL 阻断了从 C 到 A 的流量**。
- 从 node01 对 server 1 执行 `arping` 没有回复。两台主机**不在同一个二层网络中**，尽管它们连在同一套交换设施上。

**约束**

- 我们只能修改 node01。对交换机、路由器/防火墙和 DHCP 服务器都没有管理权限。
- node01 运行 Ubuntu。其网络由 **netplan** 配置，底层由 **systemd-networkd** 实际执行。

**目标：** 建立一条从 node01 到 server 1 的可用且持久的路径，同时不破坏 node01 现有的网络：恰好一条默认路由，SSH 保持连接。

## 3. 结果一览

| | 之前 | 之后 |
|---|---|---|
| node01 的接口 | `enp1s0f0np0`（网络 C） | `enp1s0f0np0`（网络 C，不带标签）**+ `vlan3032`**（网络 A，带 3032 标签） |
| node01 在网络 A 中的地址 | 无 | `10.107.32.y`，来自 DHCP ✅ |
| 到 server 1 网络 A 地址的路径 | 经网关，被防火墙/ACL **阻断** | 在 VLAN 3032 内直接经过交换机，不经路由器 ✅ |
| 默认路由 | 经网络 C 的网关 | 不变：仍然恰好一行 `default via` |

```mermaid
flowchart LR
    subgraph NC["网络 C"]
        N["node01<br/>enp1s0f0np0"]
    end
    subgraph NA["网络 A：VLAN 3032，10.107.32.x"]
        S["server 1"]
    end
    R["路由器 / 网关<br/>带防火墙/ACL"]
    N -- "之前：路由路径" --> R
    R -. "C 到 A 被阻断" .-> S
    N -- "之后：vlan3032，同一二层，不经路由器" --> S
```

**一句话总结：** 我们没有去请求路由器放行网络 C 进入网络 A，而是在网络 A 的 VLAN *内部*给 node01 一个自己的接口。node01 和 server 1 成了二层邻居，它们之间的流量根本不会到达路由器及其防火墙。

## 4. 时间线

```mermaid
flowchart LR
    subgraph P1["5.1 诊断"]
        direction TB
        S1["1. arping：无回复<br/>不同 VLAN"] --> S2["2. 策略：<br/>加入 VLAN 3032"]
    end
    subgraph P2["5.2 配置"]
        direction TB
        S3["3–5. netplan vlans 配置块，<br/>generate + try"] --> S6["6. degraded (configuring)：<br/>没有 IPv4"]
    end
    subgraph P3["5.3 隔离故障"]
        direction TB
        S7["7. 带标签的帧到达 ✅"] --> S8["8. Discover 持续 64 秒，<br/>没有 Offer ❌"]
        S8 --> S9["9. 服务器 = 中央 DNS 服务器；<br/>怀疑需要保留"]
        S9 --> S10["10. 静态 IP：ping 通 ✅"]
    end
    subgraph P4["5.4 解决"]
        direction TB
        S12["11–12. 重启：<br/>DHCP 正常 ✅"] --> S13["13. 验证：直接路径，<br/>一条默认路由"]
    end
    P1 --> P2 --> P3 --> P4
```

| # | 步骤 | 结果 | 方法 |
|---|---|---|---|
| 1 | 检查两个子网是否共享一个二层网段 | ❌ 不共享：`arping` 没有回复 | [[connecting-two-subnets_zh#2. 测试两个子网是否共享二层\|IV.F.04 二层测试]] |
| 2 | 选择策略 | 加入网络 A 的 VLAN，而不是走路由 | [[connecting-two-subnets_zh#3. 连接两个子网的方案\|IV.F.04 方案]] |
| 3 | 找到并备份 netplan 文件 | 文件在 `/etc/netplan/`；备份放在该目录之外 | [[netplan-vlan-interface_zh#1. 查找并备份配置\|IV.F.05 Netplan §1]] |
| 4 | 为 VLAN 3032 添加 `vlans:` 配置块 | 创建了接口 `vlan3032` | [[netplan-vlan-interface_zh#3. vlans 配置块\|IV.F.05 Netplan §3]] |
| 5 | 不重启即应用（`netplan generate` / `try`） | 配置被接受 | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV.F.05 Netplan §8]] |
| 6 | 读取接口状态 | `degraded (configuring)`：没有 IP | [[vlan-interface-dhcp-troubleshooting_zh#2. 读取接口状态\|IV.F.06 排查 §2]] |
| 7 | VLAN 3032 是否到达端口？（`tcpdump -e … vlan 3032`） | ✅ 是：看到了另一台主机的 ARP | [[vlan-interface-dhcp-troubleshooting_zh#3. 检查带标签的帧是否到达\|IV.F.06 排查 §3]] |
| 8 | 观察 DHCP 交互 | ❌ DISCOVER 持续 64 秒，没有 OFFER | [[vlan-interface-dhcp-troubleshooting_zh#4. 观察 DHCP 交互\|IV.F.06 排查 §4]] |
| 9 | 找出 DHCP 服务器是谁 | 中央 DNS 服务器（另一台节点租约中的 `SERVER_ADDRESS`） | [[vlan-interface-dhcp-troubleshooting_zh#5. 找到 DHCP 服务器\|IV.F.06 排查 §5]] |
| 10 | 静态 IP 测试（**方式 B**） | ✅ `ping` server 1 成功：方案得到证实 | [[vlan-interface-dhcp-troubleshooting_zh#7. 静态 IP 隔离测试\|IV.F.06 排查 §7]] |
| 11 | 质疑“需要保留”的理论 | 准备了测试；最终没用上 | [[vlan-interface-dhcp-troubleshooting_zh#8. 从客户端探测 DHCP 服务器\|IV.F.06 排查 §8]] |
| 12 | 重启 | ✅ DHCP 正常，不需要保留 | [[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置\|IV.F.06 排查 §9.3]] |
| 13 | 最终验证与清理 | 一条默认路由，经 `vlan3032` 的直接路径 | [[netplan-vlan-interface_zh#9. 验证结果\|IV.F.05 Netplan §9]] |

## 5. 逐步发现

### 5.1 诊断（第 1 至 2 步）

- **第 1 步。** 从 node01 到 server 1 的 ARP 测试没有回复 → 不同 VLAN。“同一台物理交换机”并不意味着“同一个二层网络”，因此只改主机的廉价方案都被排除。
- **第 2 步。** 路由路径本来就存在（经网关），而它正是被防火墙/ACL 阻断的那条路径。加防火墙规则需要网络团队，而我们只能修改 node01。于是 node01 加入了网络 A 的 VLAN。所有方案的列表以及最后两种方案的比较见[[connecting-two-subnets_zh#3. 连接两个子网的方案|IV.F.04 连接两个子网第 3、4 节]]。

### 5.2 配置（第 3 至 6 步）

- **第 3 步。** netplan 文件在 `/etc/netplan/`；备份放到了 `/root/`，在该目录之外。
- **第 4 步。** `vlan3032` 的 `vlans:` 配置块复制自一台已在 VLAN 3032 中的节点：DHCP，加上 `dhcp-identifier: mac`、`use-routes: false`、`use-dns: false`、`optional: true`。该配置块和每个键的解释见 [[netplan-vlan-interface_zh#3. vlans 配置块|IV.F.05 Netplan 第 3 节]]。
- **第 5 步。** `netplan generate` 和 `netplan try` 接受了配置。
- **第 6 步。** `networkctl status vlan3032` 显示 `degraded (configuring)`：接口已存在，但没有 IPv4，正在等待 DHCP 应答。

### 5.3 隔离故障（第 7 至 10 步）

- **第 7 步。** 在父接口上 `tcpdump` 看到了另一台主机 `10.107.32.82` 发来的 ARP 请求（这不是 node01 的 IP）。✅ VLAN 3032 到达了 node01。交换机和 trunk 都正常。问题在 DHCP。抓包内容及解读方法见[[vlan-interface-dhcp-troubleshooting_zh#3. 检查带标签的帧是否到达|IV.F.06 排查第 3 节]]。
  ⚠️ 由此推断：node01 的交换机端口在同一根线上以**不带标签**方式承载网络 C（access 或本征 VLAN），以**带标签**方式承载 VLAN 3032。否则两个接口不可能同时工作。
- **第 8 步。** node01 持续发送 DHCP Discover 达 64 秒（`secs 64`）。始终只看到 Discover，从未出现 Offer；由于 tcpdump 在主机防火墙之前看到数据包，可以断定 Offer 根本没有到达。解读后的抓包见[[vlan-interface-dhcp-troubleshooting_zh#4.2 解读 Discover 报文|IV.F.06 排查第 4.2 节]]。
- **第 9 步。** 另一台节点的租约中，`SERVER_ADDRESS` 是**中央 DNS 服务器**。由此得知：
  - ⚠️ 存在 `10.107.32.x` 的 DHCP 作用域，因为另一台节点从中获得租约。
  - ⚠️ 从 VLAN 3032 到该服务器存在某条路径：服务器要么在该 VLAN 内，要么经网关 A 上的 DHCP 中继到达。

  **当时的假设：** 服务器只应答**已保留**的 MAC（在存储网络中很常见），而 node01 的 MAC 没有登记。这无法核实：我们无权访问 DHCP 服务器及其日志。**后来证明这个假设是错的**（第 12 步）。当时本打算在服务器上检查的内容见[[vlan-interface-dhcp-troubleshooting_zh#6. 检查 DHCP 服务器|IV.F.06 排查第 6 节]]。
- **第 10 步。** 给 `vlan3032` 配一个临时静态地址后：✅ **ping 通了。** 这一个测试就证实了整个方案：
  - VLAN 3032 在 node01 与 server 1 之间双向承载流量。
  - 直接的二层路径绕过了路由器及其防火墙。
  - 唯一剩下的问题是 node01 如何获得地址：DHCP 还是静态，比较见 [[netplan-vlan-interface_zh#10. 地址分配，DHCP 还是静态|IV.F.05 Netplan 第 10 节]]。

### 5.4 解决（第 11 至 13 步）

- **第 11 步。** 你怀疑“需要保留”的理论，而且怀疑得对。我们准备了三个只在 node01 上就能做的测试（[[vlan-interface-dhcp-troubleshooting_zh#8. 从客户端探测 DHCP 服务器|IV.F.06 排查第 8 节]]）。它们还揭示了一个微妙之处：另一台节点保住了租约，**并不**能证明新客户端会得到应答（[[dhcp-exchange-relay-and-scopes_zh#3. 续租不能证明新客户端能得到服务|IV.E.02 DHCP 第 3 节]]）。在需要这些测试之前，重启就解决了问题。如果以后再次发生，它们仍是正确的下一步（[[vlan-interface-dhcp-troubleshooting_zh#9. 重启之前|IV.F.06 排查第 9 节]]）。
- **第 12 步。** 你问过 VLAN 的 DHCP 设置是否需要重启。原则上不需要：`netplan apply` 在运行时就会创建 VLAN 并启动其 DHCP 客户端。但各种测试留下的状态*可能*造成干扰，而重启会从 YAML 重新开始一切。不重启的干净重启方法见[[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置|IV.F.06 排查第 9.3 节]]。
  **结果：** ✅ **重启后，`vlan3032` 通过 DHCP 获得了一个 `10.107.32.x` 地址。** 不需要保留，所以你的判断是对的。重启为什么有效，见[[#6. 为什么重启前 DHCP 一直没有应答|IV.F.02 第 6 节]]。
- **第 13 步。** 最终检查全部通过（[[netplan-vlan-interface_zh#9. 验证结果|IV.F.05 Netplan 第 9 节]]）：有一个来自 DHCP 租约的 `10.107.32.x` 地址，仍然恰好一行 `default via`，`ip route get SERVER1_IP`（`SERVER1_IP` 为 server 1 在网络 A 中的地址）显示 `dev vlan3032` 且没有 `via`。剩下要做的事见[[#7. 遗留事项|IV.F.02 第 7 节]]。

## 6. 为什么重启前 DHCP 一直没有应答

### 6.1 确定的事实

| 事实 | 证据 |
|---|---|
| 重启前，`vlan3032` 已存在并处于 UP 状态 | `networkctl status`：`degraded (configuring)` ✅ |
| node01 向 VLAN 3032 发送 DHCP Discover 至少 64 秒 | `tcpdump -i vlan3032`：`Discover`，`secs 64` ✅ |
| 从未有 Offer **到达** `vlan3032` | tcpdump（在主机防火墙之前看到数据包）一个也没看到 ✅ |
| VLAN 3032 双向正常 | 收到来自 `10.107.32.82` 的 ARP ✅，静态 IP 能 ping 通 ✅ |
| 重启后，使用 DHCP 配置，DHCP 正常 | `vlan3032` 上有地址 ✅。可用租约文件确认 |
| 不需要保留 | 没有保留 DHCP 也正常 ✅（前提是期间没人添加保留） |

### 6.2 未解的问题与假设

重启前为什么没有 Offer 到达，**没有证据**。一次解决问题的重启并不能告诉你*原因*。以下是各种假设，以及支持和反对它们的理由：

| 假设 | 支持 | 反对 |
|---|---|---|
| **主机残留状态**：运行时创建的 VLAN、networkd 的 DHCP 客户端状态、手动运行的 `dhclient`、手动添加的地址 | 重启会清除这一切。对*已存在*的虚拟接口所做的修改，在运行时并不总能完全重新应用 | 客户端*确实*在发送正确的 Discover，而线路上没有 Offer 到达。主机侧的状态无法阻止 Offer 到达 |
| **链路抖动重置了交换机端口状态**：重启会让网卡链路断开再恢复，从而重置交换机的端口级状态（例如 DHCP Snooping 绑定、端口安全） | 可以解释为什么只有重启才有效 | 没有交换机权限，无法观察 |
| **服务器或中继的状态随时间变化**（冲突检测、该客户端 ID 的陈旧绑定、管理员改动……） | 失败的测试与重启之间过了一段时间 | 没有服务器权限，无法观察 |
| **缺少保留** | 存储网络的典型做法 | ❌ 已被否定：没有保留也正常 |

### 6.3 对对话结论的更正

> 对话中曾把**临时静态测试 IP** 当作残留状态。但静态 IP 是在观察到 DHCP 失败**之后**才添加的（第 10 步在第 8 步之后）。它无法解释最初的沉默，最多只会干扰后来的重试。如实的结论是：**“原因不明；最可能是某种在 node01 的 IP 协议栈之外、被重启的链路重置或时间推移清除掉的东西”**。

下次要找到真正的原因，请按[[vlan-interface-dhcp-troubleshooting_zh#9. 重启之前|IV.F.06 重启之前]]操作：先收集证据，再逐层重置，并向 DHCP 管理员索取故障时关于 `7c:c2:55:42:72:98` 的日志记录。

## 7. 遗留事项

- **使用正确的目的地址。** node01 必须使用 server 1 的**网络 A 地址**。server 1 的任何其他 IP 只能匹配默认路由，又会经过网关和防火墙（[[multi-homed-route-selection_zh#7. 使用对端在共享子网中的地址|IV.B.04 原因]]）。相应地更新主机名、`/etc/hosts` 和应用配置（Slurm、Ceph 客户端……）。
- **地址是动态租约。** 它通常保持不变，但没有保证。如果其他系统依赖它，就通过主机名引用 node01，或者以后申请一个保留。
- **重新打开防火墙**，如果测试期间在 server 1 或 node01 上关闭过的话。
- **清除测试残留**，例如第二个 netplan 文件中的静态 IP 配置块。
- **与网络 A 的负责人确认** node01 应当属于该网络：加入 VLAN 绕过了防火墙（[[connecting-two-subnets_zh#4. 经网关路由还是加入 VLAN|IV.F.04 安全考虑]]）。

## 8. 谁配置什么，我们如何得知

| # | 位置 | 必须具备什么 | 状态 | 我们如何得知 |
|---|---|---|---|---|
| 1 | 交换机 | 定义了 VLAN 3032；node01 的端口承载它（带标签）；中间的 trunk 允许它 | ✅ | 收到带标签的 ARP + ping 成功。直接检查：`show vlan brief`、`show interfaces trunk`（Cisco），`display vlan`、`display port vlan`（华为/H3C） |
| 2 | 路由器 / 网关 | 一个带网关 IP 的 VLAN 3032 接口；若服务器在别处，还要有 DHCP 中继 | ⚠️ 推断 | 另一台节点从中央服务器获得租约。直接检查：`arping -I vlan3032 ROUTER_IP`（`ROUTER_IP` 为租约中的路由器地址），或在路由器上看 `show ip interface brief` 和 `ip helper-address` |
| 3 | DHCP 服务器 | `10.107.32.x` 的作用域，带地址池和/或保留 | ✅ 存在，并为 node01 服务（重启后） | 另一台节点的租约；现在 node01 的租约 |
| 4 | 路由器防火墙/ACL | VLAN 之间的规则 | 不需要 | node01 ↔ server 1 的流量一直在 VLAN 3032 内 |
| 5 | 主机 | netplan 中的 `vlan3032` | ✅ | `networkctl status`、`ip route get` |
| 6 | DNS / IPAM（良好实践） | 登记 node01 的网络 A 地址和名称 | ❓ 建议 | — |

对于一个**全新**的 VLAN，第 1–3 行必须由网络管理员*先*完成，任何主机上的 `dhcp4: true` 才能得到应答（见[[dhcp-exchange-relay-and-scopes_zh#1. 谁决定 VLAN 的子网|IV.E.02 谁决定子网]]）。这里它们都已存在：我们只是把 node01 加入了一个现有网络。

## 9. 过程中纠正的误解

| 想法 | 更正 | 讲解位置 |
|---|---|---|
| “同一台交换机上的两个子网可以互通” | 跨 VLAN 不行。同一台交换机 ≠ 同一个二层 | [[connecting-two-subnets_zh#1. 为什么先检查二层\|IV.F.04 连接子网 §1]] |
| “VLAN 是包在 IP 外面的一层” | 标签在**以太网帧**上（802.1Q），IP 包装在里面。二者只靠约定关联：每个 VLAN 一个子网 | [[vlan-tagging-and-switch-ports_zh#1. 标签位于以太网帧中\|IV.F.03 VLAN 标签 §1]] |
| “同一 VLAN = 两端标签相同” | 是同一 VLAN **成员关系**。接入端口不带标签；交换机负责添加和去除标签 | [[vlan-tagging-and-switch-ports_zh#4. 每个端口以自己的方式承载 VLAN\|IV.F.03 VLAN 标签 §4]] |
| “交换机会自己识别 VLAN” | 端口成员关系由管理员配置。交换机只学习 MAC | [[vlan-tagging-and-switch-ports_zh#5. 端口成员关系由配置决定，而非自动发现\|IV.F.03 VLAN 标签 §5]] |
| “VLAN 接口需要 `nameservers`” | 可选。DNS 是系统级的 | [[netplan-vlan-interface_zh#5. DNS 设置是可选的\|IV.F.05 Netplan §5]] |
| “我必须运行 `ip link set vlan3032 up`” | netplan 会启用它。何况 `ip link` 的改动是临时的 | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV.F.05 Netplan §8]] |
| “保存 YAML 就生效了” | 只有 `netplan apply` / `try` 或开机才会应用 | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV.F.05 Netplan §8]] |
| “`10.107.32.82` 是我的新 IP” | 那是以广播形式看到的另一台主机的 ARP 请求 | [[vlan-interface-dhcp-troubleshooting_zh#3. 检查带标签的帧是否到达\|IV.F.06 排查 §3]] |
| “VLAN 或 DHCP 决定子网” | 由管理员决定；路由器和 DHCP 作用域负责实现 | [[dhcp-exchange-relay-and-scopes_zh#1. 谁决定 VLAN 的子网\|IV.E.02 DHCP §1]] |
| “我的配置必须写明 DHCP 服务器和地址池” | 客户端广播；它在哪个 VLAN 里询问，就决定了服务器和作用域 | [[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池\|IV.E.02 DHCP §4]] |
| “需要保留”（助手的假设） | ❌ 已被否定：重启后没有保留 DHCP 也正常 | [[#5.4 解决（第 11 至 13 步）\|IV.F.02 §5.4]] |
| “永远不需要重启”（助手最初的说法） | 原则上正确，但残留状态可能需要一次干净的重启，而真正的原因仍然不明 | [[#6. 为什么重启前 DHCP 一直没有应答\|IV.F.02 §6]] |
| “静态测试 IP 导致了 DHCP 失败”（助手后来的说法） | 不可能：它是在失败*之后*才添加的 | [[#6.3 对对话结论的更正\|IV.F.02 §6.3]] |

## 10. 与 Ceph 和 Kubernetes 工作的关系

本案例与 12 月 7–8 日的笔记 `Ceph_Kubernetes_Network_Discussion_2026-12-07_08.md`（不在本文件夹中）相关：

| 那篇笔记的观点 | 本案例 |
|---|---|
| Kubernetes 节点*不必*与 Ceph public 网络共享 VLAN 或子网；*只要防火墙放行*，路由访问就可行 | 路由路径被防火墙/ACL 阻断，因此加入 VLAN 是切实可行的办法（[[connecting-two-subnets_zh#4. 经网关路由还是加入 VLAN\|IV.F.04 比较]]） |
| Ceph public 网络不必是默认路由 | `use-routes: false` 保留网络 C 的默认路由，只通过直连路由访问网络 A（[[multi-homed-route-selection_zh#5. 只保留一条默认路由\|IV.B.04 一条默认路由]]） |
| 用 `ip route get` 查看本机的选路决定 | `ip route get SERVER1_IP` → `dev vlan3032`，没有 `via` |

**如果 `10.107.32.x` 就是 Ceph public 网络，下一步：**

1. 确认 Ceph 公布的地址都在其中：`ceph mon dump`、`ceph fs dump`、`ceph osd dump`。
2. 在 node01 上：`ip route get MON_IP`（`MON_IP` 为 `ceph mon dump` 中的一个 monitor 地址）必须显示 `dev vlan3032` 且没有 `via`。
3. 经 VLAN 运行那篇笔记第 6 节中的定向 TCP 测试：`nc -vz -w 3 MON_IP 3300`，然后是公布的 MDS 和 OSD 端点。按那篇笔记的建议与安全团队协调，以免被当成端口扫描。
4. **其他四台节点：** 每台都需要在其交换机端口上有 VLAN 3032（先用 `tcpdump -e … vlan 3032` 检查），再加上相同的 netplan 配置块。
5. **Pod：** Ceph CSI 在节点上下文中挂载，所以源地址是节点的 `vlan3032` 地址。运行在 Pod *内部*的客户端取决于 CNI 的路由和 NAT（那篇笔记第 3.4 节）。

## 11. 关键经验

| # | 经验 | 详见 |
|---|---|---|
| 1 | **同一台交换机 ≠ 同一个二层。** 选择方案之前先用 `arping` 或 `tcpdump -e` 检查 | [[connecting-two-subnets_zh#2. 测试两个子网是否共享二层\|IV.F.04 连接子网 §2]] |
| 2 | **直接通信需要同一 VLAN *且* 同一子网。** 否则中间隔着一台路由器及其防火墙 | [[vlan-tagging-and-switch-ports_zh#3. 直接通信需要同一 VLAN 且同一子网\|IV.F.03 VLAN 标签 §3]] |
| 3 | **VLAN 标签在以太网帧里**，不在 IP 里。交换机读标签和 MAC；主机和路由器读 IP | [[vlan-tagging-and-switch-ports_zh#1. 标签位于以太网帧中\|IV.F.03 VLAN 标签 §1]] |
| 4 | **VLAN 接口是一块虚拟网卡：** 父接口（`link`）+ `id`，与父接口 MAC 相同，MTU ≤ 父接口 | [[netplan-vlan-interface_zh#7. VLAN 接口的特性\|IV.F.05 Netplan §7]] |
| 5 | **对额外的网络，只要地址，不要网关**（`use-routes: false`）。保持恰好一条默认路由 | [[multi-homed-route-selection_zh#5. 只保留一条默认路由\|IV.B.04 路由选择 §5]] |
| 6 | **Linux 按最长前缀匹配选择接口。** `ip route get` 显示其决定。使用对端*在共享子网中*的地址 | [[multi-homed-route-selection_zh#2. 最长前缀匹配\|IV.B.04 路由选择 §2]] |
| 7 | **保存 YAML 什么也不会发生。** 立即运行 `generate` → `try` → 验证 | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV.F.05 Netplan §8]] |
| 8 | **DHCP 客户端从不指定服务器或地址池。** 它的广播进入哪个 VLAN，就决定了二者 | [[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池\|IV.E.02 DHCP §4]] |
| 9 | **自下而上排查：** 链路 → 带标签的帧是否到达 → DHCP 交互 → 静态 IP 测试 → 应用 | [[vlan-interface-dhcp-troubleshooting_zh#1. 排查流程\|IV.F.06 排查 §1]] |
| 10 | **一个静态测试 IP 就能一步区分“路径坏了”和“DHCP 坏了”** | [[vlan-interface-dhcp-troubleshooting_zh#7. 静态 IP 隔离测试\|IV.F.06 排查 §7]] |
| 11 | **tcpdump 在主机防火墙之前看到进入的数据包。** “tcpdump 里没有”就意味着“根本没到达” | [[vlan-interface-dhcp-troubleshooting_zh#4.3 tcpdump 在主机防火墙之前看到数据包\|IV.F.06 排查 §4.3]] |
| 12 | **把证据和推断分开。** 标明测试证实了什么、你猜测了什么。一次修复（比如重启）并不能解释原因 | [[#6. 为什么重启前 DHCP 一直没有应答\|IV.F.02 §6]] |
| 13 | **重启之前，先记录状态，再逐层温和重置。** 否则证据会随问题一起消失 | [[vlan-interface-dhcp-troubleshooting_zh#9. 重启之前\|IV.F.06 排查 §9]] |
| 14 | **登记静态 IP 并让它们位于 DHCP 地址池之外**，同时留意 DHCP Snooping / IP Source Guard | [[netplan-vlan-interface_zh#10.2 静态配置块\|IV.F.05 Netplan §10.2]] |

## 12. 各主题在哪篇笔记中讲解

案例依赖六篇主题笔记和一份速查表。下图显示从哪篇笔记读到哪篇；从与你的问题对应的那篇开始即可。适用于任何网络的一般背景（VLAN 与 VLAN 间路由、路由表、主机配置与 DHCP、排障）见[[network-overview_zh|IV.B.01 网络笔记]]。

```mermaid
flowchart LR
    CASE["案例报告<br/>（本篇）"] --> CONN["连接<br/>两个子网"]
    CASE --> NET["Netplan<br/>VLAN 接口"]
    CASE --> TS["排查<br/>拿不到 DHCP 地址"]
    CONN --> VLAN["VLAN 标签<br/>与交换机端口"]
    NET --> ROUTE["多宿主主机的<br/>路由选择"]
    TS --> DHCP["DHCP 交互、<br/>中继与作用域"]
    TS --> CHEAT["速查表"]
```

| 笔记 | 内容 |
|---|---|
| [[connecting-two-subnets_zh\|IV.F.04 连接两个子网]] | 测试两台主机是否共享二层、所有方案、走路由还是加入 VLAN |
| [[netplan-vlan-interface_zh\|IV.F.05 Netplan VLAN 接口]] | 逐键解释 `vlans:` 配置块、不重启即应用、验证、DHCP 与静态地址 |
| [[vlan-interface-dhcp-troubleshooting_zh\|IV.F.06 排查拿不到 DHCP 地址的 VLAN 接口]] | 自下而上的方法：带标签的帧、解读 Discover、检查服务器、静态测试、重启前先取证 |
| [[vlan-tagging-and-switch-ports_zh\|IV.F.03 VLAN 标签与交换机端口]] | 802.1Q 标签、按 VLAN 转发、接入端口与干道端口、MAC 学习 |
| [[multi-homed-route-selection_zh\|IV.B.04 多宿主主机的路由选择]] | 直连路由、最长前缀匹配、`ip route get`、一条默认路由、`rp_filter` |
| [[dhcp-exchange-relay-and-scopes_zh\|IV.E.02 DHCP：交互过程、中继与作用域选择]] | DORA、续租、中继与 `giaddr`、作用域与保留、租约文件 |
| [[vlan-networking-cheat-sheet_zh\|IV.F.07 VLAN 与 DHCP 速查表]] | 所有命令和术语汇总一页，每项都链接到讲解 |
