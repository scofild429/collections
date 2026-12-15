---
title: "VI-H-02 单点登录与 Keycloak"
unlisted: true
permalink: infra/web_and_cross_system_identity/sso_and_keycloak_zh
---

[[sso-and-keycloak_en|VI-H-02 English]] · [[security/web-sso/index|VI-H Web 单点登录]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

**单点登录**（single sign-on，SSO）让一次登录在很多应用里都有效，就像音乐节上一个手环能进所有舞台。这一篇讲它怎样工作、每种会话和令牌的有效期、**Keycloak**（我们用的登录服务器）由哪些部分组成，以及 Keycloak 怎样把 FreeIPA 当作它的用户来源。底层的协议（OIDC 授权码流程、令牌、检查 JWT）见 [[oauth2-oidc-and-jwt_zh|VI-H-01 OAuth 2.0、OIDC 与 JWT]]。

![VI-I-02 统一身份工作流程（A3，英文）。A 区的步骤 A19–A24 是对第二个应用的单点登录；P4 面板是通过 LDAP 联合连接 FreeIPA 的 Keycloak 领域，P5 是 OIDC 客户端](identity_workflow_a3.svg)

示例：Keycloak 位于 `https://auth.example.org`，领域 `hpc`；应用 Portal、JupyterHub 和 Grafana。

## 1. 什么是单点登录

**SSO** 指用户登录一次，然后在多个应用里重复使用这次登录。它是系统提供的一种能力，而不是某个特定协议：OIDC、SAML 2.0、CAS 和 Kerberos（浏览器里的 SPNEGO、SSH 的 GSSAPI）都在各自的场合里提供它。集群里的 Kerberos SSO 见 [[freeipa-ldap-and-kerberos_zh#10. Kerberos 要点|VI-E-07 Kerberos]]；这一篇讲通过 Keycloak 实现的网页 SSO。

## 2. 第二个应用如何复用登录

Portal、JupyterHub 和 Grafana 是同一个 Keycloak 领域的客户端：

```mermaid
sequenceDiagram
    participant B as 浏览器
    participant P as Portal
    participant K as Keycloak
    participant J as JupyterHub
    B->>P: 首次访问 Portal
    P-->>B: 重定向到 Keycloak
    B->>K: 登录（密码 + MFA）
    K-->>B: 设置 auth.example.org 的 SSO cookie，带授权码重定向
    B->>P: 带授权码回调
    P->>K: 兑换授权码
    K-->>P: Portal 的令牌
    P-->>B: Portal 会话 cookie
    B->>J: 首次访问 JupyterHub
    J-->>B: 重定向到 Keycloak
    B->>K: 授权请求；浏览器自动带上 Keycloak 的 SSO cookie
    K-->>B: 会话有效，不提示：带新的授权码重定向
    B->>J: 带授权码回调
    J->>K: 兑换授权码
    K-->>J: JupyterHub 自己的令牌（aud = jupyterhub）
    J-->>B: JupyterHub 会话 cookie
```

- 每个应用都有**自己的**注册、令牌和本地会话。应用之间不共享密码，也不共享令牌；它们都信任同一个领域。
- SSO cookie 属于 Keycloak 的网站，任何应用都读不到。浏览器之所以发送它们，是因为重定向把整个页面带到了 Keycloak。
- 应用可以提出比当前会话更高的要求（`prompt=login`、`max_age`，或者用 `acr_values` 升级到多因素登录）；这时即使有 SSO，Keycloak 也会再次要求用户登录。
- 藏在隐藏 iframe 里的“静默”检查（`prompt=none`、Keycloak 的会话状态 iframe）依赖第三方 cookie，在浏览器屏蔽第三方 cookie 的地方就会失效；整页重定向和刷新令牌更可靠。
- SSO 跨协议有效：同一个领域里的 SAML 和 OIDC 客户端共用 SSO 会话。

## 3. 会话与令牌的生命周期

| 对象 | Keycloak 设置 | 默认值 | 本例 | 用途 |
|---|---|---|---|---|
| 授权码 | Client login timeout | 1 分钟 | 60 秒 | 换取一次令牌后即失效 |
| 访问令牌 | Access Token Lifespan | 5 分钟 | 5 分钟 | 调用 API |
| 刷新令牌 | 受 SSO Session Idle / Max（或 Client Session Idle / Max）限制 | 跟随会话 | — | 获取新令牌 |
| SSO 会话空闲 | SSO Session Idle | 30 分钟 | 30 分钟 | 结束无人使用的中央会话 |
| SSO 会话上限 | SSO Session Max | 10 小时 | 8 小时 | 中央会话的最长时间 |
| 离线令牌 | Offline Session Idle（可选 Offline Session Max） | 30 天不用就失效 | — | 没有 SSO 会话时，长期获取新令牌 |
| 登录页 | Login timeout | 30 分钟 | — | 填写登录表单的时间 |
| 应用会话 | 由应用设置 | — | 4 小时 | 应用自己的登录 |

- 访问令牌过期不会让用户登出：应用会在后台获取一个新的令牌。
- 如果应用会话比 SSO 会话长，中央会话结束后，用户在这个应用里仍然保持登录，除非应用去刷新令牌，或者收到后端通道登出（back-channel logout）。
- 登出一个应用不会让你登出其他应用；要处处登出，需要 OIDC 的登出机制（[[oauth2-oidc-and-jwt_zh#4.8 登出（A26–A27）|VI-H-01 登出]]）。已经签发的令牌可能一直有效到过期（[[identity-across-kubernetes-hpc-cephfs_zh#9. 撤销访问与吊销延迟|VI-I-03 吊销延迟]]）。

## 4. 一张图看懂 Keycloak

Keycloak 是管理登录和访问（IAM）的开源软件（Apache 2.0 许可，CNCF 孵化项目；Red Hat build of Keycloak 是有支持的版本），实现了 OIDC、OAuth 2.0 和 SAML 2.0。从 17 版起，它运行在 Quarkus 上。

```mermaid
flowchart TD
    A[Web 应用 / API] --> P[OIDC / OAuth 2.0 / SAML 端点]
    AD[管理员] --> AC[管理控制台与 Admin REST API]
    subgraph K[Keycloak]
        P --> F[认证流程：密码、OTP、通行密钥、Kerberos、身份代理]
        P --> T[令牌签发、刷新、内省、吊销]
        P --> S[SSO 会话与登出]
        P --> R[组、角色、客户端范围、协议映射器]
        AC --> R
        F --> U[用户存储 / 联合 / 代理]
        R --> U
        S --> C[(Infinispan 缓存)]
        T --> EV[事件与管理审计日志]
    end
    U --> D[(Keycloak 数据库，例如 PostgreSQL)]
    S --> D
    U --> E[外部 LDAP / FreeIPA]
    U --> I[外部 OIDC / SAML IdP]
```

- 从 Keycloak 26 起，用户会话默认存进数据库，重启后仍然保留；Infinispan 仍然用作缓存。
- 把登录和管理**事件**和其他身份日志（KDC、LDAP、SSSD、sshd、sudo、Kubernetes 审计、Slurm 记账）收集到一起：只检查登录而不留记录，工作只完成了一半。

## 5. 核心概念

| 概念 | 含义 |
|---|---|
| 领域（Realm） | 一个隔离的空间，有自己的用户、客户端、密钥和登录步骤。`master` 只用来管理 Keycloak 本身 |
| 客户端（Client） | 一个注册过的应用。“Client authentication”打开 = 机密客户端（能保管秘密），关闭 = 公开客户端 |
| 用户（User） | 一个带着密码或其他凭据、属性和必需操作的账号 |
| 组（Group） | 一组用户，里面还可以嵌套组；成员继承它的角色和属性 |
| 角色（Role） | 权限标签：领域角色、客户端角色、复合角色；`default-roles-<realm>` 分配给每个用户 |
| 客户端范围（Client scope） | 一组可以重复使用的协议映射器和角色；默认范围总是生效，可选范围在被请求时生效 |
| 认证流程（Authentication flow） | 一次登录的步骤（browser、direct grant、first broker login……） |
| 必需操作（Required action） | 用户下次登录时必须做的事：改密码、设置一次性验证码应用、确认邮箱、注册通行密钥 |
| 协议映射器（Protocol mapper） | 把属性、组、角色和受众放进令牌的声明里 |
| 用户资料（User profile） | 有哪些属性，谁能看、谁能改（比如 `uidNumber` 只有管理员能改） |
| 用户联合（User federation） | 一个外部目录：LDAP（FreeIPA、Active Directory）、Kerberos、自定义 |
| 身份代理（Identity brokering） | 把登录交给外部的 OIDC/SAML 登录提供方 |
| 会话（Session） | 用户（SSO）会话、客户端会话、离线会话 |
| 事件（Events） | 登录事件和管理事件，留作记录 |

一个 Keycloak 可以包含多个领域，每个领域有很多客户端。

## 6. 端点

相对于签发者 `https://auth.example.org/realms/hpc`：

| 路径 | 功能 |
|---|---|
| `/.well-known/openid-configuration` | 发现：签发者、各端点地址、`jwks_uri`、支持什么。客户端应该从这里读地址 |
| `/protocol/openid-connect/auth` | 授权端点（登录从这里开始） |
| `/protocol/openid-connect/token` | 令牌端点：授权码、刷新、客户端凭据、设备码 |
| `/protocol/openid-connect/userinfo` | 凭有效的访问令牌获取用户声明 |
| `/protocol/openid-connect/certs` | JWKS：公开的签名密钥 |
| `/protocol/openid-connect/logout` | 由应用发起的登出 |
| `/protocol/openid-connect/token/introspect` | 询问令牌是否仍然有效（内省，introspection），RFC 7662（只限登录过的客户端） |
| `/protocol/openid-connect/revoke` | 吊销令牌，RFC 7009 |
| `/protocol/openid-connect/auth/device` | 设备授权，RFC 8628 |
| `/protocol/openid-connect/ext/par/request` | 推送授权请求，RFC 9126 |

Keycloak 17 之前的版本把它们放在 `/auth/realms/…` 下面。

## 7. 应用自己的用户记录

OIDC 让应用不再接触密码，但用户数据并没有因此移走：项目成员关系、配额、偏好和应用权限，仍然可以留在应用里。

```json
{
  "local_user_id": 42,
  "oidc_issuer": "https://auth.example.org/realms/hpc",
  "oidc_subject": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "project": "research-01"
}
```

- 用 **`(iss, sub)`** 来识别外部用户，这是 OIDC 唯一保证不变且唯一的一对；不要用会变的用户名或邮箱地址。成对（pairwise）主体 ID 对每个客户端都不一样，所以要在不同应用之间识别同一个用户，需要一份专门维护的对照表。
- 在 Keycloak 里，`sub` 是 Keycloak 自己内部的用户 ID，不是 FreeIPA 的用户名或 UID。对从 LDAP 读取的用户，它在 Keycloak 第一次导入或关联这个用户时生成，所以删掉再重建 LDAP 连接，或者重新导入用户，都可能让它改变。另外再把一个永远不变、也改不了的目录属性（`uid` 或 `ipaUniqueID`）放进一个声明里。
- 把 `(iss, sub)` 转换成 Linux UID/GID 是另一个单独的、受保护的步骤：[[identity-across-kubernetes-hpc-cephfs_zh#5. 从 (iss, sub) 到 UID 和 GID|VI-I-03 从 (iss, sub) 到 UID/GID]]。

## 8. Keycloak 与 FreeIPA

FreeIPA 是用户和组的权威来源；Keycloak 是网页的大门。把两者连接起来有好几种办法。

### 8.1 LDAP 用户联合（通常的方式）

Keycloak 在 FreeIPA 的 LDAP 里搜索用户和组，并通过 LDAPS **以这个用户的身份登录 LDAP** 来检查密码。FreeIPA 的密码从不复制进 Keycloak，FreeIPA 始终是权威来源。LDAP 这一边的过程（先搜索，再以用户身份登录，从 `memberOf` 读组）见 [[freeipa-ldap-and-kerberos_zh#11.4 Kubernetes 中的应用（JupyterHub、Keycloak）|VI-E-07 LDAP 与 Kerberos]]。

图里把这台服务器画成 `ipa.example.org`；按 FreeIPA 那几篇笔记的部署方式，设置如下：

| 设置 | 值 |
|---|---|
| Vendor | Red Hat Directory Server |
| Connection URL | `ldaps://ipa01.idm.example.com ldaps://ipa02.idm.example.com`（备用服务器用空格隔开） |
| Bind DN | 一个只读的系统账户，例如 `uid=keycloak,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com`，按[[freeipa-ldap-and-kerberos_zh#5. 应用绑定账户\|VI-E-07 绑定账户]]创建 |
| Users DN | `cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| 用户名 / RDN 属性 | `uid` |
| UUID 属性 | `ipaUniqueID` |
| 用户对象类 | `inetOrgPerson, organizationalPerson` |
| Edit mode | `READ_ONLY` |
| 映射器 | 针对 `cn=groups,cn=accounts,dc=idm,dc=example,dc=com` 的组 LDAP 映射器；只有应用需要时才加只读的属性映射器（例如 `uidNumber`） |

每项设置是什么意思，以及 Active Directory 下该填什么，见[[ldap-identity-providers_zh#3. Keycloak 接 LDAP 的关键设置|VI-G-22 身份提供方第 3 节]]。

- 为了 LDAPS，Keycloak 必须信任 IdM CA。在 Kubernetes 里：让 `KC_TRUSTSTORE_PATHS` 指向来自 ConfigMap 的 CA（见 [[kubernetes-trust-freeipa-ca_zh#5. 与 FreeIPA 通信的应用|VI-F-01 Kubernetes 信任]]）。Keycloak 总会检查 LDAP 服务器的主机名。
- 在 FreeIPA 里有一次性验证码令牌的用户：如果设置了 `EnforceLDAPOTP`，LDAP 登录需要密码 + 验证码；否则就在 Keycloak 自己的登录步骤里做多因素登录（[[freeipa-users-groups-and-policy_zh#9. 双因素、通行密钥与外部身份提供者|VI-E-06 双因素]]）。

### 8.2 Kerberos（SPNEGO）

有了 `HTTP/auth.example.org` 服务主体和它的 keytab，Keycloak 就能接受加入了域的桌面电脑上浏览器发来的 Kerberos 票据：已经有 TGT 的用户不用密码就能登录网页。这是 Linux → 网页的方向。

### 8.3 SSSD 联合提供者

Keycloak 还自带一个提供者，用 Keycloak 机器上的 SSSD（D-Bus InfoPipe 和 PAM）。它要求 Keycloak 机器已经作为客户端加入 IdM，而且不如从 LDAP 读取用户那么常用。

### 8.4 身份代理

Keycloak 把登录交给外部的 OIDC 或 SAML 登录提供方（比如大学的统一登录），并信任它的答复，而不是去读取目录。*first broker login* 步骤把外部身份和已有用户关联起来；只有在外部提供方会核实邮箱地址的真实性时，按邮箱自动关联才安全。

### 8.5 反方向：FreeIPA 委托给 Keycloak

FreeIPA 可以通过设备授权，把用户的登录**交给** Keycloak 这样的 OAuth 2.0 登录提供方：在 `kinit` 或登录时，用户会看到一个网址和一个代码，在浏览器里批准后，KDC 签发一张普通的 Kerberos TGT。这是把网页（OIDC）登录变成 Linux 登录的少数办法之一。在 Keycloak 这边，为 FreeIPA 创建一个启用了设备授权的客户端；IdM 命令（`ipa idp-add`、`ipa user-mod --user-auth-type=idp`）见[[freeipa-users-groups-and-policy_zh#9. 双因素、通行密钥与外部身份提供者|VI-E-06 用户、组与策略]]。网页身份和 Linux 身份之间的其他桥梁见[[identity-across-kubernetes-hpc-cephfs_zh#2. 连接 Web 与 Linux 两条路径|VI-I-03 桥接]]。

## 9. 参考资料

- Keycloak [服务器管理指南](https://www.keycloak.org/docs/latest/server_admin/)、[用 OIDC 保护应用](https://www.keycloak.org/securing-apps/oidc-layers)、[配置受信任的证书](https://www.keycloak.org/server/keycloak-truststore)。
- FreeIPA [外部 IdP 设计](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html)。
- OpenID Connect [Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)、[Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)。
