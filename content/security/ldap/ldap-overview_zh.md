---
title: "VI-G-01 LDAP 总览"
unlisted: true
permalink: ldap/ldap_overview_zh
---

[[ldap-overview_en|VI-G-01 English]] · [[security/ldap/index|VI-G LDAP]]

**目录服务**（directory service）是公司里集中存放人、组、电脑和服务账号的名单，有点像一本每个系统都能来查的电子电话簿。**LDAP** 是程序和目录通信的标准方式。几乎每个需要回答“你是谁、你在哪些组里？”的系统，最后都会来读它。

这组笔记讲 LDAP 的来历和设计、它的用途和日常用法、怎样接入你自己的应用，以及 LDAP 怎样和 Kerberos、RADIUS、SAML、OIDC、SCIM 分工。这篇总览给出全景图、要记住的五个要点和阅读顺序。

## 1. LDAP 在公司 IT 里的位置

往目录里写入数据的来源只有几个。从目录里读取数据的系统却多得多，而且各用各的方式（协议）。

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

目录（Active Directory、OpenLDAP 或 FreeIPA）把人、组、电脑、服务账号和证书存在一棵树里。右边的读者通过五种方式读到它：

| 读者 | 协议 | 详见 |
|---|---|---|
| 直接连接的应用：GitLab、Jenkins、Grafana、数据库、你的应用 | LDAP | [[ldap-app-integration_zh\|VI-G-16 把应用接入 LDAP]] |
| 集中的登录服务（身份提供方：Keycloak、Entra ID、Okta），以及它们背后的在线服务和云平台 | OIDC、SAML | [[ldap-identity-providers_zh\|VI-G-22 身份提供方]] |
| 操作系统：Windows 公司登录，Linux 的 SSH 和 sudo | Kerberos、SSSD | [[ldap-kerberos_zh\|VI-G-23 Kerberos 与 LDAP]]、[[ldap-linux-integration_zh\|VI-G-24 Linux 接入 LDAP]] |
| 网络接入：VPN、Wi-Fi、交换机和防火墙 | RADIUS | [[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI-G-20 用途与场景 §4]] |
| 云目录和在线服务的账号 | 同步、SCIM | [[ldap-provisioning-and-scim_zh\|VI-G-26 预配与同步]] |

哪个协议解决哪个问题，比较见 [[ldap-identity-ecosystem_zh|VI-G-21 LDAP 在身份生态中的位置]]。

## 2. 先记住五句话

