---
title: "VI.H.01 OAuth 2.0、OpenID Connect 与 JWT"
unlisted: true
permalink: infra/web_and_cross_system_identity/oauth2_oidc_and_jwt_zh
---

[[oauth2-oidc-and-jwt_en|VI.H.01 English]] · [[security/identity/web-sso/index|VI.H.00 Web 单点登录]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

Web 应用如何让中央身份提供者替它完成用户登录，以及应用和它背后的 API 如何信任这个结果。本篇讲协议：OAuth 2.0（委托授权）、建立在它之上的 OpenID Connect（认证）以及 JWT（令牌格式）。示例中的身份提供者是 Keycloak；Keycloak 本身和单点登录见 [[sso-and-keycloak_zh|VI.H.02 SSO 与 Keycloak]]，Linux 一侧的身份见 [[linux-identity-sssd-nss-pam_zh|VI.I.01 Linux 身份]]。

![VI.I.02 统一身份工作流程（A3，英文）。A 区（Web 路径）是本篇的主题：步骤 A1–A15 是第 4 节的登录，A16–A18 是 API 调用，A25–A27 是刷新与登出。右下角的表列出了每种令牌及其生命周期](identity_workflow_a3.svg)

示例（与图一致）：Keycloak 位于 `https://auth.example.org`，领域（realm）`hpc`；Web 应用 `portal` 位于 `https://portal.example.org`；API `hpc-api`；用户 `alice`。默认值指 Keycloak 26.x；Keycloak 17 及以后的路径不再带旧的 `/auth` 前缀。

## 1. 身份与访问：基本概念

| 概念 | 缩写 | 问题 | 例子 |
|---|---|---|---|
| 标识 | — | 你声称自己是谁？ | 用户名 alice |
| 认证 | AuthN | 你如何证明？ | 密码、通行密钥（passkey）、Kerberos 票据、多因素认证 |
| 授权 | AuthZ | 你可以做什么？ | 访问某个项目、使用 GPU、提交作业 |
| 身份管理 | IdM | 身份及其生命周期如何管理？ | 创建、停用、删除用户；分配组 |
| 记账 / 审计 | — | 你在何时、从何处做了什么？ | 登录事件、令牌签发日志、sudo 日志、Slurm 记账 |

**认证成功并不等于可以访问一切。** 认证确定某人是谁；拥有资源的系统仍然要按最小权限原则决定他在那里能做什么。

**集中认证。** 如果每个应用都保存自己的用户库和密码哈希，账户就会重复，改密码无法同步，MFA 要一遍遍实现，密码被重复使用，离职时总有系统被遗忘。正确做法是让应用**把认证委托给受信任的身份提供者（IdP）**：应用自己从不检查密码，只验证 IdP 给出的**签名认证结果**，然后自行决定用户能做什么。

在浏览器协议（OIDC、SAML）中，用户的浏览器在应用和 IdP 之间传递重定向（**前端通道**），应用还可以通过 TLS 直接调用 IdP（**后端通道**）。

```mermaid
flowchart TD
    U[用户浏览器] -->|访问| A[应用 A]
    U -->|访问| B[应用 B]
    A -.->|把浏览器重定向去登录| I[中央身份提供者]
    B -.->|把浏览器重定向去登录| I
    U -->|只认证一次| I
    I -->|检查凭据| D[(用户目录)]
    I -->|签名的认证结果| A
    I -->|签名的结果，复用已有的 SSO 会话| B
```

OAuth、OIDC、SAML、Keycloak、FreeIPA、SSSD 等各自处于什么位置，见[[identity-and-pki-overview_zh|VI.A.01 总览]]；这些协议怎样与 Kerberos、RADIUS、SCIM 一起围绕 LDAP 目录分工，见[[ldap-identity-ecosystem_zh#2. 各协议的分工|VI.G.22 LDAP 在身份生态中的位置第 2 节]]。

## 2. OAuth 2.0：委托授权

OAuth 2.0（RFC 6749，持有者令牌的用法见 RFC 6750）让**客户端**在不获得资源所有者密码的前提下，代表资源所有者或代表自己，获得对 HTTP 服务的有限访问。当前的安全指南是 RFC 9700（OAuth 2.0 安全最佳实践，2025）；仍是 IETF 草案的 OAuth 2.1 把它并入了核心规范。

例子：一个照片编辑器读取你云存储中的文件。你在授权服务器上登录并同意；编辑器得到一个**访问令牌**，用它调用存储 API。它从头到尾看不到你的存储密码。

### 2.1 四个角色与授权码模式

| 角色 | 职责 |
|---|---|
| 资源所有者 | 能够授权访问受保护资源；是人时就是最终用户 |
| 客户端 | 请求访问的应用 |
| 授权服务器 | 认证资源所有者、取得同意、签发访问令牌（以及可选的刷新令牌） |
| 资源服务器 | 托管资源、验证访问令牌、执行访问决定 |

```mermaid
sequenceDiagram
    participant U as 用户（资源所有者）与浏览器
    participant C as 客户端应用
    participant A as 授权服务器
    participant R as 资源服务器
    U->>C: 开始
    C-->>U: 重定向到授权端点
    U->>A: 认证，必要时同意
    A-->>U: 带授权码重定向回来
    U->>C: 浏览器送回授权码
    C->>A: 后端通道：兑换授权码
    A-->>C: 访问令牌（以及可选的刷新令牌）
    C->>R: 携带访问令牌的 API 请求
    R->>R: 验证令牌和权限
    R-->>C: 资源
```

### 2.2 客户端类型

| 类型 | 例子 | 向令牌端点认证的方式 |
|---|---|---|
| 机密客户端 | 服务器端 Web 应用、后端服务 | 客户端密钥（`client_secret_basic` / `client_secret_post`）、签名 JWT（`private_key_jwt`）或双向 TLS |
| 公开客户端 | 单页应用、原生和移动应用、命令行工具 | 无：它保存不了密钥，所以 PKCE 是必需的，令牌应当短期有效或与发送方绑定 |

### 2.3 授权模式

| 模式 | 用途 | 状态 |
|---|---|---|
| 授权码 + PKCE | 在浏览器或原生应用中代表用户的任何客户端 | 所有面向用户的客户端都推荐使用（RFC 9700） |
| 客户端凭据 | 服务之间，没有用户 | 令牌代表客户端本身（Keycloak 的“服务账户”） |
| 设备授权（RFC 8628） | 没有可用浏览器的 CLI 和设备，例如 HPC 登录 shell | 用户在另一台设备上输入代码来批准 |
| 刷新令牌 | 无需用户交互获得新的访问令牌 | 建议轮换或与发送方绑定，公开客户端尤其如此 |
| 令牌交换（RFC 8693） | 服务把一个令牌换成另一个（委托、更换受众） | Keycloak 支持；需按客户端启用并加以限制 |
| 隐式模式 | 令牌放在 URL 片段中 | **已弃用，不要使用** |
| 资源所有者密码凭据 | 客户端收集用户密码 | **已弃用**：暴露密码，绕过 MFA 和 SSO |

### 2.4 访问令牌与范围（scope）

```http
GET /api/files HTTP/1.1
Host: storage.example.org
Authorization: Bearer <access_token>
```

- **范围：** 客户端请求的以空格分隔的列表（`files.read`）。服务器可以少给；由资源服务器执行。
- **格式：** JWT（规范见 RFC 9068），或由资源服务器通过内省（RFC 7662）检查的不透明字符串。OAuth 不规定格式；Keycloak 签发 JWT。
- **持有者语义：** 谁拿到令牌谁就能用。只通过 TLS 传送，绝不放进 URL，并保持短期有效。与发送方绑定的令牌，即 DPoP（RFC 9449）和绑定双向 TLS 的令牌（RFC 8705），把令牌绑定到客户端持有的密钥上；较新的 Keycloak 两者都支持。

**访问令牌不是登录的证明。** 它的受众是 API 而不是客户端，签发给别的客户端的令牌可能被冒用。把它当作登录结果是众所周知的反模式；这正是 OIDC 要填补的空白。

## 3. OpenID Connect：OAuth 之上的认证

OpenID Connect Core 1.0（OpenID 基金会 2014 年发布，2023 年勘误；也是 ISO/IEC 26131:2024）增加了一个身份层：客户端得知用户*已经*认证、*何时*、*如何*认证，并得到标准的身份声明。

```text
+--------------------------------------------------------------+
| OpenID Connect：ID 令牌、UserInfo、标准声明、                 |
|                 发现、会话管理、登出                          |
+--------------------------------------------------------------+
| OAuth 2.0：访问令牌、刷新令牌、范围、                         |
|            授权码、PKCE、授权模式                             |
+--------------------------------------------------------------+
| HTTPS（TLS）                                                 |
+--------------------------------------------------------------+
```

| 功能 | OAuth 2.0 | OIDC |
|---|---|---|
| 委托访问资源 | 支持 | 支持 |
| 标准的认证结果 | 未定义 | **ID 令牌**（总是 JWT） |
| 标准的身份属性 | 未定义 | 标准声明、UserInfo 端点 |
| 发现元数据 | RFC 8414 | `/.well-known/openid-configuration` |
| 登出 | 只有令牌吊销（RFC 7009） | RP 发起、前端通道和后端通道登出 |
| Web 单点登录 | 单靠它不够 | 通常的基础 |

`openid` 范围把授权请求变成认证请求：

| 范围 | 请求的内容 |
|---|---|
| `openid` | 必需：ID 令牌和 `sub` 声明 |
| `profile` | 姓名、首选用户名、语言区域等 |
| `email` | `email`、`email_verified` |
| `address`、`phone` | 邮寄地址、电话号码 |
| `offline_access` | 在 SSO 会话结束后仍可使用的刷新令牌（Keycloak 的“离线令牌”） |

实际返回什么取决于服务器。在 Keycloak 中，范围以**客户端范围（client scope）**实现：默认范围（`profile`、`email`、`roles`、`web-origins`、`acr`、`basic`）总会加上，可选范围只在请求时才加。OIDC 定义了三种流程（授权码、隐式、混合）；新部署只使用**带 PKCE 的授权码流程**。

### 3.1 三种令牌，不可互换

| 令牌 | 给谁 | 格式 | 用途 |
|---|---|---|---|
| ID 令牌 | 客户端（`aud` = 它的 `client_id`） | 总是签名的 JWT，可选加密 | 告诉应用是谁、如何登录的 |
| 访问令牌 | 资源服务器 / API | 不透明或 JWT（Keycloak：JWT） | 承载被授予的访问权 |
| 刷新令牌 | 只给签发者的令牌端点 | 对客户端不透明（Keycloak：用领域 HMAC 密钥签名的 JWT） | 获取新令牌 |

不要用 ID 令牌调用 API（Kubernetes 的 OIDC 认证是一个有意为之、有文档说明、使用专用受众的例外：见 [[identity-across-kubernetes-hpc-cephfs_zh#6. 用 Keycloak 访问 Kubernetes API|VI.I.03 Kubernetes API]]）。刷新令牌只发给签发它的服务器，并像密码一样保存。

## 4. 带 PKCE 的授权码流程，逐步说明

`portal` 是用客户端密钥认证的**机密**客户端。步骤编号 A1–A15 对应图中的 A 区。

```mermaid
sequenceDiagram
    participant B as 浏览器
    participant P as portal 后端
    participant K as Keycloak（领域 hpc）
    participant F as FreeIPA LDAP（可选）
    B->>P: 访问，没有本地会话
    P->>P: 生成 state、nonce、PKCE code_verifier，存入登录前会话
    P-->>B: 302 到授权端点（code_challenge、state、nonce）
    B->>K: 授权请求
    alt 没有有效的 SSO 会话，或要求重新认证
        K-->>B: 登录页
        B->>K: 密码，然后 OTP 或通行密钥
        opt LDAP 用户联合
            K->>F: LDAPS 查找用户，然后以该用户身份绑定
            F-->>K: 结果、属性、组
        end
        K->>K: 创建 SSO 会话，设置 Keycloak cookie
    else 有效的 SSO 会话
        K->>K: 复用它，不提示
    end
    opt 需要同意
        K-->>B: 同意页
        B->>K: 同意
    end
    K-->>B: 302 到 redirect_uri，带 code、state、iss
    B->>P: 回调
    P->>P: 用登录前会话核对 state 和 iss
    P->>K: 后端通道：POST /token（code、code_verifier、客户端认证）
    K->>K: 检查客户端、授权码（一次性、未过期、同一客户端和 redirect_uri）、PKCE
    K-->>P: ID 令牌、访问令牌、可选的刷新令牌
    P->>P: 验证 ID 令牌，把 (iss, sub) 映射到本地用户
    P-->>B: 新的应用会话 cookie
```

### 4.1 开始：state、nonce 与 PKCE（A1–A4）

没有本地会话时，应用生成三个一次性的秘密值，保存在服务器端（或短期有效的加密 cookie 中）：

```text
state          = 不可预测的随机值     （把回调与这个浏览器和请求关联起来）
nonce          = 不可预测的随机值     （会出现在 ID 令牌里）
code_verifier  = 43–128 个随机字符 [A-Z a-z 0-9 - . _ ~]
code_challenge = BASE64URL( SHA-256( ASCII(code_verifier) ) )   （方法 S256）
```

它返回 `302 Found`，`Location` 指向授权端点（这里解码并分行显示；实际传输时是一行 URL 编码的字符串）：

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
|---|---|
| `client_id` | 在领域中注册的应用 |
| `response_type=code` | 请求授权码 |
| `scope` | 必须包含 `openid` |
| `redirect_uri` | 必须与注册的重定向 URI 完全一致（Keycloak 的“Valid redirect URIs”中避免通配符） |
| `state` | 把回调与请求和浏览器绑定；防御 CSRF 和登录注入 |
| `nonce` | 被复制进 ID 令牌；把令牌绑定到这次请求，防止重放 |
| `code_challenge` | 由秘密的 verifier 派生；把后面的兑换绑定到这个客户端实例 |
| `code_challenge_method=S256` | SHA-256；绝不用 `plain`。Keycloak 可以按客户端强制 PKCE（“PKCE method”） |
| 可选 `prompt`、`max_age`、`login_hint`、`acr_values` | 强制或禁止交互、要求近期登录、预填用户名、要求更强的方式（升级认证） |
| 可选 `kc_idp_hint` | Keycloak 专有：直接跳到某个代理的外部 IdP |

从发现文档读取端点 URL，而不是硬编码（见 [[sso-and-keycloak_zh#6. 端点|VI.H.02 Keycloak 端点]]）。

### 4.2 Keycloak 认证用户（A5–A8）

由领域的 *browser* 流程决定：有效的 SSO cookie 意味着复用会话；否则用户输入密码，并视流程配置输入 OTP 或使用通行密钥。Keycloak 对照自己的数据库检查密码，或通过 LDAP 联合对照 FreeIPA（一次 LDAP 绑定），或接受 Kerberos 票据（SPNEGO），或委托给另一个 IdP（身份代理）。然后它创建或复用自己的 SSO 会话，由只有 `auth.example.org` 能看到的 cookie 引用。**应用永远拿不到密码。**

### 4.3 授权码返回（A9–A10）

```text
https://portal.example.org/callback?state=<random_state>
    &session_state=<sso_session_id>
    &iss=https%3A%2F%2Fauth.example.org%2Frealms%2Fhpc
    &code=<authorization_code>
```

- 授权码有效期很短（Keycloak“Client login timeout”，1 分钟），并且**只能用一次**；被提交两次时会被拒绝，已由它签发的令牌也会被吊销。
- `iss`（RFC 9207）让信任多个签发者的客户端能发现混淆攻击。
- 失败或取消时，回调带的是 `error`（`access_denied`、`login_required`）和 `state`，而不是 `code`。

### 4.4 用授权码兑换令牌（A11–A13）

后端核对 `state` 和 `iss`，然后通过 TLS 直接调用令牌端点，并以机密客户端身份认证：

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

Keycloak 检查：客户端是真的；授权码未用过、未过期、签发给这个客户端；`redirect_uri` 与之前相同；`BASE64URL(SHA-256(code_verifier))` 等于保存的 challenge。有了 PKCE，被截获或被注入的授权码没有 verifier 就毫无用处。公开客户端只发送 `client_id`，依靠 PKCE。

```json
{
  "access_token": "<access_token>",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "refresh_token": "<refresh_token>",
  "token_type": "Bearer",
  "id_token": "<id_token>",
  "session_state": "<sso_session_id>",
  "scope": "openid profile email"
}
```

`expires_in` 300 秒是 Keycloak 默认的访问令牌寿命；`refresh_expires_in` 跟随 SSO 会话空闲超时（30 分钟）。所有生命周期见[[sso-and-keycloak_zh#3. 会话与令牌的生命周期|VI.H.02 生命周期]]。

### 4.5 验证 ID 令牌并建立本地会话（A14–A15）

在信任 ID 令牌之前（OIDC Core §3.1.3.7）：

1. 如果是加密的，先解密。
2. `iss` 与发现文档中的签发者完全相同（`https://auth.example.org/realms/hpc`）。
3. `aud` 包含 `client_id`；有多个受众时，`azp` 必须存在并等于 `client_id`。
4. 签名用 `kid` 指定的 JWKS 密钥验证通过，算法在允许列表内（见第 6 节）。
5. `exp` 在未来，`iat` 是最近的（允许少量时钟偏差）。
6. `nonce` 等于保存的值。
7. 如果请求了 `max_age` 或 `acr_values`，检查 `auth_time` 和 `acr`。

然后应用用 **`(iss, sub)`** 识别用户（原因见[[sso-and-keycloak_zh#7. 应用自己的用户记录|VI.H.02 这里]]），创建一个**新的**会话 ID（防御会话固定），把令牌留在服务器端，只给浏览器一个随机 ID：

```http
Set-Cookie: __Host-portal_session=<random_id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

需要在从 IdP 跳回的顶层重定向中被带上的 cookie（例如登录前保存 state 的 cookie）必须用 `SameSite=Lax` 而不是 `Strict`；`__Host-` 前缀防止子域覆盖该 cookie。

### 4.6 调用 API 与 UserInfo（A16–A18）

后端发送 `Authorization: Bearer <access_token>`；API 自己验证令牌（第 6 节），并按范围、角色和自身规则授权：令牌无效或过期返回 `401`，缺少范围或角色返回 `403`。在 Keycloak 中，API 只有通过 *Audience* 映射器或专用的客户端范围才会出现在 `aud` 中；默认 `aud` 往往只有 `account`。用访问令牌请求 `GET …/protocol/openid-connect/userinfo` 会返回当前的声明；它的 `sub` 必须等于 ID 令牌的 `sub`。

### 4.7 刷新（A25）

```http
POST /realms/hpc/protocol/openid-connect/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=refresh_token&refresh_token=<refresh_token>
```

Keycloak 的普通刷新令牌只在 SSO 会话存活期间有效，每次刷新都会延长空闲计时。带重用检测的轮换（“Revoke Refresh Token”）默认关闭。`offline_access` 令牌在 SSO 会话结束后依然有效。令牌可以在吊销端点上显式吊销（RFC 7009）。

### 4.8 登出（A26–A27）

| 机制 | 效果 |
|---|---|
| 本地登出 | 应用结束自己的会话；SSO 会话和其他应用不受影响 |
| RP 发起的登出 | 重定向到 `…/logout?id_token_hint=<id_token>&post_logout_redirect_uri=<uri>`；Keycloak 结束 SSO 会话（没有 hint 时会要求用户确认） |
| 后端通道登出 | Keycloak 把签名的 `logout_token`（`sid`、`sub`）POST 到每个客户端注册的 URL；服务器端应用**推荐**使用 |
| 前端通道登出 | 隐藏的 iframe 加载每个客户端的登出 URL；浏览器阻止第三方 cookie 时不可靠 |

已经签发的自包含访问令牌在 `exp` 之前仍然有效，除非 API 使用内省。

### 4.9 其他类型的客户端

- **单页应用**是公开客户端；推荐的模式是 Backend-for-Frontend：一个小的服务器端组件以机密客户端的身份执行流程，令牌不进入 JavaScript。
- **原生和 CLI 应用**使用带 PKCE 的授权码流程和回环或已声明的 HTTPS 重定向（RFC 8252），或者使用**设备授权**。在 HPC 登录节点上，CLI 向 `…/protocol/openid-connect/auth/device` 发起 POST，向用户显示 `verification_uri` 和 `user_code`，然后用 `grant_type=urn:ietf:params:oauth:grant-type:device_code` 轮询令牌端点，直到用户在浏览器中批准。
- 没有用户的**服务**使用客户端凭据；令牌代表客户端的服务账户。

## 5. JWT：令牌格式

JWT（RFC 7519）是一组紧凑的声明。它要么是 **JWS**（签名或 MAC 保护；三段），要么是 **JWE**（加密；五段）。签名形式：

```text
BASE64URL(Header) . BASE64URL(Payload) . BASE64URL(Signature)
Signature = Sign( private_key, ASCII( BASE64URL(Header) + "." + BASE64URL(Payload) ) )
```

```json
{ "alg": "RS256", "typ": "JWT", "kid": "<key id>" }
```

头部和载荷只是**编码，没有加密**：拿到令牌的人都能读。绝不要把密码、秘密或不必要的个人数据放进声明，也不要把令牌写入日志。签名让任何持有公钥的人都能检查头部和载荷确实来自密钥持有者、且未被修改（见[[cryptography-fundamentals_zh|VI.A.02 数字签名]]）。

签发给 `portal` 的 ID 令牌（`iat` = 2026-11-25 14:00:00 UTC）：

```json
{
  "exp": 1795615500, "iat": 1795615200, "auth_time": 1795615190,
  "jti": "<unique token id>",
  "iss": "https://auth.example.org/realms/hpc",
  "aud": "portal",
  "sub": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "typ": "ID", "azp": "portal",
  "nonce": "<random_nonce>", "sid": "<sso_session_id>", "acr": "1",
  "email_verified": true, "name": "Alice Example",
  "preferred_username": "alice", "email": "alice@example.org"
}
```

同一次登录的访问令牌，带有 Keycloak 的角色和组结构：

```json
{
  "exp": 1795615500, "iat": 1795615200, "jti": "<unique token id>",
  "iss": "https://auth.example.org/realms/hpc",
  "aud": ["hpc-api", "account"],
  "sub": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "typ": "Bearer", "azp": "portal", "sid": "<sso_session_id>",
  "scope": "openid profile email",
  "realm_access": { "roles": ["student", "default-roles-hpc"] },
  "resource_access": { "hpc-api": { "roles": ["submit-jobs"] } },
  "groups": ["researchers"],
  "preferred_username": "alice"
}
```

| 声明 | 含义 |
|---|---|
| `iss` | 签发者；必须与预期的 URL 完全一致 |
| `sub` | 主体；在签发者内唯一，永不重新分配 |
| `aud` | 预期的接收者：`client_id`（ID 令牌）或 API（访问令牌）；字符串或数组 |
| `exp` / `iat` / `nbf` | 过期时间 / 签发时间 / 生效时间 |
| `jti` | 唯一令牌 ID（检测重放、吊销列表） |
| `auth_time` | 用户真正认证的时间（有 SSO 时早于 `iat`） |
| `nonce` | 请求中 nonce 的回显（ID 令牌） |
| `azp` | 被授权方：令牌签发给的客户端 |
| `sid` | SSO 会话 ID；后端通道登出使用 |
| `acr` / `amr` | 认证强度 / 使用的方式 |
| `at_hash` | 访问令牌的哈希，把它绑定到 ID 令牌（只在部分流程中必需） |
| `scope` | 授予的范围（访问令牌） |
| `typ`（声明） | Keycloak 的令牌种类：`ID`、`Bearer`、`Refresh`、`Offline`；API 拒绝 `Bearer` 以外的一切 |
| `preferred_username` | 可能改变，且不保证唯一：**绝不能当主键** |
| `email`、`email_verified` | 邮箱地址以及 IdP 是否验证过它 |
| `realm_access.roles`、`resource_access.<client>.roles` | Keycloak 的领域角色和客户端角色 |
| `groups` | 只有配置了 *Group Membership* 映射器才有（如果开启“Full group path”，是 `/researchers` 这样的完整路径） |

## 6. 验证令牌：签名与 JWKS

```mermaid
flowchart LR
    K[Keycloak 领域] --> P[私钥：签名]
    P --> T[签名的 JWT，头部带 kid]
    K --> J[公钥：位于 jwks_uri 的 JWKS]
    T --> V[应用或 API：验证签名和声明]
    J -->|缓存；遇到未知 kid 时重新获取| V
    V --> D{有效？}
    D -->|是| A[接受，然后授权]
    D -->|否| R[拒绝]
```

Keycloak 用领域当前的非对称密钥签名（默认 RS256；也可配置 ES256、PS256 等）。验证方通过发现文档中的 `jwks_uri` 找到 JWKS，再按 `kid` 选取密钥。密钥轮换期间新旧密钥同时发布，所以验证方遇到未知 `kid` 时（限速地）重新获取 JWKS。这个 JWKS **不是** TLS 信任：让客户端通过 HTTPS 访问 `auth.example.org` 的 CA 证书包（见 [[tls-handshake-and-verification_zh|VI.B.01 TLS]]）和 JWKS 中的签名密钥是两个独立的信任锚。

资源服务器按以下顺序验证每个令牌（RFC 8725，JWT 最佳实践）：

1. 只接受显式允许列表中的算法。绝不接受 `alg: none`；对本应是非对称的密钥绝不接受 HMAC（HS256）（算法混淆攻击）。
2. 按 `kid` 从受信任的 JWKS 中选取密钥并验证签名。
3. 检查 `iss`、`aud`（API 自己的标识）、带少量偏差的 `exp`/`nbf`，以及令牌类型。
4. 然后才授权：范围、角色、组、资源规则。

**解码 JWT 不等于认证。** 把载荷中的 `student` 改成 `admin`，签名就对不上了，但只有真正验证签名的接收方才会发现。

用缓存的密钥在本地验证，免去了每次请求都访问 Keycloak，代价是：**吊销不是即时的**。已登出或已停用用户的访问令牌在 `exp` 之前依然有效。短寿命、内省（被吊销的令牌返回 `active: false`）或不透明令牌可以弥补这一点；吊销延迟的全貌见[[identity-across-kubernetes-hpc-cephfs_zh#9. 撤销访问与吊销延迟|VI.I.03 撤销访问]]。

## 7. 参考资料

- OAuth 2.0：[RFC 6749](https://www.rfc-editor.org/rfc/rfc6749)、[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)（持有者令牌）、[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)（安全最佳实践）、[RFC 7636](https://www.rfc-editor.org/rfc/rfc7636)（PKCE）、[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)（吊销）、[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662)（内省）、[RFC 8414](https://www.rfc-editor.org/rfc/rfc8414)（元数据）、[RFC 8252](https://www.rfc-editor.org/rfc/rfc8252)（原生应用）、[RFC 8628](https://www.rfc-editor.org/rfc/rfc8628)（设备授权）、[RFC 8693](https://www.rfc-editor.org/rfc/rfc8693)（令牌交换）、[RFC 9126](https://www.rfc-editor.org/rfc/rfc9126)（PAR）、[RFC 9207](https://www.rfc-editor.org/rfc/rfc9207)（签发者标识）、[RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)（DPoP）。
- JWT：[RFC 7519](https://www.rfc-editor.org/rfc/rfc7519)、[RFC 8725](https://www.rfc-editor.org/rfc/rfc8725)（最佳实践）、[RFC 9068](https://www.rfc-editor.org/rfc/rfc9068)（JWT 访问令牌）。
- OpenID Connect：[Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)、[Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html)、[RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)、[Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)。
- Keycloak：[用 OIDC 保护应用](https://www.keycloak.org/securing-apps/oidc-layers)。
