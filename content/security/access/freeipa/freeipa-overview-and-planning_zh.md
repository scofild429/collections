---
title: "VI.E.01 Rocky Linux 10 上的 FreeIPA：总览与规划"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_overview_and_planning_zh
---

[[freeipa-overview-and-planning_en|VI.E.01 English]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

本篇是 FreeIPA 笔记的入口。它说明 FreeIPA 由哪些部分组成、Rocky Linux 10 提供什么版本、哪些决定在安装时就固定下来，以及**我们的**域如何布局，并把每个安装参数和每个管理密钥记录在一张参数表中。具体工作由其他 FreeIPA 笔记完成：

| 笔记 | 内容 |
|---|---|
| 本篇 | 组件、版本、规划、我们的部署、参数表 |
| [[freeipa-server-installation_zh\|VI.E.03 服务器安装]] | 准备虚拟机、防火墙、安装并验证第一台服务器、第一天的设置、其他安装场景 |
| [[freeipa-dns-records_zh\|VI.E.02 DNS 记录]] | 正向/反向记录、外部 DNS 上的 SRV/TXT/`ipa-ca` 记录、集成 DNS |
| [[freeipa-replicas-and-topology_zh\|VI.E.04 副本与拓扑]] | 添加、连接和移除服务器 |
| [[freeipa-client-enrollment_zh\|VI.E.05 客户端注册]] | Kubernetes 节点、Rocky 与 Ubuntu 机器、automount |
| [[freeipa-users-groups-and-policy_zh\|VI.E.06 用户、组与访问策略]] | 用户、组、主机、密码策略、HBAC、sudo、RBAC、双因素、ID 范围 |
| [[freeipa-ldap-and-kerberos_zh\|VI.E.07 LDAP 与 Kerberos]] | 目录、绑定账户、Kerberos，以及两者在各种登录流程中如何协作 |
| [[freeipa-certificate-authority_zh\|VI.E.08 证书颁发机构]] | 集成的 Dogtag CA：信任、签发、配置文件、续期、ACME、恢复 |
| [[freeipa-operations_zh\|VI.E.10 运维]] | 服务、Web UI 访问、备份与恢复、监控、更新、Ansible、故障排查 |

> [!warning] 仅为占位示例
> FreeIPA 笔记中的所有名称、地址和密钥都是示例。这些笔记可能随 Quartz 站点发布：真实密码请保存在密码管理器或 Ansible Vault 中，这里只记录每个密码*存放在哪里*。

Rocky Linux 是 RHEL 的重建版本，因此 Red Hat 针对 RHEL 10 的 *Identity Management*（IdM，身份管理）文档就是 Rocky 所带 FreeIPA 版本的权威参考。“IdM”与“FreeIPA”指同一套软件。这些笔记中的命令已对照 FreeIPA 4.13 手册页和 Red Hat 文档核对，但尚未在本部署上实际运行：请先在可丢弃的虚拟机上演练。

## 1. FreeIPA 由什么组成

FreeIPA 不是单个守护进程，而是一组标准服务，它们共享**一个可复制的 LDAP 数据库**和一个管理框架。

```text
                  客户端：SSSD、certmonger、krb5 库、ipa 命令行、浏览器
      88/464 Kerberos   389/636 LDAP   443 Web UI + JSON-RPC API   80 OCSP/CRL   (53 DNS)
 ┌───────────────────────────────────────┴───────────────────────────────────────────┐
 │ ipa01.idm.example.com                                                              │
 │                                                                                     │
 │  httpd ──── IPA 框架（Python）：Web UI、JSON-RPC API、代理到 CA                      │
 │  krb5kdc / kadmin ─── MIT Kerberos KDC；主体和密钥存放在 LDAP 中                     │
 │  ns-slapd（389-ds 实例 slapd-IDM-EXAMPLE-COM）                                       │
 │      ├── dc=idm,dc=example,dc=com   用户、组、主机、服务、策略、DNS                  │
 │      └── o=ipaca                    Dogtag CA 数据（证书、请求、CRL）                │
 │  pki-tomcatd ─── Dogtag：CA、可选的 KRA（保险库）、ACME 服务                         │
 │  named + bind-dyndb-ldap ─── 可选的集成 DNS，区域存放在 LDAP 中                      │
 │  ipa-custodia（向副本传递密钥）、ipa-otpd（OTP/RADIUS/外部 IdP/通行密钥）            │
 │  certmonger（跟踪并续期证书）、sssd、chronyd                                         │
 └────────────────────────────────────────────────────────────────────────────────────┘
          ▲  两个后缀（domain 和 ca）的多主复制  ▼
                   ipa02、ipa03……（每台服务器都可读写；最多 60 台）
```

| 组件 | systemd 单元 | 作用 | 数据位置 |
|---|---|---|---|
| 389 Directory Server | `dirsrv@IDM-EXAMPLE-COM` | 一切数据的数据库：身份、策略、Kerberos 密钥、DNS 区域、CA 记录 | `/var/lib/dirsrv/slapd-IDM-EXAMPLE-COM/`，配置在 `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` |
| MIT Kerberos | `krb5kdc`、`kadmin` | 单点登录票据；修改密码（kpasswd，端口 464） | 主体和密钥在 LDAP 中；`/var/kerberos/krb5kdc/` |
| Dogtag PKI | `pki-tomcatd@pki-tomcat` | 签发、续期和吊销证书；OCSP/CRL；KRA；ACME | NSS 数据库 `/etc/pki/pki-tomcat/alias/`，LDAP `o=ipaca` |
| Apache httpd | `httpd` | Web UI `https://<服务器>/ipa/ui/`、API、CA 代理、80 端口上的 CRL/OCSP | `/var/lib/ipa/certs/httpd.crt`、`/etc/httpd/conf.d/ipa*.conf` |
| BIND（可选） | `named`、`ipa-dnskeysyncd` | IdM 区域的权威 DNS，自动维护 SRV 记录 | 区域在 LDAP 中（`cn=dns,…`） |
| Custodia | `ipa-custodia` | 安全地把机密（CA 密钥等）传给新副本 | `/etc/ipa/custodia/` |
| OTP 守护进程 | `ipa-otpd`（socket） | 双因素、RADIUS 代理、外部 IdP 和通行密钥认证 | — |
| certmonger | `certmonger` | 跟踪每张 IdM 证书并在到期前续期 | `/var/lib/certmonger/` |
| Samba/winbind（可选） | `smb`、`winbind` | 仅在与 Active Directory 建立信任时需要 | — |

389-ds 实例名就是把领域名中的点换成短横线。客户端一侧刻意保持精简：**SSSD**（身份、认证、缓存，以及 HBAC/sudo/automount 规则）、**certmonger**、Kerberos 配置（`/etc/krb5.conf`）、CA 证书包（`/etc/ipa/ca.crt`）和 `ipa` 命令行。LDAP 与 Kerberos 如何分工，见 [[freeipa-ldap-and-kerberos_zh|VI.E.07 LDAP 与 Kerberos]]。FreeIPA 与 Active Directory、OpenLDAP、389 DS 相比如何，以及为什么身份系统不能只有 LDAP，见[[ldap-implementations_zh#4. FreeIPA 与完整的身份系统|VI.G.04 LDAP 的实现第 4 节]]。

## 2. Rocky Linux 10 提供的版本

读取自 Rocky Linux 10.3 的 `AppStream`/`BaseOS` 软件包列表（2026-12-02）：

| 组件 | 版本 |
|---|---|
| FreeIPA（`ipa-server`、`ipa-client`） | 4.13.4 |
| 389 Directory Server（`389-ds-base`） | 3.3.0（仅 LMDB 后端） |
| Dogtag PKI（`idm-pki-*`） | 11.9.0 |
| SSSD | 2.13.1 |
| BIND（集成 DNS） | 9.18.33 |
| `ipa-healthcheck` | 0.19 |
| `ansible-freeipa` | 1.17.0 |

影响部署的 Rocky Linux 10 事实：

| 事实 | 影响 |
|---|---|
| CPU 基线为 x86-64-v3 | Proxmox CPU 类型设为 `host` 或 `x86-64-v3`；默认的 `kvm64` / `x86-64-v2-AES` 无法启动 Rocky 10 |
| 389 Directory Server 3.x 只创建 LMDB 实例 | 随机证书序列号（RSNv3）为默认 |
| IdM 软件包是普通的 AppStream RPM | `dnf install ipa-server`；没有 `dnf module enable idm` 这一步 |
| SSSD：不枚举用户，`authselect` 配置文件为 `sssd` | 不带用户名的 `getent passwd` 只列出本地用户；请按名字查询用户 |
| 移除了 NIS 服务器模拟和 RSA PKINIT | 使用 SSSD/LDAP；PKINIT 使用 Diffie-Hellman |
| FIPS 模式在安装操作系统时启用（安装程序引导参数 `fips=1`） | 安装 IdM 之前就要决定；非 FIPS 领域无法迁移到 FIPS |
| 完全支持把 CA 密钥存放在 HSM 中 | CA 密钥的一种选择，但只适用于新建的 CA |

需要预先了解的 FreeIPA 4.13 默认行为：

| 默认行为 | 对新安装的影响 |
|---|---|
| 随机序列号 v3（RSNv3） | 证书序列号随机；过期证书在过期 30 天后自动清理 |
| 默认禁用 compat 树和 NIS 插件 | 读取 `cn=compat` 的旧式 LDAP 客户端需要 `ipa-compat-manage enable`（见 [[freeipa-ldap-and-kerberos_zh\|VI.E.07 LDAP]]） |
| `ipa sysaccount-*` 命令 | 应用的 LDAP 绑定账户用命令行管理，无需手写 LDIF |
| 加密 DNS（DNS over TLS） | 服务器、副本和客户端都有 `--dns-over-tls` 选项（仅限集成 DNS） |
| `ipa-idrange-fix` | 找出不在已定义 ID 范围内的用户和组并给出修复建议 |
| 完整的 32 位 UID/GID 空间 | 只有在禁用从属 ID 后才可用（见 [[freeipa-users-groups-and-policy_zh\|VI.E.06 ID 范围]]） |

## 3. 规划：无法撤销的决定

### 3.1 安装时即固定

| 决定 | 选项 | 之后能否修改？ |
|---|---|---|
| 服务器主机名（FQDN） | 小写，只含字母/数字/短横线，不是 `localhost`，解析到非回环地址，不等于域名本身 | **不能。** 只能用新副本替换该服务器 |
| DNS 域 | 如 `idm.example.com`；多级名称，绝不能是 `.lab` 这样的单级名称；若计划与 AD 建立信任，不得与 AD 域重叠 | **不能** |
| Kerberos 领域 | 按惯例是大写的域名：`IDM.EXAMPLE.COM`；LDAP 基准 DN 由它派生 | **不能** |
| CA 模式 | 集成自签名根（默认）/ 由外部 CA 签名的集成 CA / 无 CA | 部分可以：之后可以添加 CA（`ipa-ca-install`）；自签名与外部签名可以互相切换（`ipa-cacert-manage renew`）；但不重装就**无法**从服务器上移除 CA |
| CA 主题和证书主题基准 | `--ca-subject`、`--subject-base` | 对现有 CA **不能** |
| 随机序列号 | 默认开启 | 只能在**新建** CA 时选择 |
| CA 密钥存放在 HSM | `--token-name`、`--token-library-path` | **不能**把现有 CA 或 KRA 迁移到 HSM |
| FIPS 模式 | 在安装 IdM 之前于操作系统上启用 | **不能**从非 FIPS 领域迁移 |
| ID 范围 | 默认随机分配 200,000 个 ID 的块，或用 `--idstart`/`--idmax` 指定 | 可以添加新范围，但初始范围不可更改。如果 UID 必须与现有文件属主（NFS、Lustre、CephFS）一致，现在就要设定 |

### 3.2 之后可以添加

| 能力 | 方法 |
|---|---|
| 在某台服务器上启用集成 DNS | `ipa-dns-install`（无法卸载；要从服务器上移除 DNS，只能下线后重装） |
| 在副本上部署 CA | `ipa-ca-install` |
| KRA / 保险库 | `ipa-kra-install` |
| AD 信任 | `ipa-adtrust-install`，然后 `ipa trust-add` |
| ACME | `ipa-acme-manage enable` |
| 加密 DNS | `ipa-dns-install --dns-over-tls …` |

集成 DNS 与外部 DNS 的比较见 [[freeipa-dns-records_zh#2. 集成 DNS 还是外部 DNS|VI.E.02 DNS 记录]]。我们使用**外部 DNS**。

### 3.3 拓扑与容量

| 条目数量 | 内存（最低） | 交换空间 |
|---|---|---|
| 10,000 个用户和 100 个组 | 4 GB | 4 GB |
| 100,000 个用户和 50,000 个组 | 16 GB | 4 GB |

带证书的用户或主机条目约 5–10 kB。增加内存比增加磁盘更有用，因为目录服务从缓存中提供数据。在虚拟化平台上要**关闭内存气球**，或为 IdM 虚拟机预留全部内存。每台服务器给 2 个以上 vCPU，`/var` 下留出 10–20 GB 空闲空间。

拓扑规则（Red Hat 复制与灾难恢复指南）：

- 至少运行**两台、最好三台带 CA 角色的服务器**。如果唯一的 CA 服务器丢失，又没有 CA 服务器的备份，整个部署将无法重建。
- 每台服务器至少连接**两台**其他服务器，**最多四台**（软限制）；一个拓扑最多 60 台服务器。
- **一次只安装一个副本**。
- 可选：把一台服务器设为承担全部角色的**隐藏副本**，只用于备份和快照，不向客户端公布。

## 4. 我们的部署一览

```mermaid
flowchart LR
    subgraph DNS["机构 DNS（PowerDNS）"]
        F["idm.example.com：A、SRV、TXT、ipa-ca"]
        R["1.168.192.in-addr.arpa：PTR"]
    end
    subgraph IDM["FreeIPA 服务器：Proxmox 上的 Rocky Linux 10 虚拟机"]
        I1["ipa01 .50：CA 续期 + CRL"]
        I2["ipa02 .51：CA"]
        I3["ipa03 .52：CA + 备份"]
        I1 <-->|复制| I2
        I2 <-->|复制| I3
        I3 <-->|复制| I1
    end
    K["Kubernetes 节点（SSSD）"] -->|"Kerberos、LDAP、HTTPS"| IDM
    W["Ubuntu 26.04 工作站（SSSD、浏览器）"] -->|"Kerberos、LDAP、Web UI"| IDM
    P["Pod：JupyterHub、Keycloak"] -->|"LDAPS 636"| IDM
    K -.->|SRV 查询| DNS
    W -.->|SRV 查询| DNS
```

| 项目 | 示例值（请替换） |
|---|---|
| 操作系统 | Rocky Linux 10 x86_64，最小安装；来自 AppStream 的 FreeIPA 4.13 |
| 每台服务器的虚拟机 | Proxmox，CPU 类型 `host` 或 `x86-64-v3`，2 个以上 vCPU，8 GB 内存（最低 4 GB），关闭气球，40 GB 磁盘 |
| IdM DNS 域 | `idm.example.com` |
| Kerberos 领域 | `IDM.EXAMPLE.COM` |
| LDAP 基准 DN | `dc=idm,dc=example,dc=com` |
| Directory Server 实例 | `slapd-IDM-EXAMPLE-COM`（systemd 单元 `dirsrv@IDM-EXAMPLE-COM`） |
| 网络 | `192.168.1.0/24`，网关 `192.168.1.1`；管理 VPN `10.8.0.0/24` |
| IdM 服务器 | `ipa01.idm.example.com` `192.168.1.50`（第一台服务器、CA 续期服务器、CRL 发布者）· `ipa02` `192.168.1.51` · `ipa03` `192.168.1.52`（备份主机）。三台都有 CA 角色 |
| 外部 DNS | 机构的 PowerDNS（`dns01.example.com`，权威服务器）；解析器 `192.168.1.10`、`192.168.1.11` |
| NTP | `ntp1.example.com`、`ntp2.example.com` |
| Kubernetes 节点 | `k8s-cp01` `.61`、`k8s-w01` `.62`、`k8s-w02` `.63`（都在 `idm.example.com` 中） |
| 个人工作站 | `ws01.idm.example.com`，Ubuntu 26.04 LTS |
| 根 CA | 集成的 Dogtag CA，自签名：`CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM` |
| Web UI | `https://ipa01.idm.example.com/ipa/ui/`（任一服务器均可） |

**搭建顺序**

1. 填写参数表并保存好密钥（第 5 节）。
2. 创建 `ipa01`，发布其 A 和 PTR 记录，打开防火墙（见[[freeipa-server-installation_zh|VI.E.03 服务器安装]]、[[freeipa-dns-records_zh|VI.E.02 DNS 记录]]）。
3. 安装 `ipa01`，发布生成的记录，应用第一天的设置。
4. 先添加 `ipa02`，再添加 `ipa03`，每加一台都重新发布记录（见[[freeipa-replicas-and-topology_zh|VI.E.04 副本]]）。
5. 在 `ipa03` 上设置备份（见[[freeipa-operations_zh|VI.E.10 运维]]）。
6. 注册 Kubernetes 节点和工作站（见[[freeipa-client-enrollment_zh|VI.E.05 客户端注册]]）；通过 Web UI 或命令行管理。

## 5. 参数表：设置与密码

运行安装程序前，决定并记录每个值。标为**固定**的值在安装后不能修改。

### 5.1 安装程序设置（`ipa-server-install` 选项）

| 设置 | 选项 | 我们的取值 | 含义与用途 | 之后能否修改？ |
|---|---|---|---|---|
| 服务器 FQDN | `--hostname` | `ipa01.idm.example.com` | 这台服务器的身份：Web UI 地址，Kerberos 主体 `host/`、`HTTP/`、`ldap/` + FQDN，证书名称 | **固定**（要改名只能替换服务器） |
| IP 地址 | `--ip-address` | `192.168.1.50` | 必须已配置在网卡上，并与 A/PTR 记录一致；安装程序不配置网络 | 尽量避免 |
| DNS 域 | `--domain` | `idm.example.com` | 承载 IdM SRV/TXT 记录的区域；客户端在这里发现服务器。其他 Kerberos/LDAP 系统（如 AD）不得在其中发布 SRV 记录 | **固定** |
| Kerberos 领域 | `--realm` | `IDM.EXAMPLE.COM` | 认证命名空间（`alice@IDM.EXAMPLE.COM`）；基准 DN `dc=idm,dc=example,dc=com` 由它派生 | **固定** |
| Directory Manager 密码 | `--ds-password`（`-p`） | 交互输入 | 见 5.2 节第 1 行 | 见 5.2 节 |
| `admin` 密码 | `--admin-password`（`-a`） | 交互输入 | 见 5.2 节第 2 行 | 见 5.2 节 |
| 集成 DNS | `--setup-dns` | **不使用** | DNS 留在 PowerDNS 上；安装程序写出需要我们发布的记录 | 之后可以添加，但永远不能移除 |
| CA 类型 | 无（默认） | 集成 CA，自签名根 | 这台服务器上的 Dogtag 就是根 CA，签发所有 IdM 证书。*不*给出 `--external-ca` 或 `--*-cert-file` 即选择根模式 | 无法移除；之后可改由外部 CA 重新签名 |
| CA 主题 | `--ca-subject` | `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM` | 每个客户端都信任的根证书主题。默认为 `CN=Certificate Authority,O=IDM.EXAMPLE.COM` | **固定** |
| 主题基准 | `--subject-base` | `O=IDM.EXAMPLE.COM`（默认） | 附加到所签发证书上，例如 `CN=ipa01.idm.example.com,O=IDM.EXAMPLE.COM` | **固定** |
| CA 签名算法 | `--ca-signing-algorithm` | `SHA256withRSA`（默认） | CA 证书上的签名；CA 密钥为 RSA 3072 | CA 续期时 |
| 随机序列号 | `--random-serial-numbers` | 开启（Rocky 10 自动开启） | 随机序列号并自动清理过期证书 | **固定** |
| NTP 服务器 | `--ntp-server`（可重复） | `ntp1.example.com`、`ntp2.example.com` | 写入 chrony。只有 Ansible 已管理 chrony 时才用 `-N`。Kerberos 容忍 5 分钟的时钟偏差 | 编辑 `/etc/chrony.conf` |
| ID 范围 | `--idstart`、`--idmax` | `1000000`、`1199999` | 用户和组的 UID/GID 池（200,000 个 ID）。不得与本地 UID、其他目录或现有 CephFS 文件属主重叠 | 第一个范围**固定**；可以再添加 |
| 默认 HBAC 规则 | `--no-hbac-allow` | 设置 | 不创建 `allow_all`：在 HBAC 规则允许之前，没有人能登录 IdM 主机 | 规则可编辑 |
| 主目录 | `--mkhomedir` | 设置 | PAM 在用户首次登录这台服务器时创建 `/home/<user>` | 可以 |
| 机密保险库（KRA） | `--setup-kra` | 暂不 | 需要保险库时再用 `ipa-kra-install` 添加 | 可以添加 |
| 无人值守模式 | `-U` | 不使用 | 交互模式会提示输入两个密码，因此它们不会出现在 shell 历史或 `ps` 中 | – |

### 5.2 管理账户与密码

每个密钥都在密码管理器中生成。最后一列是这里唯一需要记录的内容。

| # | 账户或密钥 | 身份 | 由谁设置 | 用途 | 规则与说明 | 存放为 |
|---|---|---|---|---|---|---|
| 1 | **Directory Manager** 密码 | `cn=Directory Manager`：LDAP 超级用户，绕过所有访问控制，**不是** Kerberos 主体 | `ipa-server-install` 提示 | `ipa-restore`、`ipa-ca-install`、`ipa-kra-install`、`ipa-server-certinstall`、对 `cn=config` 的 `ldapmodify`。它还用于加密 `/root/cacert.p12`（根 CA 密钥备份）和 `/root/ca-agent.p12` | 8 到 **63** 个字符（更长会导致 CA 安装失败）。副本在安装时复制它；之后修改必须在每台服务器上重复 | Vault `ipadm_password`；密码管理器 “IdM / Directory Manager” |
| 2 | **`admin`** 密码 | `admin@IDM.EXAMPLE.COM`、`uid=admin,cn=users,cn=accounts,dc=idm,dc=example,dc=com`，`admins` 组成员 | `ipa-server-install` 提示 | 完整的 IdM 管理：Web UI、`ipa` 命令行、注册主机、安装副本 | 至少 8 个字符。应急账户；受密码策略约束，注意检查其到期时间（`ipa user-show admin --all`） | Vault `ipaadmin_password`；密码管理器 “IdM / admin” |
| 3 | 具名管理员 | 如 `admins` 组中的 `alice-adm@IDM.EXAMPLE.COM` | `ipa user-add`（第一天的设置） | 日常管理，可按人审计 | 个人账户；可选 OTP 第二因素 | 各管理员自己的密码管理器 |
| 4 | 主机一次性密码 | 主机条目，如 `k8s-w01.idm.example.com` | `ipa host-add FQDN --random` | 无需交出管理员凭据即可注册客户端或副本 | 一次性；主机注册后即失效。不必保存 | – |
| 5 | 应用绑定账户 | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` | `ipa sysaccount-add jupyterhub --random` | JupyterHub、Keycloak、Grafana 等的 LDAP 绑定 | 每个应用一个；默认只读；定期轮换 | Kubernetes Secret 或外部密钥库 |
| 6 | 备份加密密钥 | `ipa03` 上的 GPG 密钥 “IdM backup” | `gpg --quick-generate-key` | `ipa-backup --gpg` 用它加密；恢复时需要密钥和口令 | 在服务器之外保留一份导出副本，否则失去 `ipa03` 后备份将无法读取 | 密码管理器 “IdM / backup GPG” + 离线密钥文件 |
| 7 | 异地复制凭据 | `ipa03` 上用于 `backup01` 的 root SSH 密钥 | `ssh-keygen` | 用 `rsync` 把备份传到备份服务器 | 在 `backup01` 上限制其只能访问备份目录 | 服务器本地密钥 |
| 8 | 本地 root / 控制台访问 | 每台服务器上的 `root`（或有 sudo 的本地管理员） | 操作系统安装 | IdM 不可用时登录（Proxmox 控制台） | 不受 IdM 管理 | 密码管理器 “ipa0X / root” |
| 9 | DNS 更新凭据 | PowerDNS 账户、API 密钥或 TSIG 密钥 | DNS 团队 | 发布 IdM 记录 | 归 DNS 团队所有 | DNS 团队 |
| – | Kerberos 主密钥 | KDC 数据库主密钥 | 自动生成 | 加密存放在 LDAP 中的 Kerberos 密钥 | 无需记录（`--master-password` 已弃用） | – |

### 5.3 对应的 Ansible 变量

我们的 Ansible 仓库使用 [ansible-freeipa](https://github.com/freeipa/ansible-freeipa) 角色（见[[freeipa-operations_zh#7. 用 Ansible 自动化|VI.E.10 自动化]]）。变量与上面的选项一一对应；两个密码存放在 `ansible-vault` 文件中：

```yaml
# group_vars/ipaserver.yml（非机密）
ipaserver_domain: idm.example.com
ipaserver_realm: IDM.EXAMPLE.COM
ipaserver_setup_dns: false
ipaserver_ca_subject: "CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM"
ipaserver_subject_base: "O=IDM.EXAMPLE.COM"
ipaserver_ca_signing_algorithm: SHA256withRSA
ipaserver_idstart: 1000000
ipaserver_idmax: 1199999
ipaserver_no_hbac_allow: true
ipaclient_ntp_servers: [ntp1.example.com, ntp2.example.com]
# host_vars/ipa01.idm.example.com.yml: ipaserver_ip_addresses: [192.168.1.50]

# vault/idm.yml（ansible-vault 加密）
ipadm_password: "<Directory Manager，8 到 63 个字符>"
ipaadmin_password: "<admin>"
```

## 6. 参考资料

- FreeIPA 4.13 手册页（分支 `ipa-4-13`）：[ipa-server-install(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-server-install.1)、[ipa-replica-install(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-replica-install.1)、[ipa-client-install(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/client/man/ipa-client-install.1)、[ipa-backup(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-backup.1)、[ipa-restore(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-restore.1)。在服务器上：`man ipa-server-install`、`ipa-server-install --help`。
- Red Hat Enterprise Linux 10 文档中的身份管理部分：[docs.redhat.com，RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)（安装 IdM、证书、访问控制、灾难恢复、“采用 RHEL 10 的注意事项”）。
- FreeIPA 项目：[freeipa.org](https://www.freeipa.org/)（发行说明和设计文档）。
- ansible-freeipa 角色变量：[ipaserver](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaserver/README.md)、[ipaclient](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaclient/README.md)。
- Rocky Linux 软件包镜像：[dl.rockylinux.org](https://dl.rockylinux.org/pub/rocky/)。
