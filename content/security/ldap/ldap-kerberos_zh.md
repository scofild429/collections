---
title: "VI-G-23 Kerberos 与 LDAP"
unlisted: true
permalink: ldap/ldap_kerberos_zh
---

[[ldap-kerberos_en|VI-G-23 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

**Kerberos** 和 LDAP 是一对搭档：Kerberos 发证明你是谁的票据，LDAP 存放关于人和组的信息。这一篇讲票据怎样代替密码、一台服务器怎样同时承担两个角色、怎样用 Kerberos 票据登录 LDAP、浏览器怎样不用密码就让你登录（靠 **SPNEGO**），以及 Kerberos 出问题时先查什么。

## 1. 用票据代替密码

Kerberos 让你只输一次密码。登录时，你的电脑用密码向 **KDC**（Key Distribution Center，密钥分发中心）换一张 **票据授权票据**（ticket-granting ticket，TGT），有点像在音乐节入口换一个当天有效的手环。之后要访问文件服务器、数据库或网站，它再用 TGT 换一张只给那个服务用的票据。你的密码再也不会在网络上传。

```mermaid
sequenceDiagram
  participant C as 客户端
  participant K as KDC
  participant S as 服务
  C->>K: ① 登录一次
  K-->>C: 票据授权票据（TGT）
  C->>K: ② 用 TGT 换服务票据
  K-->>C: 这个服务的服务票据
  C->>S: ③ 出示服务票据
  S-->>C: 允许访问，不传密码
```

完整的交换过程，包括 AS 和 TGS 两步、keytab 和票据有效期，见[[freeipa-ldap-and-kerberos_zh#10. Kerberos 要点|VI-E-07 FreeIPA 的 LDAP 与 Kerberos 第 10 节]]，那里以 FreeIPA 为例。

## 2. 一台服务器两个角色

Active Directory（AD）的域控制器既是 LDAP 服务器，又是 KDC。账号、由密码生成的密钥，以及服务的名字（服务主体名称，SPN）都存在目录里，KDC 从那里读。

```mermaid
flowchart LR
  subgraph DC["AD 域控"]
    KDC["KDC<br/>签发票据"] -- "读取" --> D[("目录<br/>账号、由密码派生的密钥、SPN")]
    LS["LDAP 服务器<br/>响应搜索和绑定"] --- D
  end
  C1["申请票据的客户端"] --> KDC
  C2["用 LDAP 的应用"] --> LS
```

| 产品 | LDAP 和 KDC |
|---|---|
| Active Directory | 一台域控制器同时提供两者 |
| FreeIPA | 同样的组合（见[[ldap-implementations_zh#4. FreeIPA 与完整的身份系统\|VI-G-04 实现 §4]]） |
| 单独搭建的 MIT Kerberos | 可以用 LDAP 存它的数据 |

## 3. 用 Kerberos 绑定 LDAP

已经有票据的电脑可以用 SASL GSSAPI 登录 LDAP（bind），不用发送密码（见[[ldap-security_zh#2. 认证与绑定方式|VI-G-10 安全 §2]]）。例如先拿一张票据，再用 `-Y GSSAPI` 加上平常的起点（base）、过滤器和属性去搜索：

```bash
kinit zhangsan
ldapsearch -Y GSSAPI -H ldap://dc01.corp.example.com …
```

## 4. 浏览器免密登录 SPNEGO

公司内部的网站打开 SPNEGO（HTTP Negotiate）后，已经登录到域的电脑一打开网页，就会用票据证明你是谁，不会弹出密码框。Keycloak、Apache 和 IIS 都支持；Keycloak 的设置见[[ldap-identity-providers_zh#3. Keycloak 接 LDAP 的关键设置|VI-G-22 身份提供方 §3]]。

```mermaid
sequenceDiagram
  participant B as 域内电脑上的浏览器
  participant W as 内网网站
  participant K as KDC
  B->>W: ① 请求网页
  W-->>B: ② 401，WWW-Authenticate: Negotiate
  B->>K: ③ 申请这个网站的服务票据
  K-->>B: 服务票据
  B->>W: ④ 再次请求，Authorization: Negotiate 带上票据
  W-->>B: ⑤ 返回网页，已登录
```

## 5. 排错

先检查这三项：

| 检查什么 | 要求 |
|---|---|
| 时钟 | 你的电脑和服务器的时钟相差不能超过 5 分钟 |
| DNS | 用名字能查到 IP，用 IP 也能查回名字；正向和反向都要正确 |
| SPN | 服务名必须存在，而且不能注册两次 |

为什么时钟和 DNS 这么重要，见[[freeipa-ldap-and-kerberos_zh#11.7 为什么 DNS 和时间很重要|VI-E-07 FreeIPA 的 LDAP 与 Kerberos 第 11.7 节]]。
