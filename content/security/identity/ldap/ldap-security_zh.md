---
title: "VI.G.10 LDAP 安全：认证、加密、密码与访问控制"
unlisted: true
permalink: ldap/ldap_security_zh
---

[[ldap-security_en|VI.G.10 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

LDAP 的认证和加密有标准，授权（谁能读、谁能改什么）则由各家自定。本篇介绍几种绑定方式、让很多 LDAP 登录出事的空密码陷阱、传输加密、密码的存储与策略，以及 OpenLDAP、389 DS 和 AD 怎样写访问控制规则。

## 1. 哪些有标准

| 部分 | 回答的问题 | 有没有标准 | 章节 |
|---|---|---|---|
| 认证 | 你是谁？ | 有：匿名、简单绑定和 SASL 绑定（RFC 4513） | §2、§3 |
| 加密 | 别人能不能看到通信内容？ | 有：TLS，用 LDAPS 或 StartTLS | §4 |
| 密码存储与策略 | 密码怎么存、怎么锁定和过期？ | 只有一部分：OpenLDAP 和 389 DS 用的密码策略至今仍是草案 | §5 |
| 授权 | 谁能读、谁能改什么？ | 没有：IETF 曾起草统一的访问控制模型，最终没有成为标准 | §6 |

一条连接按顺序经过这几部分：第 ① 步见 §4，第 ② 步见 §2 和 §3，第 ③ 步见 §6。

```mermaid
sequenceDiagram
  participant C as 客户端
  participant S as LDAP 服务器
  C->>S: ① 建立 TLS，用 LDAPS 或 StartTLS
  C->>S: ② 用 DN 和密码 Bind
  S-->>C: 这条连接从此是这个身份
  C->>S: ③ Search 或 Modify
  S-->>C: 只给访问规则允许的内容
```

## 2. 认证与绑定方式

认证靠 Bind 操作完成，它给当前连接确认身份（见[[ldap-protocol_zh#3. 连接状态、StartTLS 与断开通知|VI.G.06 协议 §3]]）。绑定分三类：

| 方式 | 客户端发送什么 | 说明 |
|---|---|---|
| 匿名 | 不带 DN 和密码 | 很多公司已经禁用，或者只允许匿名读 RootDSE |
| 简单绑定 | DN + 密码 | 最常用。密码原样发给服务器，所以必须在 TLS 里做（见 §4） |
| SASL | 看具体机制 | 可插拔的认证框架，应用集成一般用不到 |

绑定名因服务器而异：AD 还接受 `zhangsan@corp.example.com`（UPN）和 `CORP\zhangsan` 作为绑定名；OpenLDAP 等只认完整 DN。应用怎样从用户名得到用来绑定的 DN，见[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI.G.17 接入应用 §2]]；简单绑定请求的逐字节解析见[[ldap-protocol_zh#1. 逐字节看一次绑定请求|VI.G.06 协议 §1]]。

常见的 SASL 机制：

| 机制 | 凭什么认证 | 带来什么 |
|---|---|---|
| GSSAPI | Kerberos 票据 | Windows 域里不用再输密码（见[[ldap-kerberos_zh#3. 用 Kerberos 绑定 LDAP\|VI.G.24 Kerberos §3]]） |
| EXTERNAL | TLS 客户端证书 | 用证书代替密码登录 |
| SCRAM | 挑战与应答 | 网络上不传明文密码 |

## 3. 空密码陷阱

> [!warning] LDAP 登录里最危险的一个细节
> 带 DN、但密码为空的 Bind 在协议里叫“未认证绑定”，得到的是匿名身份。不少服务器（包括默认配置的 AD）会对它返回成功。如果代码只判断 Bind 是否成功，任何人留空密码就能登录任何账号。调用 Bind 之前，先拒绝空密码。

这项检查要放在登录的最前面，早于任何 LDAP 调用：

```mermaid
flowchart TD
  IN["登录表单提交的<br/>用户名和密码"] --> E{"密码为空？"}
  E -- "是" --> NO["直接拒绝登录<br/>不连 LDAP"]
  E -- "否" --> B["用用户的 DN 和密码 Bind"]
  B -- "成功" --> OK["登录成功"]
  B -- "invalidCredentials（49）" --> FAIL["用户名或密码错误"]
```

[[ldap-code-examples_zh|VI.G.18 代码示例]]里的三段程序都做了这项检查；它也是[[ldap-go-live-checklist_zh#1. 认证相关|VI.G.20 上线检查清单 §1]]的第一条。

## 4. 传输加密

| 方式 | 原理 | 端口 |
|---|---|---|
| LDAPS | 连接一建立就是 TLS | 636 |
| StartTLS | 用扩展操作把明文连接升级为 TLS（见[[ldap-protocol_zh#3. 连接状态、StartTLS 与断开通知\|VI.G.06 协议 §3]]） | 389 |
| SASL 签名和加密（AD） | AD 还能用 SASL 的签名和加密层保护明文端口 | 389 |

微软在 2020 年前后发布安全公告，推动各家启用 LDAP 签名和通道绑定，防范中间人和中继攻击。全部端口见[[ldap-protocol_zh#5. 端口|VI.G.06 协议 §5]]。

加密要起作用，客户端必须校验服务器证书：

- 不校验证书等于没加密：中间人可以冒充 LDAP 服务器收集密码。
- 公司内部 CA 签发的证书，要把 CA 加进应用的信任库，不要关掉校验。
- 有的库默认不校验，比如 Python 的 ldap3，要显式打开（见[[ldap-code-examples_zh#1. Python 与 ldap3|VI.G.18 代码示例 §1]]）。
- macOS 自带的 `ldapsearch` 用系统钥匙串判断证书是否可信（见[[ldap-exploring-a-directory_zh#7. macOS 上的 TLS|VI.G.19 动手探索 §7]]）。

TLS 客户端在每次连接时检查什么，见[[tls-handshake-and-verification_zh#3. 客户端在每次连接时检查什么|VI.B.01 TLS 握手与证书验证第 3 节]]；怎样用 `openssl s_client` 测试 LDAPS 或 StartTLS 端点，见[[tls-handshake-and-verification_zh#5. 测试 TLS 端点|VI.B.01 该篇第 5 节]]。

## 5. 密码存储与密码策略

| 服务器 | 密码存在哪里 | 能否经 LDAP 读出 |
|---|---|---|
| OpenLDAP | `userPassword` 存哈希，比如 `{SSHA}`；新版本可以用 `{ARGON2}` 等更强的算法 | 通常不能：访问规则（见 §6）会把它挡住 |
| AD | NT 哈希和 Kerberos 密钥存在 `unicodePwd` 等属性里 | 不能：任何人都无法通过 LDAP 读出 |

用户改自己的密码用 Password Modify 扩展操作（RFC 3062），见[[ldap-operations-and-search_zh#1. 全部操作|VI.G.14 操作与搜索 §1]]。在明文连接上改密码，服务器可能以 `unwillingToPerform`（53）拒绝。

锁定、过期、历史密码由密码策略控制：

| 服务器 | 机制 | 例子 |
|---|---|---|
| OpenLDAP、389 DS | draft-behera-ldap-password-policy 草案，通常叫 ppolicy | `pwdMaxFailure`、`pwdLockout`、`pwdMaxAge` 等属性 |
| AD | 域密码策略，加上细粒度密码策略 | 按域设置，或用细粒度策略按组设置 |

怎样判断账号是否被锁定、禁用或过期，见[[ldap-users-and-groups_zh#8. 账号状态|VI.G.16 用户与组 §8]]。

## 6. 授权与访问控制

拿一条规则来说：“服务账号能读 People 子树，用户能改自己的密码，其他人什么都看不到”。同一个意思，各家写法不同。

OpenLDAP 把规则写在 `cn=config` 里的 `olcAccess` 属性中：

```text
# OpenLDAP（cn=config 里的 olcAccess）
olcAccess: {0}to attrs=userPassword
  by self write
  by anonymous auth
  by * none
olcAccess: {1}to dn.subtree="ou=People,dc=example,dc=com"
  by dn.exact="cn=svc-myapp,ou=Services,dc=example,dc=com" read
  by self read
  by * none
```

| 这一行 | 意思 |
|---|---|
| `{0}to attrs=userPassword` | 第 0 条规则管密码属性 |
| `by self write` | 用户能改自己的密码 |
| `by anonymous auth` | 匿名连接只能拿密码做认证，也就是 Bind |
| `{1}to dn.subtree="ou=People,…"` | 第 1 条规则管 `ou=People` 下面的所有条目 |
| `by dn.exact="cn=svc-myapp,…" read` | 服务账号可读 |
| `by self read` | 用户能读自己的条目 |
| `by * none` | 其他人什么权限都没有 |

389 DS 把规则写成条目上的 `aci` 属性：

```text
# 389 DS（写在条目上的 aci 属性）
aci: (targetattr="cn || mail || uid")(version 3.0; acl "svc-myapp read";
  allow (read, search, compare)
  userdn="ldap:///cn=svc-myapp,ou=Services,dc=example,dc=com";)
```

AD 没有文本形式的规则：每个对象带一个安全描述符，里面是访问控制项（ACE），通常用“委派控制”向导或 PowerShell 设置。

| 服务器 | 规则放在哪里 | 形式 |
|---|---|---|
| OpenLDAP | `cn=config` 里的 `olcAccess` | 文本规则，按编号顺序检查 |
| 389 DS | 条目上的 `aci` 属性 | 文本规则，作用于所在条目及其下级条目 |
| AD | 每个对象上的安全描述符 | ACE，用“委派控制”向导或 PowerShell 编辑 |

IETF 曾经起草统一的 LDAP 访问控制模型，最终没有成为标准，所以换一种服务器，权限规则就得重写（见[[ldap-design-principles_zh#4. 留下的问题|VI.G.05 设计 §4]]）。服务账号权限不够时，操作返回 `insufficientAccessRights`（50）；没有权限看到的条目，可能表现为 `noSuchObject`（32），见[[ldap-operations-and-search_zh#5. 结果码|VI.G.14 操作与搜索 §5]]。
