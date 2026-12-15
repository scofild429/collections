---
title: "VI-G-13 LDAP 操作与搜索"
unlisted: true
permalink: ldap/ldap_operations_and_search_zh
---

[[ldap-operations-and-search_en|VI-G-13 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

LDAP 只有少数几个操作。**Bind** 回答“你是谁？”，**Search** 负责几乎所有的读取。这一篇列出这些操作，说明 Bind 在应用里处在哪一步，解释每个搜索设置，讲结果数量的上限和分页读取，并解释结果码，包括 Active Directory（AD）在结果码 49 背后附带的更多细节。

## 1. 全部操作

| 操作 | 做什么 | 你的应用会用吗？ |
|---|---|---|
| Bind | 说明这个连接上你是谁（登录） | 会：用服务账号登录，以及检查用户的密码 |
| Search | 按起点、深度和过滤器找条目 | 会：找用户、读属性、查组 |
| Compare | 检查一个属性是不是某个值 | 很少 |
| Add、Delete | 建立或删除一个条目 | 通常不会；一般也不允许它这样做 |
| Modify | 增加、删除或替换属性值 | 只在用户编辑自己的资料时 |
| ModifyDN | 给条目改名或移动位置 | 只有管理工具会做 |
| Extended | 扩展操作，比如 StartTLS、Who am I（RFC 4532）和 Password Modify（RFC 3062） | StartTLS 用来加密；用户改密码时用 Password Modify |
| Unbind、Abandon | 关闭连接；放弃一个还在运行的操作 | 管理连接 |

这些操作怎样在网络上传输，控制和扩展操作又怎样扩充它们，见 [[ldap-protocol_zh|VI-G-06 LDAP 协议]]。

## 2. Bind

Bind 成功后，这个连接上之后的一切都以这个身份进行；再 Bind 一次就换成另一个身份（[[ldap-protocol_zh#3. 连接状态、StartTLS 与断开通知|VI-G-06 协议 §3]]）。应用 Bind 有两个不同的原因：

| 以谁的身份 Bind | 为什么 | 细节 |
|---|---|---|
| 它自己的服务账号 | 搜索用户和组 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI-G-16 接入应用 §2]] |
| 用户本人，用用户的 DN 和用户输入的密码 | 检查这个密码 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI-G-16 接入应用 §2]] |

Bind 的几种方式（匿名、简单、SASL）、每种服务器接受的登录名，以及空密码陷阱，见[[ldap-security_zh#2. 认证与绑定方式|VI-G-10 安全 §2]]和[[ldap-security_zh#3. 空密码陷阱|VI-G-10 安全 §3]]。

## 3. 搜索参数

| 参数 | 意思 | 例子 |
|---|---|---|
| base | 搜索从哪个条目开始 | `ou=People,dc=example,dc=com` |
| scope | `base`：只有起点条目自己；`one`：只有紧挨在它下面的条目；`sub`：起点条目和它下面的一切 | `sub` |
| filter | 匹配条件（[[ldap-search-filters_zh\|VI-G-14 搜索过滤器]]） | `(uid=zhangsan)` |
| attributes | 要返回哪些属性。一个都不写就得到全部普通属性；`+` 给出隐藏的系统属性（操作属性）；`1.1` 只给 DN | `cn mail entryUUID` |
| sizeLimit、timeLimit | 最多返回几条、最多花几秒；服务器自己还有上限 | `2`、`10` |
| derefAliases | 要不要追踪别名条目（指向别的条目的指针） | `never` |
| controls | 额外的控制，比如分页（RFC 2696）或排序 | 每页 500 条 |

每种 scope 在真实数据上返回什么，见[[ldap-sample-directory_zh#5. scope 怎样改变结果|VI-G-11 示例目录 §5]]。过滤器用的是有索引的属性时，搜索最快（[[ldap-storage-and-indexing_zh#2. 索引类型|VI-G-08 存储 §2]]）。

## 4. 返回上限与分页

服务器对一次搜索能返回多少条目，设了硬性上限：

| 服务器 | 上限 |
|---|---|
| OpenLDAP | 默认每次搜索最多 500 条 |
| Active Directory | 每页最多 1000 条（`MaxPageSize`） |

要读全部，就得一页一页地读（**分页**，paging）。不分页的话，你只拿到结果的前一部分，外加一个 `sizeLimitExceeded`（结果码 4）。用分页控制（RFC 2696）时，每一页都带回一个书签（**cookie**），程序带着这个 cookie 再发同一个搜索，直到返回的 cookie 为空：

```mermaid
sequenceDiagram
  participant App as 应用
  participant S as LDAP 服务器
  App->>S: 带分页控制搜索，每页 500 条
  S-->>App: 第 1 到 500 条，附带 cookie
  App->>S: 同一个搜索，带上 cookie
  S-->>App: 第 501 到 1000 条，附带 cookie
  App->>S: 同一个搜索，带上 cookie
  S-->>App: 最后几条，cookie 为空
```

分页控制的 OID 见[[ldap-protocol_zh#4. 控制与扩展操作|VI-G-06 协议 §4]]。

## 5. 结果码

| 码 | 名称 | 常见原因 |
|---|---|---|
| 0 | success | 成功 |
| 4 | sizeLimitExceeded | 结果超过上限；改用分页读取（§4） |
| 10 | referral | 跨 AD 域搜索，服务器说“去别处找”；关掉自动跟随，或者改用全局编录（[[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录\|VI-G-09 分布 §3]]） |
| 32 | noSuchObject | base DN 错了，或者你无权看到它 |
| 34 | invalidDNSyntax | DN 写得不对，比如一个逗号没转义（[[ldap-data-model_zh#5. DN 的几条规矩\|VI-G-12 数据模型 §5]]） |
| 49 | invalidCredentials | 密码错了、没有这个用户，或者账号被锁、已过期 |
| 50 | insufficientAccessRights | 服务账号无权做这件事 |
| 53 | unwillingToPerform | 服务器拒绝执行，比如在没加密的连接上改密码 |
| -1 | Can't contact LDAP server | 程序连不上：查地址、端口、防火墙或加密（TLS）握手 |

## 6. AD 的错误细节

AD 会在结果码 49 的错误信息里加一个 `data` 码，比如 `AcceptSecurityContext error, data 52e, v4563`。

| data | 意思 |
|---|---|
| 525 | 没有这个用户 |
| 52e | 密码错误 |
| 530 | 这个时间段不允许登录 |
| 531 | 不允许从这台电脑登录 |
| 532 | 密码已过期 |
| 533 | 账号已停用（disabled） |
| 701 | 账号已过期 |
| 773 | 必须先修改密码 |
| 775 | 账号已锁定 |

> [!warning] 这些细节不要出现在登录页上
> 只把它们写进日志。对用户永远只说“用户名或密码错误”；把真实原因显示出来，就等于告诉陌生人谁在这家公司工作。
