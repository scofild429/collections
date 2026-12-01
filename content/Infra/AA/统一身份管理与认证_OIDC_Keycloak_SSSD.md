# 统一身份管理与认证：OAuth 2.0、OIDC、SSO、Keycloak 与 SSSD

本文从身份认证的基本概念讲起，介绍 Web 应用和 Linux 系统如何接入集中式身份管理，并梳理 OAuth 2.0、OIDC、SAML、SSO、Keycloak、FreeIPA、LDAP、Kerberos、SSSD、PAM 和 NSS 之间的关系。最后通过 Kubernetes、基于 Slurm 的高性能计算（HPC）和 CephFS，说明这些身份系统如何协作，以及各自的权限边界在哪里。

> 本文供理解概念和架构时参考。安装与部署步骤不在本文范围内。示例中的域名、用户、UID、令牌和有效期仅供说明。文中的 Keycloak 路径适用于 17 及以上版本（基于 Quarkus 的发行版，不含旧版的 `/auth` 前缀）。文中所称的“默认值”来自上游 Keycloak 26.x、FreeIPA 4.x 和 SSSD 2.x。实际使用时，请以所运行版本的文档为准。
>
> 2026 年 11 月 26 日修订。本次修订核查并纠正了相关表述，补全了不完整的说明，并增补了遗漏的主题。修订记录见 `Review_Report_and_Workflow_Explanation.md`，端到端流程图见 `Identity_Workflow_A3.svg`。

## 1. 身份与访问管理基础

身份与访问管理（Identity and Access Management，IAM）涵盖身份管理、身份认证、访问授权，以及对各身份所执行操作的审计。

| 概念 | 缩写 | 要回答的问题 | 示例 |
| --- | --- | --- | --- |
| 身份标识（Identification） | — | 你声称自己是谁？ | 输入用户名 Alice |
| 身份认证（Authentication） | AuthN | 你如何证明自己就是 Alice？ | 密码、通行密钥（passkey）、Kerberos 票据、多因素认证（MFA） |
| 授权（Authorization） | AuthZ | Alice 可以执行哪些操作？ | 访问项目、使用 GPU、提交作业 |
| 身份管理（Identity Management） | IdM | 如何管理身份及其生命周期？ | 创建、禁用或删除用户，分配用户组 |
| 使用记录与审计（Accounting / Auditing） | — | Alice 在什么时间、从哪里、做了什么？ | 登录事件、令牌签发日志、sudo 日志、Slurm 作业记账记录 |

**通过身份认证，并不意味着可以访问所有资源。** 认证确认用户所声称的身份是否可信。授权决定该身份可以访问哪些资源，由掌管资源的系统遵循最小权限原则执行。

### 1.1 传统认证方式的局限

传统应用各自维护用户数据库、密码哈希和登录机制。随着应用增多，同一个账号要在多处管理，密码变更难以同步，各应用也要重复实现 MFA。用户可能跨系统复用密码，离职时有些系统又容易漏停账号。安全管理和审计记录也随之分散。

### 1.2 集中认证的原理

应用将用户认证委托给可信的**身份提供方**（Identity Provider，IdP）。用户的密码由 IdP 校验。应用验证 IdP 签发的认证结果，再自行决定用户可以执行哪些操作。

在 OIDC、SAML 等基于浏览器的协议中，用户浏览器负责在应用和 IdP 之间传递重定向，这条路径称为**前端通道**（front channel）。应用也可以通过 TLS 直接调用 IdP，这条路径称为**后端通道**（back channel）。

```mermaid
flowchart TD
    U["用户浏览器"] -->|访问| A["应用 A"]
    U -->|访问| B["应用 B"]
    A -.->|将浏览器重定向至登录页| I["中央身份提供方"]
    B -.->|将浏览器重定向至登录页| I
    U -->|完成一次认证| I
    I -->|验证凭据| D[("用户目录或身份数据库")]
    I -->|带签名的认证结果| A
    I -->|复用已有 SSO 会话，返回带签名的认证结果| B
```

## 2. 各项技术的职责与关系

| 技术 | 类型 | 主要职责 |
| --- | --- | --- |
| OAuth 2.0 | 授权框架 | 规范客户端如何代表用户或以自身身份，在获准的范围内访问受保护资源 |
| OpenID Connect（OIDC） | 身份层（认证层） | 在 OAuth 2.0 之上，统一定义认证结果（ID 令牌）、用户声明（claim）、服务发现和登出机制 |
| SAML 2.0 | 基于 XML 的身份联合协议 | 交换带签名的认证断言，主要用于企业或学术身份联盟中的浏览器单点登录 |
| SSO | 单点登录能力 | 让多个应用复用同一次认证的结果 |
| JWT | 令牌数据格式 | 以紧凑格式表示声明。JWS 使用数字签名或消息认证码（MAC）验证完整性和来源，也可使用 JWE 加密 |
| Keycloak | IAM 服务器软件 | 实现 OIDC、OAuth 2.0 和 SAML 2.0 端点，以及认证流程、令牌签发、SSO 会话、用户联合和身份代理 |
| FreeIPA | 集中式身份管理系统 | 管理 Linux/Unix 用户、组、主机、服务、UID/GID、Kerberos 主体、HBAC 和 sudo 规则、SSH 密钥和证书（内置 CA），还可管理 DNS |
| LDAP | 目录访问协议 | 查询和管理目录中的用户、组和属性。LDAP 绑定（Bind）也可用于验证密码 |
| Kerberos | 基于票据的网络认证协议 | 通过有时限的票据让用户与服务相互认证，无须在网络上传送密码 |
| SSSD | Linux 客户端守护进程 | 将 Linux 接入远程身份、认证和策略服务，并提供本地缓存 |
| NSS | 名称服务切换机制（glibc） | 从配置的数据源解析用户、组及其 UID/GID，也支持 hosts、netgroups 等其他数据库 |
| PAM | Linux 可插拔认证框架 | 组织认证、账号检查、密码更改和会话建立等操作 |

这些技术分属不同层次，承担的职责也不同。例如，Keycloak 实现了 OIDC 和 SAML，OIDC 建立在 OAuth 2.0 之上，而 SSO 是由协议与会话机制共同实现的一种能力。OIDC 和 SAML 用不同的数据格式解决同一个 Web 单点登录问题。一个 Keycloak Realm（领域）可以同时提供这两种协议。

## 3. OAuth 2.0 授权框架

OAuth 2.0 于 2012 年 10 月成为标准 RFC 6749，持有者令牌（Bearer Token）的使用方式由 RFC 6750 定义。客户端可以代表资源所有者，或以自身身份，获得对某项 HTTP 服务的有限访问权限，资源所有者无须把密码交给客户端。RFC 9700《OAuth 2.0 安全最佳现行实践》（2025 年 1 月）汇总了安全建议。IETF 正在制定的 OAuth 2.1 将这些建议纳入了核心框架。

例如，用户允许修图应用读取自己存储在云端的文件。用户在授权服务器完成身份认证，并在需要时同意授权。应用随后取得访问令牌，并凭它调用云存储 API，整个过程都不需要知道用户的云存储账号密码。

### 3.1 四种角色

| 角色 | 职责 |
| --- | --- |
| 资源所有者（Resource Owner） | 有权批准他人访问受保护资源的实体。如果该实体是人，就是最终用户 |
| 客户端（Client） | 代表资源所有者或以自身身份请求访问的应用 |
| 授权服务器（Authorization Server） | 验证资源所有者的身份，取得其授权，签发访问令牌，也可签发刷新令牌 |
| 资源服务器（Resource Server） | 提供受保护资源，验证访问令牌并执行访问控制决策 |

最常用的是授权码模式（Authorization Code Grant），流程如下图所示。

```mermaid
sequenceDiagram
    participant U as 用户（资源所有者）及其浏览器
    participant C as 客户端应用
    participant A as 授权服务器
    participant R as 资源服务器
    U->>C: 发起资源访问请求
    C-->>U: 将浏览器重定向至授权端点
    U->>A: 完成认证，必要时同意授权
    A-->>U: 将浏览器重定向回客户端，并附上授权码
    U->>C: 浏览器将授权码交给客户端
    C->>A: 通过后端通道用授权码换取令牌
    A-->>C: 返回访问令牌，也可一并返回刷新令牌
    C->>R: 携带访问令牌发起 API 请求
    R->>R: 验证令牌并检查权限
    R-->>C: 返回获准访问的资源
```

### 3.2 客户端类型

| 客户端类型 | 常见示例 | 如何向令牌端点证明自身身份 |
| --- | --- | --- |
| 机密客户端（Confidential） | 服务端 Web 应用、后端服务 | 使用客户端密钥（`client_secret_basic` / `client_secret_post`）、签名 JWT（`private_key_jwt`）或双向 TLS |
| 公共客户端（Public） | 单页应用、原生应用或移动应用、命令行工具 | 无法妥善保守密钥，因此不进行客户端身份认证。在授权码流程中必须使用授权码交换证明密钥（PKCE）机制，令牌应当短期有效或与发送方绑定 |

### 3.3 授权模式

| 授权模式 | 用途 | 使用说明 |
| --- | --- | --- |
| 授权码 + PKCE | 客户端在浏览器或原生应用中代表用户行事 | 推荐所有面向用户的客户端采用（RFC 9700） |
| 客户端凭据（Client Credentials） | 无用户参与的服务间调用 | 令牌代表客户端本身，在 Keycloak 中对应“服务账号” |
| 设备授权模式（RFC 8628） | 没有可用浏览器的设备或命令行工具，如 HPC 登录节点上的 shell | 用户在另一台设备上输入代码并批准授权 |
| 刷新令牌（Refresh Token） | 无须用户再次交互即可获取新的访问令牌 | 建议轮换刷新令牌或将其与发送方绑定，公共客户端尤应如此 |
| 令牌交换（Token Exchange，RFC 8693） | 服务用一个令牌换取另一个，以实现委托或更改目标受众（audience） | Keycloak 支持。须显式启用，并按客户端限制使用范围 |
| 隐式模式（Implicit） | 过去用于浏览器应用，在 URL 片段中返回令牌 | 已弃用，应避免使用 |
| 资源所有者密码凭据模式 | 客户端收集用户密码并发给服务器 | 已弃用。这会向客户端暴露密码，并绕开 MFA 和 SSO |

### 3.4 访问令牌与授权范围

访问令牌通常通过 HTTP 请求头传递。

```http
GET /api/files HTTP/1.1
Host: storage.example.org
Authorization: Bearer <access_token>
```

- **授权范围（scope）**。客户端用一组以空格分隔的字符串表示申请的权限，例如 `files.read`。授权服务器可以只授予其中一部分，资源服务器负责执行相应限制。
- **令牌格式**。访问令牌可以是 JWT（RFC 9068 定义了相应的 JWT 使用规范），也可以是不透明字符串，由资源服务器通过令牌内省（introspection，RFC 7662）查询其状态。OAuth 2.0 不限定格式。Keycloak 签发 JWT 格式的访问令牌。
- **持有者令牌的含义**。任何持有此类令牌的人都可以使用它，因此令牌只能通过 TLS 传输，不得放入 URL，有效期也应尽量短。另一种做法是将令牌绑定到客户端持有的密钥，以限定发送方。较新的 Keycloak 版本同时支持 DPoP（RFC 9449）和绑定双向 TLS 的令牌（RFC 8705）。

OAuth 2.0 在授权过程中可能需要验证用户身份，但没有为客户端定义通用的登录凭证。直接把访问令牌当作登录证明，是一种已知的设计错误。访问令牌的目标受众是 API，客户端若据此确认用户已登录，就可能误接受原本签发给其他客户端的令牌。OIDC 解决的正是这个问题。

