---
title: "VI.G.24 Kerberos 与 LDAP"
unlisted: true
permalink: ldap/ldap_kerberos_zh
---

[[ldap-kerberos_en|VI.G.24 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

Kerberos 和 LDAP 是一对搭档：一个发票据，一个存数据。本篇讲票据怎样代替密码、一台服务器怎样身兼两职、怎样用 Kerberos 票据绑定 LDAP、浏览器怎样经 SPNEGO 免密登录，以及 Kerberos 出问题时先查什么。

## 1. 用票据代替密码

Kerberos 解决的是“只输一次密码”：登录时向 KDC（密钥分发中心）换一张票据授权票据（TGT），之后访问文件服务器、数据库、网站时，用它去换各服务的服务票据，密码不再出现在网络上。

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

完整的交换过程，包括 AS 和 TGS 两步、keytab 和票据有效期，见[[freeipa-ldap-and-kerberos_zh#10. Kerberos 要点|VI.E.07 FreeIPA 的 LDAP 与 Kerberos 第 10 节]]，那里以 FreeIPA 为例。

## 2. 一台服务器两个角色

AD 的域控既是 LDAP 服务器也是 KDC：账号、由密码派生的密钥、服务主体名称（SPN）都存在目录里，KDC 从这里读。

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
| AD | 一台域控同时提供两者 |
| FreeIPA | 同样的组合（见[[ldap-implementations_zh#4. FreeIPA 与完整的身份系统\|VI.G.04 实现 §4]]） |
| 单独部署的 MIT Kerberos | 可以用 LDAP 做存储后端 |

## 3. 用 Kerberos 绑定 LDAP

拿到票据的客户端可以用 SASL GSSAPI 绑定 LDAP，不传密码（见[[ldap-security_zh#2. 认证与绑定方式|VI.G.10 安全 §2]]）。例如先拿票据，再用 `-Y GSSAPI` 加上平常的起点、过滤器和属性去搜索：

```bash
kinit zhangsan
ldapsearch -Y GSSAPI -H ldap://dc01.corp.example.com …
```

## 4. 浏览器免密登录 SPNEGO

内网网站开启 SPNEGO（HTTP Negotiate）后，已登录域的电脑打开网页会自动用票据完成认证。Keycloak、Apache、IIS 都支持；Keycloak 的设置见[[ldap-identity-providers_zh#3. Keycloak 接 LDAP 的关键设置|VI.G.23 身份提供方 §3]]。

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

排错时先查三样：

| 检查项 | 要求 |
|---|---|
| 时钟 | 客户端和服务器时钟相差不能超过 5 分钟 |
| DNS | 正向和反向解析都要对 |
| SPN | 不能缺，也不能重复 |

为什么时钟和 DNS 如此重要，见[[freeipa-ldap-and-kerberos_zh#11.7 为什么 DNS 和时间很重要|VI.E.07 FreeIPA 的 LDAP 与 Kerberos 第 11.7 节]]。
