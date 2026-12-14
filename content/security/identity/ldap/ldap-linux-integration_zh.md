---
title: "VI.G.25 Linux 接入 LDAP：SSSD、POSIX 账号、sudo 与 SSH 公钥"
unlisted: true
permalink: ldap/ldap_linux_integration_zh
---

[[ldap-linux-integration_en|VI.G.25 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

Linux 服务器可以从服务 Windows 的同一个目录里拿到账号、组、sudo 规则和 SSH 公钥。本篇讲用户条目上 Linux 需要的属性、sudo 规则怎样存进目录、SSSD 做什么、怎样配置它，以及怎样检查是否生效。Unix 账号从 NIS 到 LDAP、再到 SSSD 的演进见[[ldap-history_zh#5. Unix 与 Linux 账号的演进|VI.G.03 历史 §5]]。

## 1. 用户条目上的 POSIX 属性

同一个条目可以同时服务 Windows 和 Linux。给用户条目加上 `posixAccount`（RFC 2307）和 `ldapPublicKey` 两个类，Linux 就能从目录拿到登录所需的一切：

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

| 属性 | 用途 |
|---|---|
| `uidNumber`、`gidNumber` | 数字形式的用户 ID 和主组 ID |
| `homeDirectory`、`loginShell` | 家目录和登录 shell |
| `sshPublicKey` | SSH 公钥，由 sshd 的 `AuthorizedKeysCommand` 配合 `sss_ssh_authorizedkeys` 读取 |

给 Linux 用的组通常是带 `gidNumber` 的 `posixGroup` 条目（见[[ldap-users-and-groups_zh#4. 五种常见的组|VI.G.16 用户与组 §4]]）。

## 2. 目录里的 sudo 规则

sudo 规则也可以放进目录，用 `sudoRole` 条目描述“谁能在哪些机器上运行什么命令”：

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

Linux 程序通过两套接口和账号打交道：NSS 负责“查”，比如把用户名变成 UID；PAM 负责“验”，比如 sshd 校验密码。SSSD 实现了这两套接口，后面连 LDAP、Kerberos 或 AD，并把结果缓存在本地，目录暂时连不上时也能登录。

```mermaid
flowchart LR
  P["程序<br/>sshd、sudo、id、ls"] --> NSS["NSS：查<br/>名字、UID、组"]
  P --> PAM["PAM：验<br/>密码、访问权限"]
  NSS --> S["SSSD<br/>带本地缓存"]
  PAM --> S
  S --> B["LDAP、Kerberos 或 AD"]
```

NSS、PAM 和 SSSD 怎样回答登录的每一步、缓存和离线登录怎样工作、登录被拒时查什么，以 FreeIPA 域为例在 [[linux-identity-sssd-nss-pam_zh|VI.I.01 Linux 身份：SSSD、NSS 与 PAM]] 中详细讲解。

## 4. 配置 SSSD

接 AD 时通常用 `realm join` 加入域，SSSD 会自动配置成 `id_provider = ad`；接 OpenLDAP 或 389 DS 时手写配置：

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

| 配置项 | 决定什么 |
|---|---|
| `ldap_schema` | 组成员怎么存：`rfc2307` 用 `memberUid` 存用户名，`rfc2307bis` 用 `member` 存 DN |
| `ldap_access_filter` | 谁能登录：这里只让 linux-users 组的人登录 |
| `cache_credentials` | 目录连不上时，能否凭缓存继续登录 |

## 5. 检查是否生效

```bash
getent passwd zhangsan     # 能查到用户，说明 NSS 通了
id zhangsan                # 看 UID 和所在的组
sss_cache -E               # 清空 SSSD 缓存，让目录里的改动立即生效
```