## 4. OIDC：建立在 OAuth 2.0 之上的身份认证协议

OpenID 基金会于 2014 年 2 月正式发布 OpenID Connect Core 1.0，第二批勘误于 2023 年 12 月发布。该规范也作为国际标准 ISO/IEC 26131:2024 发布。OIDC 在 OAuth 2.0 上增加了身份层，使客户端可以验证用户是否已经通过认证，并获取标准化的身份声明。

```text
+--------------------------------------------------------------+
| OpenID Connect (OIDC)                                        |
| 身份认证：ID 令牌、UserInfo、标准声明、                      |
| 服务发现、会话管理和登出规范                                 |
+--------------------------------------------------------------+
| OAuth 2.0                                                    |
| 授权：访问令牌、刷新令牌、授权范围、                         |
| 授权码、PKCE、授权模式                                       |
+--------------------------------------------------------------+
| HTTPS (TLS)                                                  |
+--------------------------------------------------------------+
```

### 4.1 OAuth 2.0 与 OIDC 的区别

| 功能 | OAuth 2.0 | OIDC |
| --- | --- | --- |
| 委托访问受保护资源 | 支持 | 支持 |
| 标准化的用户认证结果 | 未定义 | 支持，以 ID 令牌表示 |
| 访问令牌 | 支持 | 支持 |
| ID 令牌 | 未定义 | 支持，格式始终为 JWT |
| 刷新令牌 | 可选 | 可选 |
| 标准化的用户身份属性 | 未定义 | 标准声明和 UserInfo 端点 |
| 服务发现元数据 | RFC 8414（授权服务器元数据） | OIDC Discovery（`/.well-known/openid-configuration`） |
| 登出 | 未定义登出，仅定义了令牌撤销（RFC 7009） | 定义了由依赖方发起的登出、前端通道登出和后端通道登出 |
| Web 单点登录 | 单独使用不足以实现，因为没有定义认证结果 | 常用于实现 SSO |

OIDC 请求必须包含 `openid` 范围。有了它，授权请求才同时成为身份认证请求。

```text
scope=openid profile email
```

| 范围 | 请求的内容 |
| --- | --- |
| `openid` | 必填，用于请求 ID 令牌以及其中的 `sub` 声明 |
| `profile` | 姓名、首选用户名、区域设置等声明 |
| `email` | `email` 和 `email_verified` |
| `address`、`phone` | 邮寄地址、电话号码 |
| `offline_access` | 用户的 SSO 会话结束后仍可使用的刷新令牌，在 Keycloak 中称为“离线令牌” |

实际返回哪些声明，取决于服务器配置和授权策略。Keycloak 通过**客户端范围**（client scope）实现这些范围。默认客户端范围会自动加入，例如 `profile`、`email`、`roles`、`web-origins`、`acr`，以及较新版本中的 `basic`。可选客户端范围则只在客户端请求时加入。

OIDC 定义了授权码流程、隐式流程和混合流程。对于新部署，仅推荐采用结合 PKCE 的授权码流程。

### 4.2 三类令牌

| 令牌 | 预期接收方或使用位置 | 格式 | 用途 |
| --- | --- | --- | --- |
| ID 令牌 | OIDC 客户端应用（`aud` 为该应用的 `client_id`） | 始终为签名 JWT，也可加密 | 向应用传达已认证用户的身份及本次认证事件的信息 |
| 访问令牌 | 资源服务器或 API | 不透明字符串或 JWT（Keycloak 使用 JWT） | 表示已获准访问受保护资源的权限 |
| 刷新令牌 | 仅限授权服务器的令牌端点 | 对客户端不透明。Keycloak 使用由 Realm 的 HMAC 密钥签名的 JWT，只有 Keycloak 需要解释其内容 | 换取新的访问令牌，还可能获得新的 ID 令牌和刷新令牌 |

三类令牌各有用途。访问常规 API 应使用访问令牌，不应拿 ID 令牌代替。Kubernetes 的 OIDC 认证是有明确文档说明的例外，它为集群指定了专用受众，详见第 14.3 节。刷新令牌只能发给签发它的授权服务器，应像密码一样妥善保管。

## 5. 完整的 OIDC 认证流程

本例采用服务端 Web 应用 `portal`。它是一个**机密客户端**，使用客户端密钥证明自身身份，并采用结合 PKCE 的授权码流程。应用地址为 `https://portal.example.org`，Keycloak 地址为 `https://auth.example.org`，Realm 为 `hpc`。

```mermaid
sequenceDiagram
    participant B as 用户浏览器
    participant P as Web 应用后端（portal）
    participant K as Keycloak（hpc Realm）
    participant F as FreeIPA LDAP（可选）
    B->>P: 访问应用，此时没有本地会话
    P->>P: 生成 state、nonce 和 PKCE 的 code_verifier，保存到登录前会话
    P-->>B: HTTP 302 重定向至授权端点，携带 code_challenge、state 和 nonce
    B->>K: 发起授权请求
    alt 没有有效的 SSO 会话，或需要重新认证（prompt=login、max_age、提升认证强度）
        K-->>B: 显示登录页
        B->>K: 提交凭据，再以 OTP 或通行密钥完成 MFA
        opt 启用了 LDAP 用户联合
            K->>F: 通过 LDAPS 搜索用户，再使用用户密码执行 LDAP 绑定
            F-->>K: 返回绑定结果、用户属性和所属组
        end
        K->>K: 创建 SSO 会话并设置 Keycloak 会话 Cookie
    else 已有有效的 SSO 会话
        K->>K: 复用会话，无须用户再次输入密码
    end
    opt 此客户端需要用户同意授权
        K-->>B: 显示授权确认页
        B->>K: 同意授权
    end
    K-->>B: HTTP 302 重定向至 redirect_uri，携带 code、state 和 iss
    B->>P: 回调，携带 code、state 和 iss
    P->>P: 用登录前会话中的值核对 state 和 iss
    P->>K: 通过后端通道向令牌端点发送 POST 请求，提交 code、code_verifier 和客户端凭据
    K->>K: 验证客户端和 PKCE，核实授权码尚未使用、未过期且已绑定至该客户端和 redirect_uri
    K-->>P: 返回 ID 令牌、访问令牌，也可返回刷新令牌
    P->>P: 使用 JWKS 验签，校验 iss、aud、exp、nonce，将 (iss, sub) 映射到本地用户
    P-->>B: 设置新的应用会话 Cookie，带 Secure、HttpOnly 和 SameSite 属性
```

### 5.1 发起认证

用户访问应用时，应用先检查本地是否已有有效的登录会话。如果没有，就生成三个一次性随机值并保存在服务端，也可将它们保存在短期有效的加密 Cookie 中。第四个值 `code_challenge` 由 `code_verifier` 推导得到。

```text
state          = 不可预测的随机值（将回调与当前浏览器和原始请求关联）
nonce          = 不可预测的随机值（将在 ID 令牌中原样返回）
code_verifier  = 从 [A-Z a-z 0-9 - . _ ~] 中随机选取的 43–128 个字符
code_challenge = BASE64URL( SHA-256( ASCII(code_verifier) ) )      （S256 方法）
```

接着，应用返回 `HTTP/1.1 302 Found`，并在 `Location` 响应头中指定 Keycloak 的授权端点。为方便阅读，下面将 URL 解码并分行显示。实际传输的是一个完整的 URL，参数值经过 URL 编码，例如 `scope=openid%20profile%20email`。

```text
https://auth.example.org/realms/hpc/protocol/openid-connect/auth
    ?client_id=portal
    &response_type=code
    &scope=openid profile email
    &redirect_uri=https://portal.example.org/callback
    &state=<random_state>
    &nonce=<random_nonce>
    &code_challenge=<challenge>
    &code_challenge_method=S256
```

| 参数 | 用途 |
| --- | --- |
| `client_id` | 标识在 Keycloak Realm 中注册的应用 |
| `response_type=code` | 请求授权码，即采用授权码流程 |
| `scope` | 指明申请的访问权限和身份信息。OIDC 请求必须包含 `openid` |
| `redirect_uri` | 认证后返回的地址，必须与已注册的重定向 URI 完全匹配。避免在 Keycloak 的“Valid redirect URIs”设置中使用通配符 |
| `state` | 将回调与原始请求和发起请求的浏览器关联，用于防范跨站请求伪造（CSRF）和登录注入 |
| `nonce` | Keycloak 将其原样写入 ID 令牌，把令牌与本次认证请求绑定，帮助防止重放 |
| `code_challenge` | 由保密的 `code_verifier` 推导出的 PKCE 质询值，将后续的授权码兑换操作绑定到发起请求的客户端实例 |
| `code_challenge_method=S256` | 表示用 SHA-256 计算质询值。应避免使用 `plain`。Keycloak 可通过高级设置“PKCE method”为各客户端强制启用 PKCE |
| 可选的 `prompt`、`max_age`、`login_hint`、`acr_values` | 分别用于要求或禁止与用户交互、要求用户在最近一段时间内完成过登录、预填用户名、指定所需认证强度（可触发升级认证） |
| 可选的 `kc_idp_hint` | Keycloak 专用参数，将用户直接引导至由 Keycloak 代理的外部 IdP |

旧版 Keycloak（17 之前、基于 WildFly 的版本）将同样的端点放在 `/auth/realms/...` 下。客户端应从发现文档（第 8.3 节）读取端点 URL，避免硬编码。

### 5.2 Keycloak 验证用户身份

Realm 的 *browser*（浏览器）认证流程决定具体步骤。如果已有有效的 SSO Cookie，Keycloak 就复用该会话。否则，用户需要输入密码，并根据流程设定的条件使用一次性密码（OTP）或通行密钥（WebAuthn）完成额外验证。Keycloak 可以用自身数据库验证密码，也可通过用户联合向 LDAP/FreeIPA 执行 LDAP 绑定（第 9.2 节），还可通过 SPNEGO 接受 Kerberos 票据，或将整个认证过程委托给另一个身份提供方（身份代理）。

认证成功后，Keycloak 建立或复用中央 SSO 会话。会话保存在服务端，浏览器通过作用域限定为 `auth.example.org` 的 Cookie 引用它。Web 应用在整个过程中都不会收到用户密码。

### 5.3 返回授权码

Keycloak 将浏览器重定向回应用。

```text
https://portal.example.org/callback?state=<random_state>
    &session_state=<sso_session_id>
    &iss=https%3A%2F%2Fauth.example.org%2Frealms%2Fhpc
    &code=<authorization_code>
```

授权码只能使用一次，且有效期很短，对应 Keycloak 的“Client login timeout”设置，默认为 1 分钟。如果同一授权码被重复提交，授权服务器应拒绝请求，并撤销此前用它换取的令牌。对于信任多个签发者的客户端，`iss` 参数（RFC 9207）有助于发现授权服务器混淆攻击（mix-up attack）。回调携带的是授权码，其中不含用户密码，也不含三类令牌中的任何一种。

如果认证失败或用户取消操作，回调会携带 `error`（例如 `access_denied` 或 `login_required`）和 `state`，此时没有 `code`。

### 5.4 用授权码换取令牌

应用后端先核对 `state` 和 `iss` 是否与第 5.1 节保存的值一致，然后通过直连的 TLS 后端通道将授权码提交至 Keycloak 的令牌端点。作为机密客户端，`portal` 还需证明自身身份。本例以客户端 ID 和密钥进行 HTTP Basic 认证。

