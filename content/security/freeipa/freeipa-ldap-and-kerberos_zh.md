---
title: "VI-E-07 LDAP 与 Kerberos"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_ldap_and_kerberos_zh
---

[[freeipa-ldap-and-kerberos_en|VI-E-07 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

每台 IdM 服务器里，大部分工作由两个系统来完成：**LDAP**（389 Directory Server）是一本通讯录，记着谁存在、规则是什么；**Kerberos**（MIT KDC）是售票处，负责证明某人是谁。

这一篇讲目录怎样布局、怎样维护，应用怎样登录到目录，以及 Kerberos 票据和 keytab 怎样工作。然后跟着几个真实请求，看它们怎样经过这两个系统：一次 SSH 登录、单点登录、`ipa` 命令、Kubernetes 里的一个应用、一次改密码。

目录里存的东西怎样管理，见[[freeipa-users-groups-and-policy_zh|VI-E-06 用户、组与访问策略]]；客户端这一边（SSSD、NSS、PAM）见 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份：SSSD、NSS 与 PAM]]。不依赖 FreeIPA 的 LDAP 协议本身见 [[ldap-overview_zh|VI-G-01 LDAP 笔记]]；[[ldap-kerberos_zh|VI-G-23 Kerberos 与 LDAP]] 讲的是 Active Directory 里同样的搭配。

## 1. 分工

| | LDAP（389 Directory Server） | Kerberos（MIT KDC） |
|---|---|---|
| 回答的问题 | *谁存在，有哪些信息、组和规则？* | *这真的是 alice、这台机器、这个服务吗？* |
| 数据 | 用户、组、机器、服务、HBAC、sudo、密码规则、ID 范围、CA 数据，**以及**所有 Kerberos 名字和密钥 | 没有自己的数据：KDC 通过 `ipadb` 驱动从 LDAP 读取名字和密钥 |
| 端口 | 389（StartTLS 或 GSSAPI）、636（LDAPS） | 88、464（改密码） |
| 谁在用 | SSSD、用系统账户的应用、IdM 自己、服务器之间的复制 | `kinit`、SSSD、sshd、浏览器、`ipa` 命令、LDAP 本身（GSSAPI 登录） |
| 网络上传的是什么 | GSSAPI（Kerberos）登录，或 TLS 里的简单登录 | 密码从不在网络上传，传的是票据 |

它们周围还有几个部分：Dogtag CA 为 LDAP、Apache 和 KDC 签发 TLS 证书；Apache 提供网页界面和 API；DNS 告诉大家服务器在哪里。每台 IdM 服务器都运行全部这些部分，所以任何一台服务器都能回应任何请求。

**我们部署里的名字：**

