---
title: "VI.I.01 Linux 身份：SSSD、NSS 与 PAM"
unlisted: true
permalink: infra/web_and_cross_system_identity/linux_identity_sssd_nss_pam_zh
---

[[linux-identity-sssd-nss-pam_en|VI.I.01 English]] · [[security/identity/unix-identity/index|VI.I.00 跨系统 Unix 身份]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

Keycloak 为 **Web 应用**提供集中身份；SSSD 为 **Linux** 提供集中身份。本篇讲 FreeIPA 域的客户端一侧：NSS 如何回答“这个用户是谁？”，PAM 如何回答“他能登录吗？”，以及 SSSD 如何把两者连接到 FreeIPA 并缓存答案。SSSD 与 IdM 服务器之间在线路上发生的事（LDAP 查询、Kerberos 交换）见 [[freeipa-ldap-and-kerberos_zh#11.1 在 Kubernetes 节点上用密码 SSH 登录|VI.E.07 LDAP 与 Kerberos 第 11.1 节]]；SSSD 执行的 HBAC 和 sudo 规则在[[freeipa-users-groups-and-policy_zh|VI.E.06 用户、组与策略]]中定义。若要让 SSSD 改为连接普通 LDAP 目录（OpenLDAP、389 DS）或 Active Directory，见[[ldap-linux-integration_zh#4. 配置 SSSD|VI.G.25 Linux 接入 LDAP 第 4 节]]。

![VI.I.02 统一身份工作流程（A3，英文）。B 区（Linux 路径）是本篇的主题：步骤 B1–B15 跟随一次 SSH 密码登录，依次经过 sshd、NSS、PAM、SSSD 和 FreeIPA](identity_workflow_a3.svg)

示例（与图中 B 区一致）：主机 `node01.example.org`，IdM 服务器 `ipa.example.org`，领域 `EXAMPLE.ORG`，用户 `alice`，UID/GID 10001，属于组 `researchers`（GID 10020）。

## 1. Linux 为什么需要 SSSD

独立的 Linux 系统把用户保存在文件中：

| 文件 | 内容 |
|---|---|
| `/etc/passwd` | 用户名、UID、GID、GECOS、家目录、shell |
| `/etc/shadow` | 密码哈希和密码有效期 |
| `/etc/group`、`/etc/gshadow` | 组及其成员 |
| `/etc/sudoers` | sudo 规则 |

在有大量主机和用户的集群上，让这些文件在每台机器上都一致是不现实的，而同一用户在两台主机上的 UID 不同，会破坏共享存储上的文件属主。有了 FreeIPA，身份只需集中管理**一次**；每台主机上的 SSSD 按需获取，不会往 `/etc/passwd` 里复制任何东西。主机用 `ipa-client-install` 加入域，它会写入 keytab、`sssd.conf`、`krb5.conf` 并选择 authselect 配置（见[[freeipa-client-enrollment_zh#1. 注册做了什么|VI.E.05 注册做了什么]]）。在单台机器上管理本地用户和组，见[[linux-hostname-and-users_zh#2. 用户、组与 root|VII.A.02 主机名、用户与 root 账户第 2 节]]。

## 2. 组成部分

```mermaid
flowchart TD
    A[命令：id、getent、ls -l] --> N[NSS：libnss_sss]
    B[登录服务：sshd、login、sudo] --> P[PAM：pam_sss]
    B --> N
    N --> NS[SSSD nss 响应器]
    P --> PS[SSSD pam 响应器]
    subgraph S[SSSD]
        NS --> C[(缓存)]
        PS --> C
        NS --> E[域后端：id / auth / access 提供者]
        PS --> E
    end
    E -->|LDAP：身份和策略| F[FreeIPA]
    E -->|Kerberos：认证| F
```

| 部分 | 作用 |
|---|---|
| 客户端库 | 加载到应用中的 `libnss_sss.so.2`（NSS）和 `pam_sss.so`（PAM）；它们通过 `/var/lib/sss/pipes` 中的 UNIX 套接字与 SSSD 通信 |
| 响应器（responder） | `nss`、`pam`、`sudo`、`ssh`、`autofs`、`pac`、`ifp`（D-Bus InfoPipe）；`sssd-kcm` 保存 Kerberos 凭据缓存 |
| 后端（`sssd_be`） | 每个域一个，带有提供者：`id_provider`、`auth_provider`、`access_provider`、`chpass_provider`、`sudo_provider`、`autofs_provider`、`selinux_provider`、`hostid_provider` |
| 提供者类型 | `ipa`、`ad`、`ldap`、`krb5`、`proxy`、`simple`（仅访问控制）；SSSD 2.11 及以后增加了 `idp`（通过 REST 和 OAuth 2.0 设备授权对接 Keycloak 或 Entra ID）；Rocky 10.3 提供的是 SSSD 2.13 |
| 缓存 | `/var/lib/sss/db` 中的持久缓存（LDB）；`/var/lib/sss/mc` 中的快速内存映射缓存 |

`ipa-client-install` 写入的内容（简化；属主 root，权限 `0600`）：

```ini
[domain/example.org]
id_provider = ipa
auth_provider = ipa
access_provider = ipa
chpass_provider = ipa
ipa_domain = example.org
ipa_server = _srv_, ipa.example.org
ipa_hostname = node01.example.org
cache_credentials = True
krb5_store_password_if_offline = True
ldap_tls_cacert = /etc/ipa/ca.crt

[sssd]
domains = example.org
services = nss, pam, ssh, sudo
```

`_srv_` 表示“通过 DNS SRV 记录查找服务器”（见 [[freeipa-dns-records_zh|VI.E.02 DNS 记录]]）。SSSD 不会自己重新读取这个文件：修改后要重启 `sssd`。

## 3. SSSD 做什么，不做什么

| 功能 | 说明 |
|---|---|
| 身份解析 | 用户名、UID/GID、组、shell、家目录 |
| 认证 | 通过配置的后端；对 `ipa`/`krb5` 而言就是一次 Kerberos AS 交换 |
| Kerberos 票据 | 把用户的 TGT 存入凭据缓存（Rocky 10 上默认是 KCM）并可续期 |
| 访问控制 | 用户能否使用这台主机和这个服务：FreeIPA HBAC、AD 组策略、简单的允许列表 |
| SSH 密钥 | 用户公钥（`sss_ssh_authorizedkeys`）和主机密钥（`sss_ssh_knownhostsproxy`，新版本中为 `sss_ssh_knownhosts`） |
| sudo | 集中的 sudo 规则（需要在 `nsswitch.conf` 中写 `sudoers: sss`） |
| 自动挂载、SELinux、证书 | autofs 映射、SELinux 用户映射、智能卡和证书登录 |
| 身份缓存 | 缓存属性和策略（`entry_cache_timeout`，默认 5400 秒） |
| 离线认证 | 服务器不可达时，以前登录过的用户仍可登录（需 `cache_credentials = True`）；`offline_credentials_expiration` 限制可离线多少天 |

SSSD **不是**权威的身份数据库，也不签发 OIDC 令牌。保留一个不依赖 SSSD 的本地应急管理员账户。

## 4. NSS：这个用户是谁？

NSS（Name Service Switch，glibc 的一部分）把名字解析成数字：用户、组和 UID/GID，以及主机、netgroup 等其他数据库。`/etc/nsswitch.conf` 列出每个数据库的来源：

```ini
passwd:     files sss
group:      files sss
shadow:     files
netgroup:   files sss
automount:  files sss
services:   files sss
sudoers:    files sss
```

- `files` = 本地文件，`sss` = 询问 SSSD。
- 在 Rocky 10 上这个文件由 `authselect` 生成；不要手工编辑（`authselect current` 显示当前配置）。
- `shadow` 从不使用 `sss`：SSSD 不提供密码哈希。
- `sudoers` 这一行由 sudo 自己读取，而不是 glibc。

```bash
id alice
getent passwd alice
```

```text
uid=10001(alice) gid=10001(alice) groups=10001(alice),10020(researchers)
alice:*:10001:10001:Alice Example:/home/alice:/bin/bash
```

- `*` 表示本地没有密码哈希；alice 不在 `/etc/passwd` 中，系统依然认识她。
- 不带名字的 `getent passwd` 只列出本地用户，因为 SSSD 不枚举目录。请按名字查找用户。
- **查找成功并不说明用户已认证或有权登录。**

## 5. PAM：用户能登录吗？

PAM（可插拔认证模块）为每个服务（`/etc/pam.d/sshd`、`login`、`sudo`……）运行一组模块。模块有四种类型，每种都按控制标志（`required`、`requisite`、`sufficient`、`optional`、`include` 或方括号语法）依次求值：

| 类型 | 问题 |
|---|---|
| `auth` | 用户是他声称的那个人吗？（检查凭据、获取 Kerberos 票据） |
| `account` | 这个账户现在允许进入吗？（过期、锁定、**HBAC**） |
| `password` | 密码如何修改？ |
| `session` | 登录前后要建立和清理什么？（家目录、资源限制、logind 会话） |

`authselect select sssd with-mkhomedir` 生成内容的简化摘录：

```text
auth     sufficient   pam_unix.so try_first_pass nullok
auth     sufficient   pam_sss.so forward_pass
auth     required     pam_deny.so

account  required     pam_unix.so
account  [default=bad success=ok user_unknown=ignore] pam_sss.so
account  required     pam_permit.so

password sufficient   pam_sss.so use_authtok

session  optional     pam_oddjob_mkhomedir.so
session  required     pam_limits.so
session  optional     pam_systemd.so
session  required     pam_unix.so
session  optional     pam_sss.so
```

- `pam_sss.so` 把认证、账户检查和密码修改交给 SSSD，再由 SSSD 与 FreeIPA 通信。
- `pam_oddjob_mkhomedir.so`（在启用 SELinux 的系统上优先于 `pam_mkhomedir.so`）在首次登录时创建家目录。创建家目录不是 SSSD 的职责；在集群上，家目录通常位于共享存储，并在开通用户时创建（见 [[identity-across-kubernetes-hpc-cephfs_zh#7. CephFS 与共享家目录|VI.I.03 CephFS 家目录]]）。
- sudo 用 PAM 认证调用者，用 SSSD 的 sudo 响应器读取规则。
- Ubuntu 用 `pam-auth-update` 管理的 `/etc/pam.d/common-*`，而不是 authselect。

## 6. 谁回答哪个问题

| 组件 | 问题 |
|---|---|
| NSS | 这个用户的 UID、GID 和组是什么？ |
| PAM | 用户认证了吗？账户允许吗？会话如何建立？ |
| SSSD | 如何查询、缓存和使用集中的身份与认证服务？ |
| FreeIPA | 身份、凭据和访问策略的权威来源是什么？ |
| Kerberos KDC（在 FreeIPA 中） | 这个主体能证明自己的身份吗？它可以拿到哪些票据？ |

## 7. 一次 SSH 密码登录经过本地各层

`ssh alice@node01.example.org`，使用密码。步骤 B1–B15 即图中 B 区的步骤；与 IdM 服务器之间的交换详见 [[freeipa-ldap-and-kerberos_zh#11.1 在 Kubernetes 节点上用密码 SSH 登录|VI.E.07 LDAP 与 Kerberos 第 11.1 节]]。

```mermaid
sequenceDiagram
    participant U as SSH 客户端
    participant D as node01 上的 sshd
    participant N as NSS（libnss_sss）
    participant P as PAM（pam_sss）
    participant S as SSSD（响应器、缓存、ipa 后端）
    participant F as FreeIPA（LDAP + KDC）
    U->>D: B1 密钥交换，客户端检查主机密钥，“以 alice 登录”
    D->>N: B2 getpwnam(alice)
    N->>S: nss 响应器
    S->>F: B3 缓存未命中时：LDAP 查询（以 host/node01 身份，GSSAPI）
    F-->>S: uidNumber、gidNumber、组、家目录、shell
    S-->>D: B4 alice:*:10001:10001:…:/home/alice:/bin/bash
    U->>D: B5 密码，在加密通道内
    D->>P: B6 pam_authenticate
    P->>S: pam 响应器
    S->>F: B7–B9 krb5_child：AS-REQ → TGT；为 host/node01 发 TGS-REQ
    S->>S: B10 用 /etc/krb5.keytab 检查票据，TGT 存入 KCM，缓存凭据哈希
    S-->>P: B11 PAM_SUCCESS
    D->>P: B12 pam_acct_mgmt
    P->>S: HBAC（缓存的规则）、锁定、过期
    S-->>P: B13 允许
    D->>D: B14 PAM 会话（mkhomedir、limits、systemd），initgroups，setgid/setuid 10001
    D-->>U: B15 以 alice 身份运行的 shell，带 Kerberos TGT
```

`ipa-client-install` 应用的 sshd 设置，大致如下：

```text
UsePAM yes
KbdInteractiveAuthentication yes
GSSAPIAuthentication yes
AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys
AuthorizedKeysCommandUser nobody
```

- **用主机 keytab 验证 TGT（B10）**证明回复来自真正的 KDC，而不是伪造的 KDC。
- 因为密码登录得到了 TGT，alice 现在无需再次输入密码就能访问其他启用 Kerberos 的服务（到其他节点的 GSSAPI SSH、Kerberos NFS、`ipa` 命令行）：这就是集群内部的 Kerberos SSO。

### 7.1 其他登录方式

| 方式 | 过程 |
|---|---|
| SSH 公钥 | sshd 自己验证密钥；`sss_ssh_authorizedkeys` 从 IdM 提供 alice 的公钥。PAM 的 `auth` 栈被跳过，但 `account`（HBAC）和 `session` 仍会执行。**不会得到 TGT**：需要 Kerberos 服务时运行 `kinit` |
| Kerberos / GSSAPI | 持有 TGT 的客户端获取 `host/node01` 票据，sshd 用自己的 keytab 检查。`GSSAPIDelegateCredentials yes` 会转发 TGT。PAM `account` 仍然生效 |
| 密码 + OTP | 有令牌的用户把密码和 OTP 一起输入；`pam_sss` 把它们放进一次加固（FAST）的 Kerberos 交换 |
| 主机认证 | 客户端应检查服务器的主机密钥：IdM 通过 SSSD（`sss_ssh_knownhostsproxy` / `sss_ssh_knownhosts`）以及可选的 SSHFP 记录发布主机密钥，免去首次使用时的盲目信任（见 [[ssh-host-and-user-keys_zh#8. FreeIPA 域中的 SSH\|VI.D.01 FreeIPA 域中的 SSH]]） |

### 7.2 登录被拒绝时

```bash
ipa hbactest --user alice --host node01.example.org --service sshd   # 来自 IdM 的 HBAC 决定
sudo sssctl user-checks alice -s sshd                                # 本地 NSS/PAM 路径
```

日志和更多症状见[[freeipa-operations_zh#8. 故障排查|VI.E.10 运维：故障排查]]。

## 8. 缓存及其影响

- 条目在 `entry_cache_timeout`（默认 5400 秒）后过期，在下次请求时或在后台刷新。要让变更立即生效：`sudo sss_cache -E`（全部）或 `sudo sss_cache -u alice`。
- 设置 `cache_credentials = True` 后，以前登录过的用户在 FreeIPA 不可达时仍能登录。这提高了可用性，但停用账户、移除组成员关系或撤销访问可能不会立即到达离线的客户端。
- 与 SSSD 无关，已签发的 TGT 在过期（默认 1 天）之前一直有效，停用账户也不会结束正在运行的 SSH 会话或进程。吊销的全貌见[[identity-across-kubernetes-hpc-cephfs_zh#9. 撤销访问与吊销延迟|VI.I.03 撤销访问]]。

## 9. 参考资料

- [SSSD 项目](https://sssd.io/) 与 [SSSD 2.11.0 发行说明](https://sssd.io/release-notes/sssd-2.11.0.html)（`idp` 提供者）；手册页 `sssd.conf(5)`、`sssd-ipa(5)`、`sssctl(8)`、`sss_cache(8)`、`authselect(8)`、`nsswitch.conf(5)`、`pam.d(5)`。
- Red Hat，[RHEL 10 文档](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10)：*Configuring authentication and authorization in RHEL*。
- [FreeIPA 文档](https://www.freeipa.org/page/Documentation)。