```http
POST /realms/hpc/protocol/openid-connect/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=authorization_code
&code=<authorization_code>
&redirect_uri=https%3A%2F%2Fportal.example.org%2Fcallback
&code_verifier=<original_verifier>
```

实际传输的请求体只有一行，这里为方便阅读进行了分行。客户端还可采用 `client_secret_post`（在请求体中发送 `client_id` 和 `client_secret`）、`private_key_jwt`（发送签名的 `client_assertion`）或双向 TLS 进行认证。公共客户端没有密钥，只在请求体中用 `client_id` 标识自身，主要依靠 PKCE 保护授权码兑换过程。

Keycloak 会核实客户端身份，确认授权码未使用、未过期且确实签发给该客户端。它还会核对 `redirect_uri` 与原授权请求是否一致，以及 `BASE64URL(SHA-256(code_verifier))` 是否等于先前保存的 `code_challenge`。有了 PKCE，即使攻击者截获或注入授权码，没有对应的校验值也无法将其换成令牌。

以下是响应示例。

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "access_token": "<access_token>",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "refresh_token": "<refresh_token>",
  "token_type": "Bearer",
  "id_token": "<id_token>",
  "not-before-policy": 0,
  "session_state": "<sso_session_id>",
  "scope": "openid profile email"
}
```

`expires_in`（300 秒）对应 Keycloak 默认的访问令牌有效期。`refresh_expires_in`（1800 秒）取自默认的 SSO 会话空闲超时。`scope` 列出实际获准的范围。

### 5.5 验证 ID 令牌并建立应用本地会话

应用在信任 ID 令牌之前，应按 OIDC Core 第 3.1.3.7 节进行验证。

1. 如果 ID 令牌已加密，先用客户端相应的解密密钥解密。
2. 核对 `iss` 与发现文档中的签发者标识（`https://auth.example.org/realms/hpc`）是否完全一致。
3. 确认 `aud` 包含应用的 `client_id`。如果有多个受众，检查 `azp` 是否存在且等于该 `client_id`。
4. 根据 `kid` 从 JWKS 中选取密钥，并使用明确列入允许清单的算法（如 RS256）验证签名。由于本例通过 TLS 直接从令牌端点取得 ID 令牌，OIDC 也允许依赖 TLS 对服务端身份的验证。即便如此，仍建议验证令牌签名。
5. 检查 `exp` 是否在未来、`iat` 是否足够近，并允许少量时钟偏差。
6. 核对 `nonce` 与为本次登录保存的值是否一致。
7. 如果请求中指定了 `max_age` 或 `acr_values`，检查 `auth_time` 和 `acr`。

应用随后用 `(iss, sub)` 标识用户（第 8.4 节），生成**新的**会话标识符以防范会话固定攻击，并将令牌保存在服务端。浏览器只收到一个存有随机会话标识符的 Cookie。

```http
Set-Cookie: __Host-portal_session=<random_id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

此后，浏览器凭应用会话 Cookie 访问应用，接触不到令牌。应用后端调用受保护 API 时才附上访问令牌。会话 Cookie 应设置 `Secure`、`HttpOnly` 以及适当的 `SameSite` 值。如果 Cookie 必须在浏览器从另一站点的 IdP 顶层重定向回应用时随请求发送，例如保存登录前状态的 Cookie，就需要使用 `SameSite=Lax`。设置为 `Strict` 会阻止这种跨站回调携带 Cookie。`__Host-` 前缀可防止子域覆盖该 Cookie。

### 5.6 调用 API 和 UserInfo 端点

后端向资源服务器发送 `Authorization: Bearer <access_token>`。资源服务器自行验证令牌（第 6.2 节），并根据授权范围、角色和自身规则判断是否允许该请求。在 Keycloak 中，访问令牌的 `aud` 只包含预期接收它的客户端。要把某个 API 加入受众，可配置 *Audience* 协议映射器，或使用专用客户端范围。在默认配置下，`aud` 往往只包含 `account`。

应用也可携带访问令牌调用 `GET /realms/hpc/protocol/openid-connect/userinfo`，获取用户当前的声明。返回的 `sub` 必须与 ID 令牌中的 `sub` 相同。

### 5.7 刷新令牌

访问令牌过期时，后端向令牌端点提交刷新令牌。

```http
POST /realms/hpc/protocol/openid-connect/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=refresh_token
&refresh_token=<refresh_token>
```

在 Keycloak 中，普通刷新令牌仅在用户的 SSO 会话有效期间可用。其有效期受 SSO Session Idle 和 SSO Session Max 限制，也可能受更严格的客户端会话时限约束。每次刷新都会重置空闲计时器。支持重复使用检测的刷新令牌轮换（“Revoke Refresh Token”）默认关闭。使用 `offline_access` 获得的刷新令牌称为*离线令牌*，SSO 会话结束后仍可使用，其空闲时限由 Offline Session Idle 控制，默认为 30 天。也可通过撤销端点显式撤销令牌（RFC 7009）。

### 5.8 登出

| 机制 | 具体行为 |
| --- | --- |
| 应用本地登出 | 应用销毁自己的会话。Keycloak 的 SSO 会话和其他应用的会话仍然有效 |
| 由依赖方发起的登出（RP-Initiated Logout） | 应用将浏览器重定向至 `/protocol/openid-connect/logout?id_token_hint=<id_token>&post_logout_redirect_uri=<uri>`，由 Keycloak 结束 SSO 会话。如果既未提供 `id_token_hint` 也未提供 `client_id`，Keycloak 会要求用户确认 |
| 后端通道登出（Back-Channel Logout） | Keycloak 将带签名的 `logout_token`（含 `sid`、`sub` 或两者）直接发往各客户端注册的后端登出 URL，通知各服务端应用结束自己的会话。推荐服务端应用采用此方式 |
| 前端通道登出（Front-Channel Logout） | Keycloak 在隐藏的 iframe 中加载各客户端的登出 URL。浏览器阻止第三方 Cookie 时，这种方式不可靠 |

已签发的自包含访问令牌在 `exp` 指定的时间之前仍然有效，除非资源服务器使用令牌内省或其他撤销机制。

### 5.9 其他客户端类型

- **单页应用**属于公共客户端。目前推荐采用专供前端使用的后端（Backend-for-Frontend，BFF）。由一个小型服务端组件作为机密客户端执行认证流程，浏览器中的 JavaScript 无须接触令牌。
- **原生应用和命令行应用**可采用授权码流程搭配 PKCE，并使用回环地址或已验证应用归属的 HTTPS 重定向 URI（RFC 8252）。也可采用**设备授权模式**。例如在 HPC 登录节点上，命令行工具向 `/protocol/openid-connect/auth/device` 发送 POST 请求，向用户显示 `verification_uri` 和 `user_code`，然后以 `grant_type=urn:ietf:params:oauth:grant-type:device_code` 轮询令牌端点，直至用户在浏览器中批准授权。
- **无用户参与的服务**采用客户端凭据模式，令牌代表客户端的服务账号。

## 6. JWT 与令牌验证

JWT（JSON Web Token，RFC 7519）是一种紧凑的声明格式。JWT 可以采用 **JWS** 形式（用数字签名或消息认证码保护，分为三段），也可以采用 **JWE** 形式（加密，分为五段）。签名 JWT 的结构如下。

```text
BASE64URL(Header) . BASE64URL(Payload) . BASE64URL(Signature)

Signature = Sign( private_key, ASCII( BASE64URL(Header) + "." + BASE64URL(Payload) ) )
```

```json
{ "alg": "RS256", "typ": "JWT", "kid": "<key id>" }
```

- **头部**（Header）包含签名算法（`alg`）、密钥标识符（`kid`）和令牌类型（`typ`）。符合 RFC 9068 的访问令牌使用 `at+jwt`。
- **载荷**（Payload）包含身份、受众、到期时间和权限等声明。
- **签名**（Signature）使持有公钥的一方能够验证头部和载荷是否由相应私钥的持有者签发，以及内容是否被篡改。

普通签名 JWT 的头部和载荷仅经过 Base64url 编码，没有加密，任何拿到令牌的人都能读取。因此，切勿在其中放入密码、密钥或不必要的个人信息，也应避免将令牌写入日志。

### 6.1 常见声明

下面是签发给 `portal` 的 ID 令牌载荷示例。时间字段均为自 1970 年 1 月 1 日 00:00:00 UTC 起经过的秒数。示例中的 `iat` 对应 2026 年 11 月 25 日 14:00:00 UTC。

```json
{
  "exp": 1795615500,
  "iat": 1795615200,
  "auth_time": 1795615190,
  "jti": "<unique token id>",
  "iss": "https://auth.example.org/realms/hpc",
  "aud": "portal",
  "sub": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "typ": "ID",
  "azp": "portal",
  "nonce": "<random_nonce>",
  "sid": "<sso_session_id>",
  "acr": "1",
  "email_verified": true,
  "name": "Alice Example",
  "preferred_username": "alice",
  "email": "alice@example.org"
}
```

下面是同一次登录签发的访问令牌载荷，展示了 Keycloak 表示角色和组的方式。

```json
{
  "exp": 1795615500,
  "iat": 1795615200,
  "jti": "<unique token id>",
  "iss": "https://auth.example.org/realms/hpc",
  "aud": ["hpc-api", "account"],
  "sub": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "typ": "Bearer",
  "azp": "portal",
  "sid": "<sso_session_id>",
  "scope": "openid profile email",
  "realm_access": { "roles": ["student", "default-roles-hpc"] },
  "resource_access": { "hpc-api": { "roles": ["submit-jobs"] } },
  "groups": ["researchers"],
  "preferred_username": "alice"
}
```

| 声明 | 含义 |
| --- | --- |
| `iss` | 签发者，必须与预期的签发者 URL 完全一致 |
| `sub` | 主体标识符，在同一签发者范围内唯一，且不会重新分配给其他主体 |
| `aud` | 预期接收方。对 ID 令牌是客户端的 `client_id`，对访问令牌是目标 API。可以是字符串或数组 |
| `exp` / `iat` / `nbf` | 到期时间 / 签发时间 / 最早生效时间 |
| `jti` | 令牌的唯一标识符，可用于检测重放或建立撤销列表 |
| `auth_time` | 用户实际完成认证的时间。复用 SSO 会话时，它可能早于 `iat` |
| `nonce` | 认证请求中的一次性值，由签发者在 ID 令牌中原样返回 |
| `azp` | 获授权方，即接收该令牌的客户端 |
| `sid` | SSO 会话标识符，用于后端通道登出 |
| `acr` / `amr` | 认证上下文类别（可表示认证强度） / 实际使用的认证方法（如密码、OTP） |
| `at_hash` | 访问令牌的哈希值，用于将它与 ID 令牌绑定，仅在部分流程中为必填项 |
| `scope` | 已授予的范围，用于访问令牌 |
| `typ`（载荷声明） | Keycloak 特有的令牌类别，包括 `ID`、`Bearer`、`Refresh`、`Offline`。资源服务器应拒绝 `Bearer` 以外的类型 |
| `preferred_username` | 用户名，可选。它可能改变，也不保证唯一，切勿用作主键 |
| `email`、`email_verified` | 电子邮件地址，以及提供方是否已验证该地址 |
| `realm_access.roles` / `resource_access.<client>.roles` | Keycloak 的 Realm 角色 / 客户端角色 |
| `groups` | 组名。仅在配置了 *Group Membership* 映射器时返回。开启“Full group path”后返回完整路径，例如 `/researchers` |

### 6.2 非对称密钥与数字签名

```mermaid
flowchart TD
    K["Keycloak Realm"] --> P["用私钥签发令牌"]
    P --> T["已签名的 JWT，头部含 kid"]
    K --> J["通过 jwks_uri 发布公钥集 JWKS"]
    T --> V["应用或 API 验证签名和声明"]
    J -->|缓存公钥集，遇到未知 kid 时重新获取| V
    V --> D{"验证通过？"}
    D -->|是| A["接受令牌，再判断是否授权"]
    D -->|否| R["拒绝令牌"]
