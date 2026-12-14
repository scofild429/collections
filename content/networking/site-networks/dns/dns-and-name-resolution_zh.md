---
title: "IV.H.01 DNS 与名称解析"
unlisted: true
permalink: network/dns_and_name_resolution_zh
---

[[dns-and-name-resolution_en|IV.H.01 English]] · [[networking/site-networks/dns/index|IV.H.00 DNS]] · [[network-overview_zh|IV.B.01 网络总览]]

本篇说明名称解析在通信中的位置、DNS 做什么，以及 Linux 上的应用怎样把主机名解析成地址：NSS、`/etc/hosts`、`/etc/resolv.conf` 和 systemd-resolved。配置文件的逐项说明、Ubuntu 默认值和永久修改 DNS 的方法，见 Linux 手册中的 [[ubuntu-dns-resolver-configuration_zh|IV.H.02 Ubuntu 的 DNS 解析配置]]。IdM/FreeIPA 域需要的 DNS 记录见 [[freeipa-dns-records_zh|VI.E.02 FreeIPA DNS 记录]]。

## 1. 名称解析与路由是两件事

| 机制 | 回答的问题 | 详见 |
|---|---|---|
| 名称解析 | **目标是哪个地址？** | 本篇 |
| 路由 | **从哪个接口发出，下一跳是谁？** | [[routing-tables-and-route-selection_zh\|IV.B.03 路由表]] |

它们是相互独立的机制，而不是一条固定的“先解析、再路由”的两段式流水线：发往远程 DNS 服务器的查询本身就需要路由；应用可能直接使用缓存的地址；代理也可以替客户端解析名称。IP 转发只使用地址，不使用尚未解析的主机名。

典型的直接连接中，应用先解析主机名，选择一个地址，再请操作系统建立连接。如果所有适用的解析尝试都失败，就无法按主机名建立这次连接。直接提供 IP 可以跳过正向主机名解析，但 HTTPS 等协议可能仍需要正确的主机名，用于证书校验和虚拟主机。

## 2. DNS 做什么

DNS（Domain Name System，域名系统）帮助应用从域名找到 IP 地址。例如浏览器访问 `google.com` 时，需要先取得可用的目标地址，或使用已经缓存的解析结果：

```text
域名 → DNS 解析结果 → 目标 IP → 向目标服务发送数据
```

同一个域名可以对应多个地址，结果也可能变化。DNS 不负责把网站数据转发到服务器，它只提供名称查询的结果。

DNS 服务通常使用 UDP 或 TCP 的 53 端口。**DNS 查询本身也需要网络通信**：如果 DNS 服务器在其他子网，查询包同样要查路由、经过网关、通过防火墙。这不是“有了 DNS 结果才第一次使用 IP 路由”。

## 3. Linux 应用怎样解析名字：NSS 与 hosts 文件

使用 glibc 系统解析接口（如 `getaddrinfo()`）的应用，由 `/etc/nsswitch.conf` 中的 `hosts:` 行选择主机名来源及其回退方式。下面只是一种可能的配置，不是通用默认值：

```conf
hosts: files dns
```

`files` 查 `/etc/hosts`；`dns` 使用 DNS 解析器。在 `/etc/hosts` 中命中后，通常就停止查找。其他系统还可能加入 `resolve`、`myhostname` 或 mDNS 模块（Ubuntu 默认的 `mdns4_minimal` 处理 `.local` 名称），方括号中的动作规则可以改变回退行为。参见 [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html)。

```mermaid
flowchart TD
    APP["应用调用 getaddrinfo()"] --> NSS["NSS：/etc/nsswitch.conf 中的 hosts 行"]
    NSS -->|"files"| HOSTS["/etc/hosts"]
    NSS -->|"dns"| RES["由 /etc/resolv.conf 配置的解析器"]
    NSS -->|"resolve"| SR["systemd-resolved"]
    RES --> UP["DNS 服务器"]
    SR --> UP
    BR["自带 DNS 实现的应用，例如 DNS-over-HTTPS"] -.->|"绕过 NSS"| UP
```

```text
# /etc/hosts 条目示例
10.0.0.5 node1
```

本地映射适合小型实验环境，但需要维护。它不能认证服务器，也不会让通信天然安全。自带 DNS 实现的应用（例如启用了 DNS-over-HTTPS 的浏览器）可能绕过 NSS 和 `/etc/hosts`。

## 4. 选择 DNS 服务器：resolv.conf 与搜索域

`/etc/resolv.conf` 通常包含 `nameserver`、`search` 和解析器选项。它可能由网络管理工具生成，或者指向本地的 stub 解析器。

- 传统 glibc 解析器通常按列出的顺序尝试服务器，在超时时重试或换下一个；`options rotate` 会改变选择方式。
- 列出多个 nameserver **不能**可靠地实现“先查内部 DNS，查不到再查公共 DNS”。一个有效的否定回答通常不会触发这种回退。
- `NXDOMAIN` 表示所查询的名称不存在。但搜索列表仍可能让解析器再尝试其他候选名称，所以它不一定立即结束应用的整个查找。
- 搜索后缀（`search`）和 `ndots` 选项影响实际尝试哪些名称。末尾带点的名称（如 `node1.example.com.`）是绝对 DNS 名称。

参见 [resolv.conf(5)](https://man7.org/linux/man-pages/man5/resolv.conf.5.html)。

## 5. systemd-resolved

使用 systemd-resolved 时：

- 可以按链路（接口）设置路由域，把私有名称的查询引导到 VPN 或内部解析器。
- `127.0.0.53` 通常是它的本地 stub 解析器，不是上游的公共 DNS 服务器。
- 用 `resolvectl status` 查看每个接口实际使用的上游服务器；不要直接覆盖由它管理的解析文件。

参见 [systemd-resolved(8)](https://man7.org/linux/man-pages/man8/systemd-resolved.service.8.html)。

## 6. 检查名称解析

```bash
getent ahosts example.com        # 系统 NSS 的结果，即大多数应用看到的结果
dig example.com                  # 只查 DNS，结果可能与 NSS 不同
resolvectl status                # 仅在使用 systemd-resolved 时
resolvectl query example.com     # 通过 systemd-resolved 查询
```

`getent` 与 `dig` 的结果可以合理地不同：`getent ahosts` 经过 NSS，可能先命中 `/etc/hosts` 或 mDNS；`dig` 只问 DNS。名称解析在整体排障顺序中的位置见[[linux-network-troubleshooting_zh#3. 按顺序缩小故障范围|IV.I.01 排障第 3 节]]。

## 7. 易错点

| 容易误解的说法 | 应如何理解 |
|---|---|
| “先 DNS、再路由，是固定的两个阶段” | 两者相互独立；DNS 查询本身也要路由，应用也可能用缓存或代理 |
| “直接用 IP 就完全不需要主机名” | HTTPS 的证书校验和虚拟主机仍可能需要正确的主机名 |
| “列两个 nameserver，内部查不到会自动问公共 DNS” | 有效的否定回答通常不会触发回退；回退主要发生在超时等情况 |
| “`127.0.0.53` 就是我的上游 DNS” | 它是 systemd-resolved 的本地 stub；上游服务器见 `resolvectl status` |
| “`dig` 的结果就是应用看到的结果” | 应用经由 NSS，可能先命中 `/etc/hosts` 或 mDNS；用 `getent ahosts` 看系统结果 |
| “写进 `/etc/hosts` 就安全了” | 本地映射不认证服务器，部分应用还会绕过它 |
