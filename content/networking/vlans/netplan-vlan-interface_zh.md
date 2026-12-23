---
title: "IV-E-04 Netplan VLAN 接口"
unlisted: true
permalink: vlan/netplan_vlan_interface_zh
---

[[netplan-vlan-interface_en|IV-E-04 English]] · [[networking/vlans/index|IV-E VLAN]]

在 Ubuntu 上，你在 **netplan** 文件里描述网络设置，文件用 YAML（一种简单的、靠缩进的文本格式）写成，底下真正负责执行的是 **systemd-networkd**。

这一篇讲怎样安全地加一个 VLAN 接口（`vlan3032`，架在真正的网卡 `enp1s0f0np0` 上）：找到并备份文件、写 `vlans:` 配置块、不重启就生效、检查是否成功，以及在 DHCP 和固定地址之间做选择。802.1Q 标签是什么，见 [[vlan-tagging-and-switch-ports_zh|IV-E-02 VLAN 标签与交换机端口]]；接口拿不到地址时怎么办，见[[vlan-interface-dhcp-troubleshooting_zh|IV-E-05 排查 VLAN 接口]]。

## 1. 查找并备份配置

```bash
ls -l /etc/netplan/                 # 例如 00-installer-config.yaml、01-netcfg.yaml、50-cloud-init.yaml
sudo cat /etc/netplan/*.yaml        # 读取需要 root 权限
sudo netplan get                    # netplan 实际使用的合并后配置
```

要知道的几件事：

| 主题 | 规则 |
|---|---|
| 好几个文件 | **按字母顺序合在一起。**同一个设置出现两次时，后面的文件优先：`90-…` 覆盖 `50-…` |
| `50-cloud-init.yaml` | 如果文件里写着它是 cloud-init（云和服务器镜像上的一个初始化工具）生成的，你的修改可能在开机时被覆盖。把你要加的内容放进单独的文件，比如 `/etc/netplan/90-vlan.yaml`，或者关掉 cloud-init 对网络的管理（`/etc/cloud/cloud.cfg.d/99-disable-network-config.cfg`，内容是 `network: {config: disabled}`） |
| 权限 | 如果别的用户能读这些文件，netplan 会警告。用 `sudo chmod 600 /etc/netplan/*.yaml` 改好 |
| 备份 | **放在 `/etc/netplan/` 外面。**netplan 会应用那个文件夹里的每个 `*.yaml` 文件，所以留在那里的副本也会被应用 |

```bash
sudo cp /etc/netplan/FILE.yaml /root/FILE.yaml.bak
```

## 2. 没有 netplan 的系统

**没有 `/etc/netplan/` 文件夹？**那这台机器用的是别的东西：

| 系统 | 设置放在哪里 | 怎么看 |
|---|---|---|
| RHEL / Rocky / Alma / Fedora | NetworkManager：`/etc/NetworkManager/system-connections/`（较老的系统：`/etc/sysconfig/network-scripts/ifcfg-*`） | `nmcli connection show` |
| 不用 netplan 的 Debian | `/etc/network/interfaces`、`/etc/network/interfaces.d/` | `cat /etc/network/interfaces` |
| 只用 systemd-networkd | `/etc/systemd/network/*.network`、`*.netdev` | `networkctl status` |

要看一台机器用的是哪个 Linux 版本和哪个网络工具：`cat /etc/os-release`、`nmcli connection show`、`networkctl`。

## 3. vlans 配置块

VLAN 3032 案例里加到某个 netplan 文件中的配置块：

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

**每一行做什么：**

