---
title: "IV-E-06 VLAN 3032 案例"
unlisted: true
permalink: vlan/vlan3032_case_report_zh
---

[[vlan3032-case-report_en|IV-E-06 English]] · [[networking/vlans/index|IV-E VLAN]]

2026 年 12 月 7–8 日，机器 `node01` 连不上网络 A 里的 server 1，因为路由器上的防火墙（或访问列表，ACL）挡住了去路。我们的办法是在网络 A 的 VLAN 3032 *里面*给 node01 一个自己的连接，让它不经过路由器、直接和 server 1 对话。

这一篇讲整个经过：每一步看到了什么、得出什么结论、还有什么没解释清楚、学到了什么。具体怎么做，在它链接的主题笔记里：[[connecting-two-subnets_zh|IV-E-03 连接两个子网]]、[[netplan-vlan-interface_zh|IV-E-04 Netplan VLAN 接口]]和[[vlan-interface-dhcp-troubleshooting_zh|IV-E-05 排查 VLAN 接口]]；概念见 [[vlan-tagging-and-switch-ports_zh|IV-E-02 VLAN 标签]]、[[multi-homed-route-selection_zh|IV-C-06 路由选择]]和 [[dhcp-exchange-relay-and-scopes_zh|IV-D-02 DHCP]]。

## 1. 案例概况

