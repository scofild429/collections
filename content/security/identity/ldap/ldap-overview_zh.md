---
title: "VI.G.01 LDAP 总览"
unlisted: true
permalink: ldap/ldap_overview_zh
---

[[ldap-overview_en|VI.G.01 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]]

LDAP 是访问“目录服务”的标准协议。目录里存着公司的人、组、电脑和服务账号，几乎所有需要回答“你是谁、你属于哪个组”的系统，最后都会来读它。这组笔记先讲来历和设计，再讲用途和日常操作，然后讲怎样接入你的应用，以及它和 Kerberos、RADIUS、SAML、OIDC、SCIM 等身份技术的分工。本篇给出全景图、需要先记住的五句话和阅读顺序。

## 1. LDAP 在公司 IT 里的位置

写入目录的来源只有几个，读取目录的系统却很多，而且各用各的协议。

```mermaid
flowchart LR
  subgraph W["谁写入"]
    HR["人事系统<br/>入职、调岗、离职<br/>触发建号和禁用"]
    ADM["IT 管理员<br/>建组、授权、重置密码"]
    SELF["员工自助<br/>修改密码和联系方式"]
  end
  subgraph D["目录服务：AD、OpenLDAP、FreeIPA"]
    ROOT["dc=example"] --> PEOPLE["ou=People"]
    ROOT --> GROUPS["ou=Groups"]
    ROOT --> HOSTS["ou=Hosts"]
  end
  subgraph R["谁读取"]
    APPS["应用直连<br/>GitLab、Jenkins、Grafana、数据库、你的应用"]
    IDP["经身份提供方<br/>Keycloak、Entra ID、Okta，再到 SaaS 和云平台"]
    OS["操作系统<br/>Windows 域登录，Linux 的 SSH 和 sudo"]
    NET["网络接入<br/>VPN、Wi-Fi、交换机和防火墙"]
    CLOUD["云目录和 SaaS 账号<br/>同步到 Entra ID，再预配到各个 SaaS"]
  end
  W -->|"写入"| D
  D -->|"LDAP"| APPS
  D -->|"OIDC、SAML"| IDP
  D -->|"Kerberos、SSSD"| OS
  D -->|"RADIUS"| NET
  D -->|"同步、SCIM"| CLOUD
```

目录服务（Active Directory、OpenLDAP 或 FreeIPA）把人、组、电脑、服务账号、证书存在同一棵树里。右边的读者通过五类方式访问它：

| 读者 | 协议 | 详见 |
|---|---|---|
| 应用直连：GitLab、Jenkins、Grafana、数据库、你的应用 | LDAP | [[ldap-app-integration_zh\|VI.G.17 把应用接入 LDAP]] |
| 经身份提供方（Keycloak、Entra ID、Okta），再到 SaaS 和云平台 | OIDC、SAML | [[ldap-identity-providers_zh\|VI.G.23 身份提供方]] |
| 操作系统：Windows 域登录，Linux 的 SSH 和 sudo | Kerberos、SSSD | [[ldap-kerberos_zh\|VI.G.24 Kerberos 与 LDAP]]、[[ldap-linux-integration_zh\|VI.G.25 Linux 接入 LDAP]] |
| 网络接入：VPN、Wi-Fi、交换机和防火墙 | RADIUS | [[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI.G.21 用途与场景 §4]] |
| 云目录和 SaaS 账号 | 同步、SCIM | [[ldap-provisioning-and-scim_zh\|VI.G.27 预配与同步]] |

各协议分别解决什么问题，见 [[ldap-identity-ecosystem_zh|VI.G.22 LDAP 在身份生态中的位置]]。

## 2. 先记住五句话

