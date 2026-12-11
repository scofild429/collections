---
title: "Netplan VLAN 接口：配置、应用与验证"
unlisted: true
---

# Netplan VLAN 接口：配置、应用与验证

English version: [[Netplan_VLAN_Interface_EN]]

在 Ubuntu 上，**netplan** 用 YAML 描述网络，底层由 **systemd-networkd** 实际完成配置。本篇说明怎样安全地添加一个带标签的 VLAN 接口（父接口 `enp1s0f0np0` 上的 `vlan3032`）：查找并备份文件、编写 `vlans:` 配置块、不重启即应用、验证结果，以及在 DHCP 与静态地址之间做选择。802.1Q 标签是什么见 [[VLAN_Tagging_and_Switch_Ports_ZH|VLAN 标签与交换机端口]]；接口拿不到地址时怎么办见[[VLAN_Interface_DHCP_Troubleshooting_ZH|排查 VLAN 接口]]。

## 1. 查找并备份配置

```bash
ls -l /etc/netplan/                 # e.g. 00-installer-config.yaml, 01-netcfg.yaml, 50-cloud-init.yaml
sudo cat /etc/netplan/*.yaml        # reading needs root
sudo netplan get                    # the merged configuration netplan actually uses
```

（`cat` 需要 root 权限；`netplan get` 显示 netplan 实际使用的合并后配置。）

需要知道的几点：

| 主题 | 规则 |
|---|---|
| 多个文件 | **按字母顺序合并。** 同一设置出现两次时，后面的文件生效：`90-…` 覆盖 `50-…` |
| `50-cloud-init.yaml` | 如果文件注明由 cloud-init 生成，你的修改可能在启动时被覆盖。把新增内容放进单独的文件，例如 `/etc/netplan/90-vlan.yaml`，或者关闭 cloud-init 的网络管理（创建 `/etc/cloud/cloud.cfg.d/99-disable-network-config.cfg`，内容为 `network: {config: disabled}`） |
| 权限 | 文件对其他用户可读时 netplan 会警告。用 `sudo chmod 600 /etc/netplan/*.yaml` 修正 |
| 备份 | **放在 `/etc/netplan/` 之外。** netplan 会应用该目录中的每个 `*.yaml` 文件，留在那里的副本也会被应用 |

```bash
sudo cp /etc/netplan/<file>.yaml /root/<file>.yaml.bak
```

## 2. 没有 netplan 的系统

**没有 `/etc/netplan/`？** 那么这台机器用的是别的工具：

| 系统 | 配置所在位置 | 查看方式 |
|---|---|---|
| RHEL / Rocky / Alma / Fedora | NetworkManager：`/etc/NetworkManager/system-connections/`（旧版：`/etc/sysconfig/network-scripts/ifcfg-*`） | `nmcli connection show` |
| 不用 netplan 的 Debian | `/etc/network/interfaces`、`/etc/network/interfaces.d/` | `cat /etc/network/interfaces` |
| 纯 systemd-networkd | `/etc/systemd/network/*.network`、`*.netdev` | `networkctl status` |

查看机器的操作系统和网络管理工具：`cat /etc/os-release`、`nmcli connection show`、`networkctl`。

## 3. vlans 配置块

VLAN 3032 案例中加到某个 netplan 文件里的配置块：

```yaml
  vlans:
    vlan3032:
      id: 3032
      link: enp1s0f0np0

      dhcp4: true
      dhcp-identifier: mac

      dhcp4-overrides:
        use-routes: false
        use-dns: false

      optional: true
```

**每一行的作用：**

