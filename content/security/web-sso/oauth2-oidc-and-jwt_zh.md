---
title: "VI-H-01 OAuth 2.0、OIDC 与 JWT"
unlisted: true
permalink: infra/web_and_cross_system_identity/oauth2_oidc_and_jwt_zh
---

[[oauth2-oidc-and-jwt_en|VI-H-01 English]] · [[security/web-sso/index|VI-H Web 单点登录]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

当你点击“用大学账号登录”时，网页应用把登录交给一个中央登录服务（**身份提供者**，identity provider），然后必须信任它返回的答复。

这一篇讲这是怎么做到的，以及应用背后的 API 怎样也能信任这个答复。它涉及三个标准：**OAuth 2.0**（让一个应用带着有限的权限替你办事）、建立在它之上的 **OpenID Connect**（一层“谁登录了”的信息）和 **JWT**（它们之间传递的令牌的格式）。例子里的身份提供者是 Keycloak；Keycloak 本身和单点登录见 [[sso-and-keycloak_zh|VI-H-02 SSO 与 Keycloak]]，Linux 一侧的身份见 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份]]。

![VI-I-02 统一身份工作流程（A3，英文）。A 区（Web 路径）是本篇的主题：步骤 A1–A15 是第 4 节的登录，A16–A18 是 API 调用，A25–A27 是刷新与登出。右下角的表列出了每种令牌及其生命周期](identity_workflow_a3.svg)

示例（和图一致）：Keycloak 在 `https://auth.example.org`，领域（realm）`hpc`；网页应用 `portal` 在 `https://portal.example.org`；API `hpc-api`；用户 `alice`。默认值按 Keycloak 26.x；Keycloak 17 及以后的路径不再带旧的 `/auth` 前缀。

## 1. 身份与访问：基本概念

| 概念 | 缩写 | 问的是什么 | 例子 |
|---|---|---|---|
| 标识 | — | 你说你是谁？ | 用户名 alice |
| 认证 | AuthN | 你怎样证明？ | 密码、通行密钥（passkey）、Kerberos 票据、多因素登录 |
| 授权 | AuthZ | 你可以做什么？ | 打开某个项目、用 GPU、提交作业 |
| 身份管理 | IdM | 账户的整个生命周期怎样管理？ | 创建、停用、删除用户；把用户放进组 |
| 记账 / 审计 | — | 你什么时候、从哪里做了什么？ | 登录事件、签发令牌的记录、sudo 日志、Slurm 记账 |

**登录了不等于每扇门都能开。**登录证明某人是谁；拥有资源的那个系统仍然要自己决定这个人在那里能做什么，而且只授予够用的权限。

**一个集中的登录。**如果每个应用都存一份自己的用户名单和打乱过的密码，账户就会重复，修改的密码无法同步，多因素登录要一遍遍重新设置，大家会重复使用同一个密码，有人离开时总有系统被遗漏。正确的做法是让应用**把登录交给一个受信任的身份提供者（IdP）**：应用自己从不检查密码，只检查 IdP 发来的那份**签了名的“这个人已经登录”的凭证**，然后自己决定用户能做什么。

在浏览器协议（OIDC、SAML）里，用户的浏览器在应用和 IdP 之间来回传递重定向（**前端通道**），应用也可以通过 TLS 直接调用 IdP（**后端通道**）。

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