| 对象 | Kerberos 名字（主体） | LDAP 条目 |
|---|---|---|
| 用户 alice | `alice@IDM.EXAMPLE.COM` | `uid=alice,cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| 组 | – | `cn=k8s-admins,cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |
| 机器 k8s-w01 | `host/k8s-w01.idm.example.com@IDM.EXAMPLE.COM` | `fqdn=k8s-w01.idm.example.com,cn=computers,cn=accounts,dc=idm,dc=example,dc=com` |
| ipa01 上的网页界面和 API | `HTTP/ipa01.idm.example.com@IDM.EXAMPLE.COM` | 位于 `cn=services,cn=accounts,dc=idm,dc=example,dc=com` 之下 |
| ipa01 上的 Directory Server | `ldap/ipa01.idm.example.com@IDM.EXAMPLE.COM` | 位于 `cn=services,cn=accounts,dc=idm,dc=example,dc=com` 之下 |
| KDC 本身 | `krbtgt/IDM.EXAMPLE.COM@IDM.EXAMPLE.COM` | 领域容器 `cn=IDM.EXAMPLE.COM,cn=kerberos,dc=idm,dc=example,dc=com` |
| 应用的绑定（登录）账户 | –（仅 LDAP） | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` |
| Directory Manager | –（仅 LDAP） | `cn=Directory Manager` |

## 2. 目录布局

每台服务器有一个 389-ds 实例 `slapd-IDM-EXAMPLE-COM`，里面有两个顶层部分（后缀），会在服务器之间复制：

| 后缀 | 内容 | 在谁之间复制 |
|---|---|---|
| `dc=idm,dc=example,dc=com`（拓扑后缀 `domain`） | 跟账户和规则有关的一切 | 所有服务器 |
| `o=ipaca`（拓扑后缀 `ca`） | Dogtag：证书、请求、CRL、配置文件 | 只在 CA 服务器之间 |

`cn=config`（服务器自己的设置）**不会**复制：匿名访问、日志级别这类每台服务器自己的设置，必须在**每一台**服务器上都做一遍。

`dc=idm,dc=example,dc=com` 下的主要子树：

| DN | 存放什么 |
|---|---|
| `cn=users,cn=accounts` | 正在使用的用户 |
| `cn=groups,cn=accounts` | 用户组（POSIX 和非 POSIX） |
| `cn=computers,cn=accounts` | 机器 |
| `cn=services,cn=accounts` | Kerberos 服务名字 |
| `cn=hostgroups,cn=accounts` | 主机组 |
| `cn=roles`、`cn=privileges`、`cn=permissions`（位于 `cn=pbac` 下） | RBAC |
| `cn=hbac`、`cn=sudo` | HBAC 和 sudo 规则 |
| `cn=accounts,cn=provisioning` 下的 `cn=staged users` / `cn=deleted users` | 暂存用户和保留下来的用户 |
| `cn=sysaccounts,cn=etc` | LDAP 系统（登录）账户 |
| `cn=ipaconfig,cn=etc` | IdM 全局设置 |
| `cn=certificates,cn=ipa,cn=etc` | IdM 信任的 CA 证书 |
| `cn=ca_renewal,cn=ipa,cn=etc` | 已续期的共享系统证书 |
| `cn=dns` | DNS 区域（只在用集成 DNS 时） |
| `cn=kerberos` | 领域和 Kerberos 规则 |
| `cn=compat` | 旧式的扁平视图（只在打开 compat 插件时，第 8 节） |

> [!important] 通过 `ipa` 修改 IdM 数据
> 用 `ipa` 命令、网页界面、API 或 Ansible。直接往 LDAP 里写，会绕过 IdM 的检查、它的插件和它分配 ID 号码的过程。有文档写明的例外是：从外部创建暂存用户、少数几个 `cn=config` 设置，以及 Red Hat 提供的、用 `ldapmodify` 从外部管理用户的 LDIF 模板。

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

加入域的客户端有 `/etc/openldap/ldap.conf`，里面写着 `URI`、`BASE` 和 `TLS_CACERT /etc/ipa/ca.crt`，所以在那些机器上通常可以省掉 `-H` 和 `-b`。用 `ldaps://…`，或带 `-ZZ`（必须 StartTLS）的 `ldap://…`；绝不要在没加密的 LDAP 上发送简单登录的密码。

## 4. 谁能读取什么