```

Keycloak 使用 Realm 当前启用的非对称密钥对 ID 令牌和访问令牌签名。默认算法为 RS256，也可配置 ES256 或 PS256 等算法。应用通过发现文档中的 `jwks_uri` 找到 JWKS（JSON Web Key Set，JSON Web 密钥集），再按 `kid` 选取对应的密钥。公钥可以验证签名，生成签名则需要私钥。密钥轮换期间，Keycloak 会同时发布新旧公钥。因此，验证方遇到未知 `kid` 时应重新获取 JWKS，并限制重新获取的频率。

资源服务器应按以下顺序验证每个令牌，另可参阅 RFC 8725《JWT 最佳现行实践》。

1. 只接受明确列入允许清单的算法。绝不能接受 `alg: none`，也不能允许将预期用于非对称算法的密钥用于 HMAC 算法（如 HS256），以防范算法混淆攻击。
2. 根据 `kid` 从可信的 JWKS 中选取密钥并验证签名。
3. 检查 `iss`、`aud`（应包含 API 自身的标识符）、`exp`、`nbf` 和令牌类型。核对时间时可允许少量时钟偏差。
4. 以上验证均通过后，再根据授权范围、角色、组和资源自身的规则判断是否允许访问。

**仅仅解码 JWT，无法确认身份。** 例如，令牌中的角色若从 `student` 被改成 `admin`，原签名就与修改后的内容不符。接收方只有实际执行验签，才能发现这种篡改并拒绝令牌。

使用可在本地验证的签名访问令牌时，资源服务器可以用缓存的公钥验证请求，无须每次都联系 Keycloak。代价是撤销无法立即生效。即使用户已经登出或账号已被禁用，访问令牌通常仍有效至 `exp`。针对密钥轮换、即时撤销或不透明令牌，可按需重新获取 JWKS、执行令牌内省（已撤销的令牌返回 `active: false`），或缩短令牌有效期。

## 7. 单点登录（SSO）

单点登录（Single Sign-On，SSO）使用户只需认证一次，就能在多个符合条件的应用中复用该认证状态。SSO 可以由不同的协议实现，例如 Web 场景中的 OIDC、SAML 2.0、CAS，以及 Kerberos（浏览器可通过 SPNEGO、SSH 可通过 GSSAPI 使用它）。

### 7.1 多个应用如何复用一次认证

假设门户、JupyterHub 和 Grafana 都接入同一个 Keycloak Realm。

```mermaid
sequenceDiagram
    participant B as 浏览器
    participant P as 门户
    participant K as Keycloak
    participant J as JupyterHub
    B->>P: 首次访问门户
    P-->>B: 重定向至 Keycloak
    B->>K: 首次认证（密码 + MFA）
    K-->>B: 为 auth.example.org 设置 SSO Cookie，携带授权码重定向
    B->>P: 将授权码带回门户的回调端点
    P->>K: 用授权码换取令牌
    K-->>P: 签发门户专用的令牌
    P-->>B: 设置门户会话 Cookie
    B->>J: 首次访问 JupyterHub
    J-->>B: 重定向至 Keycloak
    B->>K: 发起授权请求，浏览器自动附上 Keycloak 的 SSO Cookie
    K-->>B: 复用有效的 SSO 会话，无须用户操作，携带新授权码重定向
    B->>J: 将授权码带回 JupyterHub 的回调端点
    J->>K: 用授权码换取令牌
    K-->>J: 签发 JupyterHub 专用的令牌
    J-->>B: 设置 JupyterHub 会话 Cookie
```

每个应用都有自己的客户端配置、令牌和本地会话。由于它们信任同一个 Keycloak Realm，应用之间无须共享密码或 ID 令牌。只要 SSO 会话仍然有效，且已达到当前应用要求的认证强度，用户通常就不必再次输入密码。

- SSO Cookie 归属于 Keycloak 所在的主机，其他应用无法读取。浏览器之所以会把 Cookie 发给 Keycloak，是因为这次重定向属于访问 Keycloak 的顶层导航。
- 应用可以要求重新登录（`prompt=login`）、要求足够近期的认证（`max_age`），或通过 `acr_values` 要求升级到 MFA 等更强认证方式。如果已有会话无法满足要求，Keycloak 仍会提示用户再次认证。
- 隐藏 iframe 中的“静默”会话检查（例如 `prompt=none` 或 Keycloak 的会话状态 iframe）依赖第三方 Cookie。浏览器阻止第三方 Cookie 时，这些检查就会失效。顶层重定向和刷新令牌在这种情况下更可靠。
- SSO 也支持跨协议复用。同一 Realm 中的 SAML 客户端和 OIDC 客户端可以共用一个 SSO 会话。

### 7.2 会话与令牌的有效期

| 对象 | Keycloak 设置 | 上游默认值 | 本文示例值 | 用途 |
| --- | --- | --- | --- | --- |
| 授权码 | Client login timeout | 1 分钟 | 60 秒 | 仅可用一次，用于换取令牌 |
| 访问令牌 | Access Token Lifespan | 5 分钟 | 5 分钟 | 访问 API |
| 刷新令牌 | 受 SSO Session Idle / Max 或 Client Session Idle / Max 限制 | 随会话而定 | — | 获取新令牌 |
| SSO 会话空闲时限 | SSO Session Idle | 30 分钟 | 30 分钟 | 限制中央会话可连续空闲的时间 |
| SSO 会话最长时限 | SSO Session Max | 10 小时 | 8 小时 | 限制中央会话的总时长 |
| 离线令牌 | Offline Session Idle，可选 Offline Session Max | 可空闲 30 天 | — | SSO 会话结束后仍可长期刷新令牌 |
| 登录页面 | Login timeout | 30 分钟 | — | 限制填写并提交登录表单的用时 |
| 应用会话 | 由应用自行设置 | — | 4 小时 | 应用自身的登录会话 |

访问令牌到期时，用户不一定马上退出登录，应用可能会使用刷新令牌获取新令牌。反过来，如果应用本地会话比 SSO 会话更长，中央会话结束后，用户在该应用中仍可能保持登录，除非应用尝试刷新令牌，或收到后端通道的登出通知。

从一个应用登出，不一定会同时退出其他应用。全局登出需要使用第 5.8 节介绍的 OIDC 登出机制。此前签发的令牌可能一直有效至到期。若要求停用账号、变更权限、撤销会话能立即生效，还需专门设计，详见第 14.6 节。

## 8. Keycloak 统一 Web 认证服务器

Keycloak 是采用 Apache License 2.0 许可证的开源 IAM 软件，支持 OIDC、OAuth 2.0 和 SAML 2.0。它是云原生计算基金会（CNCF）的孵化项目，Red Hat build of Keycloak 是提供商业支持的发行版。自 17 版起，Keycloak 运行于 Quarkus 之上。它实现了上述协议，也提供相应的身份管理功能。

### 8.1 内部组件的职责

```mermaid
flowchart TD
    A["Web 应用 / API"] --> P["OIDC / OAuth 2.0 / SAML 端点"]
    AD["管理员"] --> AC["管理控制台与管理 REST API"]
    subgraph K[Keycloak]
        P --> F["认证流程：密码、OTP、通行密钥、Kerberos 和身份代理"]
        P --> T["令牌签发、刷新、内省与撤销"]
        P --> S["SSO 会话与登出"]
        P --> R["组、角色、客户端范围和协议映射器"]
        AC --> R
        F --> U["用户存储 / 用户联合 / 身份代理"]
        R --> U
        S --> C[("Infinispan 缓存")]
        T --> EV["事件与管理审计日志"]
    end
    U --> D[("Keycloak 数据库，如 PostgreSQL")]
    S --> D
    U --> E["外部 LDAP / FreeIPA"]
    U --> I["外部 OIDC / SAML 身份提供方"]
```

自 Keycloak 26 起，用户会话默认写入数据库持久保存（persistent user sessions），重启后仍可继续使用。Infinispan 继续承担缓存职责。

### 8.2 核心概念

| 概念 | 含义 |
| --- | --- |
| 领域（Realm） | 相互隔离的身份与安全管理域，各有自己的用户、客户端、密钥和认证流程。`master` Realm 应仅用于管理 Keycloak |
| 客户端（Client） | 注册在 Realm 中的应用或服务。开启“Client authentication”表示机密客户端，关闭则表示公共客户端 |
| 用户（User） | 单个用户的身份，包含凭据、属性和必须完成的操作 |
| 组（Group） | 用户的集合，可按层级组织。成员继承组的角色和属性 |
| 角色（Role） | 表示权限的标签。Realm 角色作用于整个 Realm，客户端角色作用于单个应用。复合角色可组合其他角色。每位用户都会获得 `default-roles-<realm>` |
| 客户端范围（Client Scope） | 一组可复用的协议映射器和角色作用范围。默认范围始终生效，可选范围仅在被请求时生效 |
| 认证流程（Authentication Flow） | 定义用户完成认证的步骤，例如浏览器登录、直接授权以及首次通过身份代理登录等流程 |
| 必做操作（Required Action） | 用户在下次登录时必须完成的步骤，如更新密码、配置 OTP、验证电子邮件或注册通行密钥 |
| 协议映射器（Protocol Mapper） | 将用户属性、组、角色和受众映射为令牌声明 |
| 用户资料（User Profile） | 定义有哪些用户属性，以及谁可以查看或修改它们。例如可限制只有管理员才能修改 `uidNumber` |
| 用户联合（User Federation） | 接入外部用户目录或提供方，包括 LDAP（如 FreeIPA 和 Active Directory）、Kerberos 和自定义提供方 |
| 身份代理（Identity Brokering） | 将认证委托给外部 OIDC 或 SAML 身份提供方，通过映射器导入属性 |
| 会话（Session） | 包括用户（SSO）会话、客户端会话和离线会话 |
| 事件（Events） | 用于审计的登录事件和管理事件 |

一个 Keycloak 实例可以管理多个 Realm，每个 Realm 又可以接入多个应用。

### 8.3 主要 OIDC 端点

下表路径均相对于签发者 URL `https://auth.example.org/realms/hpc`。

| 路径 | 功能 |
| --- | --- |
| `/.well-known/openid-configuration` | OIDC 发现端点，发布签发者标识、各端点 URL、`jwks_uri` 和支持的功能 |
| `/protocol/openid-connect/auth` | 授权端点，接收认证和授权请求，启动相应流程 |
| `/protocol/openid-connect/token` | 令牌端点，处理授权码兑换、令牌刷新、客户端凭据和设备码换取令牌等请求 |
| `/protocol/openid-connect/userinfo` | 凭有效的访问令牌返回用户声明 |
| `/protocol/openid-connect/certs` | 发布用于验签的 JWKS 公钥集 |
| `/protocol/openid-connect/logout` | 由依赖方发起的登出 |
| `/protocol/openid-connect/token/introspect` | 令牌内省（RFC 7662），调用方必须是已通过认证的客户端 |
| `/protocol/openid-connect/revoke` | 撤销令牌（RFC 7009） |
| `/protocol/openid-connect/auth/device` | 设备授权端点（RFC 8628） |
| `/protocol/openid-connect/ext/par/request` | 推送授权请求（PAR，RFC 9126） |

