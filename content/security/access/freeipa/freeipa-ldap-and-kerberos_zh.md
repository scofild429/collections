---
title: "VI.E.07 FreeIPA 的 LDAP 与 Kerberos：目录、票据以及两者如何协作"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_ldap_and_kerberos_zh
---

[[freeipa-ldap-and-kerberos_en|VI.E.07 English]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

在每台 IdM 服务器内部，大部分工作由两个协议完成：**LDAP**（389 Directory Server）保存谁存在以及有哪些策略，**Kerberos**（MIT KDC）证明某人是谁。本篇说明目录如何组织和管理、应用如何绑定到它、Kerberos 票据和 keytab 如何工作，然后跟踪几个真实请求（SSH 登录、单点登录、`ipa` 命令行、Kubernetes 中的应用、修改密码）在两者之间的流转。目录中存放的对象按[[freeipa-users-groups-and-policy_zh|VI.E.06 用户、组与访问策略]]中的方法管理；客户端一侧（SSSD、NSS、PAM）见 [[linux-identity-sssd-nss-pam_zh|VI.I.01 Linux 身份：SSSD、NSS 与 PAM]]。不依赖 FreeIPA 的 LDAP 协议本身见 [[ldap-overview_zh|VI.G.01 LDAP 笔记]]；[[ldap-kerberos_zh|VI.G.24 Kerberos 与 LDAP]] 讲的是 Active Directory 中同样的分工。

## 1. 分工

| | LDAP（389 Directory Server） | Kerberos（MIT KDC） |
|---|---|---|
| 回答的问题 | *谁存在，有哪些属性、组和策略？* | *这真的是 alice、这台主机、这个服务吗？* |
| 数据 | 用户、组、主机、服务、HBAC、sudo、密码策略、ID 范围、CA 数据，**以及**所有 Kerberos 主体和密钥 | 没有自己的数据：KDC 通过 `ipadb` 驱动从 LDAP 读取主体和密钥 |
| 端口 | 389（StartTLS 或 GSSAPI）、636（LDAPS） | 88、464（改密） |
| 使用者 | SSSD、使用系统账户的应用、IdM 框架、复制 | `kinit`、SSSD、sshd、浏览器、`ipa` 命令行、LDAP 本身（GSSAPI 绑定） |
| 线路上传输的 | GSSAPI（Kerberos）绑定，或 TLS 内的简单绑定 | 密码从不传输；传输的是票据 |

围绕它们的是：Dogtag CA 为 LDAP、Apache 和 KDC 签发 TLS 证书；Apache 提供 Web UI 和 API；DNS 告诉所有人服务器在哪里。每台 IdM 服务器都运行全部这些组件，所以任何一台服务器都能响应任何请求。

**我们部署中的名称：**

| 对象 | Kerberos 主体 | LDAP 条目 |
|---|---|---|
| 用户 alice | `alice@IDM.EXAMPLE.COM` | `uid=alice,cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| 组 | – | `cn=k8s-admins,cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |
| 主机 k8s-w01 | `host/k8s-w01.idm.example.com@IDM.EXAMPLE.COM` | `fqdn=k8s-w01.idm.example.com,cn=computers,cn=accounts,dc=idm,dc=example,dc=com` |
| ipa01 上的 Web UI 和 API | `HTTP/ipa01.idm.example.com@IDM.EXAMPLE.COM` | 位于 `cn=services,cn=accounts,dc=idm,dc=example,dc=com` 之下 |
| ipa01 上的 Directory Server | `ldap/ipa01.idm.example.com@IDM.EXAMPLE.COM` | 位于 `cn=services,cn=accounts,dc=idm,dc=example,dc=com` 之下 |
| KDC 本身 | `krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM` | 领域容器 `cn=IDM.EXAMPLE.COM,cn=kerberos,dc=idm,dc=example,dc=com` |
| 应用绑定账户 | –（仅 LDAP） | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` |
| Directory Manager | –（仅 LDAP） | `cn=Directory Manager` |

## 2. 目录布局

每台服务器一个 389-ds 实例 `slapd-IDM-EXAMPLE-COM`，包含两个会复制的后缀：

| 后缀 | 内容 | 在谁之间复制 |
|---|---|---|
| `dc=idm,dc=example,dc=com`（拓扑后缀 `domain`） | 与身份和策略有关的一切 | 所有服务器 |
| `o=ipaca`（拓扑后缀 `ca`） | Dogtag：证书、请求、CRL、配置文件 | 仅 CA 服务器 |

`cn=config`（服务器配置）**不会**复制：匿名访问、日志级别等每台服务器自己的设置必须在**每一台**服务器上应用。

`dc=idm,dc=example,dc=com` 下的主要子树：

| DN | 存放什么 |
|---|---|
| `cn=users,cn=accounts` | 活动用户 |
| `cn=groups,cn=accounts` | 用户组（POSIX 和非 POSIX） |
| `cn=computers,cn=accounts` | 主机 |
| `cn=services,cn=accounts` | Kerberos 服务主体 |
| `cn=hostgroups,cn=accounts` | 主机组 |
| `cn=roles`、`cn=privileges`、`cn=permissions`（位于 `cn=pbac` 下） | RBAC |
| `cn=hbac`、`cn=sudo` | HBAC 和 sudo 规则 |
| `cn=accounts,cn=provisioning` 下的 `cn=staged users` / `cn=deleted users` | 暂存用户和保留的用户 |
| `cn=sysaccounts,cn=etc` | LDAP 系统（绑定）账户 |
| `cn=ipaconfig,cn=etc` | IdM 全局配置 |
| `cn=certificates,cn=ipa,cn=etc` | IdM 信任的 CA 证书 |
| `cn=ca_renewal,cn=ipa,cn=etc` | 已续期的共享系统证书 |
| `cn=dns` | DNS 区域（仅集成 DNS） |
| `cn=kerberos` | 领域和 Kerberos 策略 |
| `cn=compat` | 旧式扁平视图（仅在启用 compat 插件时，见第 8 节） |

> [!important] 通过 `ipa` 修改 IdM 数据
> 使用命令行、Web UI、API 或 Ansible。直接写 LDAP 会绕过校验、插件逻辑和 ID 分配。有文档说明的例外是：暂存用户的预置、少数 `cn=config` 设置，以及 Red Hat 提供的用 `ldapmodify` 在外部管理用户的 LDIF 模板。

## 3. 搜索目录

```bash
# 以持有 Kerberos 票据的用户身份（推荐：线路上没有密码）
kinit alice
ldapsearch -Y GSSAPI -H ldaps://ipa01.idm.example.com \
  -b "cn=users,cn=accounts,dc=idm,dc=example,dc=com" "(uid=alice)" uid uidNumber memberOf

# 匿名（在限制匿名访问之前可用，见第 7 节）
ldapsearch -x -H ldap://ipa01.idm.example.com -ZZ -b "dc=idm,dc=example,dc=com" -s base

# 以 Directory Manager 身份（配置、排障）
ldapsearch -x -D "cn=Directory Manager" -W -H ldaps://ipa01.idm.example.com -b cn=config -s base

# 在服务器上以 root 通过 LDAPI 套接字（自动绑定把 root 映射为 Directory Manager）
sudo ldapsearch -Y EXTERNAL -H ldapi://%2Frun%2Fslapd-IDM-EXAMPLE-COM.socket -b cn=config -s base
```

已注册的客户端有 `/etc/openldap/ldap.conf`，其中包含 `URI`、`BASE` 和 `TLS_CACERT /etc/ipa/ca.crt`，所以在那里通常可以省略 `-H` 和 `-b`。使用 `ldaps://…`，或带 `-ZZ`（强制 StartTLS）的 `ldap://…`；绝不要在明文 LDAP 上发送简单绑定的密码。

## 4. 谁能读取什么

- 默认允许匿名绑定，但只能看到有限的属性。
- 每个已认证的身份（用户、主机、系统账户）都能读取标准的用户、组和主机属性。对于只需要认证用户和读取组成员关系的大多数应用，这就够了。
- 写操作和敏感属性由 RBAC 权限控制，其底层就是 LDAP ACI（见 [[freeipa-users-groups-and-policy_zh#8. 委派管理（RBAC）|VI.E.06 RBAC]]）。

## 5. 应用绑定账户

无法使用 Kerberos 的应用（JupyterHub 的 LDAP 认证器、Keycloak 的 LDAP 联合、Grafana、各种设备）用专门的**系统账户**绑定。它不是 POSIX 用户，也不能登录主机。绝不要让应用以某个人的身份或以 Directory Manager 身份绑定。

```bash
kinit admin
ipa -v sysaccount-add jupyterhub --random     # -v 打印绑定 DN；记下随机密码
ipa sysaccount-find
ipa sysaccount-disable jupyterhub             # 禁止它绑定（也有 sysaccount-enable）
ipa sysaccount-mod --help                     # 修改选项，包括修改密码
```

绑定 DN 为 `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com`。把密码存放在 Kubernetes Secret 或外部密钥库中，每个应用一个账户，并定期轮换。

**通过角色赋予额外权限。** 示例：一个密码同步服务，可以设置用户密码而不强制用户下次登录时修改：

```bash
ipa sysaccount-add pwsync --random
ipa privilege-add 'pwsync password change privilege'
ipa privilege-add-permission 'pwsync password change privilege' --permission='System: Change User password'
ipa role-add 'pwsync role'
ipa role-add-privilege 'pwsync role' --privilege='pwsync password change privilege'
ipa role-add-member 'pwsync role' --sysaccounts=pwsync
ipa sysaccount-policy pwsync --privileged=true    # 对应用会访问的每一台服务器都执行
```

“特权”设置位于不复制的 `ipa_pwd_extop` 插件配置中：它只对设置它的那台服务器生效（用 `ipa --force-server=…` 或在每台服务器上执行），并且那台服务器的 Directory Server 需要重启。密码策略检查依然适用。

**应用设置：**

| 设置 | 值 |
|---|---|
| URI | `ldaps://ipa01.idm.example.com`（加上 `ipa02` 作为后备），或使用强制 StartTLS 的 `ldap://…` |
| CA 文件 | `/etc/ipa/ca.crt`（在 Kubernetes 中：ConfigMap，见 [[kubernetes-trust-freeipa-ca_zh\|VI.F.01 Kubernetes 信任]]） |
| 绑定 DN | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` |
| 用户基准 | `cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| 用户过滤器 | `(&(objectClass=posixAccount)(uid={username}))` |
| 组基准 | `cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |
| 组检查 | `memberOf=cn=hpc-users,cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |

如果设置了 `EnforceLDAPOTP`，用户的简单绑定需要 OTP；系统账户不受影响，因为它们带有 `simpleSecurityObject` 对象类。

**测试 TLS 端点**，在应用运行的地方用已验证的 CA 文件执行：

```bash
# LDAPS（636）
openssl s_client -connect ipa01.idm.example.com:636 -servername ipa01.idm.example.com \
  -verify_hostname ipa01.idm.example.com -CAfile ./freeipa-ca.crt -verify_return_error </dev/null
# StartTLS（389）
openssl s_client -starttls ldap -connect ipa01.idm.example.com:389 -servername ipa01.idm.example.com \
  -verify_hostname ipa01.idm.example.com -CAfile ./freeipa-ca.crt -verify_return_error </dev/null
# 不带凭据的匿名根 DSE 查询（服务器策略可能限制它）
LDAPTLS_CACERT=./freeipa-ca.crt LDAPTLS_REQCERT=demand \
  ldapsearch -x -H ldaps://ipa01.idm.example.com:636 -b '' -s base '(objectClass=*)' namingContexts
```

| 参数 | 用途 |
|---|---|
| `LDAPTLS_CACERT` / `LDAPTLS_REQCERT=demand` | `ldap.conf` 中 `TLS_CACERT` / `TLS_REQCERT` 的单条命令形式；`demand` 在证书不受信任或名称不匹配时中止 |
| `-x` | 简单认证（这里是匿名，因为没有 `-D`） |
| `-b '' -s base` | 搜索根 DSE（空基准，范围 base） |
| `-ZZ`（StartTLS 方式：`-H ldap://…:389 -ZZ`） | 发起 StartTLS，失败则**终止**（只用 `-Z` 会以明文继续） |

`s_client` 各选项的含义见 [[tls-handshake-and-verification_zh#5.1 openssl s_client|VI.B.01 TLS 第 5.1 节]]。

## 6. Directory Manager

`cn=Directory Manager` 是 LDAP 超级用户。它绕过所有访问控制，添加 CA（`ipa-ca-install`）、恢复、安装 KRA、`ipa-server-certinstall`、`ipa-compat-manage` 等任务都需要它。安装副本不需要它：每个副本从它加入的服务器复制密码哈希。绝不要在日常工作或应用中使用它。

它的密码**按服务器**保存在 `dse.ldif` 中。要重置它（例如丢失时），在**每台**服务器上重复：

```bash
sudo pwdhash -D /etc/dirsrv/slapd-IDM-EXAMPLE-COM 'NEW-DM-PASSWORD'   # 打印 {PBKDF2_SHA256}…
sudo ipactl stop
sudo vi /etc/dirsrv/slapd-IDM-EXAMPLE-COM/dse.ldif      # 设置  nsslapd-rootpw: {PBKDF2_SHA256}…
sudo ipactl start
```

该密码还用于加密 `/root/cacert.p12` 和 `/root/ca-agent.p12`；修改后要更新参数表中的对应条目（见[[freeipa-overview-and-planning_zh#5.2 管理账户与密码|VI.E.01 参数表]]）。

## 7. 限制匿名访问

`nsslapd-allow-anonymous-access` 可以是 `on`（默认）、`rootdse`（匿名客户端只能看到根 DSE）或 `off`。Red Hat 推荐 `rootdse` 而不是 `off`，这样客户端仍能发现服务器的能力。修改前，确认没有客户端依赖匿名读取（旧客户端、realmd 发现、compat 树的使用者）。该设置位于 `cn=config`，所以要**在每台服务器上应用**。

```bash
ldapmodify -x -D "cn=Directory Manager" -W -H ldaps://ipa01.idm.example.com <<'EOF'
dn: cn=config
changetype: modify
replace: nsslapd-allow-anonymous-access
nsslapd-allow-anonymous-access: rootdse
EOF
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM
ldapsearch -x -D "cn=Directory Manager" -W -H ldaps://ipa01.idm.example.com -b cn=config -s base nsslapd-allow-anonymous-access
```

在 Rocky 10 上，SSSD 默认匿名读取根 DSE。如果设置为 `off`，要在 SSSD 中设置 `ldap_read_rootdse = authenticated`（或 `never`）。

## 8. compat 树

compat 插件（slapi-nis）在 `cn=compat` 下为旧式 LDAP 客户端（老的 Unix 系统、某些存储设备）发布一个扁平的、RFC 2307 风格的视图。在新的 FreeIPA 4.13 安装中它是**禁用**的，Rocky 10 上也不再有 NIS 服务器模拟。

```bash
sudo ipa-compat-manage status
sudo ipa-compat-manage enable        # 会询问 Directory Manager 密码
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM
```

它是每台服务器单独的配置。现代客户端应通过 SSSD 指向 `cn=accounts`。

## 9. 日志、审计与 389-ds 工具

| 文件 | 内容 |
|---|---|
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/access` | 每个连接、绑定、搜索和修改，带结果码和耗时（`etime`、`wtime`） |
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/errors` | 错误、复制消息、插件输出 |
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/audit` | 启用审计日志后的每一次写操作 |

审计日志是最完整的变更记录，因为变更也可能经由原始 LDAP 到达，而不只是通过 API。在每台服务器上启用它：

```bash
sudo dsconf slapd-IDM-EXAMPLE-COM config replace nsslapd-auditlog-logging-enabled=on
```

`dsconf` 和 `dsctl` 可用于 IdM 实例。以 root 身份时按名字指定实例（LDAPI 自动绑定）；远程时传入 `-D "cn=Directory Manager" ldaps://host`。启动和停止 IdM 用 `systemctl` 或 `ipactl`，绝不要用 `dsctl`。

```bash
sudo dsctl slapd-IDM-EXAMPLE-COM healthcheck                 # Rocky 10.3：实例停止时也能运行
sudo dsconf slapd-IDM-EXAMPLE-COM replication monitor        # 所有复制协议的状态
sudo dsconf slapd-IDM-EXAMPLE-COM repl-agmt list --suffix="dc=idm,dc=example,dc=com"
sudo dsconf slapd-IDM-EXAMPLE-COM backend config get         # 数据库设置
sudo dsconf slapd-IDM-EXAMPLE-COM monitor server             # 连接、线程、操作
```

**LMDB：** Rocky 10 上的 389-ds 3.x 只创建 LMDB 实例。重要的设置是 `nsslapd-mdb-max-size`（位于 `cn=mdb,cn=config,cn=ldbm database,cn=plugins,cn=config`）：要足够容纳全部数据，但不要过大，因为该文件是内存映射的。较新的版本还提供 `dsconf … repl-conflict delete-all`、`dsconf … config refresh-certs`（无需重启即可加载新的 TLS 证书）以及 `cn=monitor` 中的线程池指标。

## 10. Kerberos 要点

在 **AS 交换**中，用户证明自己知道由密码派生的密钥（预认证），并获得 **TGT**。在 **TGS 交换**中，用 TGT 换取某一个服务的**服务票据**。服务用其 **keytab** 中的长期密钥解密该票据并接受它，既不需要联系 KDC，也从不看到密码。密码从不在网络上传输。

```mermaid
sequenceDiagram
    participant C as 客户端（alice）
    participant KA as KDC：认证服务
    participant KT as KDC：票据授予服务
    participant S as 服务（host/k8s-w01）
    C->>KA: 请求 krbtgt 的 AS-REQ，用密码派生的密钥做预认证
    KA-->>C: AS-REP：TGT + 会话密钥，只有用 alice 的密钥才能读取
    C->>KT: TGS-REQ：TGT + 认证符，请求 host/k8s-w01
    KT-->>C: TGS-REP：用 k8s-w01 的密钥加密的服务票据
    C->>S: AP-REQ：服务票据 + 认证符
    S->>S: 用 keytab 解密并验证；可选地回复以实现双向认证
```

```bash
kinit alice                 # 获取 TGT（管理员重置后会强制修改密码）
klist                       # 缓存中的票据（默认为 KCM:）
kdestroy -A                 # 删除所有票据
kvno HTTP/web01.idm.example.com   # 获取一个服务票据：测试 KDC 和该主体
```

**服务主体与 keytab：**

```bash
ipa service-add HTTP/web01.idm.example.com        # 该主机必须已在 IdM 中
# 在 web01 上以 root 执行（用主机 keytab 认证）
sudo ipa-getkeytab -s ipa01.idm.example.com -p HTTP/web01.idm.example.com -k /etc/httpd/conf/http.keytab
```

`ipa-getkeytab` **默认会生成新密钥**，这会使该 keytab 的所有现有副本失效（例如负载均衡的其他节点上的副本）。加 `-r` 则获取当前密钥，并允许其他主机这样做：

```bash
ipa service-allow-retrieve-keytab HTTP/web01.idm.example.com --hosts=web02.idm.example.com
sudo ipa-getkeytab -r -s ipa01.idm.example.com -p HTTP/web01.idm.example.com -k /etc/httpd/conf/http.keytab   # 在 web02 上
```

**票据有效期**（默认：1 天，可续期 7 天；时钟最多相差 5 分钟）：

```bash
ipa krbtpolicy-show
ipa krbtpolicy-mod --maxlife=86400 --maxrenew=604800       # 全局
ipa krbtpolicy-mod alice --maxlife=36000                   # 针对某个用户
```

- 更多主题见 RHEL 10 手册 *Managing IdM users, groups, hosts, and access control rules*：主体别名（`ipa user-add-principal`）、PKINIT（用证书或智能卡 `kinit`；Rocky 10 只支持 Diffie-Hellman PKINIT）、PAC 信息、约束委派和基于资源的委派，以及 KDC 代理（基于 HTTPS 的 Kerberos）。
- 绝不要用 `kadmin.local` 修改 IdM 主体；使用 `ipa` 命令，它会保持 LDAP 条目一致。
- KDC 日志：`/var/log/krb5kdc.log`、`/var/log/kadmind.log`。

## 11. LDAP 与 Kerberos 如何协作

### 11.1 在 Kubernetes 节点上用密码 SSH 登录

```mermaid
sequenceDiagram
    autonumber
    participant U as bob（终端）
    participant S as k8s-w01 上的 sshd + PAM
    participant D as k8s-w01 上的 SSSD
    participant L as ipa02 上的 LDAP
    participant K as ipa02 上的 KDC
    Note over D,K: SSSD 通过 _ldap._tcp 和 _kerberos SRV 记录找到 ipa02
    U->>S: ssh bob@k8s-w01，输入密码
    S->>D: PAM：认证 bob
    D->>L: 查询 bob（以 host/k8s-w01 做 GSSAPI 绑定，密钥来自 /etc/krb5.keytab）
    L-->>D: uidNumber、gidNumber、组、主目录、shell
    D->>K: 为 bob 发送 AS-REQ，用密码派生的密钥做预认证
    K-->>D: bob 的 TGT，存入 bob 的凭据缓存
    D->>K: 请求 host/k8s-w01 的服务票据（证明 KDC 是真的）
    K-->>D: 票据，用主机 keytab 解密
    D->>L: 获取 k8s-w01 的 HBAC 和 sudo 规则
    L-->>D: 规则
    D->>D: HBAC 检查：bob + k8s-w01 + sshd 是否允许？
    D-->>S: PAM 成功；首次登录时创建主目录
```

SSSD 会缓存身份、规则以及（成功登录后的）凭据，所以没有服务器响应时登录还能继续工作一段时间。客户端内部发生的事情（NSS、PAM 模块、SSSD 响应器和缓存）见 [[linux-identity-sssd-nss-pam_zh|VI.I.01 Linux 身份]]。

### 11.2 从工作站单点登录

1. `kinit alice-adm`（或在已注册工作站上通过 GDM 登录）向 KDC 发送一次 AS-REQ 并保存 **TGT**。
2. `ssh alice-adm@ipa01.idm.example.com`：客户端用 TGT 申请 `host/ipa01.idm.example.com` 的票据（TGS-REQ）。
3. sshd 用自己的 keytab 解密该票据并接受它（AP-REQ）。不输入也不发送密码，HBAC 仍然参与裁决。
4. 启用了 Negotiate 的浏览器对 `HTTP/ipa01.idm.example.com` 做同样的事（SPNEGO）：这就是 Web UI 的单点登录。

### 11.3 `ipa` 命令行与 Web UI

1. HTTPS 连接 Apache 上的 `/ipa/json`，用 IdM 根 CA 验证。
2. 用 `HTTP/ipa01…` 的票据认证（命令行和 SSO）。使用密码表单时，服务器代你获取该票据，并把它保存在加密会话中。
3. IdM 框架**以你的身份**执行 LDAP 操作（Kerberos 约束委派、GSSAPI 绑定），因此由 LDAP 访问控制（RBAC 就是由它们构成的）决定你能修改什么。
4. 修改写入那台服务器，并在几秒内复制到其他服务器。

### 11.4 Kubernetes 中的应用（JupyterHub、Keycloak）

通过 LDAPS 连接 636 端口，用 ConfigMap 中的 CA 验证 TLS。应用以其系统账户绑定（见第 5 节）并搜索用户，然后用用户输入的密码以该用户的 DN 绑定来校验密码，并从 `memberOf` 读取组。整个过程不涉及 Kerberos，应用也从不保存用户密码。Keycloak 的 LDAP 联合也是这样工作的（见 [[sso-and-keycloak_zh|VI.H.02 SSO 与 Keycloak]]）。

### 11.5 修改密码

`kpasswd`（464 端口）、`ipa passwd` 和 Web UI 最终都进入 Directory Server 插件 `ipa_pwd_extop`。它同时更新 LDAP 密码哈希和 Kerberos 密钥，变更复制到每台服务器，所以每个 KDC 都知道新密钥。两条路径都执行密码策略。锁定计数器按服务器保存、不复制，因此有 `N` 台服务器时，攻击者大约可以尝试 `N × maxfail` 次。

### 11.6 服务器之间

两个 LDAP 后缀通过 389 端口复制，用 `ldap/` 主体做 GSSAPI 认证：`domain`（`dc=idm,dc=example,dc=com`）在所有服务器之间复制，`ca`（`o=ipaca`）在 CA 服务器之间复制。安装副本时，Custodia 通过 HTTPS 传送 CA 密钥（见[[freeipa-replicas-and-topology_zh|VI.E.04 副本]]）。

### 11.7 为什么 DNS 和时间很重要

- 客户端通过 SRV 记录定位 LDAP 和 KDC，并从 `_kerberos` TXT 记录得知领域：缺少记录就意味着注册失败或无法故障切换（见 [[freeipa-dns-records_zh|VI.E.02 DNS 记录]]）。
- Kerberos 主体和 TLS 证书都与 FQDN 绑定，所以正向和反向 DNS 必须一致。
- Kerberos 拒绝相差超过 5 分钟的时钟。
- `ipa-ca` 必须解析到 CA 服务器，因为签发的证书指向它来做 OCSP 和 CRL。