- 默认允许匿名登录，但只能看到有限的几个属性。
- 每个已经登录的身份（用户、机器、系统账户）都能读取标准的用户、组和机器属性。对大多数只需要让用户登录、读取用户组的应用，这就够了。
- 修改和敏感属性由 RBAC 权限控制，它底层用的是 LDAP 访问规则（ACI），见 [[freeipa-users-groups-and-policy_zh#8. 委派管理（RBAC）|VI-E-06 RBAC]]。

## 5. 应用绑定账户

有些应用用不了 Kerberos，比如 JupyterHub 的 LDAP 登录、Keycloak 从 LDAP 读用户、Grafana 和各种网络设备。它们用自己的**系统账户**登录。它不是 POSIX 用户，也不能登录机器。绝不要让应用以某个人的身份或以 Directory Manager 的身份登录。

### 5.1 创建系统账户

```bash
kinit admin
ipa -v sysaccount-add jupyterhub --random     # -v 打印绑定 DN；记下随机密码
ipa sysaccount-find
ipa sysaccount-disable jupyterhub             # 禁止它绑定（也有 sysaccount-enable）
ipa sysaccount-mod --help                     # 修改选项，包括修改密码
```

登录 DN 是 `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com`。把密码放在 Kubernetes Secret 或外部的密码保险库里，每个应用一个账户，并定期更换密码。

### 5.2 通过角色给额外权限

例如，一个密码同步服务需要设置用户密码，又不能强制用户下次登录时改密码：

```bash
ipa sysaccount-add pwsync --random
ipa privilege-add 'pwsync password change privilege'
ipa privilege-add-permission 'pwsync password change privilege' --permission='System: Change User password'
ipa role-add 'pwsync role'
ipa role-add-privilege 'pwsync role' --privilege='pwsync password change privilege'
ipa role-add-member 'pwsync role' --sysaccounts=pwsync
ipa sysaccount-policy pwsync --privileged=true    # 对应用会访问的每一台服务器都执行
```

“特权”这个设置存在 `ipa_pwd_extop` 插件的配置里，而这些配置不会复制：它只在设置它的那台服务器上生效（用 `ipa --force-server=…`，或者在每台服务器上执行一遍），并且那台服务器的 Directory Server 需要重启。密码规则仍然有效。

### 5.3 应用这一边的设置

| 设置 | 值 |
|---|---|
| URI | `ldaps://ipa01.idm.example.com`（加上 `ipa02` 作为后备），或必须 StartTLS 的 `ldap://…` |
| CA 文件 | `/etc/ipa/ca.crt`（在 Kubernetes 里：ConfigMap，[[kubernetes-trust-freeipa-ca_zh\|VI-F-01 Kubernetes 信任]]） |
| 登录（绑定）DN | `uid=jupyterhub,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com` |
| 用户基准 | `cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| 用户过滤器 | `(&(objectClass=posixAccount)(uid={username}))` |
| 组基准 | `cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |
| 组检查 | `memberOf=cn=hpc-users,cn=groups,cn=accounts,dc=idm,dc=example,dc=com` |

如果设置了 `EnforceLDAPOTP`，用户的简单登录就需要一次性验证码；系统账户不受影响，因为它们带有 `simpleSecurityObject` 对象类。

### 5.4 测试 TLS 连接

在应用运行的地方，用核实过的 CA 文件执行：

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
| `LDAPTLS_CACERT` / `LDAPTLS_REQCERT=demand` | `ldap.conf` 里 `TLS_CACERT` / `TLS_REQCERT` 的单条命令版本；证书不受信任或名字不匹配时，`demand` 会让它停下 |
| `-x` | 简单登录（这里是匿名，因为没有 `-D`） |
| `-b '' -s base` | 搜索根 DSE（空基准，范围 base） |
| `-ZZ`（StartTLS 方式：`-H ldap://…:389 -ZZ`） | 启动 TLS，做不到就**失败**（只用 `-Z` 会在不加密的情况下继续） |

`s_client` 各选项的含义见 [[tls-handshake-and-verification_zh#5.1 openssl s_client|VI-B-01 TLS 第 5.1 节]]。

## 6. Directory Manager

`cn=Directory Manager` 是 LDAP 超级用户，就像一把万能钥匙。它跳过所有访问规则，添加 CA（`ipa-ca-install`）、恢复、安装 KRA、`ipa-server-certinstall`、`ipa-compat-manage` 这类工作都需要它。安装副本不需要它：每个副本会从它加入的那台服务器复制打乱过的密码（哈希）。绝不要在日常工作或应用里用它。

它的密码**在每台服务器上分开**存在 `dse.ldif` 里。要重置它（比如密码丢了），在**每台**服务器上重复：

```bash
sudo pwdhash -D /etc/dirsrv/slapd-IDM-EXAMPLE-COM 'NEW-DM-PASSWORD'   # 打印 {PBKDF2_SHA256}…
sudo ipactl stop
sudo vi /etc/dirsrv/slapd-IDM-EXAMPLE-COM/dse.ldif      # 设置  nsslapd-rootpw: {PBKDF2_SHA256}…
sudo ipactl start
```

这个密码还锁着 `/root/cacert.p12` 和 `/root/ca-agent.p12`；改了之后要更新设置表（[[freeipa-overview-and-planning_zh#5.2 管理账户与密码|VI-E-01 参数表]]）。

## 7. 限制匿名访问

`nsslapd-allow-anonymous-access` 可以是 `on`（默认）、`rootdse`（匿名客户端只能看到根 DSE）或 `off`。Red Hat 推荐 `rootdse` 而不是 `off`，这样客户端仍然能查到服务器能做什么。改之前，先确认没有客户端依赖匿名读取（旧客户端、realmd 的自动发现、任何读 compat 树的东西）。这个设置在 `cn=config` 里，所以要**在每台服务器上都做一遍**。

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

compat 插件（slapi-nis）在 `cn=compat` 下，为旧式 LDAP 客户端（老的 Unix 系统、某些存储设备）发布一个扁平的、RFC 2307 风格的视图。在新装的 FreeIPA 4.13 上它是**停用**的。在 Rocky 10 上，它也不能再充当 NIS 服务器了。

```bash
sudo ipa-compat-manage status
sudo ipa-compat-manage enable        # 会询问 Directory Manager 密码
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM
```

这是每台服务器单独的设置。对现代客户端，改用 SSSD，让它们指向 `cn=accounts`。

## 9. 日志、审计与 389-ds 工具

| 文件 | 内容 |
|---|---|
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/access` | 每个连接、登录、搜索和修改，带结果码和耗时（`etime`、`wtime`） |
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/errors` | 错误、复制消息、插件输出 |
| `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/audit` | 打开审计日志后的每一次修改 |

审计日志是最完整的修改记录，因为修改也可能直接通过 LDAP 进来，而不只是通过 API。在每台服务器上都打开它：

```bash
sudo dsconf slapd-IDM-EXAMPLE-COM config replace nsslapd-auditlog-logging-enabled=on
```

`dsconf` 和 `dsctl` 可以用在 IdM 实例上。以 root 身份运行时，写上实例名就行（LDAPI 自动绑定会帮你登录）；从另一台机器上操作时，传入 `-D "cn=Directory Manager" ldaps://host`。启动和停止 IdM 用 `systemctl` 或 `ipactl`，绝不要用 `dsctl`。

```bash
sudo dsctl slapd-IDM-EXAMPLE-COM healthcheck                 # Rocky 10.3：实例停止时也能运行
sudo dsconf slapd-IDM-EXAMPLE-COM replication monitor        # 所有复制协议的状态
sudo dsconf slapd-IDM-EXAMPLE-COM repl-agmt list --suffix="dc=idm,dc=example,dc=com"
sudo dsconf slapd-IDM-EXAMPLE-COM backend config get         # 数据库设置
sudo dsconf slapd-IDM-EXAMPLE-COM monitor server             # 连接、线程、操作
```

**LMDB：**Rocky 10 上的 389-ds 3.x 只创建 LMDB 实例。最重要的设置是 `nsslapd-mdb-max-size`（在 `cn=mdb,cn=config,cn=ldbm database,cn=plugins,cn=config` 里）：要大到装得下全部数据，但不要大得离谱，因为这个文件会被映射进内存。较新的版本还提供 `dsconf … repl-conflict delete-all`、`dsconf … config refresh-certs`（不用重启就能加载新的 TLS 证书），以及 `cn=monitor` 里的线程池数字。

## 10. Kerberos 要点

Kerberos 就像音乐节的手环。在 **AS 交换**里，用户证明自己知道由密码算出来的那把密钥（预认证），然后拿到一张 **TGT**，也就是手环。在 **TGS 交换**里，用 TGT 换一张给某个特定服务的**服务票据**，就像出示手环进某一个帐篷。服务用自己 **keytab** 里的长期密钥打开这张票据并接受它，既不用联系 KDC，也从来看不到密码。密码从不在网络上传。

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

### 10.1 日常的票据命令

```bash
kinit alice                 # 获取 TGT（管理员重置后会强制修改密码）
klist                       # 缓存中的票据（默认为 KCM:）
kdestroy -A                 # 删除所有票据
kvno HTTP/web01.idm.example.com   # 获取一个服务票据：测试 KDC 和该主体
```

### 10.2 服务名字和 keytab

每个服务在 IdM 里需要有自己的名字（**主体**，principal），在它的机器上需要有一个 keytab：

```bash
ipa service-add HTTP/web01.idm.example.com        # 该主机必须已在 IdM 中
# 在 web01 上以 root 执行（用主机 keytab 认证）
sudo ipa-getkeytab -s ipa01.idm.example.com -p HTTP/web01.idm.example.com -k /etc/httpd/conf/http.keytab
```

`ipa-getkeytab` **默认会生成新密钥**，这会让这个 keytab 现有的每一份副本都失效（比如负载均衡器后面其他节点上的副本）。要取回当前的密钥，改加 `-r`，并允许其他机器也这样做：

```bash
ipa service-allow-retrieve-keytab HTTP/web01.idm.example.com --hosts=web02.idm.example.com
sudo ipa-getkeytab -r -s ipa01.idm.example.com -p HTTP/web01.idm.example.com -k /etc/httpd/conf/http.keytab   # 在 web02 上
```

### 10.3 票据能用多久

票据默认能用 1 天，可以续期到 7 天。各台机器的时钟最多相差 5 分钟。

```bash
ipa krbtpolicy-show
ipa krbtpolicy-mod --maxlife=86400 --maxrenew=604800       # 全局
ipa krbtpolicy-mod alice --maxlife=36000                   # 针对某个用户
```

### 10.4 规则、日志和更多资料

- 更多主题见 RHEL 10 手册 *Managing IdM users, groups, hosts, and access control rules*：给一个主体起额外的名字（`ipa user-add-principal`）、PKINIT（用证书或智能卡 `kinit`；Rocky 10 只支持 Diffie-Hellman PKINIT）、PAC 信息、约束委派和基于资源的委派，以及 KDC 代理（走 HTTPS 的 Kerberos）。
- 绝不要用 `kadmin.local` 修改 IdM 主体；用 `ipa` 命令，它会让 LDAP 条目保持一致。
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

SSSD 会在本地保存一份账户、规则以及（成功登录后的）登录信息，所以服务器都没有回应时，登录还能维持一段时间。客户端内部发生的事（NSS、PAM 模块、SSSD 的各个部分和它的本地副本）见 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份]]。

### 11.2 从工作站单点登录

1. `kinit alice-adm`（或者在加入域的工作站上通过 GDM 登录）向一个 KDC 发一次 AS-REQ，并保存一张 **TGT**。
2. `ssh alice-adm@ipa01.idm.example.com`：客户端用 TGT 申请一张 `host/ipa01.idm.example.com` 的票据（TGS-REQ）。
3. sshd 用自己的 keytab 打开这张票据并接受它（AP-REQ）。不用输密码，也不发送密码，但仍然由 HBAC 决定是否允许。
4. 打开了 Negotiate 的浏览器对 `HTTP/ipa01.idm.example.com` 做同样的事（SPNEGO）：这就是网页界面的单点登录。

### 11.3 `ipa` 命令行与 Web UI

1. 通过 HTTPS 连到 Apache 上的 `/ipa/json`，用 IdM 根 CA 检查。
2. 用一张 `HTTP/ipa01…` 的票据登录（命令行和单点登录）。用密码表单时，服务器替你拿到这张票据，并把它放在一个加密的会话里。
3. IdM **以你的身份**做 LDAP 操作（Kerberos 约束委派、GSSAPI 登录），所以由 LDAP 访问规则（RBAC 就是用它们搭起来的）决定你能改什么。
4. 修改写在那台服务器上，几秒内复制到其他服务器。

### 11.4 Kubernetes 中的应用（JupyterHub、Keycloak）

应用通过 LDAPS 连到 636 端口，用 ConfigMap 里的 CA 检查 TLS。它先用自己的系统账户登录（第 5 节）并搜索这个用户；然后以这个用户的 DN 和用户输入的密码登录一次，以此检查密码；最后从 `memberOf` 读取用户组。整个过程不涉及 Kerberos，应用也从不保存用户密码。Keycloak 从 LDAP 读用户也是这样工作的（[[sso-and-keycloak_zh|VI-H-02 SSO 与 Keycloak]]）。

### 11.5 修改密码

`kpasswd`（464 端口）、`ipa passwd` 和网页界面最后都走到 Directory Server 插件 `ipa_pwd_extop`。它同时更新 LDAP 里打乱过的密码和 Kerberos 密钥，修改会复制到每台服务器，所以每个 KDC 都知道新密钥。两条路都执行密码规则。锁定计数器在每台服务器上单独计数，不会复制，所以有 `N` 台服务器时，攻击者大约能试 `N × maxfail` 次。

### 11.6 服务器之间

两个 LDAP 部分通过 389 端口复制，用 `ldap/` 主体做 GSSAPI 登录：`domain`（`dc=idm,dc=example,dc=com`）在所有服务器之间复制，`ca`（`o=ipaca`）在 CA 服务器之间复制。安装副本时，Custodia 通过 HTTPS 传送 CA 密钥（[[freeipa-replicas-and-topology_zh|VI-E-04 副本]]）。

### 11.7 为什么 DNS 和时间很重要

- 客户端通过 SRV 记录找到 LDAP 和 KDC，并从 `_kerberos` TXT 记录得知领域。少一条记录，就可能导致加入域失败，或者没法切换到另一台服务器（[[freeipa-dns-records_zh|VI-E-02 DNS 记录]]）。
- Kerberos 主体和 TLS 证书都绑在完整名字（FQDN）上，所以从名字查地址和从地址查名字的 DNS 必须一致。
- 时钟相差超过 5 分钟，Kerberos 就会拒绝请求。
- `ipa-ca` 必须指向 CA 服务器，因为签发的证书指向它来做 OCSP 和 CRL。