| 项目 | 详情 |
|---|---|
| 时间 | 2026 年 12 月 7–8 日 |
| 机器 | `node01`（最初讨论时叫“server 2”）。Ubuntu，netplan 加 systemd-networkd，网卡 `enp1s0f0np0`，MAC `7c:c2:55:42:72:98` |
| 目标 | server 1，用它在网络 A 里的地址（`10.107.32.x`，VLAN 3032） |
| 相关笔记 | `Ceph_Kubernetes_Network_Discussion_2026-12-07_08.md`（Ceph 网络的分工、路由、端口测试；不在这个文件夹里） |
| 状态 | ✅ 已解决。node01 经 VLAN 3032 直接连到 server 1，并用 DHCP 拿到地址。重启前 DHCP 为什么一直没回应，**还没有证实**（见[[#6. 为什么重启前 DHCP 一直没有应答\|IV-E-06 第 6 节]]） |

> **图例。**✅ = 在我们的系统上用测试确认过。⚠️ = 从其他线索推断出来的，没有直接看到。`192.168.x.x`、`10.107.30.x`、`10.107.32.1` 这类地址是帮助说明的**例子**，不是真实测到的值。这个案例的各篇笔记都用同样的标记。

## 2. 问题与约束

node01 需要和 **server 1** 对话。

- node01 只有一根网线 `enp1s0f0np0`，地址在**网络 C**。
- server 1 的地址在**网络 A**（`10.107.32.x`）。网络 A 跑在 **VLAN 3032** 上。⚠️ 它看起来是 Ceph 存储网络：另一台机器的 VLAN 3032 设置用了 DNS 搜索域 `ceph.example.com`。
- 网络 C 和网络 A 是**不同的 VLAN、不同的 IP 子网**。它们之间唯一的路要经过一台**路由器（网关）**，而**这台路由器上的防火墙/ACL 挡住了从 C 到 A 的流量**。
- 从 node01 向 server 1 发 `arping`，没有回复。两台机器**不在同一个本地网络（二层）里**，虽然它们插在同一套交换机上。

**限制**

- 我们只能改 node01。交换机、路由器/防火墙和 DHCP 服务器，我们都没有管理权限。
- node01 跑的是 Ubuntu。它的网络用 **netplan** 设置，底下真正负责执行的是 **systemd-networkd**。

**目标：**一条从 node01 到 server 1、能用且持久的路，同时不弄坏 node01 现有的网络：仍然恰好一条默认路由，SSH 也不能断。

## 3. 结果一览

| | 之前 | 之后 |
|---|---|---|
| node01 的连接 | `enp1s0f0np0`（网络 C） | `enp1s0f0np0`（网络 C，不带标签）**+ `vlan3032`**（网络 A，带 3032 标签） |
| node01 在网络 A 里的地址 | 无 | `10.107.32.y`，来自 DHCP ✅ |
| 到 server 1 网络 A 地址的路 | 经网关，被防火墙/ACL **挡住** | 在 VLAN 3032 里直接穿过交换机，不经路由器 ✅ |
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

**一句话：**我们没有去求路由器放网络 C 进网络 A，而是在网络 A 的 VLAN *里面*给了 node01 一个自己的连接。node01 和 server 1 成了同一个本地网络里的邻居，所以它们之间的流量根本到不了路由器和它的防火墙。这就像在另一个部门要一张办公桌，而不是每次都请保安放你进门。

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
| 1 | 检查两个子网是否在同一个本地网络里 | ❌ 不在：`arping` 没有回复 | [[connecting-two-subnets_zh#2. 测试两个子网是否共享二层\|IV-E-03 二层测试]] |
| 2 | 选一个办法 | 加入网络 A 的 VLAN，而不是走路由 | [[connecting-two-subnets_zh#3. 连接两个子网的方案\|IV-E-03 方案]] |
| 3 | 找到并备份 netplan 文件 | 文件在 `/etc/netplan/`；备份放在那个文件夹外面 | [[netplan-vlan-interface_zh#1. 查找并备份配置\|IV-E-04 Netplan §1]] |
| 4 | 为 VLAN 3032 加一个 `vlans:` 块 | 建好了连接 `vlan3032` | [[netplan-vlan-interface_zh#3. vlans 配置块\|IV-E-04 Netplan §3]] |
| 5 | 不重启就应用（`netplan generate` / `try`） | 设置被接受 | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV-E-04 Netplan §8]] |
| 6 | 读这个连接的状态 | `degraded (configuring)`：没有 IP | [[vlan-interface-dhcp-troubleshooting_zh#2. 读取接口状态\|IV-E-05 排查 §2]] |
| 7 | VLAN 3032 到端口了吗？（`tcpdump -e … vlan 3032`） | ✅ 到了：看到另一台机器的 ARP | [[vlan-interface-dhcp-troubleshooting_zh#3. 检查带标签的帧是否到达\|IV-E-05 排查 §3]] |
| 8 | 看 DHCP 的对话 | ❌ DISCOVER 发了 64 秒，没有 OFFER | [[vlan-interface-dhcp-troubleshooting_zh#4. 观察 DHCP 交互\|IV-E-05 排查 §4]] |
| 9 | 找出 DHCP 服务器是谁 | 中央 DNS 服务器（另一台机器租约里的 `SERVER_ADDRESS`） | [[vlan-interface-dhcp-troubleshooting_zh#5. 找到 DHCP 服务器\|IV-E-05 排查 §5]] |
| 10 | 固定 IP 测试（**方式 B**） | ✅ `ping` server 1 通了：办法得到证明 | [[vlan-interface-dhcp-troubleshooting_zh#7. 静态 IP 隔离测试\|IV-E-05 排查 §7]] |
| 11 | 质疑“需要保留”的说法 | 准备了测试；最后没用上 | [[vlan-interface-dhcp-troubleshooting_zh#8. 从客户端探测 DHCP 服务器\|IV-E-05 排查 §8]] |
| 12 | 重启 | ✅ DHCP 正常，不需要保留 | [[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置\|IV-E-05 排查 §9.3]] |
| 13 | 最后的检查和收尾 | 一条默认路由，经 `vlan3032` 直达 | [[netplan-vlan-interface_zh#9. 验证结果\|IV-E-04 Netplan §9]] |

## 5. 逐步发现

### 5.1 诊断（第 1 至 2 步）

- **第 1 步。**从 node01 到 server 1 的 ARP 测试没有回复 → 不同的 VLAN。“同一台物理交换机”不等于“同一个本地网络”，所以只在机器上改改的简单办法都排除了。
- **第 2 步。**经网关的路本来就有，防火墙/ACL 挡的正是这条路。加防火墙规则得找网络团队，而我们只能改 node01。所以 node01 加入了网络 A 的 VLAN。所有办法的列表，以及最后两种的比较，见[[connecting-two-subnets_zh#3. 连接两个子网的方案|IV-E-03 连接两个子网第 3、4 节]]。

### 5.2 配置（第 3 至 6 步）

- **第 3 步。**netplan 文件在 `/etc/netplan/`；备份放到了 `/root/`，在那个文件夹外面。
- **第 4 步。**`vlan3032` 的 `vlans:` 块是照着一台已经在 VLAN 3032 里的机器写的：DHCP，加上 `dhcp-identifier: mac`、`use-routes: false`、`use-dns: false`、`optional: true`。这个块和每个键的解释见 [[netplan-vlan-interface_zh#3. vlans 配置块|IV-E-04 Netplan 第 3 节]]。
- **第 5 步。**`netplan generate` 和 `netplan try` 接受了设置。
- **第 6 步。**`networkctl status vlan3032` 显示 `degraded (configuring)`：连接已经有了，但没有 IPv4 地址，正在等 DHCP 回答。

### 5.3 隔离故障（第 7 至 10 步）

- **第 7 步。**在真实网卡（父接口）上 `tcpdump`，看到另一台机器 `10.107.32.82` 发来的 ARP 请求（不是 node01 的 IP）。✅ VLAN 3032 到得了 node01。交换机和交换机之间的连线都没问题。问题出在 DHCP。抓到的包和怎么读，见[[vlan-interface-dhcp-troubleshooting_zh#3. 检查带标签的帧是否到达|IV-E-05 排查第 3 节]]。
  ⚠️ 由此推断：node01 的交换机端口在同一根线上**不带标签**地运送网络 C（access 或 native VLAN），**带标签**地运送 VLAN 3032。不然两个连接不可能同时工作。
- **第 8 步。**node01 发了 64 秒的 DHCP Discover（`secs 64`）。从头到尾只看到 Discover，从没看到 Offer；而 tcpdump 是在机器自己的防火墙之前看到包的，所以 Offer 是真的没到。读过的抓包见[[vlan-interface-dhcp-troubleshooting_zh#4.2 解读 Discover 报文|IV-E-05 排查第 4.2 节]]。
- **第 9 步。**在另一台机器的租约里，`SERVER_ADDRESS` 是**中央 DNS 服务器**。这告诉我们：
  - ⚠️ 有一个 `10.107.32.x` 的 DHCP 作用域，因为另一台机器从它那里拿到租约。
  - ⚠️ 从 VLAN 3032 到那台服务器有某条路：服务器要么在这个 VLAN 里，要么经网关 A 上的 DHCP 中继到达。

  **当时的猜测：**服务器只回答**保留过**的 MAC（存储网络里很常见），而 node01 的 MAC 没登记。这没法核实：我们进不了 DHCP 服务器，也看不到它的日志。**后来证明这个猜测是错的**（第 12 步）。当时本想在服务器上查的东西，见[[vlan-interface-dhcp-troubleshooting_zh#6. 检查 DHCP 服务器|IV-E-05 排查第 6 节]]。
- **第 10 步。**给 `vlan3032` 配一个临时的固定地址后：✅ **ping 通了。**这一个测试就证明了整个办法：
  - VLAN 3032 在 node01 和 server 1 之间来回都能走流量。
  - 穿过交换机的直接路线绕开了路由器和它的防火墙。
  - 只剩下 node01 怎样拿到地址的问题：DHCP 还是固定地址，比较见 [[netplan-vlan-interface_zh#10. 地址分配，DHCP 还是静态|IV-E-04 Netplan 第 10 节]]。

### 5.4 解决（第 11 至 13 步）

- **第 11 步。**我怀疑“需要保留”的说法，而且怀疑得对。我们准备了三个只靠 node01 就能做的测试（[[vlan-interface-dhcp-troubleshooting_zh#8. 从客户端探测 DHCP 服务器|IV-E-05 排查第 8 节]]）。它们还点出一个不容易注意到的地方：另一台机器保住了租约，**并不**能证明新机器会得到回答（[[dhcp-exchange-relay-and-scopes_zh#3. 续租不能证明新客户端能得到服务|IV-D-02 DHCP 第 3 节]]）。还没用上这些测试，重启就把问题解决了。如果以后再遇到，它们仍然是正确的下一步（[[vlan-interface-dhcp-troubleshooting_zh#9. 重启之前|IV-E-05 排查第 9 节]]）。
- **第 12 步。**我问过 VLAN 的 DHCP 设置要不要重启。原则上不需要：`netplan apply` 会在机器运行时建好 VLAN 并开始向 DHCP 要地址。但各种测试留下的残留*可能*碍事，而重启会按 YAML 把一切重新设置一遍。不重启也能干净地重来的办法，见[[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置|IV-E-05 排查第 9.3 节]]。
  **结果：**✅ **重启后，`vlan3032` 用 DHCP 拿到了一个 `10.107.32.x` 地址。**不需要保留，所以我的怀疑是对的。重启为什么管用，见[[#6. 为什么重启前 DHCP 一直没有应答|IV-E-06 第 6 节]]。
- **第 13 步。**最后的检查都通过了（[[netplan-vlan-interface_zh#9. 验证结果|IV-E-04 Netplan 第 9 节]]）：有一个来自 DHCP 租约的 `10.107.32.x` 地址，仍然恰好一行 `default via`，`ip route get SERVER1_IP`（`SERVER1_IP` 是 server 1 在网络 A 里的地址）显示 `dev vlan3032`，没有 `via`。还剩下要做的事，见[[#7. 遗留事项|IV-E-06 第 7 节]]。

## 6. 为什么重启前 DHCP 一直没有应答

### 6.1 确定的事实

| 事实 | 证据 |
|---|---|
| 重启前，`vlan3032` 已经存在，而且是开着的 | `networkctl status`：`degraded (configuring)` ✅ |
| node01 往 VLAN 3032 发 DHCP Discover 至少 64 秒 | `tcpdump -i vlan3032`：`Discover`，`secs 64` ✅ |
| 从来没有 Offer **到达** `vlan3032` | tcpdump（在机器自己的防火墙之前看到包）一个也没看到 ✅ |
| VLAN 3032 来回都通 | 收到来自 `10.107.32.82` 的 ARP ✅，用固定 IP 能 ping 通 ✅ |
| 重启后，用 DHCP 设置，DHCP 正常 | `vlan3032` 上有地址 ✅。可以用租约文件确认 |
| 不需要保留 | 没有保留，DHCP 也正常 ✅（前提是这期间没人加过保留） |

### 6.2 未解的问题与假设

重启前为什么没有 Offer 到，**没有证据**。一次把问题修好的重启，并不告诉你*为什么*。下面是可能的解释，以及支持和反对每一种的理由：

| 假设 | 支持 | 反对 |
|---|---|---|
| **node01 上的残留**：运行时建的 VLAN、networkd 的 DHCP 状态、手动跑的 `dhclient`、手动加的地址 | 重启会把这些全清掉。对一个*已经存在*的虚拟连接做的改动，在运行时并不总能完全重新生效 | 机器*确实*在发正确的 Discover，而线上没有 Offer 到。node01 上的残留拦不住 Offer 到达 |
| **断线时交换机端口的状态被重置**：重启会让网络链路断开再接上，这会重置交换机对这个端口的记忆（比如 DHCP snooping 记录、端口安全） | 能解释为什么只有重启才管用 | 没有交换机权限，看不到 |
| **服务器或中继上的东西随时间变了**（冲突检测、这个客户端 ID 的旧记录、管理员的改动……） | 失败的测试和重启之间隔了一段时间 | 没有服务器权限，看不到 |
| **缺少保留** | 存储网络里很典型 | ❌ 已被推翻：没有保留也正常 |

### 6.3 对对话结论的更正

> 讨论中，AI 助手曾说**临时的固定测试 IP** 是造成问题的残留。但固定 IP 是在看到 DHCP 失败**之后**才加的（第 10 步在第 8 步之后）。它解释不了最初的沉默，最多只会打扰后来的重试。老实的回答是：**“原因不明；最可能是重启时链路断开、或者时间推移清掉的某种东西，它在 node01 自己的网络设置之外”**。

下次要找到真正的原因，按[[vlan-interface-dhcp-troubleshooting_zh#9. 重启之前|IV-E-05 重启之前]]来做：先收集证据，再一层一层地重置，并向 DHCP 管理员要出故障那段时间关于 `7c:c2:55:42:72:98` 的日志。

## 7. 遗留事项

- **用对目的地址。**node01 必须找 server 1 的**网络 A 地址**。server 1 的任何其他 IP 都只能匹配默认路由，流量又会经过网关和防火墙（原因见 [[multi-homed-route-selection_zh#7. 使用对端在共享子网中的地址|IV-C-06 多宿主路由选择 §7]]）。相应地更新主机名、`/etc/hosts` 和程序设置（Slurm、Ceph 客户端……）。
- **地址是 DHCP 借给你的。**它通常不变，但没有保证。如果别的系统要靠它，就用名字来指 node01，或者以后申请一个保留。
- **把防火墙重新打开**，如果测试时在 server 1 或 node01 上关过的话。
- **清掉测试留下的东西**，比如第二个 netplan 文件里的固定 IP 块。
- **和网络 A 的负责人确认 node01 该不该在那里**：加入 VLAN 绕开了防火墙（[[connecting-two-subnets_zh#4. 经网关路由还是加入 VLAN|IV-E-03 安全考虑]]）。

## 8. 谁配置什么，我们如何得知

| # | 在哪里 | 必须有什么 | 状态 | 我们怎么知道的 |
|---|---|---|---|---|
| 1 | 交换机 | 设好了 VLAN 3032；node01 的端口运送它（带标签）；交换机之间的连线允许它通过 | ✅ | 收到带标签的 ARP + ping 通。直接检查：`show vlan brief`、`show interfaces trunk`（Cisco），`display vlan`、`display port vlan`（华为/H3C） |
| 2 | 路由器 / 网关 | 一个带网关 IP 的 VLAN 3032 连接；如果服务器在别处，还要一个 DHCP 中继 | ⚠️ 推断 | 另一台机器从中央服务器拿到租约。直接检查：`arping -I vlan3032 ROUTER_IP`（`ROUTER_IP` 是租约里的路由器地址），或者在路由器上看 `show ip interface brief` 和 `ip helper-address` |
| 3 | DHCP 服务器 | 一个 `10.107.32.x` 的作用域，有地址范围和/或保留 | ✅ 存在，并给 node01 发地址（重启后） | 另一台机器的租约；现在 node01 的租约 |
| 4 | 路由器防火墙/ACL | VLAN 之间的规则 | 不需要 | node01 ↔ server 1 一直待在 VLAN 3032 里 |
| 5 | 机器本身 | netplan 里的 `vlan3032` | ✅ | `networkctl status`、`ip route get` |
| 6 | DNS / IP 清单（好习惯） | 记下 node01 的网络 A 地址和名字 | ❓ 建议 | — |

对一个**全新**的 VLAN，网络管理员得*先*做好第 1–3 行，任何机器上的 `dhcp4: true` 才能得到回答（见[[dhcp-exchange-relay-and-scopes_zh#1. 谁决定 VLAN 的子网|IV-D-02 谁决定子网]]）。这里它们早就有了：我们只是把 node01 加进一个已经存在的网络。

## 9. 过程中纠正的误解

| 我们原来以为 | 实际是怎样 | 在哪里讲 |
|---|---|---|
| “同一台交换机上的两个子网能互通” | 跨 VLAN 不行。同一台交换机 ≠ 同一个本地网络 | [[connecting-two-subnets_zh#1. 为什么先检查二层\|IV-E-03 连接子网 §1]] |
| “VLAN 是包在 IP 外面的一层” | 标签在**以太网帧**上（802.1Q），IP 包在里面走。两者只靠习惯连在一起：一个 VLAN 一个子网 | [[vlan-tagging-and-switch-ports_zh#1. 标签位于以太网帧中\|IV-E-02 VLAN 标签 §1]] |
| “同一个 VLAN = 两边的标签一样” | 是同一个 VLAN 的**成员**。access 端口不带标签；交换机负责加上和去掉标签 | [[vlan-tagging-and-switch-ports_zh#4. 每个端口以自己的方式承载 VLAN\|IV-E-02 VLAN 标签 §4]] |
| “交换机自己认得 VLAN” | 哪个端口在哪个 VLAN，是管理员设的。交换机只会自己学习 MAC | [[vlan-tagging-and-switch-ports_zh#5. 端口成员关系由配置决定，而非自动发现\|IV-E-02 VLAN 标签 §5]] |
| “VLAN 连接需要 `nameservers`” | 可有可无。DNS 对整个系统起作用 | [[netplan-vlan-interface_zh#5. DNS 设置是可选的\|IV-E-04 Netplan §5]] |
| “我必须运行 `ip link set vlan3032 up`” | netplan 会把它打开。何况 `ip link` 的改动本来就是临时的 | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV-E-04 Netplan §8]] |
| “保存 YAML 就生效了” | 只有 `netplan apply` / `try`，或者重启，才会应用它 | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV-E-04 Netplan §8]] |
| “`10.107.32.82` 是我的新 IP” | 那是另一台机器的 ARP 请求，因为它是广播，所以被看到了 | [[vlan-interface-dhcp-troubleshooting_zh#3. 检查带标签的帧是否到达\|IV-E-05 排查 §3]] |
| “VLAN 或 DHCP 决定子网” | 管理员决定；路由器和 DHCP 作用域把它落实 | [[dhcp-exchange-relay-and-scopes_zh#1. 谁决定 VLAN 的子网\|IV-D-02 DHCP §1]] |
| “我的设置必须写明 DHCP 服务器和地址范围” | 电脑只是广播；它在哪个 VLAN 里问，就决定了服务器和作用域 | [[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池\|IV-D-02 DHCP §4]] |
| “需要保留”（AI 助手的猜测） | ❌ 已被推翻：重启后没有保留，DHCP 也正常 | [[#5.4 解决（第 11 至 13 步）\|IV-E-06 §5.4]] |
| “永远不需要重启”（AI 助手最初的说法） | 原则上没错，但残留可能需要干净地重来一次，而真正的原因仍然不明 | [[#6. 为什么重启前 DHCP 一直没有应答\|IV-E-06 §6]] |
| “固定测试 IP 造成了 DHCP 失败”（AI 助手后来的说法） | 不可能：它是在失败*之后*才加的 | [[#6.3 对对话结论的更正\|IV-E-06 §6.3]] |

## 10. 与 Ceph 和 Kubernetes 工作的关系

这和 12 月 7–8 日那篇笔记 `Ceph_Kubernetes_Network_Discussion_2026-12-07_08.md`（在这个文件夹外面）有关：

| 那篇笔记说 | 这里 |
|---|---|
| Kubernetes 机器*不一定*要和 Ceph public 网络共用一个 VLAN 或子网；*只要防火墙允许*，经路由器访问也行 | 经路由器的路被防火墙/ACL 挡住了，所以加入 VLAN 是实际可行的办法（[[connecting-two-subnets_zh#4. 经网关路由还是加入 VLAN\|IV-E-03 比较]]） |
| Ceph public 网络不一定要当默认路由 | `use-routes: false` 保留网络 C 的默认路由，只靠直连路由到达网络 A（[[multi-homed-route-selection_zh#5. 只保留一条默认路由\|IV-C-06 一条默认路由]]） |
| 用 `ip route get` 看机器会往哪边发 | `ip route get SERVER1_IP` → `dev vlan3032`，没有 `via` |

**如果 `10.107.32.x` 就是 Ceph public 网络，下一步：**

1. 确认 Ceph 告诉客户端去用的地址都在里面：`ceph mon dump`、`ceph fs dump`、`ceph osd dump`。
2. 在 node01 上：`ip route get MON_IP`（`MON_IP` 是 `ceph mon dump` 里的一个 monitor 地址）必须显示 `dev vlan3032`，没有 `via`。
3. 经过这个 VLAN，跑那篇笔记 §6 里有针对性的 TCP 测试：`nc -vz -w 3 MON_IP 3300`，然后是 Ceph 发出的 MDS 和 OSD 地址。照那篇笔记说的，先和安全团队打好招呼，免得被当成攻击（端口扫描）。
4. **另外四台机器：**每台的交换机端口上都要有 VLAN 3032（先用 `tcpdump -e … vlan 3032` 查），再加上同样的 netplan 块。
5. **Pod：**Ceph CSI 是替机器挂载存储的，所以发出请求的是机器的 `vlan3032` 地址。跑在 Pod *里面*的程序，要看 Kubernetes 网络插件的路由和 NAT（那篇笔记的 §3.4）。

## 11. 关键经验

| # | 经验 | 在哪里讲 |
|---|---|---|
| 1 | **同一台交换机 ≠ 同一个本地网络。**选办法之前先用 `arping` 或 `tcpdump -e` 查一查 | [[connecting-two-subnets_zh#2. 测试两个子网是否共享二层\|IV-E-03 连接子网 §2]] |
| 2 | **直接对话需要同一个 VLAN *并且* 同一个子网。**不然中间就隔着一台路由器和它的防火墙 | [[vlan-tagging-and-switch-ports_zh#3. 直接通信需要同一 VLAN 且同一子网\|IV-E-02 VLAN 标签 §3]] |
| 3 | **VLAN 标签在以太网帧里**，不在 IP 里。交换机读标签和 MAC；电脑和路由器读 IP 地址 | [[vlan-tagging-and-switch-ports_zh#1. 标签位于以太网帧中\|IV-E-02 VLAN 标签 §1]] |
| 4 | **VLAN 连接是一块虚拟网卡：**父接口（`link`）+ `id`，MAC 和父接口一样，包的大小（MTU）不超过父接口 | [[netplan-vlan-interface_zh#7. VLAN 接口的特性\|IV-E-04 Netplan §7]] |
| 5 | **多加一个网络时，要地址，不要网关**（`use-routes: false`）。保持恰好一条默认路由 | [[multi-homed-route-selection_zh#5. 只保留一条默认路由\|IV-C-06 路由选择 §5]] |
| 6 | **Linux 按最具体的路由挑连接。**`ip route get` 会显示它的选择。用对方*在共享子网里*的地址 | [[multi-homed-route-selection_zh#2. 最长前缀匹配\|IV-C-06 路由选择 §2]] |
| 7 | **光保存 YAML 什么也不会发生。**马上跑 `generate` → `try` → 检查 | [[netplan-vlan-interface_zh#8. 无需重启即可应用\|IV-E-04 Netplan §8]] |
| 8 | **DHCP 客户端从不指定服务器或地址范围。**它的广播进了哪个 VLAN，就决定了这两样 | [[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池\|IV-D-02 DHCP §4]] |
| 9 | **从下往上查：**链路 → 带标签的帧有没有到 → DHCP 对话 → 固定 IP 测试 → 程序 | [[vlan-interface-dhcp-troubleshooting_zh#1. 排查流程\|IV-E-05 排查 §1]] |
| 10 | **一个固定测试 IP 一步就能分清“路断了”还是“DHCP 坏了”** | [[vlan-interface-dhcp-troubleshooting_zh#7. 静态 IP 隔离测试\|IV-E-05 排查 §7]] |
| 11 | **tcpdump 比机器的防火墙更早看到进来的包。**“tcpdump 里没有”就是“根本没到” | [[vlan-interface-dhcp-troubleshooting_zh#4.3 tcpdump 在主机防火墙之前看到数据包\|IV-E-05 排查 §4.3]] |
| 12 | **把证明了的和猜的分开。**标清哪个是哪个。一次修复（比如重启）解释不了原因 | [[#6. 为什么重启前 DHCP 一直没有应答\|IV-E-06 §6]] |
| 13 | **重启之前，先保存证据，再一层一层温和地重置。**不然证据会和问题一起消失 | [[vlan-interface-dhcp-troubleshooting_zh#9. 重启之前\|IV-E-05 排查 §9]] |
| 14 | **把固定 IP 记下来，并放在 DHCP 范围之外**，还要留意 DHCP snooping / IP Source Guard | [[netplan-vlan-interface_zh#10.2 静态配置块\|IV-E-04 Netplan §10.2]] |

## 12. 各主题在哪篇笔记中讲解

这个案例用到六篇主题笔记和一张速查表。下图显示哪篇通向哪篇；从和你的问题对应的那篇开始。适用于任何网络的一般背景（VLAN 和它们之间的路由、路由表、电脑的设置和 DHCP、排障）见[[network-overview_zh|IV-A-01 网络笔记]]。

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
| [[connecting-two-subnets_zh\|IV-E-03 连接两个子网]] | 测试两台机器是否在同一个本地网络、所有办法、走路由还是加入 VLAN |
| [[netplan-vlan-interface_zh\|IV-E-04 Netplan VLAN 接口]] | 逐个键讲 `vlans:` 块、不重启就应用、检查、DHCP 还是固定地址 |
| [[vlan-interface-dhcp-troubleshooting_zh\|IV-E-05 排查拿不到 DHCP 地址的 VLAN 接口]] | 从下往上的办法：带标签的帧、读懂 Discover、查服务器、固定 IP 测试、重启前先留证据 |
| [[vlan-tagging-and-switch-ports_zh\|IV-E-02 VLAN 标签与交换机端口]] | 802.1Q 标签、交换机怎样把各个 VLAN 分开、access 和 trunk 端口、交换机怎样学到 MAC |
| [[multi-homed-route-selection_zh\|IV-C-06 多宿主主机的路由选择]] | 直连路由、最长前缀匹配、`ip route get`、一条默认路由、`rp_filter` |
| [[dhcp-exchange-relay-and-scopes_zh\|IV-D-02 DHCP：交互过程、中继与作用域选择]] | DORA 对话、续租、中继和 `giaddr`、作用域和保留、租约文件 |
| [[vlan-networking-cheat-sheet_zh\|IV-E-07 VLAN 与 DHCP 速查表]] | 所有命令和术语都在一页上，每一项都链接到它的讲解 |
