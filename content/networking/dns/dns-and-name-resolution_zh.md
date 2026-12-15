---
title: "IV-I-01 DNS 名称解析"
unlisted: true
permalink: network/dns_and_name_resolution_zh
---

[[dns-and-name-resolution_en|IV-I-01 English]] · [[networking/dns/index|IV-I DNS]] · [[network-overview_zh|IV-A-01 网络总览]]

人用的是 `google.com` 这样的名字；网络用的是 `198.51.100.80` 这样的数字。**名称解析**（name resolution）把前者变成后者，**DNS** 就是互联网上干这件事的电话簿。这一篇讲查名字在整个过程里处在什么位置、DNS 做什么，以及 Linux 上的程序怎样把一个名字变成地址：用到 NSS、`/etc/hosts`、`/etc/resolv.conf` 和 systemd-resolved。逐个文件的说明、Ubuntu 的默认设置，以及怎样永久修改 DNS 服务器，见 Linux 手册中的 [[ubuntu-dns-resolver-configuration_zh|IV-I-02 Ubuntu 的 DNS 解析配置]]。IdM/FreeIPA 域需要的 DNS 记录见 [[freeipa-dns-records_zh|VI-E-02 FreeIPA DNS 记录]]。

## 1. 名称解析与路由是两件事

| 机制 | 回答的问题 | 详见 |
|---|---|---|
| 名称解析 | **哪个地址？** | 本篇 |
| 路由 | **从哪个接口出去，下一台设备是谁？** | [[routing-tables-and-route-selection_zh\|IV-C-01 路由表]] |

它们是两件独立的事，并不总是“先这个、后那个”：问别处 DNS 服务器的那个问题本身就要路由，程序可以重复使用记住的地址（**缓存**，cache），代理也可以替你查名字。路由器只认地址，从不认名字。

对一个典型的直接连接，程序先查名字，挑一个地址，再请操作系统去连接。如果每次查询都失败，就没法按名字连接。直接输入 IP 地址可以跳过查询，但 HTTPS 这类东西可能仍然需要正确的名字，用来检查网站的证书，以及区分共用一台服务器的几个网站。

## 2. DNS 做什么

DNS（Domain Name System，域名系统）让程序找到一个域名背后的 IP 地址。浏览器打开 `google.com` 时，先需要一个能发过去的地址，要么是刚从 DNS 拿到的，要么是之前记住的：

```text
域名 → DNS 解析结果 → 目标 IP → 向目标服务发送数据
```

一个名字可以有好几个地址，答案也可能变。DNS 不负责运送网站本身；它只回答“这个名字的地址是什么？”。

DNS 通常用 UDP 或 TCP 的 53 端口。**DNS 问题本身也是网络流量**：如果 DNS 服务器在另一个子网，这个问题也要经过网关，像别的包一样通过防火墙。所以并不是拿到 DNS 回答之后路由才“开始”；DNS 问题本身就需要路由。

## 3. Linux 应用怎样解析名字：NSS 与 hosts 文件

大多数 Linux 程序通过系统库（glibc）、用 `getaddrinfo()` 这样的函数查名字。对它们来说，`/etc/nsswitch.conf` 里的 `hosts:` 行说明去哪里查、按什么顺序、某个来源没答案时怎么办。这就是 **Name Service Switch（NSS）**。下面是一种可能的设置，不是每台机器都一样：

```conf
hosts: files dns
```

`files` 查 `/etc/hosts`，一份简单的本地名字和地址清单；`dns` 问 DNS。如果在 hosts 文件里找到了这个名字，查询通常就停在那里。别的系统会加上 `resolve`、`myhostname` 或 mDNS 模块（Ubuntu 默认的 `mdns4_minimal` 处理 `.local` 名字），方括号里的规则可以改变某个来源没答案时的做法。参见 [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html)。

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

本地记录对小实验环境很方便，但得手工保持更新。它们不能证明服务器是真的，也不会让连接变安全。自己带 DNS 查询的程序（比如用 DNS-over-HTTPS 的浏览器）可能完全跳过 NSS 和 `/etc/hosts`。

## 4. 选择 DNS 服务器：resolv.conf 与搜索域

`/etc/resolv.conf` 通常列出 DNS 服务器（`nameserver`）、搜索域（`search`）和几个选项。它常常由网络管理器写出来，也可能指向在本机上运行的一个小 DNS 帮手（**本地 stub 解析器**）。

- 经典的 glibc 查询按列出的顺序试服务器，一个没及时回答就重试或换下一个；`options rotate` 会改变这一点。
- 列出几个 DNS 服务器 **不是** 一条可靠的“先问内部的，名字不存在再问公共的”链。一个真正的“不存在”回答，通常不会被转去问下一个服务器。
- `NXDOMAIN` 意思是“这个名字不存在”。搜索列表仍然可能让它再试这个名字的其他写法，所以它不一定马上结束整个查询。
- 搜索后缀（`search`）和 `ndots` 选项影响会去试哪些名字。比如设了 `search example.com`，查 `node1` 时也可能去试 `node1.example.com`。末尾带一个点，比如 `node1.example.com.`，意思是“这就是完整的名字，什么都别加”。

参见 [resolv.conf(5)](https://man7.org/linux/man-pages/man5/resolv.conf.5.html)。

## 5. systemd-resolved

systemd-resolved 是许多现代 Linux 系统（包括 Ubuntu）上的 DNS 帮手。用了它之后：

- 每个接口可以有自己的域名，所以关于私有名字的问题会发给 VPN 或内部 DNS 服务器。
- `127.0.0.53` 通常是它在本机上的本地帮手，不是网络上一台真正的 DNS 服务器。
- `resolvectl status` 显示每个接口实际用的 DNS 服务器；不要直接覆盖它管着的文件。

参见 [systemd-resolved(8)](https://man7.org/linux/man-pages/man8/systemd-resolved.service.8.html)。

## 6. 检查名称解析

```bash
getent ahosts example.com        # 系统 NSS 的结果，即大多数应用看到的结果
dig example.com                  # 只查 DNS，结果可能与 NSS 不同
resolvectl status                # 仅在使用 systemd-resolved 时
resolvectl query example.com     # 通过 systemd-resolved 查询
```

`getent` 和 `dig` 可能都对，结果却不一样：`getent ahosts` 经过 NSS，可能先在 `/etc/hosts` 或 mDNS 里找到名字；`dig` 只问 DNS。查名字在整个排障顺序里处在哪一步，见[[linux-network-troubleshooting_zh#3. 按顺序缩小故障范围|IV-J-01 排障第 3 节]]。

## 7. 易错点

| 常见的误解 | 实际是怎样 |
|---|---|
| “先 DNS、再路由，顺序永远固定” | 它们是独立的；DNS 问题本身也要路由，程序还可能用缓存或代理 |
| “用 IP 连接，名字就无所谓了” | HTTPS 的证书检查和共用的网站服务器可能仍然需要正确的名字 |
| “设两个 DNS 服务器，内部那台不认识的名字会去问公共那台” | 一个真正的“不存在”通常就到此为止；主要是一台没回答时才试下一台 |
| “`127.0.0.53` 是我网络上的 DNS 服务器” | 它是 systemd-resolved 的本地帮手；`resolvectl status` 显示真正的服务器 |
| “`dig` 返回什么，程序看到的就是什么” | 程序经过 NSS，可能先在 `/etc/hosts` 或 mDNS 里找到名字；`getent ahosts` 显示系统看到的结果 |
| “写进 `/etc/hosts` 就让连接安全了” | 本地记录不能证明服务器是真的，有些程序还会跳过它们 |
