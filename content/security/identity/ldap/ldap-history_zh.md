---
title: "VI.G.03 LDAP 的历史"
unlisted: true
permalink: ldap/ldap_history_zh
---

[[ldap-history_en|VI.G.03 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

从 X.500 的全球电话簿，到今天企业身份的底座。LDAP 诞生于 1993 年，起初只是 X.500 目录的一个“轻量入口”；后来独立的 LDAP 服务器取代了 X.500 本身。三十多年里，它成了企业账号体系的公共语言；到了云时代，又退到幕后，成为身份平台背后的数据源。本篇沿着这条线讲下来；由此产生的各家产品见 [[ldap-implementations_zh|VI.G.04 实现与部署形态]]。

## 1. 五个时期一览

```mermaid
timeline
    title LDAP 的五个时期
    section X.500 时代 1988–1992
        1988 : X.500 第一版发布
        1991 : DAS、DIXIE 尝试轻量访问
    section LDAP 诞生 1993–1996
        1993 : RFC 1487 定义 LDAP
        1995 : RFC 1777，即 LDAPv2
        1996 : 密歇根大学团队加入 Netscape
    section LDAPv3 与商业化 1997–2005
        1997 : RFC 2251 定义 LDAPv3
        1998 : OpenLDAP 成立 : RFC 2307 让 Unix 账号进入 LDAP
        2000 : Windows 2000 带来 Active Directory
        2004 : Red Hat 收购 Netscape 目录服务器
    section 成熟与普及 2006–2013
        2006 : RFC 4510–4519 修订 LDAPv3
        2009 : 389 DS 改名 : FreeIPA、SSSD 成型
        2011 : OpenLDAP 推出 LMDB
        2012 : Samba 4 能当 AD 域控
    section 云与联合身份 2014 至今
        2014 : OpenID Connect 发布
        2015 : SCIM 2.0 发布
        2023 : Azure AD 更名 Entra ID : Ping 与 ForgeRock 合并
```

各个事件在哪里展开：

| 事件 | 详见 |
|---|---|
| X.500、DAS、DIXIE | 下文 §2 |
| RFC 1487、RFC 1777、加入 Netscape | 下文 §3 |
| LDAPv3 及其 2006 年的修订 | 下文 §4 |
| RFC 2307、SSSD | 下文 §5；配置见 [[ldap-linux-integration_zh\|VI.G.25 Linux 接入 LDAP]] |
| OpenLDAP、Active Directory、Red Hat 与 389 DS、FreeIPA、Samba 4、Ping 与 ForgeRock | [[ldap-implementations_zh\|VI.G.04 实现与部署形态]] |
| LMDB | [[ldap-storage-and-indexing_zh#1. 存储引擎\|VI.G.08 存储 §1]] |
| OpenID Connect、SCIM 2.0、Entra ID | 下文 §6 |

## 2. X.500 与它留下的数据模型

X.500 是一个宏大的全球目录设想，LDAP 继承了它的数据模型。1988 年，国际电信联盟（当时叫 CCITT）发布了 X.500 系列标准，ISO 随后发布了对应的标准。它设想一本覆盖全世界的电子电话簿：按国家、组织、部门一级级分下去，每个国家、每家公司运营自己那一段，合起来是一棵全球的树。

X.500 设计得很完整：客户端（DUA）用 DAP 协议访问服务器（DSA）；服务器之间用 DSP 互相转发请求，用 DISP 复制数据。问题在于它跑在完整的 OSI 七层协议栈上，实现复杂，对当时的 PC 和工作站来说太重了，而互联网很快选择了 TCP/IP。

于是 1991 年前后出现了几种“轻量访问”方案，例如 DAS（RFC 1202）和密歇根大学的 DIXIE（RFC 1249）：客户端用简单的 TCP 协议访问一个网关，由网关去说 DAP。LDAP 是这条思路的集大成者。

值得记住的是：LDAP 换掉的是访问协议，数据模型几乎原样保留。今天看到的 DN、objectClass，以及 c、o、ou、cn 这些缩写，都是 X.500 的遗产。早期的 DN 也按 X.500 的方式写成 `cn=张三,o=Example,c=CN`，后来才普遍改用基于域名的 `dc=example,dc=com`（RFC 2247，1998 年）。

| X.500 概念 | 含义 | 到了 LDAP |
|---|---|---|
| DIT、DN、RDN | 全球一棵树，用层级名字定位条目 | 原样保留 |
| 属性、objectClass | 条目的数据模型 | 原样保留，连 OID 都沿用 |
| DSA | 存数据的服务器 | 就是 LDAP 服务器 |
| DUA | 访问目录的客户端 | 就是 LDAP 客户端 |
| DAP | 客户端访问协议，跑在 OSI 协议栈上 | 被 LDAP 取代，直接跑在 TCP/IP 上 |
| DSP | 服务器之间转发请求（链接） | LDAP 更多用引用，让客户端自己去问（见[[ldap-distribution-and-replication_zh#2. 引用与链接\|VI.G.09 分布 §2]]） |
| DISP | 服务器之间复制数据 | LDAP 没有统一的复制标准，各家自己实现（见[[ldap-distribution-and-replication_zh#5. 各家怎样实现复制\|VI.G.09 分布 §5]]） |
| `c=CN`、`o=公司` | 按国家和组织命名 | 后来更常用 `dc=域名` 的写法 |

## 3. LDAP 的诞生

先做翻译网关，再做独立服务器。1993 年 7 月，Wengyik Yeong、Tim Howes 和 Steve Kille 发表 RFC 1487，定义了 LDAP。最初的设计很务实：客户端用 LDAP 通过 TCP 连到一个网关，网关把请求翻译成 DAP，再去访问真正的 X.500 服务器。客户端从此不用实现 OSI 协议栈。

密歇根大学的 Tim Howes 团队随后迈出了关键一步：既然客户端都只说 LDAP，何不让服务器直接用 LDAP 存取数据？他们做出的 slapd 自己存数据，不再依赖后面的 X.500。从这时起，LDAP 不再只是 X.500 的入口，而是一种独立的目录技术。

1995 年，RFC 1777 取代 RFC 1487，也就是通常说的 LDAPv2。1996 年，密歇根大学发布了最后一个版本 3.3，slapd 的核心开发者加入 Netscape，开始做商业目录服务器。

```mermaid
flowchart TB
  subgraph S1["第一步：网关"]
    direction LR
    C1["客户端"] -->|"LDAP / TCP"| G["ldapd 网关"] -->|"DAP / OSI"| X["X.500 服务器"]
  end
  subgraph S2["第二步：独立服务器"]
    direction LR
    C2["客户端"] -->|"LDAP / TCP"| SL["slapd<br/>自己存数据"]
  end
  S1 ~~~ S2
```

这个转变决定了 LDAP 后来的样子：数据模型来自 X.500，协议和实现却完全属于互联网世界。今天说“LDAP 服务器”，指的就是这种独立的目录服务器。

## 4. LDAPv3 的扩展设计

LDAPv3 为扩展而设计，所以一直用到今天。1997 年 12 月发布的 RFC 2251 定义了 LDAPv3。和 v2 相比，最重要的变化是给协议留了扩展口：任何操作都可以附加“控制”，可以定义新的“扩展操作”，认证可以接入 SASL，服务器还要公开自己的 schema 和能力。各家因此能在不改协议的前提下加功能，这正是 LDAPv3 能用近三十年的原因。

2006 年，IETF 把散落在十几份文档里的 LDAPv3 规范整理修订为 RFC 4510–4519，修正了歧义，加强了安全要求。LDAPv2 则在 2003 年被 RFC 3494 列为“历史”状态，不再推荐使用。

| LDAPv3 新增 | 作用 | 例子 | 详见 |
|---|---|---|---|
| 控制（control） | 给已有操作加参数 | 分页、排序、代理授权 | [[ldap-protocol_zh#4. 控制与扩展操作\|VI.G.06 协议 §4]] |
| 扩展操作 | 定义全新的操作 | StartTLS、改密码、Who am I | [[ldap-protocol_zh#4. 控制与扩展操作\|VI.G.06 协议 §4]] |
| SASL 认证 | 接入任意认证机制 | Kerberos（GSSAPI）、客户端证书 | [[ldap-security_zh#2. 认证与绑定方式\|VI.G.10 安全 §2]] |
| 引用（referral） | 把请求指向别的服务器 | 跨分区、跨域的目录 | [[ldap-distribution-and-replication_zh#2. 引用与链接\|VI.G.09 分布 §2]] |
| schema 公开 | 客户端能读出服务器的 schema | RootDSE 里的 `subschemaSubentry` | [[ldap-schema-and-oids_zh#3. 服务器在哪里公开 schema\|VI.G.07 Schema §3]] |
| UTF-8 | 字符串统一用 UTF-8 | 中文姓名、中文部门 | [[ldap-data-model_zh#6. LDIF\|VI.G.13 数据模型 §6]] |

## 5. Unix 与 Linux 账号的演进

从 NIS 到 LDAP，再到 SSSD。在 LDAP 之前，Unix 服务器共享账号靠的是 Sun 在 1985 年推出的 NIS（最初叫 Yellow Pages）。NIS 简单好用，但数据是平的，安全性也弱。1998 年的 RFC 2307 定义了 posixAccount、posixGroup 等 objectClass，把 `/etc/passwd`、`/etc/group` 里的信息搬进 LDAP，从此 Linux 和 Windows 可以共用一个目录。

最早的 Linux 客户端是 nss_ldap 和 pam_ldap 两个模块，后来演变成 nslcd。2009 年前后 Red Hat 推出 SSSD，加入了缓存、离线登录和对 AD 的原生支持，成为今天的主流。怎样配置见 [[ldap-linux-integration_zh|VI.G.25 Linux 接入 LDAP]]；Red Hat 在这条线上推出的 FreeIPA 见 [[ldap-implementations_zh#4. FreeIPA 与完整的身份系统|VI.G.04 实现 §4]]。

## 6. 云时代的 LDAP

LDAP 从台前退到幕后，但没有消失。Web 和 SaaS 带来了新需求：用户要在浏览器里登录几十个外部服务，应用也分布在公司网络之外。LDAP 不适合直接暴露在互联网上，于是出现了一批新标准：SAML 2.0（2005 年）负责 Web 单点登录，OAuth 2.0（2012 年）负责授权，OpenID Connect（2014 年）在 OAuth 之上加了身份层，SCIM 2.0（2015 年）负责跨系统建号和删号。它们和 LDAP 怎样分工，见 [[ldap-identity-ecosystem_zh|VI.G.22 LDAP 在身份生态中的位置]]。

微软的云目录 Entra ID（2023 年前叫 Azure AD）对外提供的是 Microsoft Graph API 以及 OIDC、SAML，而不是 LDAP。需要 LDAP 的老应用搬上云时，可以用 Entra Domain Services、AWS Managed Microsoft AD 这类托管服务，或者 JumpCloud、Google Secure LDAP 这类目录即服务（见[[ldap-implementations_zh#5. 部署形态|VI.G.04 实现 §5]]）。

LDAP 今天的三个位置：

1. **公司内部的权威数据源。** 人和组在 AD 或 LDAP 里维护，其他系统从这里同步。
2. **身份提供方的后端。** Keycloak、Okta、Entra Connect 读 LDAP，对外讲 SAML 和 OIDC（见[[ldap-identity-providers_zh|VI.G.23 身份提供方]]）。
3. **基础设施的直接依赖。** Linux 服务器、网络设备、数据库和大量内部工具仍然直接说 LDAP。

所以今天学 LDAP，学的是企业身份体系的地基。
