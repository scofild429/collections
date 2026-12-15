---
title: "VI-G-28 LDAP 术语表"
unlisted: true
permalink: ldap/ldap_glossary_zh
---

[[ldap-glossary_en|VI-G-28 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

这组笔记用到的词，按主题分组。碰到不认识的缩写就回来查；每个词都链接到完整解释它的那一节。

## 1. 目录与数据模型

| 术语 | 解释 | 详见 |
|---|---|---|
| 目录服务 | 把人、组、设备等东西存在一棵树里、并回答关于它们的问题的服务；为大量读、少量写而设计 | [[ldap-directory-concepts_zh#3. 目录擅长什么\|VI-G-02 LDAP 与目录 §3]] |
| DIT（目录信息树） | 目录里全部条目组成的那棵树 | [[ldap-design-principles_zh#1. 四个模型\|VI-G-05 设计 §1]] |
| 条目（entry） | 树上的一条记录，由一个 DN 和一组属性组成 | [[ldap-data-model_zh\|VI-G-12 数据模型]] |
| DN | 条目的完整名字，在哪里都唯一，从条目本身一直写到顶，比如 `uid=zhangsan,ou=People,dc=example,dc=com` | [[ldap-data-model_zh#1. DN 与 RDN\|VI-G-12 数据模型 §1]] |
| RDN | DN 最左边的一段；只要求在它的父条目下唯一 | [[ldap-data-model_zh#1. DN 与 RDN\|VI-G-12 数据模型 §1]] |
| 后缀、命名上下文 | 一台服务器负责的那个分支的顶端，比如 `dc=example,dc=com` | [[ldap-distribution-and-replication_zh#1. 命名上下文与后缀\|VI-G-09 分布 §1]] |
| Base DN | 搜索从哪里开始；几乎每个应用的 LDAP 设置都会问它 | [[ldap-operations-and-search_zh#3. 搜索参数\|VI-G-13 操作与搜索 §3]] |
| 属性（attribute） | 条目里的一对“名字: 值”；多数属性可以有多个值 | [[ldap-data-model_zh#2. 属性\|VI-G-12 数据模型 §2]] |
| 操作属性 | 服务器维护的隐藏属性，比如 `entryUUID`、`modifyTimestamp` 和 `memberOf`；只有你点名要才返回 | [[ldap-data-model_zh#4. 操作属性\|VI-G-12 数据模型 §4]] |
| objectClass | 条目的类型，列出它必须有和可以有的属性；分结构型、辅助型（附加型）和抽象型 | [[ldap-data-model_zh#3. objectClass\|VI-G-12 数据模型 §3]] |
| schema | 规则手册：全部属性类型和 objectClass 的定义，包括名字、OID、值的类型和比较规则 | [[ldap-schema-and-oids_zh#1. 每个元素都有 OID\|VI-G-07 Schema §1]] |
| OID | 用点隔开的一串数字写成的全球唯一 ID；schema 的各部分、控制和扩展操作都用 OID 命名 | [[ldap-schema-and-oids_zh#1. 每个元素都有 OID\|VI-G-07 Schema §1]] |
| LDIF | 用来写下条目和改动的纯文本格式（RFC 2849） | [[ldap-data-model_zh#6. LDIF\|VI-G-12 数据模型 §6]] |
| RootDSE | DN 为空的特殊条目，服务器在这里介绍自己：支持的版本、控制、命名上下文等 | [[ldap-exploring-a-directory_zh#3. 读 RootDSE\|VI-G-18 动手探索 §3]] |

## 2. 协议与操作

| 术语 | 解释 | 详见 |
|---|---|---|
| BER | ASN.1 把消息变成字节的方式，每个字段都分三段：类型、长度、值。LDAP 消息就用它 | [[ldap-protocol_zh#1. 逐字节看一次绑定请求\|VI-G-06 协议 §1]] |
| Bind | 登录的操作：它确定你在当前连接上是谁 | [[ldap-operations-and-search_zh#2. Bind\|VI-G-13 操作与搜索 §2]] |
| 匿名绑定、未认证绑定 | 不带密码的登录。带着 DN 但密码为空的登录属于第二种，结果同样是匿名 | [[ldap-security_zh#3. 空密码陷阱\|VI-G-10 安全 §3]] |
| SASL | 一个可以插进各种登录方式的框架；常见的有 GSSAPI（Kerberos）和 EXTERNAL（用户这一端的证书） | [[ldap-security_zh#2. 认证与绑定方式\|VI-G-10 安全 §2]] |
| StartTLS、LDAPS | 前者把 389 端口上没加密的连接切换成 TLS；后者在 636 端口上从一开始就加密 | [[ldap-security_zh#4. 传输加密\|VI-G-10 安全 §4]] |
| 控制（control） | 附在一次操作上的可选附加项，比如分页或排序，用 OID 命名 | [[ldap-protocol_zh#4. 控制与扩展操作\|VI-G-06 协议 §4]] |
| 扩展操作 | 协议预留了位置、可以自行定义的操作，比如 StartTLS、Who am I 和 Password Modify | [[ldap-protocol_zh#4. 控制与扩展操作\|VI-G-06 协议 §4]] |
| 引用（referral） | 服务器告诉程序去另一台服务器接着做（“去那边问”） | [[ldap-distribution-and-replication_zh#2. 引用与链接\|VI-G-09 分布 §2]] |
| 链接（chaining） | 服务器替程序去问另一台服务器，再把答案转回来 | [[ldap-distribution-and-replication_zh#2. 引用与链接\|VI-G-09 分布 §2]] |

## 3. 安全、复制与账号

| 术语 | 解释 | 详见 |
|---|---|---|
| syncrepl | OpenLDAP 在服务器之间复制数据的办法，基于 RFC 4533 的内容同步 | [[ldap-distribution-and-replication_zh#5. 各家怎样实现复制\|VI-G-09 分布 §5]] |
| 多主复制 | 几台服务器都接受改动，互相复制，并按固定规则解决冲突 | [[ldap-distribution-and-replication_zh#4. 单主复制与多主复制\|VI-G-09 分布 §4]] |
| ACL、ACI | 访问规则。OpenLDAP 写在 `olcAccess` 里，389 DS 叫 ACI，AD 用对象上的安全描述符 | [[ldap-security_zh#6. 授权与访问控制\|VI-G-10 安全 §6]] |
| ppolicy | 基于草案 draft-behera-ldap-password-policy 的密码规则，负责账号锁定、密码过期和禁止重用旧密码 | [[ldap-security_zh#5. 密码存储与密码策略\|VI-G-10 安全 §5]] |
| 服务账号 | 属于应用或系统、而不是某个人的账号，通常只读 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI-G-16 接入应用 §2]] |

## 4. 组与标识

| 术语 | 解释 | 详见 |
|---|---|---|
| memberOf | 用户条目上的一个属性，从用户这一边列出所在的组；由服务器填写，只含直接所属的组 | [[ldap-users-and-groups_zh#3. 查一个人在哪些组\|VI-G-15 用户与组 §3]] |
| 嵌套组 | 成员里包含其他组的组；要逐层展开才能拿到全部成员 | [[ldap-users-and-groups_zh#5. 嵌套组\|VI-G-15 用户与组 §5]] |
| entryUUID、objectGUID | 条目永远不变的唯一 ID，改名、移动都不变；前者是标准属性，后者是 AD 的 | [[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI-G-15 用户与组 §7]] |

## 5. Windows 与 AD

| 术语 | 解释 | 详见 |
|---|---|---|
| 域控制器（DC） | 运行 AD 的服务器，同时提供 LDAP、Kerberos 和 DNS | [[ldap-kerberos_zh#2. 一台服务器两个角色\|VI-G-23 Kerberos §2]] |
| 全局编录（GC） | 一台 AD 服务器，保存整个林里每个对象的部分属性；端口 3268 和 3269 | [[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录\|VI-G-09 分布 §3]] |
| UPN、sAMAccountName | AD 的两种登录名：`zhangsan@corp.example.com` 这种形式，以及最长 20 个字符的老式登录名 | [[ldap-users-and-groups_zh#9. AD 与 OpenLDAP 对照\|VI-G-15 用户与组 §9]] |
| SID、SPN | Windows 的安全 ID（`objectSid`）；服务主体名称，Kerberos 用它找到一个服务属于哪个账号 | [[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI-G-15 用户与组 §7]]、[[ldap-kerberos_zh#5. 排错\|VI-G-23 Kerberos §5]] |
| 主要组 | AD 用户的默认组（`primaryGroupID`，通常是 Domain Users），它不出现在 `memberOf` 里 | [[ldap-users-and-groups_zh#6. AD 的主要组陷阱\|VI-G-15 用户与组 §6]] |

## 6. Linux、网络与联合身份

| 术语 | 解释 | 详见 |
|---|---|---|
| Kerberos、KDC | 一种基于票据的登录系统，以及发票据的售票处（密钥分发中心） | [[ldap-kerberos_zh#1. 用票据代替密码\|VI-G-23 Kerberos §1]] |
| SSSD | Linux 上连接 LDAP、Kerberos 和 AD 的服务，会在本地留一份副本，并允许离线登录 | [[ldap-linux-integration_zh#3. SSSD 的作用\|VI-G-24 Linux §3]] |
| NSS、PAM | Linux 的名字服务开关（用来查用户和组），以及它的可插拔登录模块 | [[ldap-linux-integration_zh#3. SSSD 的作用\|VI-G-24 Linux §3]] |
| RADIUS | 网络设备的登录协议，常见于 VPN 和 Wi-Fi 上的 802.1X 登录 | [[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI-G-20 用途 §4]] |
| IdP | 身份提供方：一个集中的登录服务，检查用户，再给应用发签了名的断言或令牌，比如 Keycloak、Entra ID 和 Okta | [[ldap-identity-providers_zh#1. IdP 怎样使用 LDAP\|VI-G-22 身份提供方 §1]] |
| SP、RP | 参与单点登录的应用：SAML 里叫服务提供方，OIDC 里叫依赖方 | [[ldap-identity-providers_zh#1. IdP 怎样使用 LDAP\|VI-G-22 身份提供方 §1]] |
| SAML 2.0 | 一种网站单点登录标准，基于签了名的 XML 凭证（断言），2005 年发布 | [[ldap-identity-ecosystem_zh#2. 各协议的分工\|VI-G-21 身份生态 §2]] |
| OIDC | 建在 OAuth 2.0 之上的“你是谁”层，用 JSON 格式的 ID 令牌，2014 年发布 | [[ldap-identity-ecosystem_zh#2. 各协议的分工\|VI-G-21 身份生态 §2]] |
| SCIM 2.0 | 用 REST 和 JSON 在其他系统里创建、更新、删除账号的标准，2015 年发布（RFC 7643、7644） | [[ldap-provisioning-and-scim_zh#3. 一个 SCIM 请求\|VI-G-26 预配与同步 §3]] |
| JIT 预配 | 用户第一次登录时，应用自己给这个用户建账号 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI-G-16 接入应用 §2]] |