### 8.4 应用还需要用户数据库吗？

接入 OIDC 后，应用不再需要管理用户密码，但仍可根据业务需要保存用户信息，例如用户所属项目、配额、偏好和应用内权限。

```json
{
  "local_user_id": 42,
  "oidc_issuer": "https://auth.example.org/realms/hpc",
  "oidc_subject": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "project": "research-01"
}
```

标识外部身份时，应使用 `(iss, sub)` 组合。OIDC 仅保证这对标识稳定且唯一，用户名和电子邮件地址都可能改变。采用成对主体标识符（pairwise subject identifier）时，同一用户在不同客户端上的 `sub` 也可能不同，因此跨应用关联身份需要明确的映射策略。

在 Keycloak 中，`sub` 是 Keycloak 的内部用户 ID，与 FreeIPA 的用户名和数值 UID 各有含义。对于通过 LDAP 联合接入的用户，Keycloak 会在首次导入或关联该用户时分配这个 ID。删除并重建联合提供方，或重新导入用户，都可能导致 `sub` 变化。设计映射时要考虑这种情况，例如可将一个稳定、只读的目录属性（如 FreeIPA 的 `uid` 或 `ipaUniqueID`）一并映射为令牌声明。

## 9. FreeIPA、LDAP 与 Kerberos

FreeIPA 是面向 Linux/Unix 的集中式身份管理系统。它集成了 389 Directory Server（LDAP）、MIT Kerberos 密钥分发中心（KDC）、Dogtag 证书颁发机构（CA），并可选配 BIND DNS。管理入口包括 Web 界面、`ipa` 命令行工具和 JSON-RPC API，客户端使用 SSSD。Red Hat Identity Management（IdM）是基于 FreeIPA、提供厂商支持的下游产品。

| 功能 | 主要组件或机制 |
| --- | --- |
| 用户、组、主机和服务的目录条目及属性 | LDAP 目录（389 Directory Server） |
| 用户和服务认证 | Kerberos KDC。主体示例为 `alice@EXAMPLE.ORG` 和 `host/node01.example.org@EXAMPLE.ORG` |
| POSIX 身份管理 | 从 ID 范围内分配 UID/GID，默认随机选取一段可容纳 200,000 个 ID 的范围。管理用户私有组（GID = UID）、主目录和登录 shell。默认 shell 为 `/bin/sh`，可更改 |
| 主机访问策略 | 基于主机的访问控制（HBAC）规则，规定哪些用户或组能在哪些主机上使用哪些服务 |
| 管理权限 | 集中管理的 sudo 规则 |
| SSH 密钥管理 | 用户公钥（`ipaSshPubKey`）和主机公钥 |
| 证书 | 由内置 CA 颁发主机、服务和用户证书，可用于 TLS、智能卡登录等场景 |
| 双因素认证 | 支持 TOTP/HOTP 令牌、RADIUS 代理、通行密钥（较新版本），以及委托外部 IdP 认证（第 9.3 节） |
| 名称服务 | 可选的集成 DNS，客户端利用 SRV 记录定位服务器 |
| 信任关系 | 与 Active Directory 建立跨林信任 |

### 9.1 LDAP 与 Kerberos 的区别

- **LDAP** 主要负责检索和管理目录信息，例如 Alice 的 UID、GID 和所属组。她的目录条目可用 `uid=alice,cn=users,cn=accounts,dc=example,dc=org` 标识。LDAP 绑定也能验证密码，Keycloak 的 LDAP 用户联合就采用这种方式。简单绑定会把密码发给服务器，因此必须用 TLS 保护连接，例如在 636 端口使用 LDAPS，或在 389 端口使用 StartTLS。
- **Kerberos** 主要负责认证。在认证服务交换（AS 交换）中，用户通过预认证向密钥分发中心（KDC）证明自己掌握由密码派生的密钥，随后获得票据授予票据（Ticket Granting Ticket，TGT）。在票据授予服务交换（TGS 交换）中，用户凭 TGT 换取某个特定服务的服务票据。服务用其密钥表（keytab）中的长期密钥解密并验证票据，无须联系 KDC，也接触不到用户密码。密码本身不会在网络上传输。
- Kerberos 票据有时限。FreeIPA 默认的票据最长有效期为 1 天，最长可续订期限为 7 天。Kerberos 要求各方时钟同步，默认允许 5 分钟偏差。KDC 还执行密码策略，并可在多次认证失败后锁定账号。

```mermaid
sequenceDiagram
    participant C as 客户端（alice）
    participant KA as KDC 认证服务
    participant KT as KDC 票据授予服务
    participant S as 目标服务（host/node02）
    C->>KA: 发送 AS-REQ，申请 krbtgt 票据，附上基于密码派生密钥生成的预认证数据
    KA-->>C: AS-REP 返回 TGT 和会话密钥，客户端用 alice 的密钥取得会话密钥
    C->>KT: 发送 TGS-REQ，提交 TGT 和认证器，申请 host/node02 的票据
    KT-->>C: TGS-REP 返回使用 node02 的密钥加密的服务票据
    C->>S: 发送 AP-REQ，提交服务票据和认证器
    S->>S: 用 keytab 解密并验证，需要双向认证时再向客户端回送响应
```

LDAP 和 Kerberos 在 FreeIPA 中协同工作。两者各有自己的协议，KDC 的主体记录则保存在同一个 LDAP 目录中。

### 9.2 Keycloak 与 FreeIPA 的关系

Keycloak 可通过 **LDAP 用户联合**接入 FreeIPA 用户目录，使用集中管理的用户身份和组，并将密码验证交给 LDAP 服务器，即以用户身份执行 LDAP 绑定。在这种模式下，FreeIPA 始终是权威身份源，密码不会被复制到 Keycloak 数据库中。下表给出典型配置。

| 设置项 | FreeIPA 的典型取值 |
| --- | --- |
| 目录厂商（Vendor） | Red Hat Directory Server |
| 连接地址（Connection URL） | `ldaps://ipa.example.org` |
| 绑定 DN（Bind DN） | 专用只读系统账号，例如 `uid=keycloak,cn=sysaccounts,cn=etc,dc=example,dc=org` |
| 用户搜索基准 DN（Users DN） | `cn=users,cn=accounts,dc=example,dc=org` |
| 用户名 / RDN 属性 | `uid` |
| UUID 属性 | `ipaUniqueID` |
| 用户对象类 | `inetOrgPerson, organizationalPerson` |
| 编辑模式 | `READ_ONLY` |
| 映射器 | 为 `cn=groups,cn=accounts,dc=example,dc=org` 设置组 LDAP 映射器。仅在应用需要时添加只读属性映射器，例如用于 `uidNumber` 的映射器 |

还有以下几种集成方式。

- **Kerberos / SPNEGO**。为 `HTTP/auth.example.org` 配置服务 keytab 后，Keycloak 可以接收已加入域的桌面系统通过浏览器提交的 Kerberos 票据。已经持有 TGT 的用户即可免密登录 Web 应用。
- **SSSD 联合提供方**。Keycloak 自带的这一提供方通过 D-Bus/InfoPipe 和 PAM 使用 Keycloak 主机自身的 SSSD。它要求 Keycloak 主机已加入身份域，实际使用不如 LDAP 用户联合普遍。
- **身份代理**。Keycloak 可通过 OIDC 或 SAML 将认证委托给外部 IdP，例如大学的统一登录平台。身份代理信任外部 IdP 返回的认证结果，LDAP 用户联合则直接接入用户目录。*first broker login*（首次代理登录）流程负责把外部身份与已有用户关联。若要按电子邮件地址自动关联账号，前提是外部 IdP 会验证这些地址。

### 9.3 FreeIPA 接入外部身份提供方

从 4.9.10 版起，FreeIPA 可以通过 OAuth 2.0 设备授权模式，把用户认证委托给 Keycloak、Microsoft Entra ID、Google、GitHub 或 Okta 等身份提供方。该功能在 RHEL 8.7 中以技术预览形式提供，后续版本正式支持。系统向用户显示一个 URL 和一个验证码。用户在浏览器中确认后，KDC 即可签发常规 Kerberos TGT。这是少数能将 Web（OIDC）登录转化为 Linux/Kerberos 凭据的机制之一。

```bash
ipa idp-add keycloak --provider keycloak --organization hpc \
    --base-url auth.example.org --client-id ipa-device-client
ipa user-mod alice --user-auth-type=idp --idp=keycloak --idp-user-id=alice
```

不同版本的命令选项略有差异，具体请查看 `ipa help idp-add` 和 `ipa help user-mod`。

## 10. SSSD 如何让 Linux 接入集中式身份服务

SSSD（System Security Services Daemon，系统安全服务守护进程）运行在 Linux 客户端上。它为 Linux 提供统一接口，用于访问 FreeIPA、Active Directory 及其他基于 LDAP/Kerberos 的身份服务，并将获取的信息缓存在本地。

**Keycloak 主要让 Web 应用能够使用集中管理的身份，SSSD 则让 Linux 系统能够使用这些身份。**

### 10.1 为什么需要 SSSD？

传统 Linux 系统主要通过下列文件管理本地用户。

| 文件 | 用途 |
| --- | --- |
| `/etc/passwd` | 保存用户名、UID、GID、GECOS（用户说明字段）、主目录和登录 shell |
| `/etc/shadow` | 保存本地密码哈希和密码过期信息 |
| `/etc/group` 和 `/etc/gshadow` | 保存组及其成员关系 |
| `/etc/sudoers` | 定义 sudo 权限规则 |

当集群拥有大量服务器和用户时，如果在每台服务器上分别维护账号，就很难保证各处的身份、UID/GID 和权限一致。

采用 FreeIPA 和 SSSD 后，只需集中维护用户身份。配置好 SSSD 的 Linux 系统可以直接查询和使用远程身份，无须逐个修改本机的 `/etc/passwd`。主机可通过 `ipa-client-install` 加入域。该命令会创建主机条目和主机主体，写入主机密钥表 `/etc/krb5.keytab`，并配置 `krb5.conf`、`sssd.conf`、NSS/PAM、SSH 和时间同步。在 RHEL 系发行版上，NSS/PAM 通过 `authselect` 配置。

### 10.2 SSSD 的架构

| 组成部分 | 作用 |
| --- | --- |
| 客户端库 | 应用通过 `libnss_sss.so.2`（NSS）和 `pam_sss.so`（PAM）接入 SSSD。这些库经由 `/var/lib/sss/pipes` 下的 UNIX 套接字与 SSSD 通信 |
| 响应进程（responder） | 包括 `nss`、`pam`、`sudo`、`ssh`、`autofs`、`pac` 和 `ifp`（D-Bus InfoPipe）。`sssd-kcm` 提供 Kerberos 凭据缓存 |
| 后端（`sssd_be`） | 每个域有一个后端，可配置 `id_provider`、`auth_provider`、`access_provider`、`chpass_provider`、`sudo_provider`、`autofs_provider`、`selinux_provider` 和 `hostid_provider` |
| 提供方类型 | 包括 `ipa`、`ad`、`ldap`、`krb5`、`proxy` 和 `simple`（仅用于访问控制）。自 SSSD 2.11 起还支持 `idp`，可通过 REST 和 OAuth 2.0 设备授权模式接入 Keycloak 或 Entra ID |
| 缓存 | 持久缓存（LDB）位于 `/var/lib/sss/db`，快速内存映射缓存位于 `/var/lib/sss/mc` |

以下是 `ipa-client-install` 生成配置的简化示例。文件必须归 root 所有，权限模式须为 `0600`。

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