OAuth、OIDC、SAML、Keycloak、FreeIPA、SSSD 等各自处于什么位置，见[[identity-and-pki-overview_zh|VI-A-01 总览]]；这些协议怎样与 Kerberos、RADIUS、SCIM 一起围绕 LDAP 目录分工，见[[ldap-identity-ecosystem_zh#2. 各协议的分工|VI-G-21 LDAP 在身份生态中的位置第 2 节]]。

## 2. OAuth 2.0：委托授权

OAuth 2.0（RFC 6749，持有者令牌的用法见 RFC 6750）让一个应用（**客户端**）替某个人或替它自己，获得对一个网页服务的有限访问，而且始终拿不到这个人的密码。想想酒店房卡：前台给你一张卡，只能开你的房间，只能用到退房，你永远拿不到万能钥匙。当前的安全建议是 RFC 9700（OAuth 2.0 安全最佳实践，2025）；仍是 IETF 草案的 OAuth 2.1 把它并入了核心规范。

例子：一个照片编辑器读取你云存储里的文件。你在授权服务器上登录并点击同意；编辑器获得一个**访问令牌**，用它调用存储 API。它始终看不到你的存储密码。

### 2.1 四个角色与授权码模式

| 角色 | 职责 |
|---|---|
| 资源所有者 | 能授予受保护资源的访问权；如果是人，就是最终用户 |
| 客户端 | 请求访问的应用 |
| 授权服务器 | 让资源所有者登录、征得同意、签发访问令牌（以及可选的刷新令牌） |
| 资源服务器 | 保管资源、检查访问令牌、执行访问决定 |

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
    U->>C: 浏览器带回授权码
    C->>A: 后端通道：兑换授权码
    A-->>C: 访问令牌（以及可选的刷新令牌）
    C->>R: 携带访问令牌的 API 请求
    R->>R: 验证令牌和权限
    R-->>C: 资源
```

### 2.2 客户端类型

| 类型 | 例子 | 向令牌端点证明身份的方式 |
|---|---|---|
| 机密客户端 | 在服务器上运行的网页应用、后端服务 | 客户端密钥（`client_secret_basic` / `client_secret_post`）、签名 JWT（`private_key_jwt`）或双向 TLS |
| 公开客户端 | 单页应用、手机和桌面应用、命令行工具 | 无：它保管不了秘密，所以必须用 PKCE，令牌应当短期有效或绑定到发送方 |

### 2.3 授权模式

| 模式 | 用途 | 状态 |
|---|---|---|
| 授权码 + PKCE | 在浏览器或应用里替用户办事的任何客户端 | 推荐所有面向用户的客户端使用（RFC 9700） |
| 客户端凭据 | 服务对服务，没有用户 | 令牌代表客户端本身（Keycloak 的“服务账户”） |
| 设备授权（RFC 8628） | 没有可用浏览器的命令行工具和设备，比如 HPC 登录 shell | 用户在另一台设备上输入一个代码来同意 |
| 刷新令牌 | 在不打扰用户的情况下获取新的访问令牌 | 建议每次使用后更换（轮换），或绑定到发送方，公开客户端尤其如此 |
| 令牌交换（RFC 8693） | 一个服务把一个令牌换成另一个（替某人办事、换一个受众） | Keycloak 支持；要按客户端启用并加以限制 |
| 隐式模式 | 令牌放在 URL 片段里 | **已过时，不要用** |
| 资源所有者密码凭据 | 客户端收集用户密码 | **已过时**：暴露密码，跳过多因素登录和 SSO |

### 2.4 访问令牌与范围（scope）

```http
GET /api/files HTTP/1.1
Host: storage.example.org
Authorization: Bearer <access_token>
```

- **范围（scope）：**客户端请求的一串权限，用空格隔开（`files.read`）。服务器可以只授予其中一部分；由资源服务器来执行。
- **格式：**JWT（规范见 RFC 9068），或者一串不透明的字符串（本身没有含义），资源服务器要向授权服务器查询才能检查它（内省，RFC 7662）。OAuth 不规定用哪种；Keycloak 签发的是 JWT。
- **持有者令牌：**谁拿着令牌谁就能用，就像现金。只通过 TLS 发送，绝不放进 URL，并且让它短期有效。绑定到发送方的令牌，即 DPoP（RFC 9449）和绑定到双向 TLS 的令牌（RFC 8705），会把令牌和客户端持有的一把密钥绑在一起；较新的 Keycloak 两种都支持。

**访问令牌不能证明某人登录过。**它是给 API 用的，不是给客户端用的，而且签发给别的客户端的令牌可能被注入进来。把它当作登录结果，是一个众所周知的错误；OIDC 正是为了填补这个空缺。

## 3. OpenID Connect：OAuth 之上的认证

OpenID Connect Core 1.0（OpenID 基金会 2014 年发布，2023 年勘误；也是 ISO/IEC 26131:2024）增加了一层“你是谁”：客户端得知用户*已经*登录、*什么时候*、*怎样*登录的，并获得关于用户的标准信息（声明，claims）。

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
| 替某人访问资源 | 支持 | 支持 |
| 标准的登录结果 | 没有定义 | **ID 令牌**（总是 JWT） |
| 标准的用户信息 | 没有定义 | 标准声明、UserInfo 端点 |
| 发现元数据 | RFC 8414 | `/.well-known/openid-configuration` |
| 登出 | 只有令牌吊销（RFC 7009） | 由应用（RP）发起、前端通道和后端通道登出 |
| 网页单点登录 | 单靠它不够 | 通常的基础 |

`openid` 范围把一个“请求访问”变成一个“请求登录”：

| 范围 | 请求的内容 |
|---|---|
| `openid` | 必需：ID 令牌和 `sub` 声明 |
| `profile` | 姓名、首选用户名、语言区域之类 |
| `email` | `email`、`email_verified` |
| `address`、`phone` | 邮寄地址、电话号码 |
| `offline_access` | 有效期比 SSO 会话更长的刷新令牌（Keycloak 的“离线令牌”） |

实际返回什么取决于服务器。在 Keycloak 里，范围是**客户端范围（client scope）**：默认的那些（`profile`、`email`、`roles`、`web-origins`、`acr`、`basic`）总会加上，可选的只在请求时才加。OIDC 定义了三种流程（授权码、隐式、混合）；新的应用都只用**带 PKCE 的授权码流程**。

### 3.1 三种令牌，不可互换

| 令牌 | 给谁用 | 格式 | 用途 |
|---|---|---|---|
| ID 令牌 | 客户端（`aud` = 它的 `client_id`） | 总是签了名的 JWT，可选加密 | 告诉应用是谁登录的、怎样登录的 |
| 访问令牌 | 资源服务器 / API | 不透明的字符串或 JWT（Keycloak：JWT） | 携带被授予的访问权 |
| 刷新令牌 | 只给签发者的令牌端点 | 对客户端没有含义（Keycloak：用领域 HMAC 密钥签名的 JWT） | 换取新的令牌 |

不要用 ID 令牌调用 API（Kubernetes 的 OIDC 登录是一个有意为之、有文档写明、用专门受众的例外：[[identity-across-kubernetes-hpc-cephfs_zh#6. 用 Keycloak 访问 Kubernetes API|VI-I-03 Kubernetes API]]）。刷新令牌只发给签发它的服务器，并像密码一样小心保管。

## 4. 带 PKCE 的授权码流程，逐步说明

`portal` 是一个**机密**客户端，用客户端密钥证明自己是谁。步骤编号 A1–A15 对应图中的 A 区。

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

没有本地会话时，应用生成三个一次性的秘密值，存在服务器上（或者一个短期有效的加密 cookie 里）：

```text
state          = 不可预测的随机值     （把回调与这个浏览器和请求关联起来）
nonce          = 不可预测的随机值     （会出现在 ID 令牌里）
code_verifier  = 43–128 个随机字符 [A-Z a-z 0-9 - . _ ~]
code_challenge = BASE64URL( SHA-256( ASCII(code_verifier) ) )   （方法 S256）
```

它回复 `302 Found`，`Location` 指向授权端点（这里解码后分行显示；实际发送的是一行 URL 编码的字符串）：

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
| `client_id` | 在领域里注册的应用 |
| `response_type=code` | 请求一个授权码 |
| `scope` | 必须包含 `openid` |
| `redirect_uri` | 必须和一个注册过的重定向地址完全一致（在 Keycloak 的“Valid redirect URIs”里不要用通配符） |
| `state` | 把回复和这次请求、这个浏览器绑在一起；防止伪造的请求（CSRF）和登录注入 |
| `nonce` | 被复制进 ID 令牌；把它和这次请求绑在一起，防止被重复使用 |
| `code_challenge` | 由秘密的 verifier 算出来；把之后的兑换和这个客户端实例绑在一起 |
| `code_challenge_method=S256` | SHA-256；绝不用 `plain`。Keycloak 可以按客户端要求必须用 PKCE（“PKCE method”） |
| 可选的 `prompt`、`max_age`、`login_hint`、`acr_values` | 强制或跳过询问用户、要求最近登录过、预先填好用户名、要求更强的方式（升级认证） |
| 可选的 `kc_idp_hint` | Keycloak 专用：直接跳到某个外部登录提供方 |

从发现文档里读端点地址，而不是把它们写死在代码里（[[sso-and-keycloak_zh#6. 端点|VI-H-02 Keycloak 端点]]）。

### 4.2 Keycloak 认证用户（A5–A8）

由领域的 *browser* 流程来决定：有效的 SSO cookie 意味着重用会话；否则用户输入密码，并按流程的设置输入一次性验证码或使用通行密钥。Keycloak 用自己的数据库检查密码，或者通过 LDAP 交给 FreeIPA 检查（以这个用户的身份登录一次 LDAP），或者接受 Kerberos 票据（SPNEGO），或者交给另一个 IdP（代理，brokering）。然后它创建或重用自己的 SSO 会话，并用一个只有 `auth.example.org` 能读取的 cookie 来记录。**应用永远拿不到密码。**

### 4.3 授权码返回（A9–A10）

```text
https://portal.example.org/callback?state=<random_state>
    &session_state=<sso_session_id>
    &iss=https%3A%2F%2Fauth.example.org%2Frealms%2Fhpc
    &code=<authorization_code>
```

- 授权码的有效期很短（Keycloak“Client login timeout”，1 分钟），并且**只能用一次**；提交两次就会被拒绝，已经用它换出来的令牌也会被吊销。
- `iss`（RFC 9207）让一个信任多个签发者的客户端能识别混淆签发者的攻击（mix-up 攻击）。
- 如果登录失败或被取消，回复里带的是 `error`（`access_denied`、`login_required`）和 `state`，而不是 `code`。

### 4.4 用授权码兑换令牌（A11–A13）

后端检查 `state` 和 `iss`，然后通过 TLS 直接调用令牌端点，以机密客户端的身份证明自己是谁：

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

Keycloak 检查：客户端是真的；授权码没用过、没过期、是发给这个客户端的；`redirect_uri` 和之前一样；`BASE64URL(SHA-256(code_verifier))` 等于存下的 challenge。有了 PKCE，被盗或被注入的授权码，没有 verifier 就毫无用处。公开客户端只发送 `client_id`，靠 PKCE 保护。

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

`expires_in` 300 秒是 Keycloak 访问令牌的默认有效期；`refresh_expires_in` 取决于 SSO 会话的空闲超时（30 分钟）。所有有效期见[[sso-and-keycloak_zh#3. 会话与令牌的生命周期|VI-H-02 生命周期]]。

### 4.5 验证 ID 令牌并建立本地会话（A14–A15）

在信任 ID 令牌之前（OIDC Core §3.1.3.7）：

1. 如果是加密的，先解密。
2. `iss` 与发现文档中的签发者完全相同（`https://auth.example.org/realms/hpc`）。
3. `aud` 包含 `client_id`；有多个受众时，`azp` 必须存在并等于 `client_id`。
4. 签名用 `kid` 指定的 JWKS 密钥验证通过，算法在允许列表内（见第 6 节）。
5. `exp` 在未来，`iat` 是最近的（允许时钟稍微有点偏差）。
6. `nonce` 等于保存的值。
7. 如果请求了 `max_age` 或 `acr_values`，检查 `auth_time` 和 `acr`。

然后应用用 **`(iss, sub)`** 识别这个用户（原因见 [[sso-and-keycloak_zh#7. 应用自己的用户记录|VI-H-02 单点登录与 Keycloak §7]]），创建一个**新的**会话 ID（这样攻击者就没法预先种下一个，也就是会话固定），把令牌留在服务器上，只给浏览器一个随机 ID：

```http
Set-Cookie: __Host-portal_session=<random_id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

从 IdP 整页跳回来时还必须带上的 cookie（比如登录前存 state 的那个），要用 `SameSite=Lax` 而不是 `Strict`；`__Host-` 前缀能防止子域覆盖这个 cookie。

### 4.6 调用 API 与 UserInfo（A16–A18）

后端发送 `Authorization: Bearer <access_token>`；API 自己检查令牌（第 6 节），再按范围、角色和自己的规则决定：令牌不对或过期返回 `401`，缺范围或角色返回 `403`。在 Keycloak 里，API 只有通过 *Audience* 映射器或为它专门做的客户端范围，才会出现在 `aud` 里；默认的 `aud` 往往只有 `account`。用访问令牌请求 `GET …/protocol/openid-connect/userinfo` 会返回当前的声明；它的 `sub` 必须等于 ID 令牌的 `sub`。

### 4.7 刷新（A25）

```http
POST /realms/hpc/protocol/openid-connect/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=refresh_token&refresh_token=<refresh_token>
```

Keycloak 的普通刷新令牌只在 SSO 会话仍然有效时可用，每刷新一次，空闲计时就重新开始。每次使用都更换令牌并检测重复使用的功能（“Revoke Refresh Token”）默认关闭。`offline_access` 令牌在 SSO 会话结束后仍然有效。令牌可以在吊销端点上吊销（RFC 7009）。

### 4.8 登出（A26–A27）

| 机制 | 效果 |
|---|---|
| 本地登出 | 应用结束自己的会话；SSO 会话和其他应用不受影响 |
| 由应用发起的登出（RP-initiated） | 重定向到 `…/logout?id_token_hint=<id_token>&post_logout_redirect_uri=<uri>`；Keycloak 结束 SSO 会话（没有 hint 时会请用户确认） |
| 后端通道登出 | Keycloak 把签了名的 `logout_token`（`sid`、`sub`）POST 到每个客户端登记的地址；在服务器上运行的应用**推荐**用它 |
| 前端通道登出 | 隐藏的 iframe 加载每个客户端的登出地址；浏览器拦截第三方 cookie 时就不可靠 |

自包含的访问令牌（所有信息都在令牌本身里）一旦签发，在 `exp` 之前都有效，除非 API 每次都向 Keycloak 查询（内省）。

### 4.9 其他类型的客户端

- **单页应用**是公开客户端；推荐的模式是 Backend-for-Frontend：一个小型的服务器端组件以机密客户端的身份运行这个流程，不让 JavaScript 接触令牌。
- **桌面和命令行应用**用带 PKCE 的授权码流程，重定向到本机或一个声明过的 HTTPS 地址（RFC 8252），或者用**设备授权**。在 HPC 登录节点上，命令行工具向 `…/protocol/openid-connect/auth/device` 发 POST，给用户显示 `verification_uri` 和 `user_code`，然后用 `grant_type=urn:ietf:params:oauth:grant-type:device_code` 反复轮询令牌端点，直到用户在浏览器里同意。
- 没有用户的**服务**用客户端凭据；令牌代表客户端的服务账户。

## 5. JWT：令牌格式

JWT（RFC 7519，常读作 “jot”）是一组紧凑的声明（claims），就像一份签了名的凭证。

### 5.1 三段内容，谁都能读

JWT 要么是 **JWS**（签名或用 MAC 保护；三段），要么是 **JWE**（加密；五段）。签名的形式：

```text
BASE64URL(Header) . BASE64URL(Payload) . BASE64URL(Signature)
Signature = Sign( private_key, ASCII( BASE64URL(Header) + "." + BASE64URL(Payload) ) )
```

```json
{ "alg": "RS256", "typ": "JWT", "kid": "<key id>" }
```

头部和载荷只是**换了一种写法（编码），并没有加密**：拿到令牌的人都能读，就像明信片。绝不要把密码、秘密或用不着的个人数据放进声明，也不要把令牌写进日志。签名让任何有公钥的人都能检查头部和载荷确实来自密钥的所有者、而且没被改过（[[cryptography-fundamentals_zh|VI-A-02 数字签名]]）。

### 5.2 ID 令牌和访问令牌示例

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

同一次登录获得的访问令牌，带着 Keycloak 的角色和组结构：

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

### 5.3 各个声明的含义

| 声明 | 含义 |
|---|---|
| `iss` | 签发者；必须和预期的地址完全一致 |
| `sub` | 主体；在签发者内唯一，永远不会再分配给别人 |
| `aud` | 给谁用的：`client_id`（ID 令牌）或 API（访问令牌）；一个字符串或一个列表 |
| `exp` / `iat` / `nbf` | 到期时间 / 签发时间 / 在此之前无效 |
| `jti` | 唯一的令牌 ID（发现重复使用、吊销列表） |
| `auth_time` | 用户真正登录的时间（有 SSO 时早于 `iat`） |
| `nonce` | 原样送回的请求 nonce（ID 令牌） |
| `azp` | 被授权方：令牌签发给的客户端 |
| `sid` | SSO 会话 ID；后端通道登出使用 |
| `acr` / `amr` | 登录有多强 / 用了哪些方式 |
| `at_hash` | 访问令牌的哈希，把它和 ID 令牌绑在一起（只在部分流程里需要） |
| `scope` | 给出的范围（访问令牌） |
| `typ`（声明） | Keycloak 的令牌种类：`ID`、`Bearer`、`Refresh`、`Offline`；API 拒绝 `Bearer` 以外的所有类型 |
| `preferred_username` | 可能会变，也不保证唯一：**绝不要把它用作主键** |
| `email`、`email_verified` | 邮箱地址，以及 IdP 有没有核实过它 |
| `realm_access.roles`、`resource_access.<client>.roles` | Keycloak 的领域角色和客户端角色 |
| `groups` | 只有配了 *Group Membership* 映射器才有（如果打开了“Full group path”，是 `/researchers` 这样的完整路径） |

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

Keycloak 用领域当前的公钥/私钥对签名（默认 RS256；也可以设成 ES256、PS256 等）。检查方通过发现文档里的 `jwks_uri` 找到 JWKS（公开发布的公钥列表），再按 `kid` 选出密钥。更换密钥期间新旧密钥一起发布，所以检查方碰到不认识的 `kid` 时会重新获取一次 JWKS（但不能太频繁）。这个 JWKS 和 TLS 信任**毫无关系**：让客户端通过 HTTPS 连上 `auth.example.org` 的 CA 证书包（[[tls-handshake-and-verification_zh|VI-B-01 TLS]]），和 JWKS 里的签名密钥，是你要信任的两样不同的东西。

资源服务器按这个顺序检查每个令牌（RFC 8725，JWT 最佳实践）：

1. 只接受批准名单上的算法。绝不接受 `alg: none`；对本该是公钥/私钥对的密钥，绝不接受 HMAC（HS256）（算法混淆）。
2. 按 `kid` 从受信任的 JWKS 里选出密钥，检查签名。
3. 检查 `iss`、`aud`（API 自己的名字）、允许时钟稍有偏差的 `exp`/`nbf`，以及令牌类型。
4. 这之后才决定允许什么：范围、角色、组、资源规则。

**读懂 JWT 不等于检查过它。**把载荷里的 `student` 改成 `admin`，签名就无法通过验证了，但只有真正去检查的接收方才会发现。

用缓存的密钥在本地检查令牌，可以避免每个请求都查询 Keycloak，代价是：**吊销不是立刻生效的**。已经登出或被停用的用户，访问令牌在 `exp` 之前仍然有效。短有效期、内省（已吊销的令牌返回 `active: false`）或不透明的字符串令牌能弥补这个缺口；收回访问需要多久的全貌见[[identity-across-kubernetes-hpc-cephfs_zh#9. 撤销访问与吊销延迟|VI-I-03 撤销访问]]。

## 7. 参考资料

- OAuth 2.0：[RFC 6749](https://www.rfc-editor.org/rfc/rfc6749)、[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)（持有者令牌）、[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)（安全最佳实践）、[RFC 7636](https://www.rfc-editor.org/rfc/rfc7636)（PKCE）、[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)（吊销）、[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662)（内省）、[RFC 8414](https://www.rfc-editor.org/rfc/rfc8414)（元数据）、[RFC 8252](https://www.rfc-editor.org/rfc/rfc8252)（原生应用）、[RFC 8628](https://www.rfc-editor.org/rfc/rfc8628)（设备授权）、[RFC 8693](https://www.rfc-editor.org/rfc/rfc8693)（令牌交换）、[RFC 9126](https://www.rfc-editor.org/rfc/rfc9126)（PAR）、[RFC 9207](https://www.rfc-editor.org/rfc/rfc9207)（签发者标识）、[RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)（DPoP）。
- JWT：[RFC 7519](https://www.rfc-editor.org/rfc/rfc7519)、[RFC 8725](https://www.rfc-editor.org/rfc/rfc8725)（最佳实践）、[RFC 9068](https://www.rfc-editor.org/rfc/rfc9068)（JWT 访问令牌）。
- OpenID Connect：[Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)、[Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html)、[RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)、[Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)。
- Keycloak：[用 OIDC 保护应用](https://www.keycloak.org/securing-apps/oidc-layers)。
