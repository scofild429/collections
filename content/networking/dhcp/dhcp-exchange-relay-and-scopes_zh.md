---
title: "IV-D-02 DHCP 中继与作用域"
unlisted: true
permalink: vlan/dhcp_exchange_relay_and_scopes_zh
---

[[dhcp-exchange-relay-and-scopes_en|IV-D-02 English]] · [[networking/dhcp/index|IV-D DHCP]] · [[networking/vlans/index|IV-E VLAN 3032 笔记]]

在电脑上，只要一行 `dhcp4: true` 就够了，可电脑最后却能从正确的 DHCP 服务器、正确的范围里拿到地址。它是怎么知道的？

这一篇讲谁决定一个 VLAN 的子网、四步的 DORA 对话、广播怎样通过中继找到服务器、服务器怎样挑出正确的范围（**作用域**，scope），以及电脑收到了什么。电脑得不到回答时怎样排查，见[[vlan-interface-dhcp-troubleshooting_zh|IV-E-05 排查 VLAN 接口]]；netplan 一侧见 [[netplan-vlan-interface_zh#3. vlans 配置块|IV-E-04 Netplan VLAN 接口第 3 节]]。基础知识（每台电脑都需要的四项设置，以及手工填写和 DHCP 的区别）见[[host-network-configuration-and-dhcp_zh|IV-D-01 主机网络配置：静态地址与 DHCP]]。

## 1. 谁决定 VLAN 的子网

答案既不是 VLAN，也不是 DHCP，而是 **网络管理员**。管理员在两个地方把它设好：

| 位置 | 设置了什么 | 作用 |
|---|---|---|
| 路由器 / 路由交换机（L3） | VLAN 3032 里的一个接口，比如 `10.107.32.1/24` | 在网络这一侧定下这个子网，并当它的网关 |
| DHCP 服务器 | `10.107.32.0/24` 的一个 **作用域**（scope）：要发出去的范围（地址池）、保留、选项（网关、DNS、域名、租期） | 从这个子网发地址 |

## 2. DORA 交互

| 报文 | 从 → 到 | 含义 |
|---|---|---|
| **D**ISCOVER | 电脑 `0.0.0.0:68` → `255.255.255.255:67` | “有 DHCP 服务器吗？我需要一个地址” |
| **O**FFER | 服务器 → 电脑 | “你可以用 `10.107.32.y`，还有掩码、网关、DNS、租期” |
| **R**EQUEST | 电脑 → 所有人（广播） | “我要服务器 X 的那份”（其他服务器收回自己提供的地址） |
| **A**CK | 服务器 → 电脑 | “确认，租约现在开始” |
| 在 T1（租期的 50 %）续租（Renew） | 电脑 → 服务器，**直接发**（单播） | 延长租约 |
| 在 T2（87.5 %）重新绑定（Rebind） | 电脑 → 所有人（广播） | 原来的服务器没有回应续租，就改问任何一台服务器 |

## 3. 续租不能证明新客户端能得到服务

一台电脑保住了租约，**并不** 能证明新来的会得到回答。电脑 *续租* 时，直接把消息发到服务器的 IP 地址（在 T1，也就是租期过半时）。一台全新的电脑却只能走广播加中继这条路。所以一个坏掉的中继可能很久都没人发现。

## 4. 客户端如何找到正确的服务器和地址池

**什么都没设置，`dhcp4: true` 怎么找到正确的服务器和范围？** 电脑没法点名找哪台服务器：它还没有 IP 地址，对网络也一无所知。它 **向它发问的那个接口所在的 VLAN 广播**，由网络来决定：

```mermaid
sequenceDiagram
    participant N as node01 (vlan3032)
    participant R as 网关 A（DHCP 中继）
    participant D as 中央 DNS/DHCP 服务器
    N->>R: DISCOVER，在 VLAN 3032 中广播
    R->>D: 以单播转发，giaddr = 中继在 VLAN 3032 中的 IP
    Note over D: giaddr 属于 10.107.32.0/24，因此使用该作用域
    D->>R: 来自 10.107.32.x 作用域的 OFFER
    R->>N: OFFER
    N->>R: REQUEST，广播
    R->>D: 转发
    D->>R: ACK
    R->>N: ACK，地址配置到 vlan3032 上
```

*（⚠️ 在 VLAN 3032 这个案例里，中继是推断出来的，不是亲眼看到的：中央服务器很可能不在 VLAN 3032 里面。）*

| 情形 | 服务器怎样知道请求是给哪个子网的 |
|---|---|
| **A. 服务器就在这个 VLAN 里** | 它直接听到广播，也知道是从自己哪个接口进来的 |
| **B. 中继（“ip helper”）** 在这个 VLAN 的网关上 | 中继把广播当作一条直接消息转给中央服务器，并把自己在这个 VLAN 里的地址写进 **`giaddr`** 字段。服务器挑出包含 `giaddr` 的那个作用域 |

所以：**哪台服务器回答** 由网络决定（谁在这个 VLAN 里、中继把东西送到哪里）。**用哪个范围** 由服务器决定（匹配作用域）。电脑只决定 **在哪个接口上问**。这个选择就是你的设置和正确范围之间的纽带。就像在一个房间里大声提问：你只需要站在对的房间里。

## 5. 多台服务器、多个作用域和地址池

| 情况 | 怎样运作 |
|---|---|
| 一台服务器，多个作用域（最常见） | 每个 VLAN/子网一个作用域；由 `giaddr` 或请求进来的接口选定 |
| 一个作用域，多条规则 | 按这个顺序：**保留**（MAC/客户端 ID → 固定 IP）→ **客户端类别**（比如按厂商 ID）→ **地址池** 里下一个空闲 IP |
| 备份对（Kea HA、ISC failover、Windows 故障转移） | 两台服务器共用一份租约清单：谁都可以回答，不会重复分配 |
| 拆分作用域（比如 80/20） | 每台服务器发范围里不同的一部分 |
| 有多个目标的中继 | 中继把每个请求都发给两台服务器（和上面某种方式一起用） |
| 冒牌或没协调好的服务器 ⚠️ | 电脑随机拿到错误的设置。交换机上的 **DHCP Snooping** 只放行从受信任端口进来的服务器回答 |

一台机器常常同时跑 DNS 和 DHCP（同时担任两个角色的 Windows Server、Infoblox、dnsmasq、Kea……）。

## 6. 保留地址

**保留**（reservation）在一个作用域里把一个 MAC 地址（或客户端 ID）绑到一个固定的 IP 地址上，就像预留的停车位。有些作用域 **只** 回答做了保留的电脑，这在存储网络里很常见。下面的语法供参考：

```text
# ISC dhcpd (/etc/dhcp/dhcpd.conf)
host node01-ceph {
  hardware ethernet 7c:c2:55:42:72:98;
  fixed-address 10.107.32.<free>;
}
```

```json
// Kea（放在 kea-dhcp4.conf 中 10.107.32.0 子网的定义里）
"reservations": [
  { "hw-address": "7c:c2:55:42:72:98", "ip-address": "10.107.32.<free>", "hostname": "node01" }
]
```

netplan 里的 `dhcp-identifier: mac` 让电脑把自己的 MAC 当作客户端 ID 发出去，这样按 MAC 地址做的保留就能对上（见 [[netplan-vlan-interface_zh#3. vlans 配置块|IV-E-04 Netplan 第 3 节]]）。

## 7. 客户端知道什么、收到什么

**简单说：**电脑从来不需要知道子网或范围。两者都只在 DHCP 服务器上设置。电脑在回答里拿到一切：地址、`Subnet-Mask`、`Default-Gateway`、DNS、租期。

**看看你的电脑收到了什么：**

```bash
sudo cat /run/systemd/netif/leases/*          # ADDRESS=, NETMASK=, SERVER_ADDRESS=, ROUTER=, DNS=
sudo tcpdump -i vlan3032 -n -v port 67 or port 68
#   Server-ID → 谁应答的；有 giaddr / relay → 经过了中继；Your-IP → 提供的地址
```