| 键 | 意思 | 为什么要有它 |
|---|---|---|
| `vlan3032:` | 新接口的名字 | 叫什么都行；`vlan<ID>` 读起来方便 |
| `id: 3032` | 放进 802.1Q 标签里的 VLAN 编号 | 必须和交换机上网络 A 的 VLAN 一致 |
| `link: enp1s0f0np0` | 承载带标签帧的那块真正的网卡（**父接口**） | VLAN 接口是虚拟的，底下需要一个真的 |
| `dhcp4: true` | 通过 DHCP 拿一个 IPv4 地址 | 电脑不需要别的任何东西（见 [[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池\|IV-D-02 DHCP 第 4 节]]） |
| `dhcp-identifier: mac` | 把 MAC 地址当作 DHCP 客户端 ID 发出去（systemd-networkd 平常发的是另一种 ID，叫 DUID） | 按 MAC 保留或记录地址的服务器（比如 Windows DHCP）就能认出这台电脑 |
| `use-routes: false` | 不理会 DHCP 在这个网络上给的网关和路由 | **防止冒出第二条默认路由。**子网路由照样会建（见[[multi-homed-route-selection_zh#1. 直连路由自动出现\|IV-C-06 路由选择第 1 节]]） |
| `use-dns: false` | 不理会 DHCP 在这里给的 DNS 服务器 | 系统的 DNS 保持原样 |
| `optional: true` | 开机时不等这个接口（`systemd-networkd-wait-online`） | 少了这个 VLAN 也不会拖慢或卡住开机 |

## 4. 配置块放在哪里

**放在哪里很重要。**在 YAML 里，缩进决定含义。`vlans:` 和 `ethernets:` 在同一层，在 `network:` 下面缩进两个空格。父接口必须列在 `ethernets:` 下面，即使它自己没有 IP 地址：

```yaml
network:
  version: 2
  ethernets:
    enp1s0f0np0:
      # 主接口原有的设置保持不变
      # （例如 dhcp4: true, critical: true）
  vlans:
    vlan3032:
      id: 3032
      link: enp1s0f0np0
      # ...
```

（注释含义：主接口原有设置保持不变，例如 `dhcp4: true`、`critical: true`。）

## 5. DNS 设置是可选的

这些设置参照的那台机器还有一个 `nameservers:` 配置块。下面这段是根据排障过程还原的，不是原样复制：

```yaml
      nameservers:
        addresses: [10.107.32.4, 10.107.32.5]
        search: [ceph.example.com]
```

那台机器用 `use-dns: false` 不理会 DHCP 给的 DNS，然后自己指定这些服务器。**`nameservers` 是可选的**，对真实接口和 VLAN 接口都一样。DNS 是整个系统共用的，所以 node01 仍然通过主接口的 DNS 查名字。只有需要网络 A 的 DNS 服务器或搜索域时才加它。

## 6. ethernets 与 vlans 对比

**两者的设置基本一样，`vlans:` 多两个键。**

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
| **绑在父接口上** | 父接口断了（网线被拔、交换机端口被关），VLAN 接口也跟着断 |
| **一个父接口，好几个 VLAN** | `vlan3032`、`vlan3040`……都可以用 `link: enp1s0f0np0`。父接口也可以是一个 bond（几块网卡当一块用） |
| 默认 **和父接口 MAC 相同** | 这对 DHCP 很重要：服务器看到的是父接口的 MAC（见[[vlan-interface-dhcp-troubleshooting_zh#4.2 解读 Discover 报文\|IV-E-05 排查第 4.2 节]]） |
| **包的大小（MTU）不能比父接口大** | VLAN 上设 `mtu: 9000`，父接口至少要 9000 |

## 8. 无需重启即可应用

**光保存 YAML 文件什么也不会改变。**netplan 是个翻译器：只有你运行它，或者开机时，它才会读 YAML：

```mermaid
flowchart LR
    Y["/etc/netplan/*.yaml<br/>你编辑的文件"] -- "netplan generate" --> G["/run/systemd/network/*<br/>生成的文件"]
    G -- "netplan apply / try，或开机时" --> D["systemd-networkd<br/>配置接口"]
```

步骤：

```bash
sudo netplan generate                 # 语法检查：没有输出即正常
sudo netplan try                      # 应用配置；120 秒内按回车保留，
                                      # 否则自动回滚（通过 SSH 操作也安全）
```

`sudo netplan apply` 会马上生效，但没有 `try` 的安全计时器：如果你连不上了，它不会自动撤销改动。

- **不需要 `ip link set vlan3032 up`。**netplan 会建好接口、打开它并启动 DHCP。`ip link …` 命令只是临时改动，重启后就失效。
- **原则上不需要重启。**`netplan apply`（或 `try`）在机器运行时就能把一切做完。接口重新设置时，SSH 会话可能卡一下。主接口上的 `critical: true` 有助于它保住地址。之前几次尝试留下的残余状态可能是例外：见[[vlan3032-case-report_zh#5.4 解决（第 11 至 13 步）|IV-E-06 案例第 12 步]]和[[vlan-interface-dhcp-troubleshooting_zh#9.3 逐层温和重置|IV-E-05 干净重启]]。
- **改完马上运行 `generate` 和 `try`。**否则错误会一直藏着，直到下一次应用。如果那是几周后的一次重启，服务器可能起来后就没有网络。

## 9. 验证结果

```bash
ip -d link show vlan3032                        # 接口存在、UP，显示 "vlan protocol 802.1Q id 3032"
ip -br addr show vlan3032                       # 拿到 IP 了吗？（这里是一个 10.107.32.x 地址）
networkctl status vlan3032                      # 详细状态（含 DHCP）："routable (configured)"，
                                                # 地址标为 DHCPv4
sudo cat /run/systemd/netif/leases/*            # 有 vlan3032 的租约 = 地址确实来自 DHCP
ip route                                        # 仍然恰好只有一行 "default via"（主接口）
ip route get SERVER1_IP                         # SERVER1_IP = server 1 在网络 A 中的地址；
                                                # 必须显示 "dev vlan3032"，且没有 "via"
ping -c 3 SERVER1_IP
```

`ip route get` 怎么读，见[[multi-homed-route-selection_zh#3. 用 ip route get 询问内核|IV-C-06 路由选择第 3 节]]。如果状态显示的是 `degraded (configuring)`，接着看[[vlan-interface-dhcp-troubleshooting_zh#2. 读取接口状态|IV-E-05 排查第 2 节]]。

## 10. 地址分配，DHCP 还是静态

### 10.1 “固定 IP”的两种含义

“固定 IP”可能指两种不同的东西：

| | A. DHCP（动态，或带保留） | B. netplan 中的静态 IP |
|---|---|---|
| 怎么运作 | DHCP 发地址；保留（reservation）把一个 MAC 绑定到永远相同的 IP（见 [[dhcp-exchange-relay-and-scopes_zh#6. 保留地址\|IV-D-02 DHCP 第 6 节]]） | 地址写在 netplan 里，完全不用 DHCP |
| 谁来设置 | DHCP 管理员，在中央服务器上 | 你自己，在 node01 上 |
| 不碰 DHCP 服务器也能用 | 只有服务器愿意回答它不认识的电脑时才行（这台服务器是愿意的） | ✅ 总是可以 |
| 所有 IP 在一个地方管 | ✅ | ❌ 你得自己记下来（IP 管理工具、IP 清单、DNS） |
| 两台机器拿到同一个 IP 的风险 | 低：DHCP 知道这个地址被占了 | 较高，如果没记下来，或者落在 DHCP 范围里 |
| 以后换 IP | 在 DHCP 服务器上改 | 在机器上改 netplan |
| VLAN 3032 案例的最终状态 | ✅ **正在使用**（重启后的动态租约） | ✅ 测试期间可用 |

### 10.2 静态配置块

**方式 B，静态配置块**（没有 `dhcp4`，也故意不设网关）：

```yaml
  vlans:
    vlan3032:
      id: 3032
      link: enp1s0f0np0
      addresses:
        - 10.107.32.<your IP>/<prefix>     # e.g. /24, same as network A
      optional: true
```

（`<prefix>` 与网络 A 相同，例如 `/24`。）Linux 会自己建好通往 `10.107.32.0/<prefix>` 的直连路由。其他一切照旧走主接口。挑一个 **在 DHCP 范围之外** 的 IP，向管理网络 A 的人申请，并记下来。

### 10.3 DHCP Snooping 与 IP Source Guard

> **当心 DHCP Snooping + IP Source Guard / Dynamic ARP Inspection。**这些是交换机的安全功能。开了它们之后，有些可网管交换机只放行 DHCP 发出去的 IP 地址，固定 IP 就会被悄悄挡住。如果 VLAN 没问题，一个正确的固定 IP 却不通，就怀疑这一点。在这个网络里，固定地址测试成功了，所以那里没开这个功能，或者至少这个端口没开。