### 10.3 SSSD 的主要功能

| 功能 | 说明 |
| --- | --- |
| 身份解析 | 查询用户名、UID/GID、所属组、登录 shell 和主目录 |
| 身份认证 | 通过配置的后端完成认证。使用 `ipa` 或 `krb5` 时，会执行 Kerberos AS 交换 |
| Kerberos 票据管理 | 将用户的 TGT 存入凭据缓存，并可续订票据。当前 Fedora/RHEL 默认使用 KCM 缓存 |
| 访问控制 | 根据集中管理的策略判断用户能否访问某台主机上的某项服务，例如 FreeIPA HBAC、AD 组策略对象（GPO）或简单的允许清单 |
| SSH 密钥查询 | 通过 `sss_ssh_authorizedkeys` 提供集中管理的用户公钥，通过 `sss_ssh_knownhostsproxy` 或较新版本中的 `sss_ssh_knownhosts` 提供主机密钥信息 |
| sudo 集成 | 查询集中管理的 sudo 规则。需在 `nsswitch.conf` 的 `sudoers:` 项中配置 `sss`，例如 `sudoers: sss` |
| 自动挂载、SELinux 和证书 | 提供 autofs 映射、SELinux 用户映射，以及智能卡登录和证书登录 |
| 身份缓存 | 在本地缓存身份属性和策略。`entry_cache_timeout` 默认为 5400 秒 |
| 离线认证 | 设置 `cache_credentials = True` 后，服务器不可达时仍可为已有缓存凭据的用户认证。可通过 `offline_credentials_expiration` 限制允许离线认证的天数 |

SSSD 的职责是对接身份服务并缓存数据。权威身份数据库与 OIDC 令牌签发服务由其他组件承担。应保留一个不依赖 SSSD 的本地应急管理员账号。

## 11. NSS、PAM 与 SSSD 的关系

SSSD 通过 NSS、PAM 等接口为 Linux 提供身份服务，使系统能像处理本地用户一样处理集中目录中的用户。

```mermaid
flowchart TD
    A["Linux 命令：id、getent、ls"] --> N["NSS，通过 libnss_sss"]
    B["登录及权限服务：sshd、login、sudo"] --> P["PAM，通过 pam_sss"]
    B --> N
    N --> NS["SSSD 的 NSS 响应进程"]
    P --> PS["SSSD 的 PAM 响应进程"]
    subgraph S[SSSD]
        NS --> C[("本地缓存")]
        PS --> C
        NS --> E["域后端：身份、认证和访问控制提供方"]
        PS --> E
    end
    E -->|通过 LDAP 获取身份和策略| F[FreeIPA]
    E -->|通过 Kerberos 认证| F
```

### 11.1 NSS 如何查询用户身份？

NSS（Name Service Switch，名称服务切换机制）为应用提供解析用户名、数值 UID/GID 和其他身份信息的接口。系统从哪些数据源读取信息，由 `/etc/nsswitch.conf` 决定。

下面是一个简化示例。

```ini
passwd:     files sss
group:      files sss
shadow:     files
netgroup:   files sss
automount:  files sss
services:   files sss
sudoers:    files sss
```

`files` 表示查询本地文件，`sss` 表示通过 SSSD 查询身份信息。在 RHEL 系发行版上，这个文件由 `authselect` 生成，应避免手工编辑。具体查询顺序及其他数据源（如 `systemd`）因发行版而异。由于 SSSD 不对外提供密码哈希，`shadow` 不使用 `sss`。`sudoers` 这一行由 sudo 自行读取，无须经过 glibc。

例如，可以运行以下两条命令。

```bash
id alice
getent passwd alice
```

它们可能分别返回以下结果。

```text
uid=10001(alice) gid=10001(alice) groups=10001(alice),10020(researchers)
alice:*:10001:10001:Alice Example:/home/alice:/bin/bash
```

密码字段中的 `*` 表示本地没有可用的密码哈希。即使本机的 `/etc/passwd` 没有 Alice 的条目，Linux 也能识别她的身份。由于默认不枚举目录中的用户，不带用户名运行 `getent passwd` 时只列出本地用户，属于预期行为。NSS 查询成功只说明系统能找到 Alice 的身份信息。她是否已经通过认证、是否有权登录，还需分别判断。

### 11.2 PAM 如何判断用户能否登录？

PAM（Pluggable Authentication Modules，可插拔认证模块）是 Linux 的模块化认证框架。每项服务（如 `sshd`、`login`、`sudo`）在 `/etc/pam.d/` 下都有对应的配置文件，可配置以下四类模块。同一类型的模块按配置顺序执行，具体行为由 `required`、`requisite`、`sufficient`、`optional`、`include` 等控制标志或方括号控制语法决定。

| 模块类型 | 要回答的问题 |
| --- | --- |
| `auth` | 用户是否确实拥有所声称的身份？可在此验证凭据、获取 Kerberos 票据 |
| `account` | 该账号现在是否允许访问？检查账号过期、锁定和 HBAC 策略等 |
| `password` | 如何更改密码？ |
| `session` | 登录与退出时需要建立或清理哪些会话环境？例如主目录、资源限制和 logind 会话 |

以下节选简化了 RHEL 系发行版上 `authselect select sssd with-mkhomedir` 生成的配置。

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

SSSD 提供 `pam_sss.so` 模块。PAM 通过该模块将身份认证、账号访问检查和密码更改委托给 SSSD，SSSD 再与 FreeIPA 等后端通信。Debian 和 Ubuntu 使用 `pam-auth-update` 管理的 `/etc/pam.d/common-*` 配置文件。

PAM 通过其他模块处理登录会话。例如，`pam_mkhomedir.so` 可以在用户首次登录时创建主目录。在 SELinux 系统上，通常优先使用 `pam_oddjob_mkhomedir.so`。SSSD 本身不负责创建主目录。在集群中，主目录通常位于共享存储上，由资源开通过程负责创建（第 14.4 节）。sudo 则通过 PAM 验证调用者身份，并通过 SSSD 的 sudo 响应进程读取授权规则。

### 11.3 各组件分别回答什么问题？

| 组件 | 要回答的问题 |
| --- | --- |
| NSS | 这个用户的 UID、GID 和所属组分别是什么？ |
| PAM | 用户是否已通过认证？账号是否允许访问？应如何建立会话？ |
| SSSD | 如何查询、缓存和使用集中式身份与认证服务？ |
| FreeIPA | 应从哪个权威来源获取用户身份、凭据和访问策略？ |
| Kerberos KDC（FreeIPA 的组件） | 这个主体能否证明自身身份？它可以获得哪些票据？ |

## 12. Linux 上的 SSH 认证如何工作

假设 Alice 使用自己的 FreeIPA 密码，通过 SSH 登录一台已接入 FreeIPA 并配置好 SSSD 的 Linux 服务器。

```bash
ssh alice@node01.example.org
```

```mermaid
sequenceDiagram
    participant U as SSH 客户端
    participant L as Linux 上的 sshd / NSS / PAM
    participant S as SSSD
    participant F as FreeIPA（LDAP 和 KDC）
    U->>L: 建立 TCP 连接并交换密钥，客户端验证服务器的主机密钥
    U->>L: 请求以 alice 身份登录
    L->>S: 通过 NSS 查询 alice（getpwnam）
    S->>F: 缓存未命中或条目已过期时，执行 LDAP 搜索
    F-->>S: 返回 UID、GID、所属组、主目录和 shell
    S-->>L: 返回身份信息
    U->>L: 通过加密的 SSH 通道以键盘交互方式提交密码
    L->>S: 通过 pam_sss 执行 PAM 的 auth 认证
    S->>F: 发送 Kerberos AS-REQ，使用基于密码生成的预认证数据
    F-->>S: AS-REP 返回 TGT，需用正确密码派生的密钥才能解开响应中的客户端加密部分
    S->>F: 申请 host/node01 服务票据
    S->>S: 使用 /etc/krb5.keytab 验证服务票据，将 TGT 存入 alice 的 KCM 缓存并更新缓存凭据
    S-->>L: 认证成功
    L->>S: 通过 pam_sss 执行 PAM 的 account 检查
    S->>S: 检查从 LDAP 缓存的 HBAC 规则，以及账号是否锁定或过期
    S-->>L: 允许或拒绝访问
    L->>L: 建立 PAM 会话（主目录、资源限制、logind 会话），执行 initgroups，再切换至 UID/GID 10001
    L-->>U: 启动以 alice 身份运行的 shell，该会话已有 Kerberos TGT
```

上述流程以启用了基于 PAM 的密码认证为前提。`ipa-client-install` 配置的 SSH 选项大致如下。

```text
# /etc/ssh/sshd_config（简化示例）
UsePAM yes
KbdInteractiveAuthentication yes            # 较旧的 OpenSSH 使用 ChallengeResponseAuthentication
GSSAPIAuthentication yes
AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys
AuthorizedKeysCommandUser nobody
```

SSSD 使用主机 keytab 验证凭 TGT 换取的主机服务票据，借此确认响应来自真正的 KDC。由于密码登录已取得 TGT，Alice 随后可以通过 GSSAPI 使用 `ssh` 连接其他节点、访问启用 Kerberos 的 NFS，或使用 `ipa` 命令行工具，无须再次输入密码。这就是集群内的 Kerberos 单点登录。

其他登录方式所经过的环节有所不同。

- **SSH 公钥登录**。`sshd` 自行验证密钥，`sss_ssh_authorizedkeys` 负责提供集中存储的 Alice 公钥。此时会跳过 PAM 的 `auth` 模块栈。若已设置 `UsePAM yes`，仍会执行 `account`（包括 HBAC）和 `session` 模块栈。因为用户没有输入密码，**本次登录不会取得 Kerberos TGT**。Alice 如需使用 Kerberos 服务，必须运行 `kinit`。
- **Kerberos/GSSAPI 登录**。已持有 TGT 的客户端申请 `host/node01` 服务票据，`sshd` 使用自身的 keytab 验证该票据。配置 `GSSAPIDelegateCredentials yes` 后，TGT 会被转发到服务器。PAM 的 `account` 检查仍然生效。
- **密码 + OTP**。如果 Alice 是配有 OTP 令牌的 FreeIPA 用户，她需一并输入密码和一次性密码。`pam_sss` 将两者交给由 FAST 机制保护的 Kerberos 认证流程。
- **主机认证**。客户端应验证服务器的主机密钥。FreeIPA 可通过 SSSD（`sss_ssh_knownhostsproxy` / `sss_ssh_knownhosts`）发布主机公钥，也可发布 SSHFP DNS 记录，从而避免只能在首次连接时信任所见密钥（trust on first use）。

登录被拒绝时，可以用 `ipa hbactest --user alice --host node01.example.org --service sshd` 检查 HBAC 的判定结果，并用 `sssctl user-checks alice -s sshd` 检查本机 NSS/PAM 的处理过程。

### 12.1 SSSD 缓存的作用与影响

SSSD 将身份信息和部分策略缓存在本地，以减少重复的 LDAP 查询。缓存条目经过 `entry_cache_timeout` 指定的时间（默认 5400 秒）后过期，随后会在下次请求时或在后台从后端刷新。如果变更需要尽快生效，可用 `sss_cache -E` 将所有缓存条目标记为失效，或用 `sss_cache -u alice` 仅使 Alice 的条目失效。

