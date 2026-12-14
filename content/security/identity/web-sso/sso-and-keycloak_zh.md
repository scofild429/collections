---
title: "VI.H.02 单点登录与 Keycloak"
unlisted: true
permalink: infra/web_and_cross_system_identity/sso_and_keycloak_zh
---

[[sso-and-keycloak_en|VI.H.02 English]] · [[security/identity/web-sso/index|VI.H.00 Web 单点登录]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

单点登录让一次登录服务于多个应用。本篇说明它如何工作、每种会话和令牌能活多久、Keycloak 由哪些部分组成，以及 Keycloak 如何把 FreeIPA 用作用户目录。底层协议（OIDC 授权码流程、令牌、JWT 验证）见 [[oauth2-oidc-and-jwt_zh|VI.H.01 OAuth 2.0、OIDC 与 JWT]]。

![VI.I.02 统一身份工作流程（A3，英文）。A 区的步骤 A19–A24 是对第二个应用的单点登录；P4 面板是通过 LDAP 联合连接 FreeIPA 的 Keycloak 领域，P5 是 OIDC 客户端](identity_workflow_a3.svg)

示例：Keycloak 位于 `https://auth.example.org`，领域 `hpc`；应用 Portal、JupyterHub 和 Grafana。

## 1. 什么是单点登录

**SSO** 指用户认证一次，然后在多个应用中复用这次认证。它是一种能力，而不是协议：OIDC、SAML 2.0、CAS 和 Kerberos（浏览器中的 SPNEGO、SSH 的 GSSAPI）都在各自的场景中提供它。集群内部的 Kerberos SSO 见 [[freeipa-ldap-and-kerberos_zh#10. Kerberos 要点|VI.E.07 Kerberos]]；本篇讲通过 Keycloak 实现的 Web SSO。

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

- 每个应用都有**自己的**客户端注册、令牌和本地会话。应用之间不共享密码，也不共享令牌；它们信任的是同一个领域。
- SSO cookie 属于 Keycloak 的主机，任何应用都读不到。它们之所以被发送，是因为重定向是到 Keycloak 的顶层导航。
- 应用可以要求比当前会话更多的东西（`prompt=login`、`max_age`，或用 `acr_values` 升级到 MFA）；这时即使有 SSO，Keycloak 也会再次提示。
- 隐藏 iframe 中的“静默”检查（`prompt=none`、Keycloak 的会话状态 iframe）依赖第三方 cookie，在阻止第三方 cookie 的浏览器中会失效；顶层重定向和刷新令牌更可靠。
- SSO 跨协议有效：同一领域中的 SAML 和 OIDC 客户端共享 SSO 会话。

## 3. 会话与令牌的生命周期

| 对象 | Keycloak 设置 | 默认值 | 本例 | 用途 |
|---|---|---|---|---|
| 授权码 | Client login timeout | 1 分钟 | 60 秒 | 一次性兑换 |
| 访问令牌 | Access Token Lifespan | 5 分钟 | 5 分钟 | 访问 API |
| 刷新令牌 | 受 SSO Session Idle / Max（或 Client Session Idle / Max）限制 | 跟随会话 | — | 获取新令牌 |
| SSO 会话空闲 | SSO Session Idle | 30 分钟 | 30 分钟 | 结束不活动的中央会话 |
| SSO 会话上限 | SSO Session Max | 10 小时 | 8 小时 | 限制中央会话的最长时间 |
| 离线令牌 | Offline Session Idle（可选 Offline Session Max） | 空闲 30 天 | — | 没有 SSO 会话时的长期刷新 |
| 登录页 | Login timeout | 30 分钟 | — | 完成登录表单的时间 |
| 应用会话 | 由应用设置 | — | 4 小时 | 应用自己的登录 |

- 访问令牌过期不会让用户登出：应用会刷新它。
- 比 SSO 会话更长的应用会话，会在中央会话结束后继续让用户保持登录该应用，除非应用去刷新令牌或收到后端通道登出。
- 登出一个应用不会登出其他应用；全局登出需要 OIDC 的登出机制（见[[oauth2-oidc-and-jwt_zh#4.8 登出（A26–A27）|VI.H.01 登出]]）。已签发的令牌可能一直有效到过期（见[[identity-across-kubernetes-hpc-cephfs_zh#9. 撤销访问与吊销延迟|VI.I.03 吊销延迟]]）。

## 4. 一张图看懂 Keycloak

Keycloak 是开源的 IAM 软件（Apache 2.0 许可，CNCF 孵化项目；Red Hat build of Keycloak 是有商业支持的发行版），实现了 OIDC、OAuth 2.0 和 SAML 2.0。从 17 版起运行在 Quarkus 上。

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

- 从 Keycloak 26 起，用户会话默认持久化到数据库，重启后依然存在；Infinispan 仍作为缓存。
- 把登录和管理**事件**与其他身份日志（KDC、LDAP、SSSD、sshd、sudo、Kubernetes 审计、Slurm 记账）一起收集：只有认证没有记账，只做了 IAM 的一半。

## 5. 核心概念

| 概念 | 含义 |
|---|---|
| 领域（Realm） | 用户、客户端、密钥和流程的隔离域。`master` 只用来管理 Keycloak 本身 |
| 客户端（Client） | 已注册的应用。“Client authentication”开 = 机密客户端，关 = 公开客户端 |
| 用户（User） | 带有凭据、属性和必需操作的身份 |
| 组（Group） | 层级化的用户集合；成员继承它的角色和属性 |
| 角色（Role） | 权限标签：领域角色、客户端角色、复合角色；`default-roles-<realm>` 授予每个用户 |
| 客户端范围（Client scope） | 可复用的一组协议映射器和角色范围；默认范围总是生效，可选范围按请求生效 |
| 认证流程（Authentication flow） | 一次登录的步骤（browser、direct grant、first broker login……） |
| 必需操作（Required action） | 用户下次登录时必须完成的事：更新密码、配置 OTP、验证邮箱、注册通行密钥 |
| 协议映射器（Protocol mapper） | 把属性、组、角色和受众放进令牌声明 |
| 用户资料（User profile） | 有哪些属性，谁能查看或编辑（例如 `uidNumber` 仅管理员可改） |
| 用户联合（User federation） | 外部目录：LDAP（FreeIPA、Active Directory）、Kerberos、自定义 |
| 身份代理（Identity brokering） | 把登录委托给外部 OIDC/SAML IdP |
| 会话（Session） | 用户（SSO）会话、客户端会话、离线会话 |
| 事件（Events） | 用于审计的登录事件和管理事件 |

一个 Keycloak 可以承载多个领域，每个领域有多个客户端。

## 6. 端点

相对于签发者 `https://auth.example.org/realms/hpc`：

| 路径 | 功能 |
|---|---|
| `/.well-known/openid-configuration` | 发现：签发者、端点 URL、`jwks_uri`、支持的能力。客户端应从这里读取端点 |
| `/protocol/openid-connect/auth` | 授权端点 |
| `/protocol/openid-connect/token` | 令牌端点：授权码、刷新、客户端凭据、设备码 |
| `/protocol/openid-connect/userinfo` | 用有效的访问令牌获取用户声明 |
| `/protocol/openid-connect/certs` | JWKS：公开的签名密钥 |
| `/protocol/openid-connect/logout` | RP 发起的登出 |
| `/protocol/openid-connect/token/introspect` | 内省，RFC 7662（仅限已认证的客户端） |
| `/protocol/openid-connect/revoke` | 吊销，RFC 7009 |
| `/protocol/openid-connect/auth/device` | 设备授权，RFC 8628 |
| `/protocol/openid-connect/ext/par/request` | 推送授权请求，RFC 9126 |

Keycloak 17 之前的版本把它们放在 `/auth/realms/…` 下。

## 7. 应用自己的用户记录

OIDC 让应用不再管理密码，但不等于不再保存用户数据：项目成员关系、配额、偏好和应用权限仍可以放在应用中。

```json
{
  "local_user_id": 42,
  "oidc_issuer": "https://auth.example.org/realms/hpc",
  "oidc_subject": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "project": "research-01"
}
```

- 用 **`(iss, sub)`** 作为外部身份的键，这是 OIDC 唯一保证稳定且唯一的组合；不要用可能改变的用户名或邮箱。成对（pairwise）主体标识在不同客户端之间不同，所以跨应用关联用户需要显式的映射。
- 在 Keycloak 中，`sub` 是 Keycloak 内部的用户 ID，不是 FreeIPA 的用户名或 UID。对于 LDAP 联合的用户，它在 Keycloak 首次导入或关联该用户时分配，因此删除并重建联合提供者、或重新导入用户，都可能改变它。还应把一个稳定、只读的目录属性（`uid` 或 `ipaUniqueID`）映射到某个声明中。
- 把 `(iss, sub)` 变成 Linux UID/GID 是另一个受保护的步骤：见[[identity-across-kubernetes-hpc-cephfs_zh#5. 从 (iss, sub) 到 UID 和 GID|VI.I.03 从 (iss, sub) 到 UID/GID]]。

## 8. Keycloak 与 FreeIPA

FreeIPA 是用户和组的权威目录；Keycloak 是 Web 的大门。两者有几种连接方式。

### 8.1 LDAP 用户联合（通常的方式）

Keycloak 在 FreeIPA 的 LDAP 中查找用户和组，并通过 LDAPS **以该用户身份绑定**来检查密码。FreeIPA 的密码从不复制到 Keycloak，FreeIPA 保持权威。LDAP 一侧的过程（查找，然后以用户身份绑定，从 `memberOf` 读取组）见 [[freeipa-ldap-and-kerberos_zh#11.4 Kubernetes 中的应用（JupyterHub、Keycloak）|VI.E.07 LDAP 与 Kerberos]]。

图中把这台服务器画为 `ipa.example.org`；按 FreeIPA 系列笔记的部署，设置如下：

| 设置 | 值 |
|---|---|
| Vendor | Red Hat Directory Server |
| Connection URL | `ldaps://ipa01.idm.example.com ldaps://ipa02.idm.example.com`（以空格分隔的备用服务器） |
| Bind DN | 只读的系统账户，例如 `uid=keycloak,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com`，按[[freeipa-ldap-and-kerberos_zh#5. 应用绑定账户\|VI.E.07 绑定账户]]创建 |
| Users DN | `cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| 用户名 / RDN 属性 | `uid` |
| UUID 属性 | `ipaUniqueID` |
| 用户对象类 | `inetOrgPerson, organizationalPerson` |
| Edit mode | `READ_ONLY` |
| 映射器 | 针对 `cn=groups,cn=accounts,dc=idm,dc=example,dc=com` 的组 LDAP 映射器；只有应用需要时才加只读的属性映射器（例如 `uidNumber`） |

每项设置的含义，以及 Active Directory 下的取值，见[[ldap-identity-providers_zh#3. Keycloak 接 LDAP 的关键设置|VI.G.23 身份提供方第 3 节]]。

- Keycloak 必须为 LDAPS 信任 IdM CA。在 Kubernetes 中：让 `KC_TRUSTSTORE_PATHS` 指向来自 ConfigMap 的 CA（见 [[kubernetes-trust-freeipa-ca_zh#5. 与 FreeIPA 通信的应用|VI.F.01 Kubernetes 信任]]）。Keycloak 总是验证 LDAP 服务器的主机名。
- 在 FreeIPA 中有 OTP 令牌的用户：如果设置了 `EnforceLDAPOTP`，LDAP 绑定需要密码+OTP；否则在 Keycloak 自己的流程中做 MFA（见[[freeipa-users-groups-and-policy_zh#9. 双因素、通行密钥与外部身份提供者|VI.E.06 双因素]]）。

### 8.2 Kerberos（SPNEGO）

有了 `HTTP/auth.example.org` 服务主体及其 keytab，Keycloak 就能接受已注册桌面上浏览器发来的 Kerberos 票据：已持有 TGT 的用户无需密码即可登录 Web。这是 Linux → Web 的方向。

### 8.3 SSSD 联合提供者

Keycloak 还自带一个在 Keycloak 主机上使用 SSSD（D-Bus InfoPipe 和 PAM）的提供者。它要求 Keycloak 主机是已注册的 IdM 客户端，不如 LDAP 联合常见。

### 8.4 身份代理

Keycloak 把登录委托给外部 OIDC 或 SAML IdP（例如大学的统一登录）并信任其结果，而不是读取目录。*first broker login* 流程把外部身份关联到已有用户；只有当外部 IdP 会验证邮箱时，按邮箱自动关联才是安全的。

### 8.5 反方向：FreeIPA 委托给 Keycloak

FreeIPA 可以通过设备授权把用户的认证**交给** Keycloak 这样的 OAuth 2.0 IdP：在 `kinit` 或登录时，用户看到一个 URL 和代码，在浏览器中批准后，KDC 签发普通的 Kerberos TGT。这是把 Web（OIDC）登录变成 Linux 凭据的少数方法之一。在 Keycloak 一侧，为 FreeIPA 创建一个启用了设备授权的客户端；IdM 命令（`ipa idp-add`、`ipa user-mod --user-auth-type=idp`）见[[freeipa-users-groups-and-policy_zh#9. 双因素、通行密钥与外部身份提供者|VI.E.06 用户、组与策略]]。Web 与 Linux 身份之间的其他桥梁见[[identity-across-kubernetes-hpc-cephfs_zh#2. 连接 Web 与 Linux 两条路径|VI.I.03 桥接]]。

## 9. 参考资料

- Keycloak [服务器管理指南](https://www.keycloak.org/docs/latest/server_admin/)、[用 OIDC 保护应用](https://www.keycloak.org/securing-apps/oidc-layers)、[配置受信任的证书](https://www.keycloak.org/server/keycloak-truststore)。
- FreeIPA [外部 IdP 设计](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html)。
- OpenID Connect [Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)、[Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)。
