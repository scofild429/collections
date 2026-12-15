---
title: "VI-G-10 LDAP 安全"
unlisted: true
permalink: ldap/ldap_security_zh
---

[[ldap-security_en|VI-G-10 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

在 LDAP 里，检查你是谁（**认证**，authentication）和给连接加密，都遵循一个共同的标准。决定谁能读、谁能改什么（**授权**，authorization）却没有共同标准：每个产品各有一套。这一篇讲几种登录（bind）方式、让很多 LDAP 登录出问题的空密码陷阱、给连接加密、密码怎样存以及有哪些规则，还有 OpenLDAP、389 DS 和 Active Directory（AD）里访问规则怎么写。

## 1. 哪些有标准

| 部分 | 回答的问题 | 有没有标准 | 章节 |
|---|---|---|---|
| 认证 | 你是谁？ | 有：匿名、简单和 SASL 三种绑定（RFC 4513） | §2、§3 |
| 加密 | 别人能读到流量吗？ | 有：TLS，经由 LDAPS 或 StartTLS | §4 |
| 密码存储和规则 | 密码怎样保存、锁定和过期？ | 只有一部分：OpenLDAP 和 389 DS 用的密码规则至今还是草案 | §5 |
| 授权 | 谁能读、谁能改什么？ | 没有：IETF 起草过一个通用的访问规则模型，但始终没成为标准 | §6 |

一条连接按顺序经过这几部分。第 ① 步在 §4 讲，第 ② 步在 §2 和 §3，第 ③ 步在 §6。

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

你用 Bind 操作登录，它确定你在这条连接上是谁（[[ldap-protocol_zh#3. 连接状态、StartTLS 与断开通知|VI-G-06 协议 §3]]）。绑定有三种。

| 方式 | 程序发送什么 | 说明 |
|---|---|---|
| 匿名 | 没有 DN，也没有密码 | 很多公司已经把它关了，或者只让匿名用户读 RootDSE。 |
| 简单绑定 | 一个 DN 和一个密码 | 最常用的方式。密码原样到达服务器，所以简单绑定必须始终在 TLS 里做（§4）。 |
| SASL | 所选方式需要什么就发什么 | 一个可以插进其他登录方式的框架。接入应用很少用到它。 |

登录名取决于服务器。AD 还接受 `zhangsan@corp.example.com`（UPN）和 `CORP\zhangsan`；OpenLDAP 和大多数其他服务器只接受完整的 DN。应用怎样把用户名变成用来登录的 DN，见[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI-G-16 接入应用 §2]]；简单绑定请求的每个字节怎样解读，见[[ldap-protocol_zh#1. 逐字节看一次绑定请求|VI-G-06 协议 §1]]。

常见的 SASL 方式：

| 方式 | 靠什么 | 给你带来什么 |
|---|---|---|
| GSSAPI | 一张 Kerberos 票据 | 在 Windows 域里，用户不用再输一次密码（[[ldap-kerberos_zh#3. 用 Kerberos 绑定 LDAP\|VI-G-23 Kerberos §3]]） |
| EXTERNAL | 用户这一端的 TLS 证书 | 用证书代替密码登录 |
| SCRAM | 一问一答，像对暗号 | 明文密码从不在网络上传输 |

## 3. 空密码陷阱

> [!warning] LDAP 登录里最危险的一个细节
> 带着 DN、但密码为空的 Bind，在协议里叫“未认证绑定”（*unauthenticated bind*），它会让这条连接变成匿名的。很多服务器，包括默认设置下的 AD，都把它报告为成功。如果代码只看 Bind 有没有成功，任何人只要把密码留空，就能以任何账号登录。在调用 Bind 之前就拒绝空密码。

这项检查放在登录的最开头，在任何 LDAP 调用之前：

```mermaid
flowchart TD
  IN["登录表单提交的<br/>用户名和密码"] --> E{"密码为空？"}
  E -- "是" --> NO["直接拒绝登录<br/>不连 LDAP"]
  E -- "否" --> B["用用户的 DN 和密码 Bind"]
  B -- "成功" --> OK["登录成功"]
  B -- "invalidCredentials（49）" --> FAIL["用户名或密码错误"]
```

[[ldap-code-examples_zh|VI-G-17 代码示例]]里的三个程序都做了这项检查，它也是[[ldap-go-live-checklist_zh#1. 认证相关|VI-G-19 上线检查清单 §1]]的第一条。

## 4. 传输加密

| 方式 | 怎么工作 | 端口 |
|---|---|---|
| LDAPS | 从第一个字节起，连接就是加密的（TLS） | 636 |
| StartTLS | 用一个扩展操作把没加密的连接切换成 TLS（[[ldap-protocol_zh#3. 连接状态、StartTLS 与断开通知\|VI-G-06 协议 §3]]） | 389 |
| SASL 签名和加密（AD） | AD 还能用 SASL 的签名和加密层来保护没加密的端口 | 389 |

2020 年前后，微软发了一份安全公告，推动大家打开 LDAP 签名和通道绑定，以防范中间人攻击，以及把登录转发出去的攻击（中继攻击，relay attack）。全部 LDAP 端口列在[[ldap-protocol_zh#5. 端口|VI-G-06 协议 §5]]。

加密只有在程序检查了服务器证书时才有用，就像你要核对身份证上的信息，而不只是确认对方有一张：

- 不检查证书，连接就跟没加密差不多：中间的人可以假扮 LDAP 服务器收集密码。
- 如果证书是公司自己的 CA 签发的，把这个 CA 加进应用信任的 CA 名单，而不是关掉检查。
- 有些库默认不检查。Python 的 ldap3 就是一个，你得自己把检查打开（[[ldap-code-examples_zh#1. Python 与 ldap3|VI-G-17 代码示例 §1]]）。
- macOS 自带的 `ldapsearch` 用系统钥匙串来检查证书（[[ldap-exploring-a-directory_zh#7. macOS 上的 TLS|VI-G-18 动手探索 §7]]）。

TLS 程序在每次连接时检查什么，见[[tls-handshake-and-verification_zh#3. 客户端在每次连接时检查什么|VI-B-01 TLS 握手与证书验证第 3 节]]；怎样用 `openssl s_client` 测试 LDAPS 或 StartTLS 端点，见[[tls-handshake-and-verification_zh#5. 测试 TLS 端点|VI-B-01 该篇第 5 节]]。

## 5. 密码存储与密码策略

| 服务器 | 密码存在哪里 | 能经 LDAP 读出来吗？ |
|---|---|---|
| OpenLDAP | `userPassword` 存一种单向打乱后的形式（哈希），比如 `{SSHA}`；新版本可以用 `{ARGON2}` 这类更强的方案 | 通常不能：访问规则（§6）把它藏起来了 |
| AD | NT 哈希和 Kerberos 密钥，存在 `unicodePwd` 之类的属性里 | 不能：谁都没法经 LDAP 读出来 |

用户用 Password Modify 扩展操作（RFC 3062）改自己的密码，它列在[[ldap-operations-and-search_zh#1. 全部操作|VI-G-13 操作与搜索 §1]]。在没加密的连接上改密码，服务器可能以 `unwillingToPerform`（53）拒绝。

账号锁定、密码过期和“禁止重用旧密码”，由密码策略控制：

| 服务器 | 机制 | 属性或工具举例 |
|---|---|---|
| OpenLDAP、389 DS | draft-behera-ldap-password-policy 草案，通常叫 ppolicy | `pwdMaxFailure`、`pwdLockout`、`pwdMaxAge` 等属性 |
| AD | 域密码策略，加上细粒度密码策略 | 给整个域设置，或用细粒度策略按组设置 |

怎样看出一个账号是被锁定、停用还是过期了，见[[ldap-users-and-groups_zh#8. 账号状态|VI-G-15 用户与组 §8]]。

## 6. 授权与访问控制

以这样一条规则为例：“服务账号能读 People 分支，用户能改自己的密码，其他人什么都看不到”。每种服务器的写法都不一样。

OpenLDAP 把规则放在 `cn=config` 里的 `olcAccess` 属性中：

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
| `{0}to attrs=userPassword` | 第 0 条规则针对密码属性 |
| `by self write` | 用户能改自己的密码 |
| `by anonymous auth` | 匿名连接只能用密码来检查登录，也就是 Bind |
| `{1}to dn.subtree="ou=People,…"` | 第 1 条规则针对 `ou=People` 下面的所有条目 |
| `by dn.exact="cn=svc-myapp,…" read` | 服务账号可以读 |
| `by self read` | 用户能读自己的条目 |
| `by * none` | 其他人一点权限都没有 |

389 DS 把规则写成条目上的 `aci` 属性：

```text
# 389 DS（写在条目上的 aci 属性）
aci: (targetattr="cn || mail || uid")(version 3.0; acl "svc-myapp read";
  allow (read, search, compare)
  userdn="ldap:///cn=svc-myapp,ou=Services,dc=example,dc=com";)
```

AD 的规则没有文本形式。每个对象都带着一个安全描述符，里面包含访问控制项（ACE），通常用“委派控制”向导或 PowerShell 来设置。

| 服务器 | 规则放在哪里 | 形式 |
|---|---|---|
| OpenLDAP | `cn=config` 里的 `olcAccess` | 文本规则，按检查的先后编号 |
| 389 DS | 条目上的 `aci` 属性 | 文本规则，作用于它所在的条目和下面的所有条目 |
| AD | 每个对象上的安全描述符 | ACE，用“委派控制”向导或 PowerShell 编辑 |

IETF 起草过一个通用的 LDAP 访问规则模型，但它始终没成为标准。所以换到另一种服务器，就意味着重写权限规则（[[ldap-design-principles_zh#4. 留下的问题|VI-G-05 设计 §4]]）。服务账号不被允许做某件事时，操作会以 `insufficientAccessRights`（50）失败；它不被允许看到的条目，看上去可能像 `noSuchObject`（32）；见[[ldap-operations-and-search_zh#5. 结果码|VI-G-13 操作与搜索 §5]]。