如果启用了凭据缓存，且离线认证策略允许，先前通过认证的用户在 FreeIPA 暂时不可用时仍可能登录。这提高了可用性，但也意味着账号停用、组成员变更和访问权限撤销可能无法立即反映在所有离线客户端上。Kerberos TGT 的有效期独立于 SSSD 缓存，已经签发的 TGT 可继续使用直至到期。禁用账号也不会终止已有的 SSH 会话或正在运行的进程。

## 13. Keycloak 与 SSSD 的统一身份架构

```mermaid
flowchart TD
    subgraph F["FreeIPA：中央权威身份源"]
        D["LDAP：用户和组"]
        T["Kerberos KDC：身份认证"]
        P["UID/GID、HBAC、sudo 和 SSH 密钥"]
    end
    U["用户"]
    U --> W["Web 应用：门户 / JupyterHub / Grafana"]
    U --> L["Linux：SSH / 登录节点 / 登录 Pod"]
    W -->|OIDC| K[Keycloak]
    L -->|NSS / PAM| S[SSSD]
    K -->|LDAP 用户联合：查询和绑定| D
    S -->|通过 LDAP 获取身份和策略| D
    S -->|通过 Kerberos 认证| T
    S --> P
```

Web 和 Linux 两条路径共用一个身份源，但各自采用的协议、凭据和会话不同。

| 比较项 | Keycloak | SSSD |
| --- | --- | --- |
| 主要使用场景 | Web 应用与 API | Linux 操作系统和登录服务 |
| 部署方式 | 集中部署的 IAM 服务 | 在每台需要接入身份服务的 Linux 客户端上运行守护进程 |
| 面向应用的接口 | OIDC、OAuth 2.0、SAML | NSS、PAM、SSH 密钥查询、sudo、autofs、D-Bus InfoPipe |
| 与 FreeIPA 的连接方式 | LDAP 用户联合（查询和绑定），也可使用 Kerberos/SPNEGO | IPA 提供方通过 LDAP 获取身份和策略，通过 Kerberos 完成认证，并使用主机 keytab |
| 接受的凭据或登录方式 | 密码（可配合 OTP 或通行密钥）、通过 SPNEGO 提交的 Kerberos 票据、外部 IdP 登录 | 密码（可配合 OTP）、SSH 密钥（配合 sshd）、Kerberos 票据（配合 sshd 的 GSSAPI）、智能卡 |
| 主要结果 | 带签名的令牌和 Web 会话 | Linux 身份解析、认证、访问检查，以及 Kerberos TGT |
| 缓存与持久化 | 使用 Infinispan 缓存，自 Keycloak 26 起默认将用户会话持久保存到数据库 | 缓存用户属性、组和策略，也可缓存凭据 |

用户通过 Keycloak 完成 Web 认证后，不会自动取得 Kerberos 票据、SSH 凭据或 Linux 登录会话。反过来，登录 Linux 也不会创建 Keycloak 会话。

### 13.1 如何衔接 Web 与 Linux 的登录

要让用户从 Web 应用免密访问 Linux，需要显式配置可信机制。下表列出几种方式，并说明它们适用的方向。

| 机制 | 工作方式 | 说明 |
| --- | --- | --- |
| FreeIPA 接入外部 IdP（第 9.3 节） | KDC 通过设备授权模式将用户认证委托给 Keycloak，再签发 TGT | 得到可实际用于 Kerberos 的凭据，需要使用支持外部 IdP 的 FreeIPA 版本 |
| SSSD 的 `idp` 提供方（SSSD 2.11 及以上版本） | Linux 通过 Keycloak REST API 读取用户和组，并通过设备授权模式完成认证 | 无须 FreeIPA。功能较新，应核实所用发行版对它的支持成熟度 |
| 使用 OIDC 认证的 SSH 证书颁发机构 | OIDC 登录成功后，由 CA 服务签发短期 SSH 用户证书。`sshd` 通过 `TrustedUserCAKeys` 信任该 CA | 证书中的主体必须依据受保护的规则映射到 Linux 用户名 |
| 可信启动器（Open OnDemand、JupyterHub 的 Spawner、Web 终端） | Web 应用通过 OIDC 认证，将 `(iss, sub)` 映射为 Linux 账号，再以对应 UID 启动进程或 Pod | 启动器拥有很高的权限，需要相应级别的保护 |
| Kerberos SPNEGO（反向衔接） | 已有 TGT 的用户可以免密登录 Keycloak | 方向是从 Linux 登录 Web 应用 |

## 14. 在 Kubernetes、HPC 与 CephFS 环境中的应用

### 14.1 哪些地方需要部署 SSSD？

是否部署 SSSD，取决于该环境是否确实需要集中解析 Linux 身份或进行 Linux 身份认证。可以按节点和组件分别判断。

| 组件 | 是否需要 SSSD？ |
| --- | --- |
| FreeIPA 服务器 | 标准 IPA 服务器安装已包含客户端身份集成 |
| Keycloak 服务器 | LDAP 用户联合不依赖 SSSD。仅在使用 Keycloak 的 SSSD 联合提供方时需要 |
| Kubernetes 控制平面 | API 服务器自行验证 OIDC 令牌。只有主机本身需要集中管理 Linux 登录时才需部署 |
| Kubernetes 工作节点 | 取决于是否允许登录宿主机，以及工作负载是否依赖宿主机解析身份 |
| Slurm 登录节点 | 由 FreeIPA 管理 Linux 登录时，通常需要 |
| Slurm 计算节点 | `slurmd` 以用户身份启动作业步，因此各节点必须能一致地解析 UID/GID 和组。常用 SSSD，也可使用 Slurm 的 `nss_slurm` 模块或同步身份文件。在大规模集群中，应避免每个作业都触发目录查询而导致负载激增。Slurm 可以随作业一起传送用户的组列表 |
| 每用户独立的登录 Pod | 取决于是否使用 SSH、PAM，以及是否需要动态查询身份 |
| JupyterHub | OIDC 认证本身不需要 SSSD。若通过 LocalProcessSpawner、SystemdSpawner 或 batchspawner 以 Linux 用户身份启动本地进程，则需要 SSSD 或其他 NSS 数据源。KubeSpawner 可直接在 Pod 规约中设置 UID/GID |
| Ceph 服务器 | CephX 认证本身不需要 SSSD。元数据服务器（MDS）使用数值 UID/GID，无须解析用户名或组名 |

**在宿主机安装 SSSD，不会让 Pod 自动获得相同的身份解析能力。** 容器内的 NSS、PAM、用户文件、SSSD 套接字及服务配置需要单独考虑。常见做法有三种。

1. **写入静态身份信息**。可信控制器通过初始化容器或生成文件，将用户的 `passwd` 和 `group` 条目写入容器。如果工具只需要 `whoami` 能显示用户名、`$HOME` 能指向主目录、`ls -l` 能列出文件及其归属，这种方式通常已经足够。
2. **共用宿主机的 SSSD**。将宿主机的 `/var/lib/sss/pipes` 挂入容器，并在镜像中安装 `libnss_sss`。这样，Pod 会依赖宿主机的配置，双方的 SSSD 版本也必须兼容。
3. **在 Pod 内运行 SSSD**。仅当 Pod 内需要 SSH 密码登录、PAM 访问检查或动态解析组时才考虑这种方式。它需要自己的 SSSD 配置，使用 Kerberos 时还需要 keytab。

如果单用户 Pod 无须通过 FreeIPA 验证 SSH 登录密码，可信的 Pod 管理服务可以从中央身份源查询用户的 UID/GID，并据此设置 Pod 运行时的身份。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: jupyter-alice
  namespace: user-alice
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    supplementalGroups: [10020]          # researchers 组
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: notebook
      image: registry.example.org/hpc/jupyter:2026.11
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: home
          mountPath: /home/alice
  volumes:
    - name: home
      persistentVolumeClaim:
        claimName: home-alice
