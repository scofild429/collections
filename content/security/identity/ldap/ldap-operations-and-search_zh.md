---
title: "VI.G.14 LDAP 的操作与搜索"
unlisted: true
permalink: ldap/ldap_operations_and_search_zh
---

[[ldap-operations-and-search_en|VI.G.14 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

常用操作只有几个：Bind 回答“你是谁”，Search 负责几乎所有读取。本篇列出全部操作，说明 Bind 在应用里的位置，解释每个搜索参数，讲返回上限和分页，并给出结果码速查，包括 AD 藏在 49 后面的具体原因。

## 1. 全部操作

| 操作 | 作用 | 你的应用会用吗 |
|---|---|---|
| Bind | 给当前连接确认身份 | 会：服务账号登录；校验用户密码 |
| Search | 按 base、scope、filter 查条目 | 会：找用户、取属性、查组 |
| Compare | 判断某属性是否等于某值 | 很少 |
| Add、Delete | 新增、删除条目 | 一般没有这个权限 |
| Modify | 增加、删除、替换属性值 | 只在做自助改资料时 |
| ModifyDN | 改名或移动条目 | 管理工具才用 |
| Extended | 扩展操作：StartTLS、Who am I（RFC 4532）、Password Modify（RFC 3062）等 | StartTLS 加密；用户改密码 |
| Unbind、Abandon | 关闭连接；放弃进行中的操作 | 连接管理 |

这些操作在网络上怎样传输、控制和扩展操作怎样扩展它们，见 [[ldap-protocol_zh|VI.G.06 LDAP 协议]]。

## 2. Bind

Bind 成功后，这条连接上的后续操作都以该身份执行，再次 Bind 就换了身份（见[[ldap-protocol_zh#3. 连接状态、StartTLS 与断开通知|VI.G.06 协议 §3]]）。应用做 Bind 有两个目的：

| 以谁的身份 Bind | 目的 | 细节 |
|---|---|---|
| 应用自己的服务账号 | 搜索用户和组 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI.G.17 接入应用 §2]] |
| 用户本人：用户的 DN 加上他输入的密码 | 校验这个密码 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI.G.17 接入应用 §2]] |

绑定方式（匿名、简单绑定、SASL）、各服务器接受的绑定名，以及空密码陷阱，见[[ldap-security_zh#2. 认证与绑定方式|VI.G.10 安全 §2]]和[[ldap-security_zh#3. 空密码陷阱|VI.G.10 安全 §3]]。

## 3. 搜索参数

| 参数 | 含义 | 例子 |
|---|---|---|
| base | 从哪个条目开始找 | `ou=People,dc=example,dc=com` |
| scope | `base`：只看起点自己；`one`：只看直接子条目；`sub`：起点和全部后代 | `sub` |
| filter | 匹配条件（见[[ldap-search-filters_zh\|VI.G.15 搜索过滤器]]） | `(uid=zhangsan)` |
| attributes | 要返回的属性。不写返回全部普通属性；`+` 返回操作属性；`1.1` 只要 DN | `cn mail entryUUID` |
| sizeLimit、timeLimit | 最多返回几条、最多花几秒；服务器另有上限 | `2`、`10` |
| derefAliases | 是否跟随别名条目 | `never` |
| controls | 附加控制，比如分页（RFC 2696）、排序 | 每页 500 条 |

三种 scope 在实际数据上的区别见[[ldap-sample-directory_zh#5. scope 怎样改变结果|VI.G.11 示例目录 §5]]。过滤器用上索引，搜索才快（见[[ldap-storage-and-indexing_zh#2. 索引类型|VI.G.08 存储 §2]]）。

## 4. 返回上限与分页

服务器对一次搜索能返回多少有硬上限：

| 服务器 | 上限 |
|---|---|
| OpenLDAP | 默认一次最多返回 500 条 |
| AD | 每页最多 1000 条（MaxPageSize） |

全量读取一定要用分页，否则只拿到前一部分，还会收到 `sizeLimitExceeded`（结果码 4）。用分页控制（RFC 2696）时，每一页都附带一个 cookie，客户端带着它再发同一个搜索，直到返回的 cookie 为空：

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

分页控制的 OID 见[[ldap-protocol_zh#4. 控制与扩展操作|VI.G.06 协议 §4]]。

## 5. 结果码

| 码 | 名称 | 常见原因 |
|---|---|---|
| 0 | success | 成功 |
| 4 | sizeLimitExceeded | 结果超过上限，改用分页（见 §4） |
| 10 | referral | AD 跨域；关闭自动追踪或改用全局编录（见[[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录\|VI.G.09 分布 §3]]） |
| 32 | noSuchObject | base DN 写错，或者没有权限看到它 |
| 34 | invalidDNSyntax | DN 格式错，比如逗号没转义（见[[ldap-data-model_zh#5. DN 的几条规矩\|VI.G.13 数据模型 §5]]） |
| 49 | invalidCredentials | 密码错、用户不存在、账号被锁或过期 |
| 50 | insufficientAccessRights | 服务账号权限不够 |
| 53 | unwillingToPerform | 服务器拒绝执行，比如在明文连接上改密码 |
| -1 | Can't contact LDAP server | 客户端连不上：地址、端口、防火墙或 TLS 握手 |

## 6. AD 的错误细节

AD 在结果码 49 的错误信息里附带 data 码，例如 `AcceptSecurityContext error, data 52e, v4563`。

| data | 含义 |
|---|---|
| 525 | 用户不存在 |
| 52e | 密码错误 |
| 530 | 此时段不允许登录 |
| 531 | 不允许从这台机器登录 |
| 532 | 密码已过期 |
| 533 | 账号已禁用 |
| 701 | 账号已过期 |
| 773 | 必须先修改密码 |
| 775 | 账号已锁定 |

> [!warning] 这些细节不要出现在登录页上
> 只写进日志。返回给用户的一律是“用户名或密码错误”，否则等于告诉别人谁在公司。
