---
title: "VI.G.06 LDAP 协议：消息、BER 编码与扩展"
unlisted: true
permalink: ldap/ldap_protocol_zh
---

[[ldap-protocol_en|VI.G.06 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

在网线上，LDAP 是一串带编号的二进制消息，一条连接可以同时跑多个请求。本篇逐字节拆开一次真实的绑定请求，说明消息编号怎样让请求交错进行，讲连接状态、StartTLS 和断开通知，列出常见的控制和扩展操作，并给出端口。各个操作本身见 [[ldap-operations-and-search_zh|VI.G.14 操作与搜索]]。

## 1. 逐字节看一次绑定请求

LDAP 消息用 ASN.1 定义、用 BER 编码，这是从 X.500 继承来的（见[[ldap-history_zh#2. X.500 与它留下的数据模型|VI.G.03 历史 §2]]）。每个字段都是“类型、长度、值”三段，这叫 BER 编码。下面是一次简单绑定请求，共 46 字节；粗体是每个字段的类型和长度，“层级”表示嵌套关系。

| 字节 | 层级 | 含义 |
|---|---|---|
| **30 2c** | 0 | LDAPMessage：一个 SEQUENCE，后面还有 44 字节 |
| **02 01** 01 | 1 | messageID = 1。客户端给每个请求编号，响应带回同一个编号 |
| **60 27** | 1 | BindRequest：[APPLICATION 0]，后面还有 39 字节 |
| **02 01** 03 | 2 | version = 3 |
| **04 1a** 63 6e 3d 61 64 6d 69 6e 2c 64 63 3d 65 78 61 6d 70 6c 65 2c 64 63 3d 63 6f 6d | 2 | name：26 字节的字符串 `cn=admin,dc=example,dc=com` |
| **80 06** 73 65 63 72 65 74 | 2 | simple 认证：[0]，6 字节，就是密码 `secret` 本身。**没有 TLS 时，网络上谁都能看到。** |

```mermaid
flowchart LR
  M["LDAPMessage<br/>30 2c"] --> ID["messageID = 1<br/>02 01 01"]
  M --> B["BindRequest<br/>60 27"]
  B --> V["version = 3<br/>02 01 03"]
  B --> NM["name<br/>04 1a，26 字节"]
  B --> PW["simple 密码<br/>80 06，6 字节"]
  style PW fill:#cc0e57,color:#ffffff,stroke:#cc0e57
```

服务器的回复是 `30 0c 02 01 01 61 07 0a 01 00 04 00 04 00`：messageID 1，BindResponse，resultCode 0，也就是成功。逐个字段看：

| 字节 | 含义 |
|---|---|
| **30 0c** | LDAPMessage，后面还有 12 字节 |
| **02 01** 01 | messageID = 1，和请求对上 |
| **61 07** | BindResponse：[APPLICATION 1]，后面还有 7 字节 |
| **0a 01** 00 | resultCode = 0，成功 |
| **04 00** | matchedDN：空 |
| **04 00** | diagnosticMessage：空 |

其他结果码的含义见 [[ldap-operations-and-search_zh#5. 结果码|VI.G.14 操作与搜索 §5]]；用 TLS 保护密码见 [[ldap-security_zh#4. 传输加密|VI.G.10 安全 §4]]。

## 2. 一条连接上的编号消息

每条消息都带一个 messageID，客户端不必等上一个请求结束就能发下一个，服务器的响应用同一个编号对回去。一次 Search 的结果是一串消息：每个命中的条目一条 SearchResultEntry，最后一条 SearchResultDone 带回结果码。

同一条连接上交错进行的两个搜索：

```mermaid
sequenceDiagram
  participant C as 客户端
  participant S as 服务器
  C->>S: 编号 2，SearchRequest ou=People (uid=zhang*)
  C->>S: 编号 3，SearchRequest ou=Groups (member=…)
  S-->>C: 编号 3，SearchResultEntry cn=developers
  S-->>C: 编号 2，SearchResultEntry uid=zhangsan
  S-->>C: 编号 3，SearchResultDone success
  S-->>C: 编号 2，SearchResultDone success
```

| 方向 | 编号 | 消息 |
|---|---|---|
| 客户端 → 服务器 | 2 | SearchRequest：`ou=People`，`(uid=zhang*)` |
| 客户端 → 服务器 | 3 | SearchRequest：`ou=Groups`，`(member=…)` |
| 服务器 → 客户端 | 3 | SearchResultEntry：`cn=developers` |
| 服务器 → 客户端 | 2 | SearchResultEntry：`uid=zhangsan` |
| 服务器 → 客户端 | 3 | SearchResultDone：success |
| 服务器 → 客户端 | 2 | SearchResultDone：success |

## 3. 连接状态、StartTLS 与断开通知

- **连接是有状态的。** Bind 成功后，这条连接上的后续操作都以该身份执行，再次 Bind 就换了身份。这一点对连接池很重要（见[[ldap-app-integration_zh#6. 连接与运维|VI.G.17 接入应用 §6]]）。
- **StartTLS** 能把明文连接升级为加密连接。
- **断开通知。** 服务器要异常关闭连接时，会先发一条“断开通知”。

## 4. 控制与扩展操作

扩展靠两种机制，都用 OID 标识；服务器在 RootDSE 的 `supportedControl` 和 `supportedExtension` 里公开自己支持哪些（读 RootDSE 的方法见[[ldap-exploring-a-directory_zh#3. 读 RootDSE|VI.G.19 动手探索 §3]]）：

- **控制：** 附加在已有操作上，带一个“是否关键”的标志。服务器不认识关键控制时必须拒绝整个操作，不认识非关键控制可以忽略。
- **扩展操作：** 定义全新的请求和响应，例如 StartTLS、Who am I。

常见的控制和扩展操作：

| 名称 | OID | 用途 |
|---|---|---|
| 分页（RFC 2696） | `1.2.840.113556.1.4.319` | 分批取回大量结果 |
| 服务器端排序（RFC 2891） | `1.2.840.113556.1.4.473` | 让服务器排好序再返回 |
| ManageDsaIT（RFC 3296） | `2.16.840.1.113730.3.4.2` | 把引用条目当普通条目修改 |
| 代理授权（RFC 4370） | `2.16.840.1.113730.3.4.18` | 以另一个用户的身份执行操作 |
| 内容同步（RFC 4533） | `1.3.6.1.4.1.4203.1.9.1.1` | OpenLDAP 的 syncrepl 复制 |
| StartTLS，扩展操作 | `1.3.6.1.4.1.1466.20037` | 升级为加密连接 |
| Password Modify，扩展操作（RFC 3062） | `1.3.6.1.4.1.4203.1.11.1` | 修改密码 |
| Who am I，扩展操作（RFC 4532） | `1.3.6.1.4.1.4203.1.11.3` | 查询当前身份 |

OID 的前缀透露了出处，各前缀的归属见 [[ldap-schema-and-oids_zh#4. OID 前缀里的历史|VI.G.07 Schema §4]]。分页控制在微软名下，是因为这份规范主要由微软的工程师撰写。

## 5. 端口

| 端口 | 用途 |
|---|---|
| 389 | LDAP。默认明文，可以用 StartTLS 升级成加密连接 |
| 636 | LDAPS，连接一建立就是 TLS |
| 3268、3269 | 仅 AD：全局编录（Global Catalog），一次搜遍整个林；前者明文，后者 TLS（见[[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录\|VI.G.09 分布 §3]]） |

LDAPS 和 StartTLS 怎么选、怎样校验证书，见 [[ldap-security_zh#4. 传输加密|VI.G.10 安全 §4]]。
