---
title: "IV-I-02 Ubuntu DNS 解析配置"
unlisted: true
permalink: notes/linux_handbook/ubuntu_dns_resolver_configuration_zh
---

[[ubuntu-dns-resolver-configuration_en|IV-I-02 English]] · [[networking/dns/index|IV-I DNS]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

<!-- 合并自 Linux_DNS_Resolution.org（Org ID C28DE385-19F7-4B66-AB36-7A12DD2CF6DA）。 -->

这一篇一个文件一个文件地讲 Ubuntu 怎样把名字变成地址。它讲一次查询经过 NSS、mDNS 和 systemd-resolved 的路线、每个设置文件做什么、怎样检查和排错，以及怎样修改 DNS 服务器，让改动保持下去。DNS 是什么、它与路由的关系，见 [[dns-and-name-resolution_zh|IV-I-01 DNS 与名称解析]]；路由、网关和 NAT 的整体关系见 [[network-overview_zh|IV-A-01 网络总览]]。

## 1. 一次查询的过程

```mermaid
flowchart LR
  APP["应用<br/>getaddrinfo()"] --> NSS["glibc NSS<br/>读取 /etc/nsswitch.conf 中的 'hosts:'"]
  NSS -->|"files"| H["/etc/hosts"]
  NSS -->|"mdns4_minimal"| M["通过 Avahi（mDNS）解析 *.local"]
  NSS -->|"dns"| R["/etc/resolv.conf → 127.0.0.53<br/>（systemd-resolved stub）"]
  R --> UP["上游 DNS 服务器<br/>（按接口 / VPN）"]
```

1. 使用系统查询函数（`getaddrinfo()`）的程序，按 `/etc/nsswitch.conf` 里的 `hosts:` 行，从左到右依次试每个来源。
2. 每个来源要么给出答案，要么说 *找不到*，要么 *不可用*。默认情况下，查询 **拿到答案就停**，否则 **接着往下**。
3. 方括号里的规则可以改变这一点：`[NOTFOUND=return]` 表示它前面那个来源说“找不到”时就停下。

Ubuntu 的默认行：

```conf
hosts: files mdns4_minimal [NOTFOUND=return] dns
```

也就是：先查 `/etc/hosts`；然后对 `.local` 名字用 mDNS（在本地网络上查询），如果 mDNS 说这个 `.local` 名字不存在，就到此为止；最后查 DNS。参见 [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html)。

## 2. 配置文件

| 文件 | 作用 |
|---|---|
| `/etc/nsswitch.conf` | `hosts:` 行 = 使用哪些来源、按什么顺序 |
| `/etc/hosts` | 一份固定的名字和地址清单：`IP 规范名 [别名…]`。适合本地临时覆盖和做实验。自己带查询功能的程序可能不理它，所以它不是屏蔽网站的可靠办法。 |
| `/etc/resolv.conf` | DNS 服务器、搜索域和选项。在 Ubuntu 上它是一个快捷方式（符号链接），指向 `/run/systemd/resolve/stub-resolv.conf`，里面写的服务器是 `127.0.0.53`。**它是自动写出来的：不要编辑。** |
| `/etc/networks` | 一张旧的网络名字表；它不设置任何东西。 |

## 3. systemd-resolved

- `127.0.0.53` 是 resolved 在本机上的本地帮手（**stub** 解析器）。`resolvectl status` 列出它背后真正的 DNS 服务器。
- resolved 按域名把每个问题发给对应接口的 DNS 服务器。只在 VPN 里存在的名字就是这样查到的。
- 它自己也会用 `/etc/hosts` 回答。
- 如果 `/etc/resolv.conf` 指向的是 `/run/systemd/resolve/resolv.conf`，程序就会跳过这个帮手，直接和真正的服务器说话。
- `.local` 是留给 mDNS 的；测试 DNS 时用 `example.com` 或你真实的域名。

参见 [systemd-resolved(8)](https://www.man7.org/linux/man-pages/man8/systemd-resolved.service.8.html)。

## 4. 检查与排错

```bash
grep '^hosts:' /etc/nsswitch.conf
readlink -f /etc/resolv.conf
resolvectl status                        # 各接口的上游 DNS

getent ahosts example.com                # 完整的系统路径（NSS）：应用看到的结果
resolvectl query example.com             # 经过 systemd-resolved
dig example.com                          # 向配置的服务器发出原始 DNS 查询
dig @1.1.1.1 example.com                 # 直接问公共服务器（绕过本地/VPN 的 DNS）
sudo resolvectl flush-caches             # 清空 resolved 的缓存
```

| 工具 | 测的是哪条路线 |
|---|---|
| `getent ahosts` | 完整的 NSS 路线，包括 `/etc/hosts` 和 mDNS：程序看到的结果 |
| `resolvectl query` | 只经过 systemd-resolved |
| `dig` | 只查 DNS：跳过 `/etc/hosts` 和 mDNS |

- 所以 `getent` 和 `dig` 可能都对，结果却不一样。用 DNS-over-HTTPS 的浏览器则完全跳过系统的查询。
- 像 `1.1.1.1` 这样的公共服务器查不到只在 VPN 里存在的私有名字。
- `dig` 来自 `bind9-dnsutils` 软件包。

## 5. 永久修改 DNS 服务器

在网络管理器里改设置，而不是改 `/etc/resolv.conf`（它会被覆盖）。用 NetworkManager（Ubuntu 桌面）时：

```bash
nmcli connection show                                       # 找到连接名
nmcli connection modify "CONNECTION" ipv4.dns "1.1.1.1 9.9.9.9" ipv4.ignore-auto-dns yes
nmcli connection up "CONNECTION"
```

在服务器上，在 Netplan 设置文件（YAML）里设置 `nameservers:`，然后运行 `sudo netplan apply`。
