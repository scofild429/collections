---
title: "IV-E-05 VLAN 接口无 DHCP 租约"
unlisted: true
permalink: vlan/vlan_interface_dhcp_troubleshooting_zh
---

[[vlan-interface-dhcp-troubleshooting_en|IV-E-05 English]] · [[networking/vlans/index|IV-E VLAN]]

你加了一个新的 VLAN 接口，它就是拿不到地址。问题可能出在好几层：交换机可能没把这个 VLAN 送过来，DHCP 可能不回答，也可能地址到了却不能用。

这一篇是一套自下而上找出原因的方法：读状态，检查带标签的帧有没有到，观察并解读 DHCP 对话，找到并检查服务器，用固定地址测试这条路，并在任何重启之前先收集证据。

例子来自 [[vlan3032-case-report_zh|IV-E-06 VLAN 3032 案例]]；协议本身见 [[dhcp-exchange-relay-and-scopes_zh|IV-D-02 DHCP：交互过程、中继与作用域选择]]；所有命令汇总在一页[[vlan-networking-cheat-sheet_zh|IV-E-07 速查表]]里。适用于任何 Linux 机器的逐层检查命令，以及排查其他故障的顺序，见 [[linux-network-troubleshooting_zh|IV-J-01 Linux 网络查看与排障]]。

## 1. 排查流程

**从下往上查：**链路 → 带标签的帧有没有到 → DHCP 对话 → 固定 IP 测试 → 程序。

```mermaid
flowchart TD
    A["networkctl status vlanX"] --> B{"状态？"}
    B -- "routable (configured)" --> OK["验证：ip route get + ping"]
    B -- "degraded (configuring)" --> C["tcpdump -i 父接口 -e -n vlan X"]
    C --> D{"有来自其他 MAC 的<br/>带标签帧进入吗？"}
    D -- "没有" --> SW["交换机端口或 trunk<br/>没有承载 VLAN X"]
    D -- "有" --> E["tcpdump -i vlanX -n -v port 67 or port 68"]
    E --> F{"有 Offer / ACK<br/>返回吗？"}
    F -- "有，但没有 IP" --> J["journalctl -u systemd-networkd"]
    F -- "没有" --> G["静态测试：arping -D、ip addr add、ping"]
    G --> H{"ping 通吗？"}
    H -- "不通" --> X["VLAN 或子网不对，<br/>或 DHCP Snooping / IP Source Guard"]
    H -- "通" --> I["二层路径正常，问题在 DHCP。<br/>先收集证据（9.1），再温和重置：<br/>reconfigure、重建、链路抖动、重启"]
```

