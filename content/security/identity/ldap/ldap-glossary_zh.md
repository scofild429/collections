---
title: "VI.G.29 LDAP 术语表"
unlisted: true
permalink: ldap/ldap_glossary_zh
---

[[ldap-glossary_en|VI.G.29 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

这组笔记用到的术语，按主题排列，遇到缩写回来查。每个术语都链接到详细解释它的章节。

## 1. 目录与数据模型

| 术语 | 解释 | 详见 |
|---|---|---|
| 目录服务 | 按层级存放人、组、设备等对象并提供查询的服务，为读多写少而优化 | [[ldap-directory-concepts_zh#3. 目录擅长什么\|VI.G.02 LDAP 与目录 §3]] |
| DIT（目录信息树） | 目录里全部条目组成的那棵树 | [[ldap-design-principles_zh#1. 四个模型\|VI.G.05 设计 §1]] |
| 条目（entry） | 树上的一个节点，由一个 DN 和一组属性组成 | [[ldap-data-model_zh\|VI.G.13 数据模型]] |
| DN | 条目的全局唯一名字，从叶写到根，如 `uid=zhangsan,ou=People,dc=example,dc=com` | [[ldap-data-model_zh#1. DN 与 RDN\|VI.G.13 数据模型 §1]] |
| RDN | DN 最左边的一段，只要求在同一个父条目下唯一 | [[ldap-data-model_zh#1. DN 与 RDN\|VI.G.13 数据模型 §1]] |
| 后缀、命名上下文 | 一台服务器负责的子树的根，如 `dc=example,dc=com` | [[ldap-distribution-and-replication_zh#1. 命名上下文与后缀\|VI.G.09 分布 §1]] |
| Base DN | 搜索的起点，应用的 LDAP 配置里几乎都有这一项 | [[ldap-operations-and-search_zh#3. 搜索参数\|VI.G.14 操作与搜索 §3]] |
| 属性（attribute） | 条目里的“名字: 值”，多数可以有多个值 | [[ldap-data-model_zh#2. 属性\|VI.G.13 数据模型 §2]] |
| 操作属性 | 由服务器维护的属性，如 `entryUUID`、`modifyTimestamp`、`memberOf`，默认不返回 | [[ldap-data-model_zh#4. 操作属性\|VI.G.13 数据模型 §4]] |
| objectClass | 条目的类型，规定必须有和可以有的属性；分结构型、辅助型、抽象型 | [[ldap-data-model_zh#3. objectClass\|VI.G.13 数据模型 §3]] |
| schema | 全部属性类型和 objectClass 的定义，包括名字、OID、语法和匹配规则 | [[ldap-schema-and-oids_zh#1. 每个元素都有 OID\|VI.G.07 Schema §1]] |
| OID | 点分数字形式的全球唯一标识。schema 元素、控制、扩展操作都用它命名 | [[ldap-schema-and-oids_zh#1. 每个元素都有 OID\|VI.G.07 Schema §1]] |
| LDIF | 描述条目和修改的纯文本格式（RFC 2849） | [[ldap-data-model_zh#6. LDIF\|VI.G.13 数据模型 §6]] |
| RootDSE | DN 为空的特殊条目，服务器在这里介绍自己：支持的版本、控制、命名上下文等 | [[ldap-exploring-a-directory_zh#3. 读 RootDSE\|VI.G.19 动手探索 §3]] |

## 2. 协议与操作

| 术语 | 解释 | 详见 |
|---|---|---|
| BER | ASN.1 的二进制编码规则，每个字段都是“类型、长度、值”三段。LDAP 消息用它编码 | [[ldap-protocol_zh#1. 逐字节看一次绑定请求\|VI.G.06 协议 §1]] |
| Bind | 确认当前连接身份的操作 | [[ldap-operations-and-search_zh#2. Bind\|VI.G.14 操作与搜索 §2]] |
| 匿名绑定、未认证绑定 | 不带凭据的绑定。有 DN 但密码为空属于后者，得到的同样是匿名身份 | [[ldap-security_zh#3. 空密码陷阱\|VI.G.10 安全 §3]] |
| SASL | 可插拔的认证框架，常见机制有 GSSAPI（Kerberos）和 EXTERNAL（客户端证书） | [[ldap-security_zh#2. 认证与绑定方式\|VI.G.10 安全 §2]] |
| StartTLS、LDAPS | 前者在 389 端口的明文连接上升级为 TLS；后者在 636 端口一开始就用 TLS | [[ldap-security_zh#4. 传输加密\|VI.G.10 安全 §4]] |
| 控制（control） | 附加在一次操作上的可选参数，比如分页、排序，用 OID 标识 | [[ldap-protocol_zh#4. 控制与扩展操作\|VI.G.06 协议 §4]] |
| 扩展操作 | 协议预留的自定义操作，如 StartTLS、Who am I、Password Modify | [[ldap-protocol_zh#4. 控制与扩展操作\|VI.G.06 协议 §4]] |
| 引用（referral） | 服务器告诉客户端去另一台服务器继续操作 | [[ldap-distribution-and-replication_zh#2. 引用与链接\|VI.G.09 分布 §2]] |
| 链接（chaining） | 服务器替客户端去另一台服务器查询，再把结果转回来 | [[ldap-distribution-and-replication_zh#2. 引用与链接\|VI.G.09 分布 §2]] |

## 3. 安全、复制与账号

| 术语 | 解释 | 详见 |
|---|---|---|
| syncrepl | OpenLDAP 的复制机制，基于 RFC 4533 的内容同步操作 | [[ldap-distribution-and-replication_zh#5. 各家怎样实现复制\|VI.G.09 分布 §5]] |
| 多主复制 | 多台服务器都能写，相互复制并按规则解决冲突 | [[ldap-distribution-and-replication_zh#4. 单主复制与多主复制\|VI.G.09 分布 §4]] |
| ACL、ACI | 访问控制规则。OpenLDAP 写在 `olcAccess`，389 DS 叫 ACI，AD 用对象上的安全描述符 | [[ldap-security_zh#6. 授权与访问控制\|VI.G.10 安全 §6]] |
| ppolicy | 基于草案 draft-behera-ldap-password-policy 的密码策略，管锁定、过期和历史密码 | [[ldap-security_zh#5. 密码存储与密码策略\|VI.G.10 安全 §5]] |
| 服务账号 | 给应用或系统用的非个人账号，通常只读 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI.G.17 接入应用 §2]] |

## 4. 组与标识

| 术语 | 解释 | 详见 |
|---|---|---|
| memberOf | 用户条目上反向列出所属组的属性，由服务器生成，只含直接组 | [[ldap-users-and-groups_zh#3. 查一个人在哪些组\|VI.G.16 用户与组 §3]] |
| 嵌套组 | 组的成员又是组，要递归展开才能得到全部成员 | [[ldap-users-and-groups_zh#5. 嵌套组\|VI.G.16 用户与组 §5]] |
| entryUUID、objectGUID | 条目的永久唯一 ID，改名、移动都不变；前者是标准属性，后者是 AD 的 | [[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI.G.16 用户与组 §7]] |

## 5. Windows 与 AD

| 术语 | 解释 | 详见 |
|---|---|---|
| 域控（DC） | 运行 AD 的服务器，同时提供 LDAP、Kerberos 和 DNS | [[ldap-kerberos_zh#2. 一台服务器两个角色\|VI.G.24 Kerberos §2]] |
| 全局编录（GC） | 保存整个林所有对象部分属性的 AD 服务器，端口 3268、3269 | [[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录\|VI.G.09 分布 §3]] |
| UPN、sAMAccountName | AD 的两种登录名：`zhangsan@corp.example.com` 形式，以及最长 20 个字符的传统登录名 | [[ldap-users-and-groups_zh#9. AD 与 OpenLDAP 对照\|VI.G.16 用户与组 §9]] |
| SID、SPN | Windows 的安全标识（`objectSid`）；Kerberos 用来找到服务所属账号的服务主体名称 | [[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI.G.16 用户与组 §7]]、[[ldap-kerberos_zh#5. 排错\|VI.G.24 Kerberos §5]] |
| 主要组 | AD 用户的默认组（`primaryGroupID`，通常是 Domain Users），不出现在 `memberOf` 里 | [[ldap-users-and-groups_zh#6. AD 的主要组陷阱\|VI.G.16 用户与组 §6]] |

## 6. Linux、网络与联合身份

| 术语 | 解释 | 详见 |
|---|---|---|
| Kerberos、KDC | 基于票据的认证协议，以及签发票据的密钥分发中心 | [[ldap-kerberos_zh#1. 用票据代替密码\|VI.G.24 Kerberos §1]] |
| SSSD | Linux 上对接 LDAP、Kerberos 和 AD 的系统服务，带缓存和离线登录 | [[ldap-linux-integration_zh#3. SSSD 的作用\|VI.G.25 Linux §3]] |
| NSS、PAM | Linux 查询用户和组的名字服务开关，以及可插拔认证模块 | [[ldap-linux-integration_zh#3. SSSD 的作用\|VI.G.25 Linux §3]] |
| RADIUS | 网络设备使用的认证协议，常见于 VPN 和 Wi-Fi 的 802.1X 认证 | [[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI.G.21 用途 §4]] |
| IdP | 身份提供方：负责认证用户，再给应用签发断言或令牌，例如 Keycloak、Entra ID、Okta | [[ldap-identity-providers_zh#1. IdP 怎样使用 LDAP\|VI.G.23 身份提供方 §1]] |
| SP、RP | 接入单点登录的应用。SAML 里叫服务提供方，OIDC 里叫依赖方 | [[ldap-identity-providers_zh#1. IdP 怎样使用 LDAP\|VI.G.23 身份提供方 §1]] |
| SAML 2.0 | 基于 XML 断言的 Web 单点登录标准，2005 年发布 | [[ldap-identity-ecosystem_zh#2. 各协议的分工\|VI.G.22 身份生态 §2]] |
| OIDC | 建立在 OAuth 2.0 之上的身份层，用 JSON 格式的 ID Token，2014 年发布 | [[ldap-identity-ecosystem_zh#2. 各协议的分工\|VI.G.22 身份生态 §2]] |
| SCIM 2.0 | 用 REST 和 JSON 创建、更新、删除账号的预配标准，2015 年发布（RFC 7643、7644） | [[ldap-provisioning-and-scim_zh#3. 一个 SCIM 请求\|VI.G.27 预配与同步 §3]] |
| JIT 预配 | 用户第一次登录时，应用自动为他建号 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI.G.17 接入应用 §2]] |
