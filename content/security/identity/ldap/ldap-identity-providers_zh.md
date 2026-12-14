---
title: "VI.G.23 身份提供方：在 LDAP 之上做单点登录"
unlisted: true
permalink: ldap/ldap_identity_providers_zh
---

[[ldap-identity-providers_en|VI.G.23 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

身份提供方（IdP）把 LDAP 变成单点登录。本篇讲 IdP 怎样使用目录、组信息怎样从 LDAP 传到应用，介绍常见的身份提供方，并列出 Keycloak 接 LDAP 的关键设置。IdP 在各协议中的位置见[[ldap-identity-ecosystem_zh|VI.G.22 LDAP 在身份生态中的位置]]。

## 1. IdP 怎样使用 LDAP

IdP 把认证从各个应用里拿出来集中做：用户在 IdP 的登录页输入密码，IdP 去 LDAP 校验，再给应用签发 SAML 断言或 OIDC 令牌。应用只需信任 IdP 的签名，从头到尾碰不到密码。

```mermaid
sequenceDiagram
  participant B as 浏览器
  participant App as 应用
  participant IdP as 身份提供方
  participant L as LDAP 目录
  B->>App: ① 打开应用
  App-->>B: ② 跳转到 IdP 的登录页
  B->>IdP: ③ 用户名和密码
  IdP->>L: ④ 校验密码，读取所在组
  L-->>IdP: 校验通过，附带所在组
  IdP-->>B: ⑤ 签过名的 SAML 断言或 OIDC 令牌
  B->>App: ⑥ 交出断言或令牌
  Note over App: ⑦ 校验 IdP 的签名<br/>把组映射成角色
```

第 ④ 步里 IdP 用 LDAP 访问目录，做法和[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI.G.17 接入应用 §2]]的先搜索再绑定差不多。组信息沿着这条链传递：

```mermaid
flowchart LR
  G1["LDAP 组"] --> G2["IdP 里的组或角色"]
  G2 --> G3["令牌里的 groups 声明<br/>或 SAML 属性"]
  G3 --> G4["应用里的角色"]
```

## 2. 常见的身份提供方

| 产品 | 怎样接目录 |
|---|---|
| Keycloak | 开源，用“用户联合”功能接 LDAP 或 AD，关键设置见 §3 |
| Microsoft Entra ID | 用 Entra Connect 或 Cloud Sync 把本地 AD 同步上云。登录方式有三种：密码哈希同步、直通身份验证、联合到 AD FS |
| Okta | 在内网装 AD Agent 或 LDAP Agent，导入用户，并把密码校验委托回目录 |
| Authentik | 开源，能从 LDAP 导入用户，也能对外提供 LDAP 接口 |
| Authelia | 开源，用 LDAP 做用户后端 |
| Dex | 开源，LDAP 连接器常用来给 Kubernetes 提供 OIDC 登录 |

## 3. Keycloak 接 LDAP 的关键设置

| 设置 | 含义 | 示例 |
|---|---|---|
| Vendor | 目录类型，决定默认属性 | Active Directory 或 Other |
| Connection URL | 目录地址 | `ldaps://ldap.example.com` |
| Bind DN、Bind credentials | 服务账号 | `cn=svc-keycloak,ou=Services,…` |
| Edit mode | READ_ONLY 只读；WRITABLE 可回写目录；UNSYNCED 改动只留在 Keycloak | READ_ONLY |
| Users DN | 用户所在子树 | `ou=People,dc=example,dc=com` |
| Username、RDN、UUID 属性 | 登录名、RDN、永久 ID 各用哪个属性 | `uid`、`uid`、`entryUUID`；AD 用 `sAMAccountName`、`cn`、`objectGUID` |
| Import users、Sync | 是否把用户导入 Keycloak 数据库，以及定期全量或增量同步 | 导入，每天全量 |
| Mappers | 把 LDAP 属性和组映射进来 | group-ldap-mapper、role-ldap-mapper、msad-user-account-control-mapper |

Keycloak 本身怎样工作（realm、客户端、会话和令牌）见[[sso-and-keycloak_zh|VI.H.02 单点登录与 Keycloak]]；同样这些设置在 FreeIPA 目录下的取值见[[sso-and-keycloak_zh#8.1 LDAP 用户联合（通常的方式）|VI.H.02 该篇第 8.1 节]]。

Keycloak 还能配合 Kerberos 做 SPNEGO：已登录 Windows 域的电脑打开网页时自动完成登录（见[[ldap-kerberos_zh#4. 浏览器免密登录 SPNEGO|VI.G.24 Kerberos §4]]）。