| 步骤 | 章节 |
|---|---|
| 读状态 | [[#2. 读取接口状态\|IV-E-05 2]] |
| 真实网卡（父接口）上的带标签帧 | [[#3. 检查带标签的帧是否到达\|IV-E-05 3]] |
| DHCP 对话 | [[#4. 观察 DHCP 交互\|IV-E-05 4]] |
| 固定 IP 测试 | [[#7. 静态 IP 隔离测试\|IV-E-05 7]] |
| 证据与温和重置 | [[#9. 重启之前\|IV-E-05 9]] |
| 检查一个正常工作的接口 | [[netplan-vlan-interface_zh#9. 验证结果\|IV-E-04 Netplan 第 9 节]] |

## 2. 读取接口状态

```text
$ networkctl status vlan3032
   State: degraded (configuring)
```

| 部分 | 含义 |
|---|---|
| `degraded` | 运行状态：链路是通的，但只有一个只在本地这根线上能用的地址（IPv6 `fe80::…`）。没有可用的 IPv4 |
| `configuring` | 设置状态：systemd-networkd 还没做完。这里它在等 DHCP 回答 |

好消息：netplan 接受了设置，接口已经存在。坏消息：DHCP 没回答。接下来一层层往上查：**VLAN 帧到底有没有到 → DHCP 回不回答 → 用固定 IP 这条路通不通**。

日志能显示电脑尝试 DHCP 的过程：

```bash
journalctl -u systemd-networkd -b --no-pager | grep -i vlan3032 | tail -20
```

## 3. 检查带标签的帧是否到达

这是最重要的测试。**在父接口上** 抓包，显示帧头（`-e`），只看带 3032 标签的帧：

```bash
sudo tcpdump -i enp1s0f0np0 -e -n -c 20 vlan 3032
```

| 结果 | 意思 |
|---|---|
| 有带标签的帧从 **其他** MAC 地址进来 | ✅ 交换机把这个 VLAN 送到了这个端口。下一步看 DHCP |
| 只有自己发出去的帧，或者什么都没有 | ❌ 交换机端口，或者路上的某条 trunk，没有承载这个 VLAN |

**VLAN 3032 案例里的例子：**

```text
... who-has 10.107.32.x tell 10.107.32.82, length 42
20 packets captured
23 packets received by filter
0 packets dropped by kernel
```

这是 **另一台机器**（`10.107.32.82`）发出的 **ARP 请求**，在问 VLAN 3032 里某台电脑的 MAC。node01 能看到它，因为它是 VLAN 3032 里的广播。

> **一个容易犯的错：**`10.107.32.82` **不是** node01 的新 IP。那时 node01 在 `vlan3032` 上还没有 IPv4（`degraded`）。`tell 10.107.32.82` 说的是提问的 *发送者*。用 `-e` 时，每行第一个 MAC 是发送方。把它和 `ip link show enp1s0f0np0` 比一比，就能分清进来的和出去的帧。

## 4. 观察 DHCP 交互

### 4.1 抓包

```bash
sudo tcpdump -i vlan3032 -n -v port 67 or port 68     # 终端 1：抓包
sudo networkctl reconfigure vlan3032                  # 终端 2：触发一次新的 DHCP 尝试
```

### 4.2 解读 Discover 报文

**VLAN 3032 案例里的例子：**

```text
13:14:20.201316 IP (tos 0xc0, ttl 64, id 0, offset 0, flags [none], proto UDP (17), length 306)
    0.0.0.0.68 > 255.255.255.255.67: BOOTP/DHCP, Request from 7c:c2:55:42:72:98, length 278, xid 0xfb147111, secs 64, Flags [none]
      Client-Ethernet-Address 7c:c2:55:42:72:98
      Vendor-rfc1048 Extensions
        Magic Cookie 0x63825363
        DHCP-Message (53), length 1: Discover
        Client-ID (61), length 7: ether 7c:c2:55:42:72:98
        Parameter-Request (55), length 9:
          Subnet-Mask (1), Default-Gateway (3), Domain-Name-Server (6), Hostname (12)
          Domain-Name (15), MTU (26), NTP (42), URL (114)
          Unknown (120)
        MSZ (57), length 2: 1472
        SLP-NA (80), length 0""
        Hostname (12), length 6: "node01"
```

| 字段 | 意思 |
|---|---|
| `0.0.0.0.68 > 255.255.255.255.67` | 发送方地址 `0.0.0.0` 表示“我还没有 IP”（客户端端口 68）；目的地址是广播，表示“发给这个 VLAN 里的每个人”（服务器端口 67） |
| `Request from 7c:c2:55:42:72:98` | 来自 node01 MAC 的一个 BOOTP 请求（BOOTP 是 DHCP 的老名字）。`vlan3032` 借用了 `enp1s0f0np0` 的 MAC |
| `xid 0xfb147111` | 对话编号。回答会带着同一个 xid |
| **`secs 64`** | **电脑开始尝试后过了多少秒：64 秒都没有回答** |
| `Flags [none]` | 没设广播标志：电脑接受直接发到它 MAC 的回答 |
| `DHCP-Message (53): Discover` | DHCP 对话的第一步（DORA，见 [[dhcp-exchange-relay-and-scopes_zh#2. DORA 交互\|IV-D-02 DHCP 第 2 节]]） |
| `Client-ID (61): ether 7c:c2:…` | `dhcp-identifier: mac` 的结果 |
| `Parameter-Request (55)` | 电脑向服务器 **要** 的东西：掩码、网关、DNS、主机名、域名、MTU、时间服务器（NTP）……这些电脑自己不提供 |
| `MSZ (57): 1472` | 电脑能接受的最大 DHCP 消息长度 |
| `SLP-NA (80)` | 选项 80 现在是 **Rapid Commit**（RFC 4039）；tcpdump 打印的是它的旧名字 |
| `Hostname (12): "node01"` | 电脑把自己的名字告诉服务器 |

在这个案例里，从头到尾只看到 **Discover**，从来没有 **Offer**。请求带着 3032 标签正确地发出去了，却没人回答。

### 4.3 tcpdump 在主机防火墙之前看到数据包

tcpdump 看到进来的包，比机器自己的防火墙（netfilter：ufw、nftables）*更早*。所以“tcpdump 里没有 Offer”意味着 Offer **从来没到** 这个接口。如果是防火墙把它丢了，tcpdump 里照样能看到。

## 5. 找到 DHCP 服务器

电脑从来不指定 DHCP 服务器（见 [[dhcp-exchange-relay-and-scopes_zh#4. 客户端如何找到正确的服务器和地址池|IV-D-02 DHCP 第 4 节]]）。要知道现在是谁在为这个 VLAN 服务，就去看一台已经在那里拿到 DHCP 租约的机器：

```bash
sudo cat /run/systemd/netif/leases/*     # 在另一台节点上执行
# ADDRESS=10.107.32.xx   NETMASK=…   SERVER_ADDRESS=…   ROUTER=…   DNS=…
```

`SERVER_ADDRESS` 就是回答的那台服务器。另一台机器上有一个能用的租约，说明服务器有这个子网的作用域，而且从这个 VLAN 到服务器有某条路（服务器在 VLAN 里，或者网关上有中继）。但它不能证明 *新* 电脑也会得到回答：见 [[dhcp-exchange-relay-and-scopes_zh#3. 续租不能证明新客户端能得到服务|IV-D-02 DHCP 第 3 节]]。

## 6. 检查 DHCP 服务器

如果能登录服务器，要检查这些：

| 在哪里 | 看什么 |
|---|---|
| 用的哪种软件 | Linux：`sudo ss -ulnp \| grep ':67'`、`systemctl list-units \| grep -iE 'dhcp\|kea\|dnsmasq'`。Windows：服务器管理器 → 工具 → DHCP |
| `10.107.32.x` 的作用域 | 有空闲的地址范围，还是只有保留？有没有 MAC 过滤（Windows：筛选器 → 允许）？ |
| 日志里关于 `7c:c2:55:42:72:98` 的记录 | Windows：`C:\Windows\System32\dhcp\DhcpSrvLog-<Day>.log`。Linux：`journalctl -u DHCP_SERVICE` |

| 日志里写着 | 意思 |
|---|---|
| “unknown client”“ignored”“no permitted pool”“filtered” | 需要一个保留，或者加进允许列表（写法见 [[dhcp-exchange-relay-and-scopes_zh#6. 保留地址\|IV-D-02 DHCP 第 6 节]]） |
| “no free leases”“pool exhausted” | 地址范围满了 |
| 一点关于这个 MAC 的记录都没有 | 请求根本没到服务器：检查中继，以及中继和服务器之间的 UDP 67/68 |

## 7. 静态 IP 隔离测试

要分清“VLAN 这条路坏了”和“DHCP 坏了”，就手工给接口一个临时地址。`FREE` 是 `10.107.32.x` 里没有机器在用的最后一个数字，`PREFIX` 是网络 A 的前缀长度（比如 `24`），`SERVER1_IP` 是 server 1 在网络 A 里的地址：

```bash
sudo arping -D -I vlan3032 -c 3 10.107.32.FREE          # 重复地址检测：无回复即空闲
sudo ip addr add 10.107.32.FREE/PREFIX dev vlan3032     # 与网络 A 相同的前缀
ping -c 3 SERVER1_IP
sudo ip addr del 10.107.32.FREE/PREFIX dev vlan3032     # 测试后删除
```

| ping 结果 | 意思 |
|---|---|
| ✅ 通 | VLAN 两个方向都能走流量，直接穿过交换机的路是通的。只剩地址要解决：DHCP，或者固定地址（见 [[netplan-vlan-interface_zh#10. 地址分配，DHCP 还是静态\|IV-E-04 Netplan 第 10 节]]） |
| ❌ 不通 | VLAN 或子网不对，或者交换机挡住了不是 DHCP 发的地址（见 [[netplan-vlan-interface_zh#10.3 DHCP Snooping 与 IP Source Guard\|IV-E-04 Netplan 第 10.3 节]]） |

这一个测试就能分清“路坏了”和“DHCP 坏了”。

## 8. 从客户端探测 DHCP 服务器

下面三个测试只需在电脑这边做，就能检查服务器是不是只回答有保留的电脑：

1. **服务器会回答一台它从没见过的电脑吗？**
   ```bash
   sudo apt install nmap
   sudo nmap --script broadcast-dhcp-discover -e vlan3032
   ```
   它用一个编出来的 MAC（默认 `DE:AD:C0:DE:CA:FE`；用 `--script-args broadcast-dhcp-discover.mac=random` 换成随机的）发一个 DHCP Discover，并打印收到的任何 Offer。有 Offer，说明有一个给陌生电脑用的空闲地址范围。没有 Offer，说明新电脑得不到服务，或者它们的请求到不了服务器。
2. **是客户端 ID 的问题吗？**临时设成 `dhcp-identifier: duid`。`vlan3032` 和主接口共用一个 MAC，所以服务器会在两个网络里看到同一个客户端 ID，有些服务器应付不好这种情况。
3. **这个 VLAN 里 DHCP 到底在不在工作？**让 `sudo tcpdump -i vlan3032 -n port 67 or port 68` 一直开着。有没有出现发给 *其他* MAC 的 Offer 或 ACK？

## 9. 重启之前

一次重启修好了问题，并不能告诉你 *为什么*，而证据也会跟着问题一起消失。要找到真正的原因，*先* 收集证据，再一层层重置。

### 9.1 记录当前状态

```bash
networkctl status vlan3032
journalctl -u systemd-networkd -b --no-pager | grep -i vlan3032 | tail -50
ip -d link show vlan3032
ip -br addr show vlan3032
ps aux | grep -i [d]hclient                     # 有没有相互竞争的 DHCP 客户端？
```

### 9.2 在父接口上寻找 Offer

Offer 可能不带标签，或者带着别的标签到达，那它就永远到不了 `vlan3032`。在 *父接口* 上抓包，并显示标签：

```bash
sudo tcpdump -i enp1s0f0np0 -e -n '(port 67 or port 68) or (vlan and (port 67 or port 68))'
```

（过滤条件写两遍是故意的。在 `vlan` 这个词后面，tcpdump 会往后挪 4 个字节去读过滤条件的其余部分，所以带标签和不带标签的包需要各写一部分。）

然后从电脑这边运行[[#8. 从客户端探测 DHCP 服务器|IV-E-05 第 8 节]]里的测试（nmap discover、`duid`、被动 tcpdump）。

### 9.3 逐层温和重置

每次重置后都测试一下。第一个起作用的重置，告诉你问题在哪里：

| 重置 | 命令 | 清掉什么 |
|---|---|---|
| a. 重新试一次 DHCP | `sudo networkctl reconfigure vlan3032` | networkd 对这个接口的设置和 DHCP 状态 |
| b. 重建 VLAN | `sudo ip link delete vlan3032 && sudo netplan apply` | Linux 里的 VLAN 设备 + networkd 的状态 |
| c. 把父接口关掉再打开 | `sudo ip link set enp1s0f0np0 down && sudo ip link set enp1s0f0np0 up` | 交换机端口的状态（链路短暂断开）。⚠️ **只能在控制台（IPMI/BMC）上做，绝不要通过经由这块网卡的 SSH 做**，否则你会把自己关在外面 |
| d. 重启 | `sudo reboot` | 一切 |

不重启机器，也能把一个接口彻底重新启动一遍（就是 b，先清掉残留）：

```bash
sudo ip addr flush dev vlan3032      # 清除残留地址（例如静态测试的地址）
sudo pkill dhclient                  # 仅当曾经手动启动过 dhclient 时才需要
sudo ip link delete vlan3032         # 彻底删除 VLAN 接口
sudo netplan apply                   # 按 YAML 重新创建（注意是 DHCP 版本！）
sleep 15; networkctl status vlan3032
```

### 9.4 询问 DHCP 管理员

可以的话，请 DHCP 管理员提供出故障那段时间里关于这台电脑 MAC（这里是 `7c:c2:55:42:72:98`）的日志。这些日志是什么意思，见[[#6. 检查 DHCP 服务器|IV-E-05 第 6 节]]。