```

只有用户不能自行指定 `runAsUser` 时，该设置才能构成安全边界。应通过准入控制强制执行身份映射，例如启用 Pod Security Admission 的 `restricted` 策略，再用 ValidatingAdmissionPolicy、Kyverno 或 Gatekeeper 等策略机制，将各命名空间或用户与相应的 UID/GID 绑定。同时禁止特权容器、`hostPath` 卷和宿主机命名空间。共享主目录卷应避免使用 `fsGroup`，因为对于支持该设置的卷类型，kubelet 可能会递归修改文件的所属组和权限。较新版本的 Kubernetes 提供 `supplementalGroupsPolicy: Strict`，防止系统自动追加镜像 `/etc/group` 中定义的组成员关系。使用用户命名空间（`hostUsers: false`）会改变宿主机和共享文件系统所见的 UID，与 CephFS 配合前需要仔细评估。

### 14.2 OIDC 身份与 Linux UID/GID 的关系

OIDC 使用 `(iss, sub)` 等标识来区分 Web 用户。Linux 使用数值 UID/GID 标识进程的运行身份，以及文件的所有者和所属组。两套标识之间没有天然的对应关系。

下表给出一个显式映射示例。

| 身份属性 | Alice | Bob |
| --- | --- | --- |
| OIDC 用户 | `(https://auth.example.org/realms/hpc, 8f92d317-…-3c5e7d2b1f04)` | Bob 的 `(iss, sub)` |
| FreeIPA 用户名 | alice | bob |
| Kerberos 主体 | `alice@EXAMPLE.ORG` | `bob@EXAMPLE.ORG` |
| UID | 10001 | 10002 |
| 主组 GID（用户私有组） | 10001 | 10002 |
| 附加组 | 10020（researchers） | 10020（researchers） |
| 主目录 | `/home/alice` | `/home/bob` |

Web 应用或可信的资源管理服务必须建立明确、受保护的映射，不能直接采信用户提交的 UID/GID 或任意令牌声明。推荐以稳定标识符为键，到 FreeIPA 查询 UID/GID。如果通过令牌声明传递 UID/GID，例如由 Keycloak 的 LDAP 属性映射器传递 `uidNumber`，就必须确保普通用户在整条链路上对该属性都只有读取权限。具体做法包括将 LDAP 映射器设为只读、在 Keycloak 用户资料中仅允许管理员修改该属性，并禁用未受管理的属性。否则，用户可能在账号控制台中修改自己的 UID。

### 14.3 使用 Keycloak 访问 Kubernetes API

Kubernetes API 服务器可以直接验证 Keycloak 签发的令牌，以此认证用户。可以使用 `--oidc-*` 启动参数，也可使用结构化的 `AuthenticationConfiguration`。后者从 Kubernetes v1.30 起为 Beta，从 v1.34 起为稳定功能，并支持配置多个签发者，以及通过 CEL 表达式进行声明映射。

```yaml
apiVersion: apiserver.config.k8s.io/v1beta1   # 使用集群支持的 API 版本
kind: AuthenticationConfiguration
jwt:
  - issuer:
      url: https://auth.example.org/realms/hpc
      audiences: ["kubernetes"]
    claimMappings:
      username:
        claim: preferred_username
        prefix: "oidc:"
      groups:
        claim: groups
        prefix: "oidc:"
```

`kubectl` 通过凭据插件（如 kubelogin）获取令牌，插件负责执行浏览器登录流程或设备授权流程。Kubernetes 通常使用面向集群专用受众的 **ID 令牌**作为持有者令牌，这是第 4.2 节所述常规用法的一个明确例外。认证只会得出用户名和所属组，用户能执行哪些操作，由 Kubernetes RBAC 中绑定到 `oidc:alice` 或 `oidc:researchers` 等主体的授权规则决定。由于 `preferred_username` 可能改变，使用带前缀的 `sub` 做映射更稳妥，但 RBAC 绑定也较难直接读懂。

### 14.4 CephFS 与共享主目录

CephFS 用数值 UID/GID 表示文件的所有者和所属组。在通常的 POSIX 权限模型下，进程以自身的 UID、GID 和附加组访问文件。一次操作能否获准，由两个独立层次共同决定。

1. **CephX** 负责 Ceph 客户端认证，并通过能力授权（capabilities，简称 caps）限定访问范围。它决定哪个客户端可以连接集群、能访问哪个文件系统及哪段路径、能读还是能写，以及是否应用 `root_squash`。
2. **POSIX 权限位和访问控制列表**（ACL）用于判断进程能否访问具体文件。MDS 和客户端根据发起调用的进程的 UID/GID 执行检查。

```bash
# 将客户端密钥的访问范围限制在 cephfs 文件系统的 /home/alice
ceph fs authorize cephfs client.home-alice /home/alice rw
# 将该目录的容量配额设为 100 GiB
setfattr -n ceph.quota.max_bytes -v 107374182400 /mnt/cephfs/home/alice
```

```mermaid
flowchart TD
    F["FreeIPA 中 alice 的 UID/GID 为 10001/10001，附加组 researchers 为 10020"]
    F --> M["可信身份映射和准入策略"]
    M --> A["登录 Pod 以 10001:10001 运行"]
    M --> B["Jupyter Pod 以 10001:10001 运行"]
    F --> C["计算节点上的 Slurm 作业经 NSS/SSSD 解析身份，以 10001:10001 运行"]
    A --> X["节点内核客户端或 ceph-csi 挂载，CephX 密钥的 caps 限定可访问的路径"]
    B --> X
    C --> X
    X --> H["CephFS 的 /home/alice，所有者及所属组为 10001:10001，权限模式为 0700"]
```

各处使用一致的 UID/GID，Alice 就能在不同工作环境中使用同一个持久化主目录。SSSD 可以帮助解析集中管理的身份，文件系统访问也可通过其他方式实现。

MDS 根据**客户端主机上报的 UID/GID** 检查 POSIX 权限。因此，能在持有 CephX 密钥的主机上取得 root 权限的人，或直接取得该密钥的人，都能在该密钥获准访问的路径范围内以任意 UID 执行操作。CephX 密钥必须只保存在可信组件中，例如节点或 ceph-csi 插件，绝不能放入用户控制的容器。caps 应尽可能收窄，还须禁止特权容器和 `hostPath` 访问。

SSSD 不负责挂载 CephFS、创建主目录、签发 CephX 密钥或实施容器隔离。实际部署时，还须在资源开通阶段创建主目录，设置正确的所有者和权限模式，并防止用户自行选择任意 UID/GID、访问其他用户的挂载路径，或取得可绕过共享存储 POSIX 权限的特权容器。

### 14.5 各系统的授权边界

| 操作 | 负责组件 |
| --- | --- |
| 用户身份生命周期管理 | FreeIPA 或其他权威身份系统 |
| Web 登录 | Keycloak / OIDC |
| Web API 访问 | 访问令牌验证和 API 自身的授权策略 |
| Linux 登录 | SSH / PAM / SSSD / FreeIPA（HBAC） |
| Linux UID/GID 与组解析 | NSS / SSSD / FreeIPA |
| sudo 提权 | 由 SSSD 提供 FreeIPA 的 sudo 规则，由 PAM 验证调用者身份 |
| 访问启用 Kerberos 的服务 | 服务使用自身的 keytab 验证服务票据 |
| Kubernetes API 访问 | Kubernetes 认证机制（OIDC、服务账号令牌、客户端证书）和 RBAC |
| Pod 运行身份与隔离 | Kubernetes 的 securityContext、Pod Security Admission 和准入策略 |
| Slurm 守护进程间的信任 | MUNGE，或 Slurm 的 `auth/slurm` 插件 |
| Slurm 作业与资源授权 | Slurm 的关联（association）、账号、分区、服务质量（QoS）和资源限额 |
| 通过 SSH 登录计算节点 | `pam_slurm_adopt`（仅允许在该节点上有作业的用户）配合 HBAC |
| Ceph 客户端认证与访问范围 | CephX 和能力授权（caps） |
| CephFS 文件访问 | POSIX UID/GID、权限位和 ACL |

用户通过门户的 Web 认证后，并不会自动获得 Kubernetes、Slurm、SSH 或 CephFS 的访问权限。身份可以集中管理，各资源系统仍须自行执行授权。

### 14.6 账号停用与权限撤销的生效时间

在 FreeIPA 中禁用 Alice 的账号后，新的在线密码登录会立即被阻止。此前已签发的凭据、已建立的会话和已启动的作业则各有自己的有效期或终止条件。

| 凭据、会话或资源 | 何时失效或终止 | 如何立即处理或缩短生效时间 |
| --- | --- | --- |
| Keycloak SSO 会话 | 达到 SSO Session Idle 或 SSO Session Max 时限 | 在 Keycloak 中注销该用户的会话 |
| 访问令牌（JWT） | 到达 `exp`，默认有效期为 5 分钟 | 缩短有效期，或由 API 执行令牌内省 |
| 刷新令牌 / 离线令牌 | 普通刷新令牌随 SSO 会话结束而失效，离线令牌受 Offline Session Idle 限制 | 注销相关会话，并撤销离线令牌 |
| 应用会话 | 由应用自行规定 | 使用后端通道登出，或由应用管理员终止会话 |
| Kerberos TGT | 票据到期，默认有效期为 1 天 | 已签发的票据无法收回，服务可以重新检查账号状态 |
| SSSD 缓存 / 缓存的凭据 | 缓存条目受 `entry_cache_timeout` 限制，离线凭据受离线策略约束 | 在客户端运行 `sss_cache -E`，将缓存条目标记为失效 |
| 活跃的 SSH 会话、Pod 和 Slurm 作业 | 会话、Pod 或作业结束时 | 终止会话、删除 Pod、用 `scancel` 取消作业 |
| 面向用户的服务所持有的 CephX 密钥 | 密钥被移除时 | 使用 `ceph auth rm` 移除对应身份，或轮换密钥 |

## 15. 各组件的核心职责总结

```text
Web 身份认证
浏览器 → 应用 → OIDC（授权码 + PKCE）→ Keycloak → FreeIPA（LDAP 用户联合）

Web API 访问
客户端 → OAuth 2.0 访问令牌 → 资源服务器（验证签名、iss、aud 和 exp，再判断是否授权）

服务间的 API 访问
服务 → 客户端凭据模式 → 访问令牌 → 资源服务器

登录节点上的命令行工具
命令行工具 → 设备授权模式 → Keycloak → 令牌

Web 单点登录
浏览器 → Keycloak SSO 会话 → 各应用自己的令牌和会话

Linux 身份查询
Linux → NSS → SSSD → FreeIPA（LDAP）

Linux 密码认证
SSH → PAM → SSSD → FreeIPA（Kerberos）→ 将 TGT 存入 KCM 缓存 → HBAC 账号检查

集群内的 Kerberos 单点登录
TGT → 服务票据 → 使用 GSSAPI 的 SSH / 启用 Kerberos 的其他服务

Kubernetes API 访问
kubectl + OIDC 插件 → kube-apiserver（验证 JWT）→ RBAC

工作负载身份
(iss, sub) → 可信映射 → UID/GID → Pod 的 securityContext / Slurm 作业

共享文件系统
Linux UID/GID → POSIX 权限位 / ACL → CephFS
Ceph 客户端 → CephX / caps → CephFS 访问范围
```

要点归纳

1. OAuth 2.0 解决委托授权问题。OIDC 在此基础上通过 ID 令牌提供标准化的用户认证结果。
2. SSO 指复用认证状态的能力，可以由多种协议实现，也不限定令牌格式。
3. Keycloak 实现统一的 Web 认证、令牌签发和单点登录。应用通过验证 Keycloak 的签名建立信任，无须接触用户密码。
4. FreeIPA 可以作为 Web 应用和 Linux 系统共用的中央权威身份源。
5. SSSD 是 Linux 接入集中式身份与认证服务的客户端。NSS 提供身份解析接口，PAM 提供认证、账号检查和会话管理接口。
6. 统一管理身份后，授权仍由各资源系统分别执行。每个系统都必须落实自身的权限和隔离策略。
7. 令牌、票据、Cookie 和缓存条目各有有效期。撤销无法在所有地方同时生效，因此需要明确设计账号停用与权限回收流程。
8. 对于持有即可使用的凭据，如持有者令牌、Kerberos 凭据缓存和 CephX 密钥，任何取得它们的人都可能获得相应访问权限。应避免将它们放入 URL、日志或用户控制的容器。

## 16. 官方参考资料

**标准与规范**

- [OAuth 2.0 授权框架（RFC 6749）](https://www.rfc-editor.org/rfc/rfc6749) 和 [持有者令牌的使用（RFC 6750）](https://www.rfc-editor.org/rfc/rfc6750)
- [OAuth 2.0 安全最佳现行实践（RFC 9700）](https://www.rfc-editor.org/rfc/rfc9700)
- [授权码交换的证明密钥机制（PKCE，RFC 7636）](https://www.rfc-editor.org/rfc/rfc7636)
- [令牌撤销（RFC 7009）](https://www.rfc-editor.org/rfc/rfc7009) 和 [令牌内省（RFC 7662）](https://www.rfc-editor.org/rfc/rfc7662)
- [授权服务器元数据（RFC 8414）](https://www.rfc-editor.org/rfc/rfc8414)
- [原生应用中的 OAuth 2.0（RFC 8252）](https://www.rfc-editor.org/rfc/rfc8252)
- [设备授权模式（RFC 8628）](https://www.rfc-editor.org/rfc/rfc8628)
- [令牌交换（RFC 8693）](https://www.rfc-editor.org/rfc/rfc8693)
- [JSON Web 令牌（JWT，RFC 7519）](https://www.rfc-editor.org/rfc/rfc7519)、[JWT 最佳现行实践（RFC 8725）](https://www.rfc-editor.org/rfc/rfc8725)、[JWT 格式的访问令牌（RFC 9068）](https://www.rfc-editor.org/rfc/rfc9068)
- [推送授权请求（RFC 9126）](https://www.rfc-editor.org/rfc/rfc9126)、[授权服务器的签发者标识（RFC 9207）](https://www.rfc-editor.org/rfc/rfc9207)、[DPoP（RFC 9449）](https://www.rfc-editor.org/rfc/rfc9449)
- [OpenID Connect 核心规范 1.0](https://openid.net/specs/openid-connect-core-1_0.html)、[服务发现 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html)、[由依赖方发起的登出 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)、[后端通道登出 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [Kerberos V5（RFC 4120）](https://www.rfc-editor.org/rfc/rfc4120) 和 [LDAP（RFC 4511）](https://www.rfc-editor.org/rfc/rfc4511)

**产品文档**

- [Keycloak 服务器管理指南](https://www.keycloak.org/docs/latest/server_admin/)
- [Keycloak 的 OpenID Connect 文档](https://www.keycloak.org/securing-apps/oidc-layers)
- [FreeIPA 文档](https://www.freeipa.org/page/Documentation) 和 [FreeIPA 外部 IdP 设计](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html)
- [SSSD 项目](https://sssd.io/) 和 [SSSD 2.11.0 发行说明（idp 提供方）](https://sssd.io/release-notes/sssd-2.11.0.html)
- [Kubernetes 身份认证（OIDC 与结构化配置）](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes 安全上下文](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)
- [CephFS 客户端授权](https://docs.ceph.com/en/latest/cephfs/client-auth/)
- [Slurm 文档](https://slurm.schedmd.com/documentation.html)