1. **LDAP 是语言，目录是数据。**目录服务器（AD、OpenLDAP 等）存数据；LDAP 规定程序怎样连上去、证明自己是谁、查询和修改数据。见 [[ldap-directory-concepts_zh#2. LDAP 是协议而不是产品|VI-G-02 LDAP 与目录 §2]]。
2. **数据是一棵树。**每个条目有一个唯一的完整名字（DN）和一组属性，它的 objectClass 决定它能有哪些属性。见 [[ldap-data-model_zh|VI-G-12 数据模型]]。
3. **最重要的是两个操作。**Bind 检查一个人是谁，Search 读数据。应用让用户登录的标准做法是“先搜索，再绑定”。见 [[ldap-operations-and-search_zh|VI-G-13 操作与搜索]] 和 [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI-G-16 接入应用 §2]]。
4. **组是指针，不是文件夹。**组的 `member` 属性指向成员的 DN。按组给权限，而不是按一个人的条目放在哪个文件夹（OU）里。见 [[ldap-users-and-groups_zh|VI-G-15 用户与组]]。
5. **如今它常在幕后工作。**集中的登录服务（身份提供方，IdP）把 LDAP 当数据源，对应用提供 SAML 和 OIDC；账号再用 SCIM 推到各个在线服务。见 [[ldap-identity-providers_zh|VI-G-22 身份提供方]] 和 [[ldap-provisioning-and-scim_zh|VI-G-26 预配与同步]]。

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

每个主题只在一篇笔记里讲透。其他笔记最多用一句话带过，并链接到写着细节的那一节。所有例子都用同一个[[ldap-sample-directory_zh|VI-G-11 示例目录]]，每个术语都在[[ldap-glossary_zh|VI-G-28 术语表]]里定义一次。

还有两个相邻的主题，各有自己的笔记。FreeIPA 把一个 LDAP 目录和 Kerberos、证书颁发机构（CA）合在一起，它的搭建和运行见[[freeipa-overview-and-planning_zh|VI-E-01 Rocky Linux 10 上的 FreeIPA：总览与规划]]。目录里的身份怎样到达网页应用和 Linux（OAuth 2.0、OIDC、Keycloak、SSSD），以及底下的 TLS，都画在[[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]。

## 4. 阅读顺序

### 4.1 如果你只需要做一件事

读这些笔记就够了：

| 如果你想 | 读 |
|---|---|
| 理解 LDAP 是什么 | [[ldap-directory-concepts_zh\|VI-G-02 LDAP 与目录是什么]]，然后 [[ldap-data-model_zh\|VI-G-12 数据模型]] |
| 让用户登录你自己的应用 | [[ldap-app-integration_zh\|VI-G-16 把应用接入 LDAP]]、[[ldap-code-examples_zh\|VI-G-17 代码示例]]、[[ldap-go-live-checklist_zh\|VI-G-19 上线检查清单]] |
| 接入现成软件或 Linux 服务器 | [[ldap-software-integration_zh\|VI-G-25 常见软件怎样接 LDAP]]、[[ldap-linux-integration_zh\|VI-G-24 Linux 接入 LDAP]] |
| 在目录前面加上单点登录 | [[ldap-identity-ecosystem_zh\|VI-G-21 LDAP 在身份生态中的位置]]、[[ldap-identity-providers_zh\|VI-G-22 身份提供方]] |
| 查一个陌生术语 | [[ldap-glossary_zh\|VI-G-28 术语表]] |

### 4.2 全部笔记的顺序

**基础**

1. [[ldap-directory-concepts_zh|VI-G-02 LDAP 与目录是什么]]：为什么一份共享目录胜过每个系统各管一张账号表，LDAP 是一种协议，以及和文件夹、文件的对比。
2. [[ldap-history_zh|VI-G-03 LDAP 的历史]]：X.500、从网关变成独立服务器、LDAPv3、Unix 账号，以及退到云登录平台背后。
3. [[ldap-implementations_zh|VI-G-04 LDAP 的实现与部署形态]]：产品家谱，Active Directory、OpenLDAP、389 DS 和 FreeIPA，以及运行目录的六种方式。

**设计与原理**

4. [[ldap-design-principles_zh|VI-G-05 LDAP 的设计：四个模型与取舍]]：信息、命名、功能、安全四个模型，目录为什么不是数据库，以及设计做对了什么、留下了哪些问题。
5. [[ldap-protocol_zh|VI-G-06 LDAP 协议]]：逐字节看一次登录请求，消息编号、控制、扩展操作和端口。
6. [[ldap-schema-and-oids_zh|VI-G-07 Schema 与 OID]]：读懂属性和 objectClass 的定义，OID 号码以什么开头，以及怎样安全地加上自己的定义。
7. [[ldap-storage-and-indexing_zh|VI-G-08 存储引擎与索引]]：LMDB、ESE 和 Berkeley DB，以及让搜索变快的索引。
8. [[ldap-distribution-and-replication_zh|VI-G-09 分布与复制]]：命名上下文、引用与链接、AD 全局编录，以及在一台或多台主服务器之间复制数据。
9. [[ldap-security_zh|VI-G-10 LDAP 安全]]：登录方式、空密码陷阱、TLS、密码存储和规则，以及访问规则。

**使用目录数据**

10. [[ldap-sample-directory_zh|VI-G-11 示例目录]]：每个例子都用的那棵树、它的 LDIF，以及现成的搜索和结果。
11. [[ldap-data-model_zh|VI-G-12 数据模型]]：DN、属性、objectClass、隐藏的系统属性和 LDIF。
12. [[ldap-operations-and-search_zh|VI-G-13 操作与搜索]]：各个操作、搜索设置、返回上限和结果码。
13. [[ldap-search-filters_zh|VI-G-14 搜索过滤器与转义]]：过滤器怎样写、AD 的常用写法、转义和过滤器注入攻击。
14. [[ldap-users-and-groups_zh|VI-G-15 用户与组]]：memberOf、几种组、嵌套组、永远不变的 ID、账号状态，以及 AD 与 OpenLDAP 的对照。

**接入应用**

15. [[ldap-app-integration_zh|VI-G-16 把应用接入 LDAP]]：先搜索再绑定的登录、把组变成角色、一个账号从创建到停用的整个过程，以及连接设置。
16. [[ldap-code-examples_zh|VI-G-17 代码示例]]：同一段登录用 Python、Java 和 Go 各写一遍，以及测试。
17. [[ldap-exploring-a-directory_zh|VI-G-18 动手探索公司目录]]：向 IT 要什么，以及只读不改的 `ldapsearch` 命令。
18. [[ldap-go-live-checklist_zh|VI-G-19 上线检查清单]]：上线前要检查的十六个常见问题。

**用途与身份生态**

19. [[ldap-use-cases_zh|VI-G-20 目录的用途与场景]]：一个员工的一天、按用途分组、通讯录、RADIUS、证书，以及哪些东西不该存进去。
20. [[ldap-identity-ecosystem_zh|VI-G-21 LDAP 在身份生态中的位置]]：四种接入方式、哪个协议做什么，以及怎样选。
21. [[ldap-identity-providers_zh|VI-G-22 身份提供方]]：Keycloak、Entra ID 和 Okta 怎样在 LDAP 前面加上单点登录。
22. [[ldap-kerberos_zh|VI-G-23 Kerberos 与 LDAP]]：票据、域控制器的两个角色、用票据登录 LDAP（GSSAPI）和 SPNEGO。
23. [[ldap-linux-integration_zh|VI-G-24 Linux 接入 LDAP]]：Linux（POSIX）账号、sudo 规则、SSH 公钥和 SSSD。
24. [[ldap-software-integration_zh|VI-G-25 常见软件怎样接 LDAP]]：每个 LDAP 登录设置页都会问的设置、软件一览表，以及 PostgreSQL、Apache、Grafana 的配置。
25. [[ldap-provisioning-and-scim_zh|VI-G-26 预配与同步]]：账号怎样从人事系统流到每个在线服务，以及一个 SCIM 请求。

**参考**

26. [[ldap-learning-path-and-references_zh|VI-G-27 学习路线与参考资料]]：五个阶段，每个阶段都有一项检查，以及原始资料。
27. [[ldap-glossary_zh|VI-G-28 术语表]]：每个术语一句话，并链接到细节。

## 5. 本组笔记的约定

- 示例公司的域名是 `example.com`，目录后缀是 `dc=example,dc=com`，LDAP 服务器是 `ldap.example.com`。AD 的例子用域 `corp.example.com`（`DC=corp,DC=example,DC=com`，短域名 `CORP`），域控制器是 `dc01.corp.example.com`。
- 人物是张三（`zhangsan`）、李四（`lisi`）和王五（`wangwu`）；赵六是新入职的同事。应用的只读服务账号是 `cn=svc-myapp,ou=Services,dc=example,dc=com`。他们都在[[ldap-sample-directory_zh|VI-G-11 示例目录]]里。
- 目录里的值保留原来的中文，因为它们正好能说明纯英文之外（非 ASCII）的数据会怎样表现（比如 LDIF 里的 Base64）。
- 公司的 CA 证书是 `/etc/ssl/corp-ca.pem`，除非某个配置需要别的路径。写成 `********` 或 `secret` 的密码只是占位符。
- 自制的 OID 用企业号 32473，这是 RFC 5612 专门留给示例的编号（见 [[ldap-schema-and-oids_zh#5. 扩展 schema 的正确做法|VI-G-07 Schema §5]]）。实际使用时，把它和其他示例值都换成你们自己的。
