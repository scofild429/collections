---
title: "VI-E-01 FreeIPA 总览与规划"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_overview_and_planning_zh
---

[[freeipa-overview-and-planning_en|VI-E-01 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

FreeIPA 笔记从这里开始。**FreeIPA**（也叫 IdM）是 Linux 的集中账号系统：一个地方存着每个用户、组、机器和权限规则，负责检查登录，还签发证书。这一篇讲它由什么组成、Rocky Linux 10 带的是哪些版本、哪些决定装完就改不了，以及**我们的**域是怎样布局的。它还用一张设置表记下每个安装参数，以及每个管理员密码存放在哪里。具体的操作由其他 FreeIPA 笔记来讲：

| 笔记 | 讲什么 |
|---|---|
| 这一篇 | 组成部分、版本、规划、我们的部署、设置表 |
| [[freeipa-server-installation_zh\|VI-E-03 服务器安装]] | 准备虚拟机、防火墙、安装并检查第一台服务器、第一天的设置、其他安装方式 |
| [[freeipa-dns-records_zh\|VI-E-02 DNS 记录]] | 从名字查地址和从地址查名字的记录、独立 DNS 上的 SRV/TXT/`ipa-ca` 记录、集成 DNS |
| [[freeipa-replicas-and-topology_zh\|VI-E-04 副本与拓扑]] | 添加、连接和移除服务器 |
| [[freeipa-client-enrollment_zh\|VI-E-05 客户端注册]] | Kubernetes 节点、Rocky 和 Ubuntu 机器、自动挂载 |
| [[freeipa-users-groups-and-policy_zh\|VI-E-06 用户、组与访问策略]] | 用户、组、机器、密码规则、HBAC、sudo、RBAC、双因素登录、ID 范围 |
| [[freeipa-ldap-and-kerberos_zh\|VI-E-07 LDAP 与 Kerberos]] | 目录、给应用用的登录账户、Kerberos，以及两者在每种登录里怎样配合 |
| [[freeipa-certificate-authority_zh\|VI-E-08 证书颁发机构]] | 集成的 Dogtag CA：信任、签发、配置文件、续期、ACME、恢复 |
| [[freeipa-operations_zh\|VI-E-10 运维]] | 服务、打开网页界面、备份与恢复、监控、更新、Ansible、故障排查 |

> [!warning] 只用占位值
> FreeIPA 笔记里的所有名字、地址和机密都是例子。这些笔记可能随 Quartz 站点发布：真实的密码放在密码管理器或 Ansible Vault 里，这里只写下每个密码*放在哪里*。

Rocky Linux 是根据 RHEL 重新构建的，所以 Red Hat 给 RHEL 10 写的 *Identity Management*（IdM，身份管理）文档，就是 Rocky 自带 FreeIPA 的官方参考。“IdM”和“FreeIPA”是同一套软件。这些笔记里的命令已经对照 FreeIPA 4.13 手册页和 Red Hat 文档核对过，但还没在这套部署上真正运行过。请先在用完即扔的虚拟机上练习一遍。

## 1. FreeIPA 由什么组成

FreeIPA 不是一个程序。它是一组标准服务，共用**一个复制到每台服务器上的 LDAP 数据库**，上面再加一层管理。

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

| 组件 | systemd 单元 | 做什么 | 数据放在哪里 |
|---|---|---|---|
| 389 Directory Server | `dirsrv@IDM-EXAMPLE-COM` | 存放一切的数据库：账户、规则、Kerberos 密钥、DNS 区域、CA 记录 | `/var/lib/dirsrv/slapd-IDM-EXAMPLE-COM/`，配置在 `/etc/dirsrv/slapd-IDM-EXAMPLE-COM/` |
| MIT Kerberos | `krb5kdc`、`kadmin` | 单点登录票据；改密码（kpasswd，端口 464） | 主体和密钥在 LDAP 里；`/var/kerberos/krb5kdc/` |
| Dogtag PKI | `pki-tomcatd@pki-tomcat` | 签发、续期和吊销证书；OCSP/CRL；KRA；ACME | NSS 数据库 `/etc/pki/pki-tomcat/alias/`，LDAP `o=ipaca` |
| Apache httpd | `httpd` | 网页界面 `https://<服务器>/ipa/ui/`、API、CA 的中间人、80 端口上的 CRL/OCSP | `/var/lib/ipa/certs/httpd.crt`、`/etc/httpd/conf.d/ipa*.conf` |
| BIND（可选） | `named`、`ipa-dnskeysyncd` | IdM 区域的权威 DNS，SRV 记录自动保持最新 | 区域在 LDAP 里（`cn=dns,…`） |
| Custodia | `ipa-custodia` | 安全地把机密（CA 密钥等）发给新副本 | `/etc/ipa/custodia/` |
| OTP 守护进程 | `ipa-otpd`（socket） | 双因素、RADIUS 中间人、外部登录提供方和通行密钥登录 | — |
| certmonger | `certmonger` | 跟踪每张 IdM 证书，在到期前续期 | `/var/lib/certmonger/` |
| Samba/winbind（可选） | `smb`、`winbind` | 只在和 Active Directory 建立信任时需要 | — |

389-ds 的实例名，就是把领域名里的点换成短横线。客户端这一边有意保持精简：**SSSD**（查用户、检查登录、在本地留一份副本、HBAC/sudo/automount 规则）、**certmonger**、Kerberos 设置（`/etc/krb5.conf`）、CA 文件（`/etc/ipa/ca.crt`）和 `ipa` 命令。LDAP 和 Kerberos 怎样分工，见 [[freeipa-ldap-and-kerberos_zh|VI-E-07 LDAP 与 Kerberos]]。FreeIPA 和 Active Directory、OpenLDAP、389 DS 比起来怎样，以及为什么一个账号系统不能只有 LDAP，见[[ldap-implementations_zh#4. FreeIPA 与完整的身份系统|VI-G-04 LDAP 的实现第 4 节]]。

## 2. Rocky Linux 10 提供的版本

取自 Rocky Linux 10.3 的 `AppStream`/`BaseOS` 软件包列表（2026-12-02）：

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

| 事实 | 意味着什么 |
|---|---|
| 至少需要 x86-64-v3 的 CPU | Proxmox CPU 类型设为 `host` 或 `x86-64-v3`；默认的 `kvm64` / `x86-64-v2-AES` 启动不了 Rocky 10 |
| 389 Directory Server 3.x 只创建 LMDB 实例 | 随机证书序列号（RSNv3）是默认 |
| IdM 软件包是普通的 AppStream RPM | `dnf install ipa-server`；没有 `dnf module enable idm` 这一步 |
| SSSD：不能列出全部用户，`authselect` 配置文件为 `sssd` | 不带名字的 `getent passwd` 只列出本地用户；要按名字查用户 |
| 去掉了充当 NIS 服务器的功能和 RSA PKINIT | 用 SSSD/LDAP；PKINIT 用 Diffie-Hellman |
| FIPS 模式在装操作系统时打开（安装程序引导行上的 `fips=1`） | 装 IdM 之前就要决定；没开 FIPS 的领域没法迁移到 FIPS |
| 完全支持把 CA 密钥放在 HSM 上 | CA 密钥的一种选择，但只适用于新建的 CA |

最好事先知道的 FreeIPA 4.13 默认行为：

| 默认 | 对新安装的影响 |
|---|---|
| 随机序列号 v3（RSNv3） | 证书序列号随机；过期证书在过期 30 天后自动清掉 |
| compat 树和 NIS 插件默认停用 | 读 `cn=compat` 的旧式 LDAP 客户端需要 `ipa-compat-manage enable`（[[freeipa-ldap-and-kerberos_zh\|VI-E-07 LDAP]]） |
| `ipa sysaccount-*` 命令 | 应用的 LDAP 登录账户用 `ipa` 命令管理，不用手写 LDIF |
| 加密 DNS（DNS over TLS） | 服务器、副本和客户端都有 `--dns-over-tls` 选项（只限集成 DNS） |
| `ipa-idrange-fix` | 找出不在已定义 ID 范围里的用户和组，并给出修复建议 |
| 完整的 32 位 UID/GID 空间 | 只有关掉从属 ID 之后才能用（[[freeipa-users-groups-and-policy_zh\|VI-E-06 ID 范围]]） |

## 3. 规划：无法撤销的决定

### 3.1 安装时即固定

| 决定 | 选项 | 以后能改吗？ |
|---|---|---|
| 服务器主机名（FQDN） | 小写，只含字母/数字/短横线，不是 `localhost`，指向一个真实的（不是回环的）地址，不能和域名本身一样 | **不能。**只能用一个新副本替换这台服务器 |
| DNS 域 | 比如 `idm.example.com`；要有好几段，绝不能是 `.lab` 这样只有一段的名字；如果打算和 AD 建立信任，不能和 AD 域重叠 | **不能** |
| Kerberos 领域 | 通常是大写的域名：`IDM.EXAMPLE.COM`；LDAP 基准 DN 由它得出 | **不能** |
| CA 模式 | 集成的、给自己签名的根（默认）/ 由外部 CA 签名的集成 CA / 没有 CA | 部分可以：以后可以加一个 CA（`ipa-ca-install`）；给自己签名和由外部签名可以互相切换（`ipa-cacert-manage renew`）；但不重装就**没法**从服务器上去掉 CA |
| CA 主题和证书主题基准 | `--ca-subject`、`--subject-base` | 对现有的 CA **不能** |
| 随机序列号 | 默认开启 | 只能在**新建** CA 时选 |
| CA 密钥放在 HSM 上 | `--token-name`、`--token-library-path` | **不能**把现有的 CA 或 KRA 搬到 HSM 上 |
| FIPS 模式 | 在装 IdM 之前在操作系统里打开 | **不能**把没开 FIPS 的领域迁移过去 |
| ID 范围 | 默认随机一块 200,000 个 ID，或者用 `--idstart`/`--idmax` 指定 | 可以加新范围，但第一个范围不会变。如果 UID 必须和现有文件的属主一致（NFS、Lustre、CephFS），现在就要设好 |

### 3.2 之后可以添加

| 能力 | 怎样做 |
|---|---|
| 在某台服务器上加集成 DNS | `ipa-dns-install`（没法卸载；要从一台服务器上去掉 DNS，只能让它退役再重装） |
| 在副本上部署 CA | `ipa-ca-install` |
| KRA / 保险库 | `ipa-kra-install` |
| AD 信任 | `ipa-adtrust-install`，然后 `ipa trust-add` |
| ACME | `ipa-acme-manage enable` |
| 加密 DNS | `ipa-dns-install --dns-over-tls …` |

集成 DNS 和外部 DNS 的比较见 [[freeipa-dns-records_zh#2. 集成 DNS 还是外部 DNS|VI-E-02 DNS 记录]]。我们用**外部 DNS**。

### 3.3 拓扑与容量

| 条目数量 | 内存（最低） | 交换空间 |
|---|---|---|
| 10,000 个用户和 100 个组 | 4 GB | 4 GB |
| 100,000 个用户和 50,000 个组 | 16 GB | 4 GB |

一个带证书的用户或机器条目大约 5–10 kB。加内存比加磁盘更有用，因为目录是从内存里回答查询的。在虚拟化平台上要**关掉内存气球（ballooning）**，或者给 IdM 虚拟机预留全部内存。每台服务器给 2 个以上 vCPU，`/var` 下留出 10–20 GB 空闲空间。

服务器之间怎样连接，有下面几条规则（来自 Red Hat 关于复制和灾难恢复的建议）：

- 至少运行**两台、最好三台带 CA 角色的服务器**。如果失去唯一的 CA 服务器，又没有 CA 服务器的备份，整套部署就没法重建。
- 每台服务器至少连**两台**其他服务器，**最多四台**（是建议，不是硬性限制）；总共最多 60 台服务器。
- **一次只装一个副本**。
- 如果愿意，可以把一台服务器设成承担全部角色的**隐藏副本**，只用来做备份和快照，不告诉客户端。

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
| 每台服务器的虚拟机 | Proxmox，CPU 类型 `host` 或 `x86-64-v3`，2 个以上 vCPU，8 GB 内存（最少 4 GB），关掉 ballooning，40 GB 磁盘 |
| IdM DNS 域 | `idm.example.com` |
| Kerberos 领域 | `IDM.EXAMPLE.COM` |
| LDAP 基准 DN | `dc=idm,dc=example,dc=com` |
| Directory Server 实例 | `slapd-IDM-EXAMPLE-COM`（systemd 单元 `dirsrv@IDM-EXAMPLE-COM`） |
| 网络 | `192.168.1.0/24`，网关 `192.168.1.1`；管理 VPN `10.8.0.0/24` |
| IdM 服务器 | `ipa01.idm.example.com` `192.168.1.50`（第一台服务器、CA 续期服务器、CRL 发布者）· `ipa02` `192.168.1.51` · `ipa03` `192.168.1.52`（备份机）。三台都有 CA 角色 |
| 外部 DNS | 机构的 PowerDNS（`dns01.example.com`，权威来源）；解析器 `192.168.1.10`、`192.168.1.11` |
| NTP | `ntp1.example.com`、`ntp2.example.com` |
| Kubernetes 节点 | `k8s-cp01` `.61`、`k8s-w01` `.62`、`k8s-w02` `.63`（都在 `idm.example.com` 中） |
| 个人工作站 | `ws01.idm.example.com`，Ubuntu 26.04 LTS |
| 根 CA | 集成的 Dogtag CA，给自己签名：`CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM` |
| 网页界面 | `https://ipa01.idm.example.com/ipa/ui/`（任何一台服务器都行） |

**搭建顺序**

1. 填好设置表，把机密存好（第 5 节）。
2. 创建 `ipa01`，发布它的 A 和 PTR 记录，打开防火墙（[[freeipa-server-installation_zh|VI-E-03 服务器安装]]、[[freeipa-dns-records_zh|VI-E-02 DNS 记录]]）。
3. 安装 `ipa01`，发布生成的记录，应用第一天的设置。
4. 先加 `ipa02`，再加 `ipa03`，每加一台都重新发布一次记录（[[freeipa-replicas-and-topology_zh|VI-E-04 副本]]）。
5. 在 `ipa03` 上设置备份（[[freeipa-operations_zh|VI-E-10 运维]]）。
6. 让 Kubernetes 节点和工作站加入域（[[freeipa-client-enrollment_zh|VI-E-05 客户端注册]]）；一切都通过网页界面或 `ipa` 命令管理。

## 5. 参数表：设置与密码

运行安装程序之前，决定并写下每个值。标着**固定**的值，装完就不能改了。

### 5.1 安装程序设置（`ipa-server-install` 选项）

| 设置 | 选项 | 我们的值 | 含义和用途 | 以后能改吗？ |
|---|---|---|---|---|
| 服务器 FQDN | `--hostname` | `ipa01.idm.example.com` | 这台服务器的身份：网页界面地址，Kerberos 主体 `host/`、`HTTP/`、`ldap/` + 完整名字，证书名字 | **固定**（要改名只能替换服务器） |
| IP 地址 | `--ip-address` | `192.168.1.50` | 必须已经设在网卡上，并和 A/PTR 记录一致；安装程序不设置网络 | 尽量不要改 |
| DNS 域 | `--domain` | `idm.example.com` | 放 IdM SRV/TXT 记录的区域；客户端在这里找到服务器。其他 Kerberos/LDAP 系统（比如 AD）不能在里面发布 SRV 记录 | **固定** |
| Kerberos 领域 | `--realm` | `IDM.EXAMPLE.COM` | 登录用的名字空间（`alice@IDM.EXAMPLE.COM`）；基准 DN `dc=idm,dc=example,dc=com` 由它得出 | **固定** |
| Directory Manager 密码 | `--ds-password`（`-p`） | 交互输入 | 见 5.2 节第 1 行 | 见 5.2 节 |
| `admin` 密码 | `--admin-password`（`-a`） | 交互输入 | 见 5.2 节第 2 行 | 见 5.2 节 |
| 集成 DNS | `--setup-dns` | **不用** | DNS 留在 PowerDNS 上；安装程序写出我们要发布的记录 | 以后可以加，但加上就去不掉 |
| CA 类型 | 无（默认） | 集成 CA，根给自己签名 | 这台服务器上的 Dogtag 就是根 CA，签发所有 IdM 证书。*不*给 `--external-ca` 或 `--*-cert-file`，就是选择这种模式 | 去不掉；以后可以改由外部 CA 重新签名 |
| CA 主题 | `--ca-subject` | `CN=IDM.EXAMPLE.COM Root CA,O=IDM.EXAMPLE.COM` | 每个客户端都信任的那个根的名字。默认是 `CN=Certificate Authority,O=IDM.EXAMPLE.COM` | **固定** |
| 主题基准 | `--subject-base` | `O=IDM.EXAMPLE.COM`（默认） | 加在签发的证书名字的末尾，比如 `CN=ipa01.idm.example.com,O=IDM.EXAMPLE.COM` | **固定** |
| CA 签名算法 | `--ca-signing-algorithm` | `SHA256withRSA`（默认） | CA 证书上的签名；CA 密钥是 RSA 3072 | CA 续期时可以改 |
| 随机序列号 | `--random-serial-numbers` | 开启（Rocky 10 上自动开启） | 随机序列号，并自动清掉过期证书 | **固定** |
| 时间服务器 | `--ntp-server`（可以重复） | `ntp1.example.com`、`ntp2.example.com` | 写进 chrony。只有 Ansible 已经在管 chrony 时才用 `-N`。Kerberos 允许时钟相差 5 分钟 | 编辑 `/etc/chrony.conf` |
| ID 范围 | `--idstart`、`--idmax` | `1000000`、`1199999` | 用户和组的 UID/GID 号码池（200,000 个 ID）。不能和本地 UID、其他目录或现有 CephFS 文件的属主重叠 | 第一个范围**固定**；可以再加 |
| 默认 HBAC 规则 | `--no-hbac-allow` | 设置 | 不建 `allow_all`：在 HBAC 规则允许之前，谁都登录不了 IdM 机器 | 规则可以改 |
| 主目录 | `--mkhomedir` | 设置 | 用户第一次登录这台服务器时，PAM 创建 `/home/<user>` | 可以改 |
| 机密保险库（KRA） | `--setup-kra` | 暂时不装 | 需要保险库时再用 `ipa-kra-install` 加上 | 可以加 |
| 不问问题地安装 | `-U` | 不用 | 不加它时，安装程序会提示输入两个密码，所以密码不会出现在 shell 历史或 `ps` 里 | – |

### 5.2 管理账户与密码

每个机密都在密码管理器里生成。这里唯一要写下的是“存放为”这一列。

| # | 账户或机密 | 身份 | 由谁设置 | 存放为 |
|---|---|---|---|---|
| 1 | **Directory Manager** 密码 | `cn=Directory Manager`：LDAP 超级用户，跳过所有访问规则，**不是** Kerberos 主体 | `ipa-server-install` 会问 | Vault `ipadm_password`；密码管理器 “IdM / Directory Manager” |
| 2 | **`admin`** 密码 | `admin@IDM.EXAMPLE.COM`、`uid=admin,cn=users,cn=accounts,dc=idm,dc=example,dc=com`，`admins` 组成员 | `ipa-server-install` 会问 | Vault `ipaadmin_password`；密码管理器 “IdM / admin” |
| 3 | 实名管理员 | 比如 `admins` 组里的 `alice-adm@IDM.EXAMPLE.COM` | `ipa user-add`（第一天的设置） | 每位管理员自己的密码管理器 |
| 4 | 机器的一次性密码 | 主机条目，比如 `k8s-w01.idm.example.com` | `ipa host-add FQDN --random` | – |
| 5 | 应用的登录账户 | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` | `ipa sysaccount-add jupyterhub --random` | Kubernetes Secret 或外部密码保险库 |
| 6 | 备份加密密钥 | `ipa03` 上的 GPG 密钥 “IdM backup” | `gpg --quick-generate-key` | 密码管理器 “IdM / backup GPG” + 离线密钥文件 |
| 7 | 把副本存到别处用的登录凭据 | `ipa03` 上用于 `backup01` 的 root SSH 密钥 | `ssh-keygen` | 密钥留在服务器上 |
| 8 | 本地 root / 控制台访问 | 每台服务器上的 `root`（或有 sudo 的本地管理员） | 装操作系统时 | 密码管理器 “ipa0X / root” |
| 9 | 更新 DNS 用的凭据 | PowerDNS 账户、API 密钥或 TSIG 密钥 | DNS 团队 | DNS 团队 |
| – | Kerberos 主密钥 | KDC 数据库主密钥 | 自动生成 | – |

每一项的用途如下，行号与上表相同：

| # | 账户或机密 | 用来做什么 | 规则和说明 |
|---|---|---|---|
| 1 | **Directory Manager** 密码 | `ipa-restore`、`ipa-ca-install`、`ipa-kra-install`、`ipa-server-certinstall`、对 `cn=config` 的 `ldapmodify`。它还锁着 `/root/cacert.p12`（根 CA 密钥的备份）和 `/root/ca-agent.p12` | 8 到 **63** 个字符（更长会让 CA 安装失败）。副本在安装时复制它；以后要改，必须在每台服务器上重复 |
| 2 | **`admin`** 密码 | 完整的 IdM 管理：网页界面、`ipa` 命令、让机器加入域、安装副本 | 至少 8 个字符。应急账户；密码规则对它也有效，所以要查它什么时候到期（`ipa user-show admin --all`） |
| 3 | 实名管理员 | 日常管理，能追溯到每个人 | 个人账户；可选一次性验证码作为第二因素 |
| 4 | 机器的一次性密码 | 不用交出管理员密码，就能让客户端或副本加入域 | 只能用一次；机器加入后就失效。不用保存 |
| 5 | 应用的登录账户 | JupyterHub、Keycloak、Grafana 之类的 LDAP 登录 | 每个应用一个；默认只读；定期更换 |
| 6 | 备份加密密钥 | `ipa-backup --gpg` 用它锁住备份；恢复时需要密钥和口令 | 在服务器之外留一份导出的副本，否则一旦失去 `ipa03`，备份也就无法读取了 |
| 7 | 把副本存到别处用的登录凭据 | 用 `rsync` 把备份传到备份服务器 | 在 `backup01` 上限制它只能访问备份目录 |
| 8 | 本地 root / 控制台访问 | IdM 停止工作时登录（Proxmox 控制台） | 不归 IdM 管 |
| 9 | 更新 DNS 用的凭据 | 发布 IdM 记录 | 归 DNS 团队 |
| – | Kerberos 主密钥 | 锁住存在 LDAP 里的 Kerberos 密钥 | 不用记（`--master-password` 已经过时） |

### 5.3 对应的 Ansible 变量

我们的 Ansible 仓库用 [ansible-freeipa](https://github.com/freeipa/ansible-freeipa) 角色（[[freeipa-operations_zh#7. 用 Ansible 自动化|VI-E-10 自动化]]）。变量和上面的选项一一对应；两个密码放在一个 `ansible-vault` 文件里：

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
