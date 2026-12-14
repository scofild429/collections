---
title: "VI.E.02 FreeIPA DNS 记录：外部 PowerDNS 与集成 DNS"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_dns_records_zh
---

[[freeipa-dns-records_en|VI.E.02 English]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

IdM 对 DNS 的依赖超过对其他任何东西：Kerberos 和证书把身份绑定到主机名上，客户端通过 SRV 记录找到服务器。本篇列出 IdM 需要的每一条记录，说明如何在我们的外部 PowerDNS 服务器上发布它们（以及其他方式），并如何验证。第 9 节介绍使用集成 DNS 服务器的部署。一般的名称解析（解析器、区域、`dig`）见 [[dns-and-name-resolution_zh|IV.H.01 DNS 与名称解析]]。

我们的域：区域 `idm.example.com` 位于机构的 PowerDNS 服务器 `dns01.example.com` 上，解析器为 `192.168.1.10` 和 `192.168.1.11`，IdM 服务器 `ipa01/02/03` = `192.168.1.50/51/52`。

## 1. IdM 需要 DNS 提供什么

| 记录 | 示例 | 谁使用 | 为什么 |
|---|---|---|---|
| 每台主机的 A + PTR | `ipa01` → `192.168.1.50`，`50` → `ipa01.idm.example.com.` | 安装程序、Kerberos、TLS | 服务主体（`host/…`、`HTTP/…`、`ldap/…`）和证书 SAN 都由 FQDN 构成；正向和反向必须一致 |
| `_ldap._tcp`、`_kerberos._tcp/_udp`、`_kerberos-master._tcp/_udp`、`_kpasswd._tcp/_udp` SRV | `0 100 389 ipa01.idm.example.com.` | `ipa-client-install`、SSSD、Kerberos 库、副本 | 发现有哪些服务器，客户端上无需写死服务器名 |
| `_kerberos` TXT | `"IDM.EXAMPLE.COM"` | Kerberos 库 | 把 DNS 域映射到领域 |
| `ipa-ca` A（每台 CA 服务器一条） | `ipa-ca` → `.50`、`.51`、`.52` | 所有证书使用者、ACME 客户端 | 每张签发证书中的 OCSP 和 CRL URL，以及 ACME 目录 |
| `_ntp._udp` SRV（可选） | `0 100 123 ntp1.example.com.` | 未指定 `--ntp-server` 的安装程序 | 查找时间源 |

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
| SRV、TXT 和 `ipa-ca` 记录 | 随服务器增减自动创建并保持最新 | 由你发布，拓扑每次变化都要重新发布 |
| 客户端动态更新 | `ipa-client-install --enable-dns-updates` 可用（GSS-TSIG） | 只有你的 DNS 接受来自 IdM 主机的 GSS-TSIG 更新时才行；否则在交付主机时创建 A/PTR |
| 前提 | 一个委派给 IdM 的区域（例如从 `example.com` 委派的 `idm.example.com`） | 有人能在现有区域中添加记录 |
| 不适合 | 通用 DNS：没有视图，高级功能有限 | – |

如果你拥有一个委派的子域，就用集成 DNS；如果组织的 DNS 团队必须掌管所有记录，就用外部 DNS。**绝不要让两者同时服务同一个区域。** 集成 DNS 之后可以添加到服务器上，但永远不能移除（见第 9 节）。

## 3. 主机记录：A 与 PTR

每台 IdM 服务器和每台客户端在安装或注册**之前**都需要自己的 A 和 PTR 记录。

| 区域 | 类型 | 内容 |
|---|---|---|
| `idm.example.com` | 正向 | 服务器和客户端的 A 记录；IdM 的 SRV 和 TXT 记录；`ipa-ca` A 记录（见第 5 节） |
| `1.168.192.in-addr.arpa` | 反向（每个 /24 一个） | 每个 IP 地址恰好一条 PTR |

如果 `idm.example.com` 是单独的区域，父区域 `example.com` 需要为它做 NS 委派，并且解析器必须能解析它。如果 DNS 团队把这些名字放在 `example.com` 内，下面命令中的区域就改用 `example.com`。`192.168.1.0/24` 之外的客户端需要在它自己的反向区域中有 PTR。

| 主机 | `idm.example.com` 中的 A | `1.168.192.in-addr.arpa` 中的 PTR |
|---|---|---|
| ipa01 | `ipa01` → `192.168.1.50` | `50` → `ipa01.idm.example.com.` |
| ipa02 | `ipa02` → `192.168.1.51` | `51` → `ipa02.idm.example.com.` |
| ipa03 | `ipa03` → `192.168.1.52` | `52` → `ipa03.idm.example.com.` |
| k8s-cp01、k8s-w01、k8s-w02 | `.61`、`.62`、`.63` | `61`、`62`、`63` |
| ws01 | 如为静态则 `.100` | `100` |

**PowerDNS Authoritative 5.x**（`pdnsutil rrset …`，使用绝对名称），在 PowerDNS 服务器上：

```bash
pdnsutil rrset replace idm.example.com ipa01.idm.example.com A 3600 192.168.1.50
pdnsutil rrset replace 1.168.192.in-addr.arpa 50.1.168.192.in-addr.arpa PTR 3600 ipa01.idm.example.com.
```

**PowerDNS Authoritative 4.x**（`replace-rrset`，名称相对于区域）：

```bash
pdnsutil replace-rrset idm.example.com ipa01 A 3600 192.168.1.50
pdnsutil replace-rrset 1.168.192.in-addr.arpa 50 PTR 3600 ipa01.idm.example.com.
```

`replace` 设置整个记录集，所以重复运行是安全的。`pdnsutil --version`（或 `pdns_server --version`）可以告诉你适用哪种语法。

在任意主机上验证：

```bash
dig +short ipa01.idm.example.com A                       # 192.168.1.50
dig +short -x 192.168.1.50                               # ipa01.idm.example.com.
dig @dns01.example.com +short ipa01.idm.example.com A    # 直接询问权威服务器
```

## 4. 规则

- 每个 IP **恰好一条 PTR**，返回 FQDN。多个 PTR 名称会让 httpd 和其他 IdM 组件行为不可预测。
- **绝不要**为 `ipa-ca` 创建 PTR 记录：它会导致之后的副本安装失败。
- `ipa-ca` 必须解析到**每一台** CA 服务器。
- 不要在 `idm.example.com` 中发布其他系统（例如 AD 域）的 `_kerberos` 或 `_ldap` SRV 记录。
- IdM 域由多个标签组成（`idm.example.com`），绝不能是 `.lab` 这样的单标签。
- 拓扑仍在变化时，TTL 用 3600 秒或更短。

## 5. 系统记录：SRV、TXT 与 ipa-ca

### 5.1 获取记录

- 第一次安装之后：`/tmp/ipa.system.records.*.db`（区域文件格式的行）。
- 任何时候，针对**当前**拓扑（推荐，因为它反映了此后添加或移除的每台服务器）：

```bash
kinit admin
ipa dns-update-system-records --dry-run                                 # 打印记录
ipa dns-update-system-records --dry-run --out ipa-records.nsupdate      # 同样的内容，nsupdate 格式
```

始终使用 `--dry-run`：没有集成 DNS 时，IdM 没有自己的区域可更新。隐藏副本被有意排除在外（见[[freeipa-replicas-and-topology_zh|VI.E.04 副本]]）。

### 5.2 三台服务器时的目标状态

相对名称位于 `idm.example.com.` 之下。IdM 生成的 TTL 是 86400；我们使用 3600。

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

以 `--dry-run` 的输出为准：如果它与这份清单不同，就发布它打印的内容。第一次安装刚结束时，文件中只有 `ipa01`。

## 6. 用 PowerDNS（`pdnsutil`）发布

在 PowerDNS 服务器上执行。脚本整体替换每个记录集，所以每次拓扑变化后重新运行都是安全的。让 `SERVERS` 和 `CA_IPS` 与 `--dry-run` 的输出保持一致。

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

如果区域启用了 DNSSEC 签名，还要运行 `pdnsutil zone rectify "$Z"`（4.x：`rectify-zone`）。

## 7. 用 `nsupdate` 发布，或交给 DNS 团队

**`nsupdate`（RFC 2136 动态更新）。** 当 DNS 服务器接受 TSIG 签名的更新时使用（BIND；PowerDNS 需要 `dnsupdate=yes` 以及 DNS 团队设置的按区域更新权限）。生成的文件已经包含删除并重新添加每个记录集的指令，只缺目标服务器：

```bash
kinit admin
ipa dns-update-system-records --dry-run --out ipa-records.nsupdate
sed -i '1i server dns01.example.com' ipa-records.nsupdate
nsupdate -k /etc/idm-dnsupdate.key ipa-records.nsupdate      # DNS 团队提供的 TSIG 密钥文件
```

主机的 A 和 PTR 记录不在这个文件中（见第 3 节）。

**交给 DNS 团队。** 把 `--dry-run` 的输出（区域文件语法）、第 3 节的 A/PTR 表格以及第 4 节的规则发给他们。

## 8. 验证，以及何时重新发布

```bash
dig +short SRV _ldap._tcp.idm.example.com          # 每台服务器一行
dig +short SRV _kerberos._udp.idm.example.com
dig +short TXT _kerberos.idm.example.com           # "IDM.EXAMPLE.COM"
dig +short ipa-ca.idm.example.com                  # 每台 CA 服务器
dig +short -x 192.168.1.51                         # ipa02.idm.example.com.
sudo ipa-healthcheck --source ipahealthcheck.ipa.idns --output-type human   # 所有预期记录都能解析
```

在以下情况之后**重新发布**：安装或移除服务器、在某台服务器上添加或移除 CA 角色、修改服务器的 IP 地址。客户端在下一次 SRV 查询时就会得到变化，无需重新配置（见[[freeipa-replicas-and-topology_zh|VI.E.04 副本与拓扑]]）。

## 9. 集成 DNS

适用于让 IdM 运行 DNS 的部署（安装见[[freeipa-server-installation_zh#8.1 集成 DNS|VI.E.03 服务器安装第 8.1 节]]）。区域存放在 LDAP 中（`bind-dyndb-ldap`），因此每台 IdM DNS 服务器都通过复制看到每一个变化，IdM 也自己维护 SRV 记录。

**安装之前**，检查每个转发器是否支持 EDNS0，如果保持验证开启，还要支持 DNSSEC：

```bash
dig @192.168.1.10 . SOA              # status: NOERROR 且有 "ra" 标志
dig +dnssec @192.168.1.10 . SOA      # DNSSEC：有 "do" 标志，ANSWER 段中有 RRSIG
```

IdM DNS 服务器默认开启 DNSSEC 验证。如果转发器不支持 DNSSEC（内部解析器很常见），安装时加 `--no-dnssec-validation`。之后该设置是 `/etc/named/ipa-options-ext.conf` 中的 `dnssec-validation`；在 Rocky 10 上 `dnssec-enable no;` 已不存在，但 `dnssec-validation no;` 仍然有效。

**安装之后：**

1. **委派区域。** 在父区域 `example.com` 中为 `idm.example.com` 添加指向 `ipa01.idm.example.com.` 的 NS 记录以及胶水 A 记录。每台获得 DNS 角色的 IdM 服务器都要重复一遍；移除服务器时也要删除它的 NS 记录。
2. **发布 NTP 时间源**，让之后的副本和客户端能找到它：

```bash
kinit admin
ipa dnsrecord-add idm.example.com _ntp._udp --srv-rec="0 100 123 ntp1.example.com."
```

**日常命令：**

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

- **为已有服务器添加 DNS 角色**：`sudo dnf install ipa-server-dns && sudo ipa-dns-install`（会询问转发器和反向区域）。没有卸载功能：要从服务器上移除 DNS，只能下线并重装该服务器。
- **DNS 位置**（`ipa location-add`、`ipa server-mod --location=`）让每个站点的客户端优先使用附近的服务器。
- **加密 DNS**（DNS over TLS）是安装选项：见[[freeipa-server-installation_zh#8.6 加密 DNS（DNS over TLS）|VI.E.03 服务器安装第 8.6 节]]。
- **日志：** `journalctl -u named`；开启调试日志时还有 `/var/named/data/named.run`。

## 10. 参考资料

- PowerDNS：[pdnsutil（5.x）](https://doc.powerdns.com/authoritative/manpages/pdnsutil.1.html)；4.x 语法见 [4.9 手册页](https://github.com/PowerDNS/pdns/blob/rel/auth-4.9.x/docs/manpages/pdnsutil.1.rst)。
- Red Hat Enterprise Linux 10 文档，*Installing Identity Management*（主机名和 DNS 要求、外部 DNS 所需的记录）与 *Working with DNS in Identity Management*：[docs.redhat.com，RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)。
