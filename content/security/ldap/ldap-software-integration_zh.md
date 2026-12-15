---
title: "VI-G-25 常见软件怎样接 LDAP"
unlisted: true
permalink: ldap/ldap_software_integration_zh
---

[[ldap-software-integration_en|VI-G-25 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

大多数现成的软件都能用 LDAP 来检查登录，它们的设置页要填的也总是那几项。这一篇用 LDAP 的说法解释这些常见设置是什么意思，列出常见软件怎样接入，并给出 PostgreSQL、Apache httpd 和 Grafana 能用的设置。这些设置背后的概念见[[ldap-app-integration_zh|VI-G-16 把应用接入 LDAP]]。

## 1. LDAP 设置页的通用配置项

GitLab、Jenkins、Grafana、Harbor 等软件的 LDAP 设置页上，各个栏位的名字各不相同，但意思一样。“这里放用户名”的写法也不同：`{0}`、`%s`、`%u` 和 `{username}` 都有人用，所以要看各个产品的文档。

| 设置（常见叫法） | 意思 | OpenLDAP 例子 | AD 例子 |
|---|---|---|---|
| Server URL | 协议、地址和端口 | `ldaps://ldap.example.com:636` | `ldaps://dc01.corp.example.com:636` |
| Bind DN / Manager DN | 应用自己的账号（服务账号） | `cn=svc-myapp,ou=Services,dc=example,dc=com` | `svc-myapp@corp.example.com` |
| Bind password | 服务账号的密码 | 放在密码保险库（secrets manager）里 | 同左 |
| User search base | 去哪里找用户 | `ou=People,dc=example,dc=com` | `OU=Staff,DC=corp,DC=example,DC=com` |
| User search filter | 怎样用登录名找到人 | `(uid={0})` | `(sAMAccountName={0})` |
| Username attribute | 哪个字段放登录名 | `uid` | `sAMAccountName` 或 `userPrincipalName` |
| Unique ID attribute | 永远不变的 ID | `entryUUID` | `objectGUID` |
| Group search base | 去哪里找组 | `ou=Groups,dc=example,dc=com` | `OU=Groups,DC=corp,DC=example,DC=com` |
| Group membership | 怎样查谁在一个组里 | `(member={dn})` | 读 `memberOf`，或 `(member={dn})` |
| StartTLS / CA certificate | 加密，以及信任哪个证书 | 公司 CA 证书 | 公司 CA 证书 |

## 2. 常见软件一览

| 软件 | 怎样接入 | 组和权限 | 备注 |
|---|---|---|---|
| GitLab | 内置，在 `gitlab.rb` 里设置 | 同步 LDAP 组需要付费版 | 也支持 OIDC 和 SAML |
| Jenkins | LDAP 插件 | 组可以用在它的权限表格里（矩阵授权） | |
| Grafana | 内置，在 `ldap.toml` 里设置（§5） | `group_mappings` 把组变成组织角色 | 团队同步需要企业版 |
| Harbor | 登录模式选 LDAP | LDAP 组可以分到项目角色 | 也支持 OIDC |
| Nexus Repository、SonarQube | 内置 | 对应或同步外部的组 | |
| Jira、Confluence | 用户目录选 LDAP，或者经过 Crowd | 同步组 | |
| Nextcloud | user_ldap 应用 | LDAP 组 | |
| HashiCorp Vault | LDAP 登录方法 | 组对应到策略 | 它的 LDAP secrets engine 还能自己按计划更换服务账号的密码 |
| PostgreSQL | `pg_hba.conf` 里的 `ldap` 方法（§3） | 不处理组，只检查密码 | 数据库里仍然要有一个同名的角色 |
| MySQL、MongoDB | 付费（企业）版里的 LDAP 插件 | 组可以变成角色 | 免费（社区）版可以经过 PAM |
| Kubernetes | 不直接支持 | 经 Dex 或 Keycloak 用 OIDC 登录，再用 RBAC 给组权限（[[ldap-identity-providers_zh#2. 常见的身份提供方\|VI-G-22 身份提供方 §2]]） | |
| Apache httpd | `mod_authnz_ldap`（见 §4） | `Require ldap-group` | |
| Nginx | 不直接支持 | 用 `auth_request` 把检查交给一个单独的登录服务 | 或者用 oauth2-proxy 走 OIDC |
| Postfix、Dovecot | LDAP 查找表；passdb 和 userdb | | 用于邮件地址、别名和投递位置 |
| FreeRADIUS | `rlm_ldap` 模块 | 按组把人分进不同的网段（VLAN，见[[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI-G-20 用途 §4]]） | |
| OpenVPN、pfSense | 插件或内置的 LDAP 登录 | 按组控制访问 | |

## 3. PostgreSQL

`pg_hba.conf` 里用先搜索再绑定（先找到用户，再检查密码）的一行：

```text
host  all  all  10.0.0.0/8  ldap ldapserver=ldap.example.com ldapscheme=ldaps ldapbasedn="ou=People,dc=example,dc=com" ldapsearchattribute=uid ldapbinddn="cn=svc-pg,ou=Services,dc=example,dc=com" ldapbindpasswd="********"
```

| 选项 | 意思 |
|---|---|
| `ldapserver`、`ldapscheme=ldaps` | 服务器，走 TLS；`ldapscheme=ldaps` 需要 PostgreSQL 11 或更新 |
| `ldapbasedn`、`ldapsearchattribute` | 从哪里开始搜索，哪个字段放登录名 |
| `ldapbinddn`、`ldapbindpasswd` | 搜索时用的服务账号 |

PostgreSQL 只用 LDAP 检查密码。用户能做什么，仍然由数据库里那个同名角色和它的权限决定。

## 4. Apache httpd

只允许 developers 组访问 `/internal`：

```apache
<Location /internal>
  AuthType Basic
  AuthName "公司账号"
  AuthBasicProvider ldap
  AuthLDAPURL "ldaps://ldap.example.com/ou=People,dc=example,dc=com?uid?sub?(objectClass=inetOrgPerson)"
  AuthLDAPBindDN "cn=svc-web,ou=Services,dc=example,dc=com"
  AuthLDAPBindPassword "exec:/usr/local/bin/get-ldap-password"
  Require ldap-group cn=developers,ou=Groups,dc=example,dc=com
</Location>
```

`AuthLDAPURL` 本身就是一个网址形式的 LDAP 地址（URL），由这几部分组成：

| 部分 | 这里的值 |
|---|---|
| 地址 | `ldaps://ldap.example.com` |
| Base DN | `ou=People,dc=example,dc=com` |
| 哪个字段当用户名 | `uid` |
| 搜索深度（scope） | `sub` |
| 过滤器 | `(objectClass=inetOrgPerson)` |

在整台服务器的设置里，还要让 `LDAPTrustedGlobalCert` 指向公司的证书颁发机构（CA）。

## 5. Grafana

`ldap.toml`，按 `memberOf` 给角色：

```toml
[[servers]]
host = "ldap.example.com"
port = 636
use_ssl = true
root_ca_cert = "/etc/grafana/corp-ca.pem"
bind_dn = "cn=svc-grafana,ou=Services,dc=example,dc=com"
bind_password = "$__env{LDAP_BIND_PASSWORD}"
search_filter = "(uid=%s)"
search_base_dns = ["ou=People,dc=example,dc=com"]

[servers.attributes]
username = "uid"
name = "cn"
email = "mail"
member_of = "memberOf"

[[servers.group_mappings]]
group_dn = "cn=app-admins,ou=Groups,dc=example,dc=com"
org_role = "Admin"

[[servers.group_mappings]]
group_dn = "*"
org_role = "Viewer"
```

如果目录里没有 `memberOf`，就改用 `group_search_filter` 和 `group_search_base_dns` 去搜组（[[ldap-users-and-groups_zh#3. 查一个人在哪些组|VI-G-15 用户与组 §3]]）。