1. **LDAP 是协议，目录是数据。** 目录服务器（AD、OpenLDAP 等）存数据，LDAP 规定客户端怎样连上去认证、查询和修改。见 [[ldap-directory-concepts_zh#2. LDAP 是协议而不是产品|VI.G.02 LDAP 与目录 §2]]。
2. **数据是一棵树。** 每个条目有全局唯一的 DN 和一组属性，objectClass 决定它能有哪些属性。见 [[ldap-data-model_zh|VI.G.13 数据模型]]。
3. **两个操作最重要。** Bind 校验身份，Search 读取数据；应用接入的标准做法是“先搜索、再绑定”。见 [[ldap-operations-and-search_zh|VI.G.14 操作与搜索]] 和 [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI.G.17 接入应用 §2]]。
4. **组是引用，不是层级。** 组的 `member` 属性指向成员的 DN；授权看组，不看人放在哪个 OU。见 [[ldap-users-and-groups_zh|VI.G.16 用户与组]]。
5. **今天它常在幕后。** 身份提供方（IdP）把 LDAP 当数据源，对外讲 SAML 和 OIDC；账号再用 SCIM 推到各个 SaaS。见 [[ldap-identity-providers_zh|VI.G.23 身份提供方]] 和 [[ldap-provisioning-and-scim_zh|VI.G.27 预配与同步]]。

## 3. 笔记之间的关系

```mermaid
flowchart TD
  F["基础<br/>概念、历史、实现"] --> DS["设计与原理<br/>模型、协议、schema、存储、复制、安全"]
  F --> DATA["使用目录数据<br/>示例目录、数据模型、操作、过滤器、用户与组"]
  DS --> DATA
  DATA --> APP["接入应用<br/>登录流程、代码、动手探索、上线检查"]
  DATA --> ECO["用途与生态<br/>用途场景、IdP、Kerberos、Linux、软件、SCIM"]
  APP --> ECO
  REF["参考<br/>学习路线、术语表"] -.-> F
```

每个主题只在一篇笔记里展开；其他笔记最多用一句话带过，并链接到写着细节的那一节。所有例子都基于同一个[[ldap-sample-directory_zh|VI.G.11 示例目录]]，每个术语都在[[ldap-glossary_zh|VI.G.29 术语表]]里有一句话的解释。FreeIPA 把 LDAP 目录与 Kerberos 和 CA 结合在一起，它的部署和运维见[[freeipa-overview-and-planning_zh|VI.E.01 Rocky Linux 10 上的 FreeIPA：总览与规划]]；目录中的身份怎样到达 Web 应用和 Linux（OAuth 2.0、OIDC、Keycloak、SSSD），以及底层的 TLS，见[[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]。

## 4. 阅读顺序

**基础**

1. [[ldap-directory-concepts_zh|VI.G.02 LDAP 与目录是什么]]：为什么一份共享目录胜过每个系统各管一张账号表，LDAP 为什么是协议，以及文件系统类比。
2. [[ldap-history_zh|VI.G.03 LDAP 的历史]]：X.500、从网关变成服务器、LDAPv3、Unix 账号，以及在云时代退到幕后。
3. [[ldap-implementations_zh|VI.G.04 LDAP 的实现与部署形态]]：产品家谱，Active Directory、OpenLDAP、389 DS 和 FreeIPA，以及六种部署形态。

**设计与原理**

4. [[ldap-design-principles_zh|VI.G.05 LDAP 的设计：四个模型与取舍]]：信息、命名、功能、安全四个模型，目录为什么不是数据库，设计的得与失。
5. [[ldap-protocol_zh|VI.G.06 LDAP 协议]]：逐字节看一次绑定请求，消息编号、控制、扩展操作和端口。
6. [[ldap-schema-and-oids_zh|VI.G.07 Schema 与 OID]]：读懂属性和 objectClass 的定义，OID 前缀，以及怎样安全地扩展 schema。
7. [[ldap-storage-and-indexing_zh|VI.G.08 存储引擎与索引]]：LMDB、ESE、Berkeley DB，以及让过滤器变快的索引。
8. [[ldap-distribution-and-replication_zh|VI.G.09 分布与复制]]：命名上下文、引用与链接、AD 全局编录、单主和多主复制。
9. [[ldap-security_zh|VI.G.10 LDAP 安全]]：绑定方式、空密码陷阱、TLS、密码存储与策略、访问控制规则。

**使用目录数据**

10. [[ldap-sample-directory_zh|VI.G.11 示例目录]]：所有例子共用的目录树、它的 LDIF，以及预设搜索和结果。
11. [[ldap-data-model_zh|VI.G.13 数据模型]]：DN、属性、objectClass、操作属性和 LDIF。
12. [[ldap-operations-and-search_zh|VI.G.14 操作与搜索]]：各个操作、搜索参数、返回上限和结果码。
13. [[ldap-search-filters_zh|VI.G.15 搜索过滤器与转义]]：过滤器语法、AD 常用写法、转义和过滤器注入。
14. [[ldap-users-and-groups_zh|VI.G.16 用户与组]]：memberOf、组的类型、嵌套组、永久 ID、账号状态，以及 AD 与 OpenLDAP 对照。

**接入应用**

15. [[ldap-app-integration_zh|VI.G.17 把应用接入 LDAP]]：先搜索再绑定的登录流程、组到角色的映射、账号生命周期和连接设置。
16. [[ldap-code-examples_zh|VI.G.18 代码示例]]：同一段登录逻辑的 Python、Java、Go 写法，以及自动化测试。
17. [[ldap-exploring-a-directory_zh|VI.G.19 动手探索公司目录]]：向 IT 要哪些信息，以及只读的 `ldapsearch` 命令。
18. [[ldap-go-live-checklist_zh|VI.G.20 上线检查清单]]：上线前逐条核对的十六个坑。

**用途与身份生态**

19. [[ldap-use-cases_zh|VI.G.21 目录的用途与场景]]：一个员工的一天、按用途归类、通讯录、RADIUS、证书，以及哪些东西不该放进去。
20. [[ldap-identity-ecosystem_zh|VI.G.22 LDAP 在身份生态中的位置]]：四条接入路径、各协议的分工、怎样选。
21. [[ldap-identity-providers_zh|VI.G.23 身份提供方]]：Keycloak、Entra ID、Okta 怎样在 LDAP 前面做单点登录。
22. [[ldap-kerberos_zh|VI.G.24 Kerberos 与 LDAP]]：票据、域控的两个角色、GSSAPI 绑定和 SPNEGO。
23. [[ldap-linux-integration_zh|VI.G.25 Linux 接入 LDAP]]：POSIX 账号、sudo 规则、SSH 公钥和 SSSD。
24. [[ldap-software-integration_zh|VI.G.26 常见软件怎样接 LDAP]]：LDAP 设置页的通用配置项、软件一览，以及 PostgreSQL、Apache、Grafana 的配置。
25. [[ldap-provisioning-and-scim_zh|VI.G.27 预配与同步]]：账号怎样从人事系统流到每个 SaaS，以及一个 SCIM 请求。

**参考**

26. [[ldap-learning-path-and-references_zh|VI.G.28 学习路线与参考资料]]：五个阶段，每站都有可检验的结果，以及原始资料。
27. [[ldap-glossary_zh|VI.G.29 术语表]]：每个术语一句话，并链接到细节。

**捷径。** 如果只需要做一件事，读这些笔记就够了：

| 如果你想 | 阅读 |
|---|---|
| 理解 LDAP 是什么 | [[ldap-directory-concepts_zh\|VI.G.02 LDAP 与目录是什么]]，然后 [[ldap-data-model_zh\|VI.G.13 数据模型]] |
| 让用户登录你自己的应用 | [[ldap-app-integration_zh\|VI.G.17 把应用接入 LDAP]]、[[ldap-code-examples_zh\|VI.G.18 代码示例]]、[[ldap-go-live-checklist_zh\|VI.G.20 上线检查清单]] |
| 接入现成软件或 Linux 服务器 | [[ldap-software-integration_zh\|VI.G.26 常见软件怎样接 LDAP]]、[[ldap-linux-integration_zh\|VI.G.25 Linux 接入 LDAP]] |
| 在目录前面加上单点登录 | [[ldap-identity-ecosystem_zh\|VI.G.22 LDAP 在身份生态中的位置]]、[[ldap-identity-providers_zh\|VI.G.23 身份提供方]] |
| 查一个陌生术语 | [[ldap-glossary_zh\|VI.G.29 术语表]] |

## 5. 本组笔记的约定

- 示例公司的域名是 `example.com`，目录后缀是 `dc=example,dc=com`，LDAP 服务器是 `ldap.example.com`。AD 的例子用域 `corp.example.com`（`DC=corp,DC=example,DC=com`，短域名 `CORP`），域控是 `dc01.corp.example.com`。
- 人物是张三（`zhangsan`）、李四（`lisi`）、王五（`wangwu`）；赵六是新入职的同事。应用的只读服务账号是 `cn=svc-myapp,ou=Services,dc=example,dc=com`。他们都在[[ldap-sample-directory_zh|VI.G.11 示例目录]]里。
- 目录里的值保留中文，因为它们正好能说明非 ASCII 数据的表现，比如 LDIF 里的 Base64。
- 公司 CA 证书默认放在 `/etc/ssl/corp-ca.pem`，个别配置另有路径。写成 `********` 或 `secret` 的密码都是占位符。
- 自定义 OID 用企业号 32473，这是 RFC 5612 专门留给文档示例的编号（见 [[ldap-schema-and-oids_zh#5. 扩展 schema 的正确做法|VI.G.07 Schema §5]]）。实际使用时，把它和其他示例值都换成你们自己的。

## 6. 关于这组笔记

这组笔记由一份单页 HTML 指南《<a href="ldap-guide.htm" data-router-ignore>VI.G.12 LDAP 全面指南</a>》整理而来。原文分八章：总览、背景与历史、设计与原理、用途与场景、使用、接入应用、生态集成、路线与术语。整理时做了这些事：

- 把八章拆成 27 篇主题笔记加上这篇总览，并合并原文里重复出现的讲解（绑定方式和空密码陷阱、memberOf、永久 ID、端口、OID 前缀、AD 的差异），让每个主题只在一篇笔记里展开，其他笔记链接过去；
- 把交互部分改成静态内容：可点击的目录树变成示意图加完整的 LDIF；搜索模拟器变成预设搜索表，结果用原页面自己的搜索代码算出；过滤器注入演示变成四种输入的对照表；代码标签页变成三节；“向 IT 要的清单”变成任务列表（原页面把勾选状态存在浏览器里，这一点没有保留）；
- 文件夹里没有图片文件，所以把原页面的图重画成 Mermaid 图或表格：位置全景图、有无目录的对比、时期色带、家谱、字节图、引用与链接、复制、组成员关系、登录时序、四条接入路径、预配流程；
- 把“第三方系统的 LDAP 配置项”对照表从登录流程一章移到 [[ldap-software-integration_zh#1. LDAP 设置页的通用配置项|VI.G.26 常见软件 §1]]，和它描述的软件放在一起；
- 英文版笔记翻译了代码注释和提示信息，中文版保留原文；
- 新增文件夹首页 `index.md`，按主题给笔记分组，每篇附一句简介。
