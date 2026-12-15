---
title: "VI-G-06 LDAP 协议"
unlisted: true
permalink: ldap/ldap_protocol_zh
---

[[ldap-protocol_en|VI-G-06 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

在网络上，LDAP 是一串带编号的二进制消息，一个连接可以同时承载好几个请求。这一篇拆开一次真实的登录请求（一次 **bind**），说明消息编号怎样让请求交错进行，解释连接状态、StartTLS 和“我要断开你了”的通知，列出常见的控制和扩展操作，并给出端口。各个操作本身见 [[ldap-operations-and-search_zh|VI-G-13 操作与搜索]]。

## 1. 逐字节看一次绑定请求

LDAP 消息用一种叫 ASN.1 的写法描述，再用 BER 变成字节，两者都是从 X.500 继承来的（[[ldap-history_zh#2. X.500 与它留下的数据模型|VI-G-03 历史 §2]]）。每个 BER 字段都有三部分：类型、长度、值，就像一个贴了标签、写明自己多大的盒子。下面是一个完整的简单绑定请求，46 字节；每个字段的类型和长度字节用粗体标出，层级表示哪个盒子装在哪个盒子里。

| 字节 | 层级 | 意思 |
|---|---|---|
| **30 2c** | 0 | LDAPMessage：一个 SEQUENCE，后面还有 44 字节 |
| **02 01** 01 | 1 | messageID = 1。程序给每个请求编号，回复带着同一个编号 |
| **60 27** | 1 | BindRequest：[APPLICATION 0]，后面还有 39 字节 |
| **02 01** 03 | 2 | version = 3 |
| **04 1a** 63 6e 3d 61 64 6d 69 6e 2c 64 63 3d 65 78 61 6d 70 6c 65 2c 64 63 3d 63 6f 6d | 2 | name：26 字节的字符串 `cn=admin,dc=example,dc=com` |
| **80 06** 73 65 63 72 65 74 | 2 | simple 认证：[0]，6 字节，就是密码 `secret` 本身。**没有 TLS 时，网络上谁都能读到它。** |

```mermaid
flowchart LR
  M["LDAPMessage<br/>30 2c"] --> ID["messageID = 1<br/>02 01 01"]
  M --> B["BindRequest<br/>60 27"]
  B --> V["version = 3<br/>02 01 03"]
  B --> NM["name<br/>04 1a，26 字节"]
  B --> PW["simple 密码<br/>80 06，6 字节"]
  style PW fill:#cc0e57,color:#ffffff,stroke:#cc0e57
```

服务器回复 `30 0c 02 01 01 61 07 0a 01 00 04 00 04 00`：messageID 1，BindResponse，resultCode 0，也就是成功。一个字段一个字段地看：

| 字节 | 意思 |
|---|---|
| **30 0c** | LDAPMessage，后面还有 12 字节 |
| **02 01** 01 | messageID = 1，和请求的编号相同 |
| **61 07** | BindResponse：[APPLICATION 1]，后面还有 7 字节 |
| **0a 01** 00 | resultCode = 0，成功 |
| **04 00** | matchedDN：空 |
| **04 00** | diagnosticMessage：空 |

其他结果码是什么意思，见 [[ldap-operations-and-search_zh#5. 结果码|VI-G-13 操作与搜索 §5]]；用 TLS 保护密码见 [[ldap-security_zh#4. 传输加密|VI-G-10 安全 §4]]。

## 2. 一条连接上的编号消息

因为每条消息都带一个 messageID，程序不用等一个请求做完再发下一个；服务器的回复靠同一个编号和请求对应起来，就像外卖柜台的取餐号。一次 Search 的回答是一串消息：每个匹配的条目一条 SearchResultEntry，最后一条 SearchResultDone 带着结果码。

一个连接上交错进行的两个搜索：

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

- **连接记得你是谁。**Bind 成功后，这个连接上之后的一切都以这个身份进行；再 Bind 一次就换成另一个身份。如果连接从连接池里反复取用，这一点很重要（[[ldap-app-integration_zh#6. 连接与运维|VI-G-16 接入应用 §6]]）。
- **StartTLS** 把一个没加密的连接变成加密的。
- **断开通知。**服务器不得不意外关闭一个连接时，会先发一条“断开通知”（notice of disconnection）。

## 4. 控制与扩展操作

附加功能有两种，都用 OID 命名。服务器在 RootDSE 的 `supportedControl` 和 `supportedExtension` 属性里列出它支持哪些（读取方法见 [[ldap-exploring-a-directory_zh#3. 读 RootDSE|VI-G-18 动手探索 §3]]）：

- **控制**（control）挂在一个已有的操作上，带一个“关键”（critical）标志。服务器不认识一个关键控制时，必须拒绝整个操作；不认识的非关键控制可以忽略。
- **扩展操作**（extended operation）定义全新的请求和回复，比如 StartTLS 和 Who am I。

常见的控制和扩展操作：

| 名称 | OID | 用来做什么 |
|---|---|---|
| 分页（RFC 2696） | `1.2.840.113556.1.4.319` | 分批取回很大的结果 |
| 服务器端排序（RFC 2891） | `1.2.840.113556.1.4.473` | 让服务器排好序再发回来 |
| ManageDsaIT（RFC 3296） | `2.16.840.1.113730.3.4.2` | 像改普通条目一样改“去别处找”（引用）条目 |
| 代理授权（RFC 4370） | `2.16.840.1.113730.3.4.18` | 以另一个用户的身份做一个操作 |
| 内容同步（RFC 4533） | `1.3.6.1.4.1.4203.1.9.1.1` | OpenLDAP 在服务器之间用 syncrepl 复制 |
| StartTLS，扩展操作 | `1.3.6.1.4.1.1466.20037` | 升级成加密连接 |
| Password Modify，扩展操作（RFC 3062） | `1.3.6.1.4.1.4203.1.11.1` | 改密码 |
| Who am I，扩展操作（RFC 4532） | `1.3.6.1.4.1.4203.1.11.3` | 查询当前的身份 |

OID 的开头说明了它从哪里来；各个开头列在 [[ldap-schema-and-oids_zh#4. OID 前缀里的历史|VI-G-07 Schema §4]]。分页控制挂在微软的编号下，是因为它的规范大部分是微软工程师写的。

## 5. 端口

| 端口 | 用途 |
|---|---|
| 389 | LDAP。默认不加密；可以用 StartTLS 切换成加密 |
| 636 | LDAPS：从连接打开的那一刻起就加密（TLS） |
| 3268、3269 | 只有 AD：全局编录（Global Catalog），一次搜遍整个林；3268 不加密，3269 用 TLS（[[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录\|VI-G-09 分布 §3]]） |

LDAPS 和 StartTLS 怎么选、怎样检查证书，见 [[ldap-security_zh#4. 传输加密|VI-G-10 安全 §4]]。
