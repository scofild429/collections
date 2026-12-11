---
title: "排查拿不到 DHCP 地址的 VLAN 接口"
unlisted: true
---

# 排查拿不到 DHCP 地址的 VLAN 接口

English version: [[VLAN_Interface_DHCP_Troubleshooting_EN]]

一个新建的 VLAN 接口一直没有地址，可能在几个层面出了问题：交换机没有送达该 VLAN，DHCP 没有应答，或者地址到了却不能用。本篇是一套自下而上的方法：读取状态，检查带标签的帧是否到达，观察并解读 DHCP 交互，找到并检查服务器，用静态 IP 隔离路径，并在任何重启之前先收集证据。示例来自 [[VLAN3032_Case_Report_ZH|VLAN 3032 案例]]；协议本身见 [[DHCP_Exchange_Relay_and_Scopes_ZH|DHCP：交互过程、中继与作用域选择]]；所有命令汇总在[[VLAN_Networking_Cheat_Sheet_ZH|速查表]]中。

## 1. 排查流程

**自下而上排查：** 链路 → 带标签的帧是否到达 → DHCP 交互 → 静态 IP 测试 → 应用。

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
| 读取状态 | [[#2. 读取接口状态\|2]] |
| 父接口上的带标签帧 | [[#3. 检查带标签的帧是否到达\|3]] |
| DHCP 交互 | [[#4. 观察 DHCP 交互\|4]] |
| 静态测试 | [[#7. 静态 IP 隔离测试\|7]] |
| 证据与温和重置 | [[#9. 重启之前\|9]] |
| 验证正常工作的接口 | [[Netplan_VLAN_Interface_ZH#9. 验证结果\|Netplan 第 9 节]] |

## 2. 读取接口状态

```text
$ networkctl status vlan3032
   State: degraded (configuring)
```

| 部分 | 含义 |
|---|---|
| `degraded` | 运行状态：链路已启用，但只有本地链路地址（IPv6 `fe80::…`），没有可用的 IPv4 |
| `configuring` | 配置状态：systemd-networkd 尚未完成。这里是在等待 DHCP 应答 |

好消息：netplan 接受了配置，接口已经存在。坏消息：没有 DHCP 应答。接下来逐层向上检查：**VLAN 帧到底有没有到达 → DHCP 有没有应答 → 用静态 IP 路径能否走通**。

日志可以显示 DHCP 客户端的尝试过程：

```bash
journalctl -u systemd-networkd -b --no-pager | grep -i vlan3032 | tail -20
```

## 3. 检查带标签的帧是否到达

这是最重要的测试。在**父接口上**抓包，带链路层头部（`-e`），只看带 3032 标签的帧：

```bash
sudo tcpdump -i enp1s0f0np0 -e -n -c 20 vlan 3032
```

| 结果 | 含义 |
|---|---|
| 有来自**其他** MAC 地址的带标签帧进入 | ✅ 交换机把该 VLAN 送到了这个端口。下一步看 DHCP |
| 只有自己发出的帧，或什么都没有 | ❌ 交换机端口或中间的 trunk 没有承载该 VLAN |

**VLAN 3032 案例中的示例：**

```text
... who-has 10.107.32.x tell 10.107.32.82, length 42
20 packets captured
23 packets received by filter
0 packets dropped by kernel
```

这是**另一台机器**（`10.107.32.82`）发出的 **ARP 请求**，询问 VLAN 3032 中某台主机的 MAC。node01 能看到它，是因为它是 VLAN 3032 内的广播。

> **值得记住的误读：** `10.107.32.82` **不是** node01 的新 IP。那时 node01 在 `vlan3032` 上还没有 IPv4（`degraded`）。`tell 10.107.32.82` 指的是提问的*发送者*。使用 `-e` 时，每行第一个 MAC 是源地址。把它与 `ip link show enp1s0f0np0` 对比，就能区分进入和发出的帧。

## 4. 观察 DHCP 交互

### 4.1 抓包

```bash
sudo tcpdump -i vlan3032 -n -v port 67 or port 68     # terminal 1
sudo networkctl reconfigure vlan3032                  # terminal 2: trigger a new attempt
```

（终端 1 抓包；终端 2 触发一次新的 DHCP 尝试。）

### 4.2 解读 Discover 报文

**VLAN 3032 案例中的示例：**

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

| 字段 | 含义 |
|---|---|
| `0.0.0.0.68 > 255.255.255.255.67` | 源地址“我还没有 IP”（客户端端口 68）→ 广播“发给本 VLAN 中的所有人”（服务器端口 67） |
| `Request from 7c:c2:55:42:72:98` | 来自 node01 MAC 的 BOOTP 请求。`vlan3032` 继承了 `enp1s0f0np0` 的 MAC |
| `xid 0xfb147111` | 事务 ID。应答携带相同的 xid |
| **`secs 64`** | **客户端开始尝试后经过的秒数：64 秒都没有应答** |
| `Flags [none]` | 未设置广播标志：客户端接受以单播发到其 MAC 的应答 |
| `DHCP-Message (53): Discover` | DHCP 交互的第一步（DORA，见 [[DHCP_Exchange_Relay_and_Scopes_ZH#2. DORA 交互\|DHCP 第 2 节]]） |
| `Client-ID (61): ether 7c:c2:…` | `dhcp-identifier: mac` 的结果 |
| `Parameter-Request (55)` | 客户端向服务器**索要**的参数：掩码、网关、DNS、主机名、域名、MTU、NTP……客户端自己并不提供这些 |
| `MSZ (57): 1472` | 客户端能接受的最大 DHCP 报文长度 |
| `SLP-NA (80)` | 选项 80 现在是 **Rapid Commit**（RFC 4039）；tcpdump 打印的是它的旧名称 |
| `Hostname (12): "node01"` | 客户端把自己的主机名告诉服务器 |

在该案例中，始终只看到 **Discover**，从未出现 **Offer**。请求正确地带着 3032 标签发出，却没有人应答。

### 4.3 tcpdump 在主机防火墙之前看到数据包

tcpdump 在主机防火墙（netfilter：ufw、nftables）*之前*捕获进入的数据包。所以“tcpdump 里没有 Offer”意味着 Offer **根本没有到达**该接口。如果是主机防火墙丢弃了它，tcpdump 里仍然能看到。

## 5. 找到 DHCP 服务器

客户端从不指定 DHCP 服务器（见 [[DHCP_Exchange_Relay_and_Scopes_ZH#4. 客户端如何找到正确的服务器和地址池|DHCP 第 4 节]]）。要知道目前是谁在为该 VLAN 服务，就去看一台已在该 VLAN 中拿到 DHCP 租约的节点：

```bash
sudo cat /run/systemd/netif/leases/*     # on the other node
# ADDRESS=10.107.32.xx   NETMASK=…   SERVER_ADDRESS=…   ROUTER=…   DNS=…
```

（在另一台节点上执行。）`SERVER_ADDRESS` 就是应答的服务器。另一台节点上有效的租约说明：该子网的作用域存在，并且从该 VLAN 到服务器存在某条路径（服务器在 VLAN 内，或网关上有中继）。但它不能证明*新*客户端会得到服务：见 [[DHCP_Exchange_Relay_and_Scopes_ZH#3. 续租不能证明新客户端能得到服务|DHCP 第 3 节]]。

## 6. 检查 DHCP 服务器

如果能访问服务器，要看的是：

| 位置 | 查看内容 |
|---|---|
| 使用哪种软件 | Linux：`sudo ss -ulnp \| grep ':67'`、`systemctl list-units \| grep -iE 'dhcp\|kea\|dnsmasq'`。Windows：服务器管理器 → 工具 → DHCP |
| `10.107.32.x` 的作用域 | 有空闲地址池，还是只有保留？有没有 MAC 过滤（Windows：筛选器 → 允许）？ |
| 日志中关于 `7c:c2:55:42:72:98` 的记录 | Windows：`C:\Windows\System32\dhcp\DhcpSrvLog-<Day>.log`。Linux：`journalctl -u <dhcp service>` |

| 日志内容 | 含义 |
|---|---|
| “unknown client”“ignored”“no permitted pool”“filtered” | 需要保留或加入允许列表（语法见 [[DHCP_Exchange_Relay_and_Scopes_ZH#6. 保留地址\|DHCP 第 6 节]]） |
| “no free leases”“pool exhausted” | 地址池已满 |
| 完全没有关于这个 MAC 的记录 | 请求根本没到服务器：检查中继，以及中继与服务器之间的 UDP 67/68 |

## 7. 静态 IP 隔离测试

为了区分“VLAN 路径坏了”和“DHCP 坏了”，手动给接口一个临时地址：

```bash
sudo arping -D -I vlan3032 -c 3 10.107.32.<free>              # duplicate check: no reply = free
sudo ip addr add 10.107.32.<free>/<prefix> dev vlan3032       # same prefix as network A, e.g. /24
ping -c 3 <server 1's network-A IP>
sudo ip addr del 10.107.32.<free>/<prefix> dev vlan3032       # remove after the test
```

（依次为：重复地址检测，无回复即空闲；添加与网络 A 相同前缀的地址，例如 `/24`；ping server 1 的网络 A 地址；测试后删除。）

| ping 结果 | 含义 |
|---|---|
| ✅ 通 | VLAN 双向承载流量，直接的二层路径可用。只剩地址分配问题：DHCP 或静态地址（见 [[Netplan_VLAN_Interface_ZH#10. 地址分配，DHCP 还是静态\|Netplan 第 10 节]]） |
| ❌ 不通 | VLAN 或子网不对，或交换机拦截非 DHCP 分配的地址（见 [[Netplan_VLAN_Interface_ZH#10.3 DHCP Snooping 与 IP Source Guard\|Netplan 第 10.3 节]]） |

这一个测试就能一步区分“路径坏了”和“DHCP 坏了”。

## 8. 从客户端探测 DHCP 服务器

以下三个测试只在客户端上就能检查服务器是否只应答已保留的客户端：

1. **服务器会应答任何新客户端吗？**
   ```bash
   sudo apt install nmap
   sudo nmap --script broadcast-dhcp-discover -e vlan3032
   ```
   它用一个伪造的客户端 MAC（默认 `DE:AD:C0:DE:CA:FE`；用 `--script-args broadcast-dhcp-discover.mac=random` 可随机生成）发送一个 DHCP Discover，并打印收到的 Offer。有 Offer 说明存在面向未知客户端的空闲地址池。没有 Offer 说明新客户端得不到服务，或者请求到不了服务器。
2. **是客户端 ID 的问题吗？** 临时设置 `dhcp-identifier: duid`。`vlan3032` 与主接口共用 MAC，服务器会在两个网络中看到同一个客户端 ID，有些服务器处理不好这种情况。
3. **这个 VLAN 里 DHCP 到底在工作吗？** 让 `sudo tcpdump -i vlan3032 -n port 67 or port 68` 一直运行。是否出现发给*其他* MAC 的 Offer 或 ACK？

## 9. 重启之前

一次解决了问题的重启并不能告诉你*原因*，而且证据会随问题一起消失。要找到真正的原因，*先*收集证据，再逐层重置。

### 9.1 记录当前状态

```bash
networkctl status vlan3032
journalctl -u systemd-networkd -b --no-pager | grep -i vlan3032 | tail -50
ip -d link show vlan3032
ip -br addr show vlan3032
ps aux | grep -i [d]hclient                     # a competing DHCP client?
```

（最后一行检查是否有一个相互竞争的 DHCP 客户端。）

### 9.2 在父接口上寻找 Offer

Offer 可能不带标签或带着别的标签到达，这样它就永远到不了 `vlan3032`。在*父接口*上带标签抓包：

```bash
sudo tcpdump -i enp1s0f0np0 -e -n '(port 67 or port 68) or (vlan and (port 67 or port 68))'
```

（这个双重表达式是有意的。在关键字 `vlan` 之后，tcpdump 会为过滤器的其余部分移动偏移量，因此带标签和不带标签的数据包需要各自的子表达式。）

然后运行[[#8. 从客户端探测 DHCP 服务器|第 8 节]]中的客户端探测（nmap discover、`duid`、被动 tcpdump）。

### 9.3 逐层温和重置

每次重置后都要测试。第一个起作用的重置，告诉你坏状态在哪里：

| 重置 | 命令 | 清除的内容 |
|---|---|---|
| a. 新的 DHCP 尝试 | `sudo networkctl reconfigure vlan3032` | networkd 对该链路的配置和 DHCP 状态 |
| b. 重建 VLAN | `sudo ip link delete vlan3032 && sudo netplan apply` | 内核 VLAN 设备 + networkd 状态 |
| c. 让父接口链路断开再恢复 | `sudo ip link set enp1s0f0np0 down && sudo ip link set enp1s0f0np0 up` | 交换机端口状态（链路抖动）。⚠️ **只能在控制台（IPMI/BMC）上执行，绝不要通过经由此网卡的 SSH 执行** |
| d. 重启 | `sudo reboot` | 一切 |

不重启而干净地重启单个接口的完整步骤（即 b，并先清除残留）：

```bash
sudo ip addr flush dev vlan3032      # remove leftover (e.g. static test) addresses
sudo pkill dhclient                  # only if dhclient was ever started by hand
sudo ip link delete vlan3032         # remove the VLAN interface completely
sudo netplan apply                   # recreate it from the YAML (DHCP version!)
sleep 15; networkctl status vlan3032
```

（依次为：清除残留地址，例如静态测试地址；仅当曾手动启动过 dhclient 时才结束它；彻底删除 VLAN 接口；按 YAML 重新创建，注意是 DHCP 版本；等待后查看状态。）

### 9.4 询问 DHCP 管理员

如果可以，请 DHCP 管理员提供故障发生时关于该客户端 MAC（这里是 `7c:c2:55:42:72:98`）的日志记录。这些日志的含义见[[#6. 检查 DHCP 服务器|第 6 节]]。
