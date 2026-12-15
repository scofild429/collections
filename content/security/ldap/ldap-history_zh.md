---
title: "VI-G-03 LDAP 的历史"
unlisted: true
permalink: ldap/ldap_history_zh
---

[[ldap-history_en|VI-G-03 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

LDAP 诞生于 1993 年，起初是老牌 X.500 目录的一个“轻量前门”；后来，能独立运行的 LDAP 服务器取代了 X.500 本身。三十年里，它成了公司账号系统的通用语言；到了云时代，它退到幕后，成为登录平台背后的数据源。今天它仍然是公司登录系统的基础。这一篇回顾这段历程。由它发展出来的各种产品，见 [[ldap-implementations_zh|VI-G-04 实现与部署形态]]。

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

每个事件在哪里讲：

| 事件 | 在哪里讲 |
|---|---|
| X.500、DAS、DIXIE | 下文 §2 |
| RFC 1487、RFC 1777、加入 Netscape | 下文 §3 |
| LDAPv3 及其 2006 年的修订 | 下文 §4 |
| RFC 2307、SSSD | 下文 §5；配置见 [[ldap-linux-integration_zh\|VI-G-24 Linux 接入 LDAP]] |
| OpenLDAP、Active Directory、Red Hat 与 389 DS、FreeIPA、Samba 4、Ping 与 ForgeRock | [[ldap-implementations_zh\|VI-G-04 实现与部署形态]] |
| LMDB | [[ldap-storage-and-indexing_zh#1. 存储引擎\|VI-G-08 存储 §1]] |
| OpenID Connect、SCIM 2.0、Entra ID | 下文 §6 |

## 2. X.500 与它留下的数据模型

1988 年，国际电信联盟（当时叫 CCITT）发布了 X.500 系列标准，ISO 随后发布了对应的标准。X.500 设想的是一本给全世界用的电子电话簿，按国家、组织、部门一级一级分下去。每个国家、每家公司运营自己那一部分，合起来就是一棵全球的树。

设计是完整的。程序（DUA）用 DAP 协议访问服务器（DSA）；服务器之间用 DSP 互相转交请求，用 DISP 复制数据。问题在于这一切都运行在完整的 OSI 七层网络协议栈上：实现起来很难，对当时的 PC 和工作站来说太重，而互联网很快就选定了 TCP/IP。

于是 1991 年前后出现了几种“轻量访问”方案，比如 DAS（RFC 1202）和密歇根大学的 DIXIE（RFC 1249）。程序用一种简单的 TCP 协议和一个中间人（网关）通信，再由网关用 DAP 访问目录。LDAP 就是这个思路的最终成果。

要记住：LDAP 换掉的是程序和目录通信的方式，数据的组织方式却几乎没变。DN、objectClass，以及 c、o、ou、cn 这些缩写，都来自 X.500。早期的 DN 按 X.500 的方式写成 `cn=张三,o=Example,c=CN`；基于域名的写法 `dc=example,dc=com`（RFC 2247，1998 年）是后来才流行的。

| X.500 概念 | 意思 | 到了 LDAP |
|---|---|---|
| DIT、DN、RDN | 全世界一棵树；条目靠像树一样层层构成的名字找到 | 原样保留 |
| 属性、objectClass | 一个条目的数据怎样组织 | 原样保留，连 OID 都一样 |
| DSA | 存数据的服务器 | 就是 LDAP 服务器 |
| DUA | 使用目录的程序 | 就是 LDAP 客户端 |
| DAP | 程序和目录通信的协议，运行在 OSI 协议栈上 | 被 LDAP 取代，LDAP 直接运行在 TCP/IP 上 |
| DSP | 服务器之间互相转交请求（链接，chaining） | LDAP 多半用引用（referral），让程序自己去问（[[ldap-distribution-and-replication_zh#2. 引用与链接\|VI-G-09 分布 §2]]） |
| DISP | 服务器之间互相复制数据 | LDAP 没有统一的复制标准，每个厂商自己做（[[ldap-distribution-and-replication_zh#5. 各家怎样实现复制\|VI-G-09 分布 §5]]） |
| `c=CN`、`o=公司` | 按国家和组织命名 | 后来更常用由域名构成的 `dc=域名` 写法 |

## 3. LDAP 的诞生

1993 年 7 月，Wengyik Yeong、Tim Howes 和 Steve Kille 发表了 RFC 1487，定义了 LDAP。最初的设计很务实：程序通过 TCP 用 LDAP 连到一个网关，网关把请求翻译成 DAP，再交给真正的 X.500 服务器。从此，程序不用自己实现整套 OSI 协议栈了。

接着，密歇根大学 Tim Howes 的团队迈出了改变一切的一步。既然程序反正只用 LDAP，为什么不让服务器自己存数据，并直接通过 LDAP 提供数据？他们的 slapd 保存自己的数据，背后不再需要 X.500 服务器。从这时起，LDAP 不只是 X.500 的前门，而是一种独立的目录技术。

1995 年，RFC 1777 取代了 RFC 1487，这就是通常说的 LDAPv2。1996 年，密歇根大学发布了最后一个版本 3.3，slapd 的主要开发者加入 Netscape，去做商业目录服务器。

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

这次转变决定了 LDAP 后来的样子：数据的组织方式来自 X.500，协议和软件却完全属于互联网世界。今天说“LDAP 服务器”，指的正是这种独立的目录服务器。

## 4. LDAPv3 的扩展设计

1997 年 12 月发布的 RFC 2251 定义了 LDAPv3。和 v2 相比，最大的变化是给附加功能留了空间：任何操作都可以带上*控制*（control），可以定义新的*扩展操作*，登录可以接入 SASL，服务器还必须公开自己的 schema 和能做什么。所以厂商不用改协议就能加功能，这正是 LDAPv3 能沿用将近三十年的原因。

2006 年，IETF 把此前散在十几份文档里的 LDAPv3 标准汇总成 RFC 4510–4519，理清了含糊的地方，收紧了安全规则。LDAPv2 早在 2003 年就被 RFC 3494 列为“历史”（Historic）状态，不再推荐使用。

| LDAPv3 新增 | 作用 | 例子 | 详见 |
|---|---|---|---|
| 控制（control） | 给已有操作加选项 | 分页、排序、代替别人操作 | [[ldap-protocol_zh#4. 控制与扩展操作\|VI-G-06 协议 §4]] |
| 扩展操作 | 定义全新的操作 | StartTLS、改密码、Who am I | [[ldap-protocol_zh#4. 控制与扩展操作\|VI-G-06 协议 §4]] |
| SASL 登录 | 接入任何登录方式 | Kerberos（GSSAPI）、用户这一端的证书 | [[ldap-security_zh#2. 认证与绑定方式\|VI-G-10 安全 §2]] |
| 引用（referral） | 把请求指向另一台服务器 | 分成几个部分或几个域的目录 | [[ldap-distribution-and-replication_zh#2. 引用与链接\|VI-G-09 分布 §2]] |
| 公开的 schema | 程序能读到服务器的 schema | RootDSE 里的 `subschemaSubentry` | [[ldap-schema-and-oids_zh#3. 服务器在哪里公开 schema\|VI-G-07 Schema §3]] |
| UTF-8 | 所有字符串都是 UTF-8 | 中文姓名和部门名 | [[ldap-data-model_zh#6. LDIF\|VI-G-12 数据模型 §6]] |

## 5. Unix 与 Linux 账号的演进

在 LDAP 之前，Unix 服务器靠 Sun 在 1985 年推出的 NIS（最初叫 Yellow Pages）共享账号。NIS 用起来简单，但数据是一张平铺的清单，安全性也弱。RFC 2307（1998 年）定义了 posixAccount、posixGroup 等 objectClass，把 `/etc/passwd` 和 `/etc/group` 里的信息搬进 LDAP。从此 Linux 和 Windows 可以共用一个目录。

最早的 Linux 附加组件是 nss_ldap 和 pam_ldap 两个模块，后来发展成 nslcd。2009 年前后 Red Hat 推出 SSSD，加上了本地副本（缓存）、离线登录和内置的 AD 支持；今天大多数人用的就是它。怎样设置见 [[ldap-linux-integration_zh|VI-G-24 Linux 接入 LDAP]]。Red Hat 沿着同一条路做出的 FreeIPA，见 [[ldap-implementations_zh#4. FreeIPA 与完整的身份系统|VI-G-04 实现 §4]]。

## 6. 云时代的 LDAP

网站和在线服务（SaaS）带来了新需求：人们要在浏览器里登录几十个外部服务，应用也跑在公司网络之外。LDAP 直接放上互联网不安全，于是出现了一批新标准：SAML 2.0（2005 年）负责网页上的单点登录，OAuth 2.0（2012 年）负责授予权限，OpenID Connect（2014 年）在 OAuth 之上加了“你是谁”这一层，SCIM 2.0（2015 年）负责跨系统创建和删除账号。它们和 LDAP 怎样分工，见 [[ldap-identity-ecosystem_zh|VI-G-21 LDAP 在身份生态中的位置]]。

微软的云目录 Entra ID（2023 年前叫 Azure AD）提供的是 Microsoft Graph API 以及 OIDC 和 SAML，不是 LDAP。需要 LDAP 的老应用如果要上云，可以用由别人代为运行的托管服务，比如 Entra Domain Services 和 AWS Managed Microsoft AD，或者 JumpCloud、Google Secure LDAP 这类“目录即服务”（[[ldap-implementations_zh#5. 部署形态|VI-G-04 实现 §5]]）。

今天，LDAP 处在三个位置上：

1. **公司内部的总名单。**人和组保存在 AD 或 LDAP 里，其他系统从这里复制。
2. **在集中登录服务的背后。**Keycloak、Okta 和 Entra Connect 读 LDAP，对外提供 SAML 和 OIDC（[[ldap-identity-providers_zh|VI-G-22 身份提供方]]）。
3. **基础设施直接依赖的东西。**Linux 服务器、网络设备、数据库和许多内部工具仍然直接使用 LDAP。

所以今天学 LDAP，就是在学公司登录系统的基础。
