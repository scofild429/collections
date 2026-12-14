---
title: "VI.G.26 常见软件怎样接 LDAP"
unlisted: true
permalink: ldap/ldap_software_integration_zh
---

[[ldap-software-integration_en|VI.G.26 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

多数现成软件都能用 LDAP 登录，它们的设置页问的也总是那几样。本篇把常见配置项对应到 LDAP 概念，列出常见软件的接入方式，并给出 PostgreSQL、Apache httpd 和 Grafana 的配置示例。配置项背后的概念见[[ldap-app-integration_zh|VI.G.17 把应用接入 LDAP]]。

## 1. LDAP 设置页的通用配置项

GitLab、Jenkins、Grafana、Harbor 等系统的 LDAP 设置页字段名各不相同，含义都一样。占位符写法也不同，`{0}`、`%s`、`%u`、`{username}` 都有，以各自文档为准。

| 配置项（常见叫法） | 含义 | OpenLDAP 示例 | AD 示例 |
|---|---|---|---|
| Server URL | 协议、地址、端口 | `ldaps://ldap.example.com:636` | `ldaps://dc01.corp.example.com:636` |
| Bind DN / Manager DN | 服务账号 | `cn=svc-myapp,ou=Services,dc=example,dc=com` | `svc-myapp@corp.example.com` |
| Bind password | 服务账号密码 | 放在密钥管理里 | 同左 |
| User search base | 从哪里找用户 | `ou=People,dc=example,dc=com` | `OU=Staff,DC=corp,DC=example,DC=com` |
| User search filter | 怎么用登录名找人 | `(uid={0})` | `(sAMAccountName={0})` |
| Username attribute | 登录名属性 | `uid` | `sAMAccountName` 或 `userPrincipalName` |
| Unique ID attribute | 永久 ID | `entryUUID` | `objectGUID` |
| Group search base | 从哪里找组 | `ou=Groups,dc=example,dc=com` | `OU=Groups,DC=corp,DC=example,DC=com` |
| Group membership | 怎么判断成员 | `(member={dn})` | 读 `memberOf`，或 `(member={dn})` |
| StartTLS / CA certificate | 加密和证书信任 | 公司 CA 证书 | 公司 CA 证书 |

## 2. 常见软件一览

| 软件 | 接入方式 | 组和授权 | 备注 |
|---|---|---|---|
| GitLab | 原生支持，配置在 `gitlab.rb` | LDAP 组同步需要付费版 | 也支持 OIDC、SAML |
| Jenkins | LDAP 插件 | 组可用于矩阵授权 | |
| Grafana | 原生支持，配置在 `ldap.toml`（见 §5） | `group_mappings` 把组映射成组织角色 | 团队同步需要企业版 |
| Harbor | 认证模式选 LDAP | LDAP 组可以绑定项目角色 | 也支持 OIDC |
| Nexus Repository、SonarQube | 原生支持 | 映射或同步外部组 | |
| Jira、Confluence | 用户目录选 LDAP，或经 Crowd | 同步组 | |
| Nextcloud | user_ldap 应用 | LDAP 组 | |
| HashiCorp Vault | LDAP 认证方法 | 组映射到策略 | LDAP 密钥引擎还能自动轮换服务账号密码 |
| PostgreSQL | `pg_hba.conf` 的 `ldap` 方法（见 §3） | 不涉及，只校验密码 | 数据库里仍要有同名角色 |
| MySQL、MongoDB | 企业版的 LDAP 插件 | 可以把组映射成角色 | 社区版可以借助 PAM |
| Kubernetes | 不直接支持 | 经 Dex 或 Keycloak 的 OIDC 登录，再用 RBAC 绑定组（见[[ldap-identity-providers_zh#2. 常见的身份提供方\|VI.G.23 身份提供方 §2]]） | |
| Apache httpd | `mod_authnz_ldap`（见 §4） | `Require ldap-group` | |
| Nginx | 不直接支持 | 用 `auth_request` 转给外部认证服务 | 或用 oauth2-proxy 走 OIDC |
| Postfix、Dovecot | LDAP 查表；passdb 和 userdb | | 邮件地址、别名、投递目标 |
| FreeRADIUS | `rlm_ldap` 模块 | 按组下发 VLAN（见[[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI.G.21 用途 §4]]） | |
| OpenVPN、pfSense | 插件或内置的 LDAP 认证 | 按组控制访问 | |

## 3. PostgreSQL

`pg_hba.conf` 里的一行，先搜索再绑定：

```text
host  all  all  10.0.0.0/8  ldap ldapserver=ldap.example.com ldapscheme=ldaps ldapbasedn="ou=People,dc=example,dc=com" ldapsearchattribute=uid ldapbinddn="cn=svc-pg,ou=Services,dc=example,dc=com" ldapbindpasswd="********"
```

| 选项 | 含义 |
|---|---|
| `ldapserver`、`ldapscheme=ldaps` | 服务器，走 TLS；`ldapscheme=ldaps` 需要 PostgreSQL 11 及以上 |
| `ldapbasedn`、`ldapsearchattribute` | 在哪里搜，用哪个属性当登录名 |
| `ldapbinddn`、`ldapbindpasswd` | 搜索时用的服务账号 |

PostgreSQL 只用 LDAP 校验密码，用户能做什么仍由数据库里的同名角色和授权决定。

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

`AuthLDAPURL` 本身就是一个 LDAP URL，由这几部分组成：

| 部分 | 这里的值 |
|---|---|
| 地址 | `ldaps://ldap.example.com` |
| Base DN | `ou=People,dc=example,dc=com` |
| 用哪个属性当用户名 | `uid` |
| 范围 | `sub` |
| 过滤器 | `(objectClass=inetOrgPerson)` |

服务器级别还要用 `LDAPTrustedGlobalCert` 指定公司 CA。

## 5. Grafana

`ldap.toml`，用 `memberOf` 映射角色：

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

目录没有 `memberOf` 时，改用 `group_search_filter` 和 `group_search_base_dns` 在组里反查（见[[ldap-users-and-groups_zh#3. 查一个人在哪些组|VI.G.16 用户与组 §3]]）。
