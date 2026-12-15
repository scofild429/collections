---
title: "VI-G-22 身份提供方"
unlisted: true
permalink: ldap/ldap_identity_providers_zh
---

[[ldap-identity-providers_en|VI-G-22 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

**身份提供方**（identity provider，IdP）是一个集中的登录服务：它把 LDAP 目录变成 **单点登录**（single sign-on），登录一次就能进很多应用。这一篇讲 IdP 怎样使用目录、组成员关系怎样从 LDAP 传到应用，介绍常见的身份提供方，并列出把 Keycloak 接到 LDAP 的关键设置。IdP 在其他协议中处在什么位置，见[[ldap-identity-ecosystem_zh|VI-G-21 LDAP 在身份生态中的位置]]。

## 1. IdP 怎样使用 LDAP

IdP 把“检查你是谁”这件事从每个应用手里接过来，在一个地方做。你在 IdP 的登录页输入密码，IdP 拿它去 LDAP 核对，然后给应用一份签了名、写明你是谁的凭证（SAML 断言或 OIDC 令牌）。这就像酒店前台核对一次你的证件，然后给你一张每扇门都能刷开的房卡。应用只要信任 IdP 的签名，从头到尾都看不到你的密码。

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

第 ④ 步里 IdP 用 LDAP 和目录通信，做法和[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI-G-16 接入应用 §2]]里先搜索再绑定的登录差不多。组成员关系沿着这条链传下去：

```mermaid
flowchart LR
  G1["LDAP 组"] --> G2["IdP 里的组或角色"]
  G2 --> G3["令牌里的 groups 声明<br/>或 SAML 属性"]
  G3 --> G4["应用里的角色"]
```

## 2. 常见的身份提供方

| 产品 | 怎样接目录 |
|---|---|
| Keycloak | 开源。它的“用户联合”（User Federation）功能接 LDAP 或 AD；关键设置见 §3 |
| Microsoft Entra ID | Entra Connect 或 Cloud Sync 把公司自己的 AD 复制到云上。登录有三种方式：把密码哈希复制到云上、把每次核对转给 AD、用 AD FS 联合 |
| Okta | 在公司网络里装一个 AD Agent 或 LDAP Agent，把用户导进来，并把密码核对交回目录来做 |
| Authentik | 开源。能从 LDAP 导入用户，自己也能充当 LDAP 服务器 |
| Authelia | 开源。用 LDAP 做它的用户后端 |
| Dex | 开源。它的 LDAP 连接器常用来给 Kubernetes 提供 OIDC 登录 |

## 3. Keycloak 接 LDAP 的关键设置

| 设置 | 意思 | 例子 |
|---|---|---|
| Vendor | 目录的种类，它决定默认的属性 | Active Directory 或 Other |
| Connection URL | 目录的地址 | `ldaps://ldap.example.com` |
| Bind DN、Bind credentials | Keycloak 用来登录的服务账号 | `cn=svc-keycloak,ou=Services,…` |
| Edit mode | READ_ONLY：只读；WRITABLE：可以把改动写回目录；UNSYNCED：改动只留在 Keycloak | READ_ONLY |
| Users DN | 目录树里存放用户的那个分支 | `ou=People,dc=example,dc=com` |
| Username、RDN、UUID 属性 | 哪个属性放登录名、哪个放条目自己的名字部分（RDN）、哪个放永久 ID | `uid`、`uid`、`entryUUID`；AD 用 `sAMAccountName`、`cn`、`objectGUID` |
| Import users、Sync | 要不要把用户复制进 Keycloak 的数据库，要不要定期重新同步，是全部重来还是只同步改动 | 导入，每天全部同步一次 |
| Mappers | 把 LDAP 的属性和组变成 Keycloak 里的属性和组 | group-ldap-mapper、role-ldap-mapper、msad-user-account-control-mapper |

Keycloak 本身怎样工作（realm、客户端、会话和令牌）见[[sso-and-keycloak_zh|VI-H-02 单点登录与 Keycloak]]；同样这些设置在 FreeIPA 目录下的取值见[[sso-and-keycloak_zh#8.1 LDAP 用户联合（通常的方式）|VI-H-02 该篇第 8.1 节]]。

Keycloak 还能用 Kerberos 做 SPNEGO，这样已经登录到 Windows 域的电脑一打开网页就自动登录（见[[ldap-kerberos_zh#4. 浏览器免密登录 SPNEGO|VI-G-23 Kerberos §4]]）。
