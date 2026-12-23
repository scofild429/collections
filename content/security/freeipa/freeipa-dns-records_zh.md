---
title: "VI-E-02 FreeIPA DNS 记录"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_dns_records_zh
---

[[freeipa-dns-records_en|VI-E-02 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

IdM 最依赖的就是 DNS，也就是互联网的电话簿：Kerberos 和证书把身份绑在主机名上，客户端靠 **SRV 记录**（写着“这个服务在那台服务器上”的 DNS 条目）找到服务器。

这一篇列出 IdM 需要的每一条记录，演示怎样在我们外部的 PowerDNS 服务器上发布它们（也介绍其他办法），以及怎样检查。用 IdM 集成 DNS 服务器的部署，看第 9 节。一般的名字解析（解析器、区域、`dig`）见 [[dns-and-name-resolution_zh|IV-I-01 DNS 与名称解析]]。

我们的域是这样的：区域 `idm.example.com` 在机构的 PowerDNS 服务器 `dns01.example.com` 上；DNS 解析器是 `192.168.1.10` 和 `192.168.1.11`；IdM 服务器 `ipa01/02/03` 的地址分别是 `192.168.1.50/51/52`。

## 1. IdM 需要 DNS 提供什么

| 记录 | 示例 | 谁用 | 为什么 |
|---|---|---|---|
| 每台主机的 A + PTR | `ipa01` → `192.168.1.50`，`50` → `ipa01.idm.example.com.` | 安装程序、Kerberos、TLS | 服务名（`host/…`、`HTTP/…`、`ldap/…`）和证书 SAN 都由完整名字构成；正向（名字到地址）和反向（地址到名字）的解析结果必须一致 |
| `_ldap._tcp`、`_kerberos._tcp/_udp`、`_kerberos-master._tcp/_udp`、`_kpasswd._tcp/_udp` SRV | `0 100 389 ipa01.idm.example.com.` | `ipa-client-install`、SSSD、Kerberos 库、副本 | 查出有哪些服务器，这样客户端里不用写死任何服务器名 |
| `_kerberos` TXT | `"IDM.EXAMPLE.COM"` | Kerberos 库 | 把 DNS 域和领域（realm）对应起来 |
| `ipa-ca` A（每台 CA 服务器一条） | `ipa-ca` → `.50`、`.51`、`.52` | 所有检查证书的程序、ACME 客户端 | 每张签发证书里的 OCSP 和 CRL 地址，以及 ACME 目录 |
| `_ntp._udp` SRV（可选） | `0 100 123 ntp1.example.com.` | 没加 `--ntp-server` 的安装程序 | 找到时间来源 |

```mermaid
sequenceDiagram
    participant C as 客户端（SSSD / kinit）
    participant D as DNS（PowerDNS）
    participant S as IdM 服务器
    C->>D: SRV _kerberos._udp.idm.example.com ?
    D-->>C: ipa01、ipa02、ipa03（端口 88）
    C->>D: A ipa02.idm.example.com ?
    D-->>C: 192.168.1.51
    C->>S: 向 ipa02:88 发送 Kerberos AS-REQ
    Note over C,S: 如果 ipa02 没有响应，客户端尝试下一个 SRV 目标
```

## 2. 集成 DNS 还是外部 DNS

| | 集成 DNS（`--setup-dns`） | 外部 DNS（我们的选择） |
|---|---|---|
| SRV、TXT 和 `ipa-ca` 记录 | 随服务器增减，自动创建并保持最新 | 由你发布；每次加减服务器都要再发布一次 |
| 客户端自己更新记录 | `ipa-client-install --enable-dns-updates` 可用（GSS-TSIG） | 只有你的 DNS 接受来自 IdM 机器的 GSS-TSIG 更新时才行；否则在装机时创建 A/PTR |
| 你需要 | 一个交给 IdM 的区域（比如从 `example.com` 交出来的 `idm.example.com`） | 有人能往现有区域里加记录 |
| 不适合 | 通用 DNS：没有视图，高级功能很少 | – |

如果有一个子域已经委派给你，就用集成 DNS；如果机构的 DNS 团队必须掌管所有记录，就用外部 DNS。**绝不要让两者同时服务同一个区域。**集成 DNS 可以以后再加到服务器上，但加上之后就去不掉了（第 9 节）。

## 3. 主机记录：A 与 PTR

每台 IdM 服务器和每台客户端在安装或注册**之前**，都需要它的 A 记录（名字 → 地址）和 PTR 记录（地址 → 名字）。

| 区域 | 类型 | 内容 |
|---|---|---|
| `idm.example.com` | 名字到地址 | 服务器和客户端的 A 记录；IdM 的 SRV 和 TXT 记录；`ipa-ca` A 记录（第 5 节） |
| `1.168.192.in-addr.arpa` | 地址到名字（每个 /24 一个） | 每个 IP 地址恰好一条 PTR |

如果 `idm.example.com` 是一个单独的区域，父区域 `example.com` 需要一条指向它的 NS 记录（委派，delegation），而且解析器必须能查到它。如果 DNS 团队把这些名字留在 `example.com` 里，下面命令中的区域就改用 `example.com`。`192.168.1.0/24` 之外的客户端，需要在它自己的反向区域里有 PTR。

| 主机 | `idm.example.com` 中的 A | `1.168.192.in-addr.arpa` 中的 PTR |
|---|---|---|
| ipa01 | `ipa01` → `192.168.1.50` | `50` → `ipa01.idm.example.com.` |
| ipa02 | `ipa02` → `192.168.1.51` | `51` → `ipa02.idm.example.com.` |
| ipa03 | `ipa03` → `192.168.1.52` | `52` → `ipa03.idm.example.com.` |
| k8s-cp01、k8s-w01、k8s-w02 | `.61`、`.62`、`.63` | `61`、`62`、`63` |
| ws01 | 如果是固定地址，`.100` | `100` |

**PowerDNS Authoritative 5.x**（`pdnsutil rrset …`，用绝对名字）。在 PowerDNS 服务器上运行：

```bash
pdnsutil rrset replace idm.example.com ipa01.idm.example.com A 3600 192.168.1.50
pdnsutil rrset replace 1.168.192.in-addr.arpa 50.1.168.192.in-addr.arpa PTR 3600 ipa01.idm.example.com.
```

**PowerDNS Authoritative 4.x**（`replace-rrset`，名字相对于区域）：

```bash
pdnsutil replace-rrset idm.example.com ipa01 A 3600 192.168.1.50
pdnsutil replace-rrset 1.168.192.in-addr.arpa 50 PTR 3600 ipa01.idm.example.com.
```

`replace` 设置的是整个记录集，所以再跑一次也安全。`pdnsutil --version`（或 `pdns_server --version`）会告诉你该用哪种写法。

在任意一台机器上检查：

```bash
dig +short ipa01.idm.example.com A                       # 192.168.1.50
dig +short -x 192.168.1.50                               # ipa01.idm.example.com.
dig @dns01.example.com +short ipa01.idm.example.com A    # 直接询问权威服务器
```

## 4. 规则

- 每个 IP **恰好一条 PTR**，给出完整名字。如果一个 IP 有多个 PTR 名字，httpd 和 IdM 的其他部分会出现难以预料的行为。
- **绝不要**为 `ipa-ca` 建 PTR 记录：它会让以后的副本安装失败。
- `ipa-ca` 必须指向**每一台** CA 服务器。
- 不要在 `idm.example.com` 里发布别的系统（比如一个 AD 域）的 `_kerberos` 或 `_ldap` SRV 记录。
- IdM 域由好几段组成（`idm.example.com`），绝不能是 `.lab` 这种只有一段的。
- 还在加减服务器的时候，TTL（别人可以缓存一条记录多久）用 3600 秒或更短。

## 5. 系统记录：SRV、TXT 与 ipa-ca

### 5.1 获取记录

- 第一次安装之后：`/tmp/ipa.system.records.*.db`（区域文件格式的行）。
- 也可以随时按**当前**的服务器生成。这样更好，因为它包括此后加上或移除的每一台服务器：

```bash
kinit admin
ipa dns-update-system-records --dry-run                                 # 打印记录
ipa dns-update-system-records --dry-run --out ipa-records.nsupdate      # 同样的内容，nsupdate 格式
```

一定要用 `--dry-run`：没有集成 DNS 时，IdM 没有自己的区域可以更新。隐藏副本是故意不列进来的（[[freeipa-replicas-and-topology_zh|VI-E-04 副本]]）。

### 5.2 三台服务器时的目标状态

短名字都在 `idm.example.com.` 下面。IdM 建议的 TTL 是 86400；我们用 3600。

```text
$ORIGIN idm.example.com.
$TTL 3600
ipa01                   IN A     192.168.1.50
ipa02                   IN A     192.168.1.51
ipa03                   IN A     192.168.1.52
ipa-ca                  IN A     192.168.1.50      ; 每台 CA 服务器一条 A 记录
ipa-ca                  IN A     192.168.1.51
ipa-ca                  IN A     192.168.1.52
_kerberos               IN TXT   "IDM.EXAMPLE.COM"
_ldap._tcp              IN SRV   0 100 389 ipa01.idm.example.com.
_ldap._tcp              IN SRV   0 100 389 ipa02.idm.example.com.
_ldap._tcp              IN SRV   0 100 389 ipa03.idm.example.com.
_kerberos._tcp          IN SRV   0 100 88  ipa01.idm.example.com.
_kerberos._tcp          IN SRV   0 100 88  ipa02.idm.example.com.
_kerberos._tcp          IN SRV   0 100 88  ipa03.idm.example.com.
_kerberos._udp          IN SRV   0 100 88  ipa01.idm.example.com.
_kerberos._udp          IN SRV   0 100 88  ipa02.idm.example.com.
_kerberos._udp          IN SRV   0 100 88  ipa03.idm.example.com.
_kerberos-master._tcp   IN SRV   0 100 88  ipa01.idm.example.com.
_kerberos-master._tcp   IN SRV   0 100 88  ipa02.idm.example.com.
_kerberos-master._tcp   IN SRV   0 100 88  ipa03.idm.example.com.
_kerberos-master._udp   IN SRV   0 100 88  ipa01.idm.example.com.
_kerberos-master._udp   IN SRV   0 100 88  ipa02.idm.example.com.
_kerberos-master._udp   IN SRV   0 100 88  ipa03.idm.example.com.
_kpasswd._tcp           IN SRV   0 100 464 ipa01.idm.example.com.
_kpasswd._tcp           IN SRV   0 100 464 ipa02.idm.example.com.
_kpasswd._tcp           IN SRV   0 100 464 ipa03.idm.example.com.
_kpasswd._udp           IN SRV   0 100 464 ipa01.idm.example.com.
_kpasswd._udp           IN SRV   0 100 464 ipa02.idm.example.com.
_kpasswd._udp           IN SRV   0 100 464 ipa03.idm.example.com.

$ORIGIN 1.168.192.in-addr.arpa.
50                      IN PTR   ipa01.idm.example.com.
51                      IN PTR   ipa02.idm.example.com.
52                      IN PTR   ipa03.idm.example.com.
; ipa-ca 没有 PTR
```

以 `--dry-run` 的输出为准：如果它和这份清单不一样，就发布它打印出来的内容。第一次安装刚结束时，文件里只有 `ipa01`。

## 6. 用 PowerDNS（`pdnsutil`）发布

在 PowerDNS 服务器上运行。脚本把每个记录集整个替换掉，所以每次服务器有变化时再跑一次都是安全的。`SERVERS` 和 `CA_IPS` 要和 `--dry-run` 的输出保持一致。

```bash
Z=idm.example.com
TTL=3600
SERVERS="ipa01 ipa02 ipa03"                          # 客户端可以使用的 IdM 服务器（不含隐藏副本）
CA_IPS="192.168.1.50 192.168.1.51 192.168.1.52"      # 所有 CA 服务器

rr() { pdnsutil rrset replace "$Z" "$1.$Z" "${@:2}"; }    # PowerDNS 5.x：绝对名称
# rr() { pdnsutil replace-rrset "$Z" "$1" "${@:2}"; }     # PowerDNS 4.x：相对于区域的名称

srv() {   # srv OWNER PORT -> 每台服务器一条 SRV 记录
  local owner=$1 port=$2 s c=()
  for s in $SERVERS; do c+=("0 100 $port $s.$Z."); done
  rr "$owner" SRV "$TTL" "${c[@]}"
}

srv _ldap._tcp            389
srv _kerberos._tcp         88
srv _kerberos._udp         88
srv _kerberos-master._tcp  88
srv _kerberos-master._udp  88
srv _kpasswd._tcp         464
srv _kpasswd._udp         464
rr _kerberos TXT "$TTL" '"IDM.EXAMPLE.COM"'
rr ipa-ca    A   "$TTL" $CA_IPS

pdnsutil zone check "$Z"              # 4.x：pdnsutil check-zone "$Z"
pdnsutil zone increase-serial "$Z"    # 4.x：pdnsutil increase-serial "$Z"；仅当有辅助服务器传输该区域时需要
```

如果区域用 DNSSEC 签了名，还要运行 `pdnsutil zone rectify "$Z"`（4.x：`rectify-zone`）。

## 7. 用 `nsupdate` 发布，或交给 DNS 团队

**`nsupdate`（RFC 2136 动态更新）。**当 DNS 服务器接受用 TSIG 签名的更新时用它（BIND；PowerDNS 要有 `dnsupdate=yes`，以及 DNS 团队按区域设的更新权限）。生成的文件已经包含删除并重新添加每个记录集的命令，只缺目标服务器这一行：

```bash
kinit admin
ipa dns-update-system-records --dry-run --out ipa-records.nsupdate
sed -i '1i server dns01.example.com' ipa-records.nsupdate
nsupdate -k /etc/idm-dnsupdate.key ipa-records.nsupdate      # DNS 团队提供的 TSIG 密钥文件
```

机器的 A 和 PTR 记录不在这个文件里（第 3 节）。

**交给 DNS 团队。**把 `--dry-run` 的输出（区域文件格式）、第 3 节的 A/PTR 表和第 4 节的规则发给他们。

## 8. 验证，以及何时重新发布

```bash
dig +short SRV _ldap._tcp.idm.example.com          # 每台服务器一行
dig +short SRV _kerberos._udp.idm.example.com
dig +short TXT _kerberos.idm.example.com           # "IDM.EXAMPLE.COM"
dig +short ipa-ca.idm.example.com                  # 每台 CA 服务器
dig +short -x 192.168.1.51                         # ipa02.idm.example.com.
sudo ipa-healthcheck --source ipahealthcheck.ipa.idns --output-type human   # 所有预期记录都能解析
```

在这些事之后**再发布一次**：装上或移除一台服务器、给某台服务器加上或去掉 CA 角色、改了某台服务器的 IP 地址。客户端在下一次查 SRV 时就会拿到变化，客户端上什么都不用改（[[freeipa-replicas-and-topology_zh|VI-E-04 副本与拓扑]]）。

## 9. 集成 DNS

这一节适用于由 IdM 运行 DNS 的部署（安装见[[freeipa-server-installation_zh#8.1 集成 DNS|VI-E-03 服务器安装第 8.1 节]]）。区域存在 LDAP 里（`bind-dyndb-ldap`），所以每个改动一复制过去，每台 IdM DNS 服务器就都能看到。IdM 也会自己让 SRV 记录保持最新。

### 9.1 安装之前

检查每台上游 DNS 服务器（转发器，forwarder）支不支持 EDNS0；如果要保留 DNSSEC 检查，还要支持 DNSSEC：

```bash
dig @192.168.1.10 . SOA              # status: NOERROR 且有 "ra" 标志
dig +dnssec @192.168.1.10 . SOA      # DNSSEC：有 "do" 标志，ANSWER 段中有 RRSIG
```

IdM DNS 服务器默认打开 DNSSEC 检查。如果转发器不支持 DNSSEC（内部解析器常常这样），安装时加 `--no-dnssec-validation`。以后要改，这个设置是 `/etc/named/ipa-options-ext.conf` 里的 `dnssec-validation`；在 Rocky 10 上 `dnssec-enable no;` 已经没有了，但 `dnssec-validation no;` 仍然有效。

### 9.2 安装之后

1. **委派区域。**在父区域 `example.com` 里为 `idm.example.com` 加一条指向 `ipa01.idm.example.com.` 的 NS 记录，再加一条配套的 A 记录（胶水记录，glue）。每台拿到 DNS 角色的 IdM 服务器都要重复一遍；移除一台服务器时，也删掉它的 NS 记录。
2. **发布时间来源**，让以后的副本和客户端找得到：

```bash
kinit admin
ipa dnsrecord-add idm.example.com _ntp._udp --srv-rec="0 100 123 ntp1.example.com."
```

### 9.3 日常命令

```bash
# 区域和记录
ipa dnszone-find
ipa dnszone-show idm.example.com
ipa dnsrecord-add idm.example.com node01 --a-rec=192.168.1.71 --a-create-reverse
ipa dnsrecord-add idm.example.com www --cname-rec=web01.idm.example.com.
ipa dnsrecord-find idm.example.com node01
ipa dnsrecord-del idm.example.com node01 --a-rec=192.168.1.71
ipa dnszone-add 2.168.192.in-addr.arpa.                # 另一个反向区域
ipa dnszone-mod idm.example.com --dynamic-update=TRUE  # 接受客户端的 GSS-TSIG 更新

# 转发
ipa dnsconfig-mod --forwarder=192.168.1.10 --forward-policy=only                     # 全局转发器
ipa dnsserver-mod ipa02.idm.example.com --forwarder=192.168.1.11                     # 按服务器设置转发器
ipa dnsforwardzone-add corp.example.com --forwarder=10.0.0.53 --forward-policy=only  # 条件转发

# 让服务记录与拓扑保持一致
ipa dns-update-system-records
```

- **给已有服务器加上 DNS 角色**：`sudo dnf install ipa-server-dns && sudo ipa-dns-install`（会问转发器和反向区域）。没有卸载：要从一台服务器上去掉 DNS，只能让这台服务器退役再重装。
- **DNS 位置**（`ipa location-add`、`ipa server-mod --location=`）让每个站点的客户端优先用附近的服务器。
- **加密 DNS**（DNS over TLS）是一个安装选项：见[[freeipa-server-installation_zh#8.6 加密 DNS（DNS over TLS）|VI-E-03 服务器安装第 8.6 节]]。
- **日志：**`journalctl -u named`；打开调试日志时还有 `/var/named/data/named.run`。

## 10. 参考资料

- PowerDNS：[pdnsutil（5.x）](https://doc.powerdns.com/authoritative/manpages/pdnsutil.1.html)；4.x 语法见 [4.9 手册页](https://github.com/PowerDNS/pdns/blob/rel/auth-4.9.x/docs/manpages/pdnsutil.1.rst)。
- Red Hat Enterprise Linux 10 文档，*Installing Identity Management*（主机名和 DNS 要求、外部 DNS 所需的记录）与 *Working with DNS in Identity Management*：[docs.redhat.com，RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)。
