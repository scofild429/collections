---
title: "VI-G-24 Linux 接入 LDAP"
unlisted: true
permalink: ldap/ldap_linux_integration_zh
---

[[ldap-linux-integration_en|VI-G-24 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

Linux 服务器可以从 Windows 电脑用的同一个目录里拿到用户账号、组、sudo 规则和 SSH 密钥，这样每个人到哪里都只有一个账号。这一篇讲 Linux 需要用户条目里有什么、sudo 规则怎样存在目录里、**SSSD** 做什么、怎样设置它，以及怎样检查它是否管用。Unix 账号怎样从 NIS 走到 LDAP 和 SSSD，见[[ldap-history_zh#5. Unix 与 Linux 账号的演进|VI-G-03 历史 §5]]。

## 1. 用户条目上的 POSIX 属性

同一个条目可以同时给 Windows 和 Linux 用。给用户条目加上 `posixAccount`（RFC 2307）和 `ldapPublicKey` 两个类，Linux 就拿到了让这个人登录所需的一切：

```text
dn: uid=zhangsan,ou=People,dc=example,dc=com
objectClass: inetOrgPerson
objectClass: posixAccount
objectClass: ldapPublicKey
uid: zhangsan
cn: zhangsan
sn: Zhang
uidNumber: 10086
gidNumber: 10000
homeDirectory: /home/zhangsan
loginShell: /bin/bash
sshPublicKey: ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIKq… zhangsan@laptop
```

| 属性 | 用来做什么 |
|---|---|
| `uidNumber`、`gidNumber` | 用户的 ID 号和主组的 ID 号 |
| `homeDirectory`、`loginShell` | 家目录，以及他们拿到的命令行程序（shell） |
| `sshPublicKey` | SSH 公钥。SSH 服务器通过 `AuthorizedKeysCommand` 配合 `sss_ssh_authorizedkeys` 读取它 |

给 Linux 用的组通常是带 `gidNumber` 的 `posixGroup` 条目（见[[ldap-users-and-groups_zh#4. 五种常见的组|VI-G-15 用户与组 §4]]）。

## 2. 目录里的 sudo 规则

sudo 规则（谁可以用管理员身份运行命令）也可以放在目录里。一个 `sudoRole` 条目写明谁可以在哪些机器上运行哪些命令：

```text
dn: cn=ops-restart,ou=SUDOers,dc=example,dc=com
objectClass: top
objectClass: sudoRole
cn: ops-restart
sudoUser: %ops
sudoHost: ALL
sudoCommand: /usr/bin/systemctl restart *
```

| 属性 | 在这里的意思 |
|---|---|
| `sudoUser: %ops` | 谁：`%ops` 表示 ops 这个 Unix 组 |
| `sudoHost: ALL` | 在哪些机器上：全部 |
| `sudoCommand` | 什么命令：用 systemctl 重启任意服务 |

## 3. SSSD 的作用

Linux 程序通过两扇门和账号打交道。**NSS** 负责查，比如把用户名变成用户 ID 号。**PAM** 负责验，比如 SSH 服务器检查密码。SSSD 站在这两扇门后面，去问 LDAP、Kerberos 或 AD，并在本地留一份答案的副本，所以目录连不上时人们照样能登录。

```mermaid
flowchart LR
  P["程序<br/>sshd、sudo、id、ls"] --> NSS["NSS：查询<br/>名字、UID、组"]
  P --> PAM["PAM：验证<br/>密码、访问权限"]
  NSS --> S["SSSD<br/>带本地缓存"]
  PAM --> S
  S --> B["LDAP、Kerberos 或 AD"]
```

NSS、PAM 和 SSSD 怎样回答登录的每一步、本地副本和离线登录怎样工作、登录被拒时查什么，以 FreeIPA 域为例在 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份：SSSD、NSS 与 PAM]] 中详细讲解。

## 4. 配置 SSSD

接 AD 时，用 `realm join` 加入域，SSSD 会自己设置成 `id_provider = ad`。接 OpenLDAP 或 389 DS 时，手写设置：

```ini
# /etc/sssd/sssd.conf，权限必须是 600
[sssd]
services = nss, pam, ssh, sudo
domains = example.com

[domain/example.com]
id_provider = ldap
auth_provider = ldap
access_provider = ldap
ldap_uri = ldaps://ldap.example.com
ldap_search_base = dc=example,dc=com
ldap_schema = rfc2307bis
ldap_default_bind_dn = cn=svc-sssd,ou=Services,dc=example,dc=com
ldap_default_authtok = ********
ldap_tls_cacert = /etc/pki/tls/certs/corp-ca.pem
ldap_access_filter = (memberOf=cn=linux-users,ou=Groups,dc=example,dc=com)
cache_credentials = true
```

| 设置 | 决定什么 |
|---|---|
| `ldap_schema` | 组成员怎样存储：`rfc2307` 在 `memberUid` 里存用户名，`rfc2307bis` 在 `member` 里存条目的完整名字（DN） |
| `ldap_access_filter` | 谁能登录：这里只有 linux-users 组的成员 |
| `cache_credentials` | 目录连不上时，能不能靠本地副本继续登录 |

用这份设置时，SSSD 的每个连接都要过两道独立的检查：

| 检查 | 回答什么问题 | 靠哪些设置 |
|---|---|---|
| TLS | 这真的是我们的 LDAP 服务器吗？ | `ldap_uri` 里是证书上必须有的名字，`ldap_tls_cacert` 里是签发证书的 CA |
| 绑定（Bind） | 是哪个 LDAP 账号在请求？它的密码对吗？ | 查询用 `ldap_default_bind_dn` 和 `ldap_default_authtok`。检查登录时，SSSD 用这个用户自己的 DN 和密码绑定 |

两道检查都要有。服务器证书有效，并不会让谁登录；密码正确，也不能证明 SSSD 连到的是真服务器。证书检查包括什么，见[[tls-handshake-and-verification_zh#3. 客户端在每次连接时检查什么|VI-B-01 TLS 握手与证书验证第 3 节]]；有哪几种绑定方式，见[[ldap-security_zh#2. 认证与绑定方式|VI-G-10 安全 §2]]。

## 5. 检查是否生效

```bash
getent passwd zhangsan     # 能查到用户，说明 NSS 通了
id zhangsan                # 看 UID 和所在的组
sss_cache -E               # 清空 SSSD 缓存，让目录里的改动立即生效
```
