---
title: "IV.E.02 DHCP：交互过程、中继与作用域选择"
unlisted: true
permalink: vlan/dhcp_exchange_relay_and_scopes_zh
---

[[dhcp-exchange-relay-and-scopes_en|IV.E.02 English]] · [[networking/site-networks/dhcp/index|IV.E.00 DHCP]] · [[networking/site-networks/vlans/index|IV.F.00 VLAN 3032 笔记]]

客户端只需要 `dhcp4: true`，最终却能从正确服务器的正确地址池拿到地址。本篇说明谁决定 VLAN 的子网、DORA 交互过程、广播怎样经中继找到服务器、服务器怎样选择作用域，以及客户端收到了什么。客户端收不到应答时如何排查见[[vlan-interface-dhcp-troubleshooting_zh|IV.F.06 排查 VLAN 接口]]；netplan 一侧见 [[netplan-vlan-interface_zh#3. vlans 配置块|IV.F.05 Netplan VLAN 接口第 3 节]]。基础知识，即每台主机需要的四项参数以及静态配置与 DHCP 的区别，见[[host-network-configuration-and-dhcp_zh|IV.E.01 主机网络配置：静态地址与 DHCP]]。

## 1. 谁决定 VLAN 的子网

既不是 VLAN，也不是 DHCP。**由网络管理员**决定，并在两处实现：

| 位置 | 配置内容 | 作用 |
|---|---|---|
| 路由器 / 三层交换机 | VLAN 3032 中的一个接口，例如 `10.107.32.1/24` | 在网络侧定义该子网，并充当它的网关 |
| DHCP 服务器 | `10.107.32.0/24` 的一个**作用域（scope）**：地址池、保留、选项（网关、DNS、域名、租期） | 从该子网分配地址 |

## 2. DORA 交互

| 报文 | 从 → 到 | 含义 |
|---|---|---|
| **D**ISCOVER | 客户端 `0.0.0.0:68` → `255.255.255.255:67` | “有 DHCP 服务器吗？我需要一个地址” |
| **O**FFER | 服务器 → 客户端 | “你可以用 `10.107.32.y`，以及掩码、网关、DNS、租期” |
| **R**EQUEST | 客户端 → 广播 | “我接受服务器 X 的提议”（其他服务器撤回各自的提议） |
| **A**CK | 服务器 → 客户端 | “确认，租约现在开始” |
| 在 T1（租期的 50 %）续租（Renew） | 客户端 → 服务器，**单播** | 直接延长租约 |
| 在 T2（87.5 %）重新绑定（Rebind） | 客户端 → 广播 | 服务器没有回应续租请求，向任何服务器询问 |

## 3. 续租不能证明新客户端能得到服务

一台主机保住了租约，**并不**能证明新客户端会得到应答。客户端*续租*时直接单播到服务器的 IP（在 T1，即租期的一半）。全新的客户端则走广播/中继路径。因此，一个坏掉的中继可能长时间不被察觉。

## 4. 客户端如何找到正确的服务器和地址池

**什么都没配置，`dhcp4: true` 怎么找到正确的服务器和地址池？** 客户端无法指定服务器：它还没有 IP，对网络一无所知。它**向发出请求的那个接口所在的 VLAN 广播**，由网络来决定：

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

*（⚠️ 在 VLAN 3032 案例中，中继是推断出来的，并未直接看到：中央服务器很可能不在 VLAN 3032 内。）*

| 情形 | 服务器怎样得知请求属于哪个子网 |
|---|---|
| **A. 服务器就在该 VLAN 内** | 它直接听到广播，并知道是自己的哪个接口收到的 |
| **B. 中继（“ip helper”）** 位于该 VLAN 的网关上 | 中继把广播以单播转发给中央服务器，并把自己在该 VLAN 中的地址写入 **`giaddr`** 字段。服务器选择包含 `giaddr` 的作用域 |

所以：**哪台服务器应答**由网络决定（谁在该 VLAN 中、中继转发到哪里）。**使用哪个地址池**由服务器决定（作用域匹配）。客户端只决定**在哪个接口上询问**。这个选择就是你的配置与正确地址池之间的纽带。就像在房间里大声提问：你只需要站在对的房间里。

## 5. 多台服务器、多个作用域和地址池

| 情况 | 工作方式 |
|---|---|
| 一台服务器，多个作用域（最常见） | 每个 VLAN/子网一个作用域；由 `giaddr` 或接收接口选定 |
| 一个作用域，多条规则 | 顺序：**保留**（MAC/客户端 ID → 固定 IP）→ **客户端类别**（例如按厂商 ID）→ **地址池**中的下一个空闲 IP |
| 故障转移 / 高可用对（Kea HA、ISC failover、Windows 故障转移） | 两台服务器共享一个租约数据库：任一台都可应答，不会重复分配 |
| 拆分作用域（例如 80/20） | 每台服务器分配地址范围的不同部分 |
| 有多个目标的中继 | 中继把每个请求转发给两台服务器（与上述某种方式组合） |
| 恶意或未协调的服务器 ⚠️ | 客户端拿到随机的错误设置。交换机上的 **DHCP Snooping** 只允许来自受信任端口的服务器应答 |

一台机器常常同时运行 DNS 和 DHCP（同时担任两个角色的 Windows Server、Infoblox、dnsmasq、Kea……）。

## 6. 保留地址

保留（reservation）在作用域内把一个 MAC（或客户端 ID）绑定到固定 IP。有些作用域**只**应答已保留的客户端，这在存储网络中很常见。语法供参考：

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

netplan 中的 `dhcp-identifier: mac` 让客户端以 MAC 作为客户端 ID 发送，因此基于 MAC 的保留能够匹配（见 [[netplan-vlan-interface_zh#3. vlans 配置块|IV.F.05 Netplan 第 3 节]]）。

## 7. 客户端知道什么、收到什么

**你的总结是对的：** 客户端从来不需要知道子网或地址池。二者都只在 DHCP 服务器上配置。客户端在应答中收到一切：地址、`Subnet-Mask`、`Default-Gateway`、DNS、租期。

**查看客户端收到了什么：**

```bash
sudo cat /run/systemd/netif/leases/*          # ADDRESS=, NETMASK=, SERVER_ADDRESS=, ROUTER=, DNS=
sudo tcpdump -i vlan3032 -n -v port 67 or port 68
#   Server-ID → 谁应答的；有 giaddr / relay → 经过了中继；Your-IP → 提供的地址
```
