---
title: "IV.H.02 Ubuntu 的 DNS 解析配置"
unlisted: true
permalink: notes/linux_handbook/ubuntu_dns_resolver_configuration_zh
---

[[ubuntu-dns-resolver-configuration_en|IV.H.02 English]] · [[networking/site-networks/dns/index|IV.H.00 DNS]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

<!-- 合并自 Linux_DNS_Resolution.org（Org ID C28DE385-19F7-4B66-AB36-7A12DD2CF6DA）。 -->

本篇是 Ubuntu 名称解析的逐文件参考：经过 NSS、mDNS 和 systemd-resolved 的查询路径，每个配置文件的作用，如何检查与排错，以及如何永久修改 DNS 服务器。DNS 是什么、它与路由的关系，见 [[dns-and-name-resolution_zh|IV.H.01 DNS 与名称解析]]；路由、网关和 NAT 的整体关系见 [[network-overview_zh|IV.B.01 网络总览]]。

## 1. 一次查询的过程

```mermaid
flowchart LR
  APP["应用<br/>getaddrinfo()"] --> NSS["glibc NSS<br/>读取 /etc/nsswitch.conf 中的 'hosts:'"]
  NSS -->|"files"| H["/etc/hosts"]
  NSS -->|"mdns4_minimal"| M["通过 Avahi（mDNS）解析 *.local"]
  NSS -->|"dns"| R["/etc/resolv.conf → 127.0.0.53<br/>（systemd-resolved stub）"]
  R --> UP["上游 DNS 服务器<br/>（按接口 / VPN）"]
```

1. 使用系统解析器（`getaddrinfo()`）的应用，按 `/etc/nsswitch.conf` 中的 `hosts:` 行从左到右依次尝试各个来源。
2. 一个来源要么给出答案，要么说*找不到*，要么*不可用*。默认情况下，查询**成功即停止**，否则**继续**。
3. 方括号中的动作可以改变这一点：`[NOTFOUND=return]` 表示前一个来源说“找不到”时就停止。

Ubuntu 的默认行：

```conf
hosts: files mdns4_minimal [NOTFOUND=return] dns
```

即：先查 `/etc/hosts`；再用 mDNS 解析 `.local` 名称（如果 mDNS 说该 `.local` 名称不存在，就到此为止）；最后查 DNS。参见 [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html)。

## 2. 配置文件

| 文件 | 作用 |
|---|---|
| `/etc/nsswitch.conf` | `hosts:` 行 = 使用哪些来源、按什么顺序 |
| `/etc/hosts` | 静态的名称 → 地址映射：`IP 规范名 [别名…]`。适合本地覆盖和实验。自带解析器的应用可能忽略它，所以它不是可靠的网站屏蔽手段。 |
| `/etc/resolv.conf` | DNS 服务器、搜索域和选项。在 Ubuntu 上是指向 `/run/systemd/resolve/stub-resolv.conf` 的符号链接，其中服务器为 `127.0.0.53`。**自动生成：不要编辑。** |
| `/etc/networks` | 旧式的网络名表；不配置任何东西。 |

## 3. systemd-resolved

- `127.0.0.53` 是 resolved 的本地 **stub** 解析器。真正的上游服务器用 `resolvectl status` 查看。
- resolved 按域名把每个查询发往对应接口的 DNS 服务器，只在 VPN 内有效的名称就是这样解析的。
- 它自己也会根据 `/etc/hosts` 作答。
- 如果 `/etc/resolv.conf` 链接到的是 `/run/systemd/resolve/resolv.conf`，程序就会绕过 stub，直接与上游服务器通信。
- `.local` 保留给 mDNS；做 DNS 测试时请用 `example.com` 或你真实的域名。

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

| 工具 | 测试的路径 |
|---|---|
| `getent ahosts` | 完整的 NSS 路径，包括 `/etc/hosts` 和 mDNS：应用看到的结果 |
| `resolvectl query` | 只经过 systemd-resolved |
| `dig` | 只查 DNS：跳过 `/etc/hosts` 和 mDNS |

- 因此 `getent` 和 `dig` 的结果不同可能是完全正常的。使用 DNS-over-HTTPS 的浏览器则完全绕过系统解析器。
- `1.1.1.1` 这样的公共服务器无法解析私有的、只在 VPN 内有效的名称。
- `dig` 来自 `bind9-dnsutils` 软件包。

## 5. 永久修改 DNS 服务器

要配置网络管理器，而不是 `/etc/resolv.conf`。使用 NetworkManager（Ubuntu 桌面）时：

```bash
nmcli connection show                                       # 找到连接名
nmcli connection modify "CONNECTION" ipv4.dns "1.1.1.1 9.9.9.9" ipv4.ignore-auto-dns yes
nmcli connection up "CONNECTION"
```

在服务器上，在 Netplan 的 YAML 中设置 `nameservers:`，然后执行 `sudo netplan apply`。