| 键 | 含义 | 为什么需要 |
|---|---|---|
| `vlan3032:` | 新接口的名称 | 名称任意；`vlan<ID>` 便于阅读 |
| `id: 3032` | 写入标签的 802.1Q VLAN ID | 必须与交换机上网络 A 的 VLAN 一致 |
| `link: enp1s0f0np0` | 承载带标签帧的父接口 | VLAN 接口是虚拟的，需要一个真实的父接口 |
| `dhcp4: true` | 通过 DHCP 获取 IPv4 地址 | 客户端不需要其他任何信息（见 [[DHCP_Exchange_Relay_and_Scopes_ZH#4. 客户端如何找到正确的服务器和地址池\|DHCP 第 4 节]]） |
| `dhcp-identifier: mac` | 以 MAC 作为 DHCP 客户端 ID 发送（systemd-networkd 默认用 DUID） | 按 MAC 保留或记录的服务器（例如 Windows DHCP）能认出该客户端 |
| `use-routes: false` | 忽略 DHCP 在此网络上提供的网关和路由 | **防止出现第二条默认路由。** 子网路由仍会创建（见[[Multi_Homed_Route_Selection_ZH#1. 直连路由自动出现\|路由选择第 1 节]]） |
| `use-dns: false` | 忽略 DHCP 在此网络上提供的 DNS 服务器 | 保持系统 DNS 不变 |
| `optional: true` | 启动时不等待此接口（`systemd-networkd-wait-online`） | 缺少该 VLAN 不会拖慢或阻塞启动 |

## 4. 配置块放在哪里

**位置很重要。** `vlans:` 与 `ethernets:` 同级，在 `network:` 下缩进两个空格。父接口必须在 `ethernets:` 下定义，即使它本身没有 IP：

```yaml
network:
  version: 2
  ethernets:
    enp1s0f0np0:
      # existing main-interface settings stay as they are
      # (e.g. dhcp4: true, critical: true)
  vlans:
    vlan3032:
      id: 3032
      link: enp1s0f0np0
      # ...
```

（注释含义：主接口原有设置保持不变，例如 `dhcp4: true`、`critical: true`。）

## 5. DNS 设置是可选的

被复制配置的那个节点还有一个 `nameservers:` 配置块。以下是根据对话重建的，不是逐字拷贝：

```yaml
      nameservers:
        addresses: [10.107.32.4, 10.107.32.5]
        search: [ceph.example.com]
```

那个节点用 `use-dns: false` 忽略 DHCP 提供的 DNS，再显式设置这些服务器。**`nameservers` 是可选的**，对物理接口和 VLAN 接口都是如此。DNS 是系统级的，所以 node01 仍通过主接口的 DNS 解析名称。只有在需要网络 A 的 DNS 服务器或搜索域时才添加它。

## 6. ethernets 与 vlans 对比

**语法相同，多两个键。**

| 设置 | `ethernets:` | `vlans:` |
|---|---|---|
| `dhcp4`、`dhcp-identifier`、`dhcp4-overrides` | ✅ | ✅ |
| `addresses`、`routes`、`routing-policy` | ✅ | ✅ |
| `nameservers`、`mtu`、`optional`、`critical` | ✅ | ✅ |
| `id`（VLAN 编号） | — | ✅ 必填 |
| `link`（父接口） | — | ✅ 必填 |
| `match`、`set-name`、`wakeonlan`（硬件相关） | ✅ | — |

## 7. VLAN 接口的特性

| 特性 | 结果 |
|---|---|
| **依附于父接口** | 父接口断开（网线、端口被禁用）时，VLAN 接口也随之断开 |
| **一个父接口，多个 VLAN** | `vlan3032`、`vlan3040`……都可以用 `link: enp1s0f0np0`。父接口也可以是 bond |
| 默认**与父接口 MAC 相同** | 这对 DHCP 很重要：服务器看到的是父接口的 MAC（见[[VLAN_Interface_DHCP_Troubleshooting_ZH#4.2 解读 Discover 报文\|排查第 4.2 节]]） |
| **MTU ≤ 父接口的 MTU** | VLAN 上设 `mtu: 9000`，父接口至少要 9000 |

## 8. 无需重启即可应用

**保存 YAML 不会改变任何东西。** netplan 是一个翻译器，只有在你运行它或开机时才读取 YAML：

```mermaid
flowchart LR
    Y["/etc/netplan/*.yaml<br/>你编辑的文件"] -- "netplan generate" --> G["/run/systemd/network/*<br/>生成的文件"]
    G -- "netplan apply / try，或开机时" --> D["systemd-networkd<br/>配置接口"]
```

工作流程：

```bash
sudo netplan generate                 # syntax check: no output = OK
sudo netplan try                      # apply; press Enter within 120 s to keep it,
                                      # otherwise it rolls back (safe over SSH)
```

（`generate` 做语法检查，无输出即正常；`try` 应用配置，120 秒内按回车保留，否则自动回滚，通过 SSH 操作也安全。）`sudo netplan apply` 直接应用，没有回滚计时。

- **不需要 `ip link set vlan3032 up`。** netplan 会创建接口、启用它并启动 DHCP。`ip link …` 命令只是临时的内核改动，重启后丢失。
- **原则上不需要重启。** `netplan apply`（或 `try`）在运行时就能完成一切。接口重新配置时 SSH 可能短暂卡顿。主接口上的 `critical: true` 有助于保住它的地址。残留状态可能是例外：见[[VLAN3032_Case_Report_ZH#5.4 解决（第 11 至 13 步）|案例第 12 步]]和[[VLAN_Interface_DHCP_Troubleshooting_ZH#9.3 逐层温和重置|干净重启]]。
- **编辑后立刻运行 `generate` 和 `try`。** 错误会一直潜伏到下一次应用。如果那次应用是几周后的一次重启，服务器可能启动后没有网络。

## 9. 验证结果

```bash
ip -d link show vlan3032                        # exists, UP, "vlan protocol 802.1Q id 3032"
ip -br addr show vlan3032                       # got an IP? (here: a 10.107.32.x address)
networkctl status vlan3032                      # detailed state incl. DHCP: "routable (configured)",
                                                # address shown as DHCPv4
sudo cat /run/systemd/netif/leases/*            # a lease for vlan3032 = it really came from DHCP
ip route                                        # still exactly ONE "default via" line (main interface)
ip route get <server 1's network-A IP>          # must say "dev vlan3032" and NO "via"
ping -c 3 <server 1's network-A IP>
```

| 命令 | 期望结果 |
|---|---|
| `ip -d link show vlan3032` | 接口存在、UP，显示 `vlan protocol 802.1Q id 3032` |
| `ip -br addr show vlan3032` | 有 IP（这里是一个 `10.107.32.x` 地址） |
| `networkctl status vlan3032` | 详细状态（含 DHCP）：`routable (configured)`，地址标为 DHCPv4 |
| `sudo cat /run/systemd/netif/leases/*` | 有 `vlan3032` 的租约 = 地址确实来自 DHCP |
| `ip route` | 仍然恰好只有一行 `default via`（主接口） |
| `ip route get <server 1 的网络 A IP>` | 必须显示 `dev vlan3032`，且**没有** `via` |

怎样解读 `ip route get` 见[[Multi_Homed_Route_Selection_ZH#3. 用 ip route get 询问内核|路由选择第 3 节]]。如果状态是 `degraded (configuring)`，请继续看[[VLAN_Interface_DHCP_Troubleshooting_ZH#2. 读取接口状态|排查第 2 节]]。

## 10. 地址分配，DHCP 还是静态

### 10.1 “固定 IP”的两种含义

“固定 IP”可能指两种不同的东西：

| | A. DHCP（动态，或带保留） | B. netplan 中的静态 IP |
|---|---|---|
| 工作方式 | 由 DHCP 分配地址；保留（reservation）把 MAC 绑定到始终相同的 IP（见 [[DHCP_Exchange_Relay_and_Scopes_ZH#6. 保留地址\|DHCP 第 6 节]]） | 地址写在 netplan 里，完全不用 DHCP |
| 谁来配置 | DHCP 管理员，在中央服务器上 | 你自己，在 node01 上 |
| 不碰 DHCP 服务器也能用 | 仅当服务器为未知客户端服务时（事实证明它会） | ✅ 总是可以 |
| 所有 IP 集中管理 | ✅ | ❌ 必须自己登记（IPAM、IP 清单、DNS） |
| IP 冲突风险 | 低：DHCP 知道这个地址 | 较高，若未登记或落在 DHCP 地址池内 |
| 以后更换 IP | 在 DHCP 服务器上改 | 在主机上编辑 netplan |
| VLAN 3032 案例的最终状态 | ✅ **正在使用**（重启后的动态租约） | ✅ 测试期间可用 |

### 10.2 静态配置块

**方式 B，静态配置块**（没有 `dhcp4`，并且刻意不设网关）：

```yaml
  vlans:
    vlan3032:
      id: 3032
      link: enp1s0f0np0
      addresses:
        - 10.107.32.<your IP>/<prefix>     # e.g. /24, same as network A
      optional: true
```

（`<prefix>` 与网络 A 相同，例如 `/24`。）Linux 会自动创建到 `10.107.32.0/<prefix>` 的直连路由，其他流量继续走主接口。选择一个**位于 DHCP 地址池之外**的 IP，向网络 A 的管理者申请，并做好登记。

### 10.3 DHCP Snooping 与 IP Source Guard

> **当心 DHCP Snooping + IP Source Guard / Dynamic ARP Inspection。** 有些可网管交换机只放行由 DHCP 分配的 IP，静态 IP 会被悄悄拦截。如果 VLAN 正常而一个正确的静态 IP 却不通，就要怀疑这一点。在我们的网络中静态测试成功了，说明那里没有启用它，或者至少这个端口没有启用。
