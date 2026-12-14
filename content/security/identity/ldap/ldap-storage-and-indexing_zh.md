---
title: "VI.G.08 LDAP 的存储引擎与索引"
unlisted: true
permalink: ldap/ldap_storage_and_indexing_zh
---

[[ldap-storage-and-indexing_en|VI.G.08 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

读得快，靠内存映射和为过滤器建的索引。LDAP 只规定协议，不规定怎么存；各家的存储引擎不同，但都为读优化。本篇介绍几种存储引擎、索引类型和索引的配置方法。

## 1. 存储引擎

| 服务器 | 存储引擎 | 说明 |
|---|---|---|
| OpenLDAP | back-mdb 后端，底层是 LMDB | 把数据库文件映射进内存，用写时复制的 B+ 树，读者之间互不加锁，读取几乎没有额外开销；同一时刻只允许一个写者 |
| AD | Windows 的 ESE 存储引擎 | 数据在域控的 `ntds.dit` 文件里 |
| 389 DS | 长期使用 Berkeley DB | 新版本转向 LMDB |

LMDB 是 OpenLDAP 在 2011 年推出的（见[[ldap-implementations_zh#3. 开源的两条主线|VI.G.04 实现 §3]]）。

## 2. 索引类型

搜索快不快，主要看过滤器能不能用上索引。没有索引的属性只能逐条扫描，在大目录上会很慢，有的服务器会直接拒绝，或在日志里报警。

| 索引类型 | 加速哪种过滤器 | 例子 |
|---|---|---|
| pres（存在） | 有没有这个属性 | `(mail=*)` |
| eq（相等） | 等值匹配 | `(uid=zhangsan)` |
| sub（子串） | 通配匹配 | `(cn=张*)` |
| approx（近似） | 近似匹配 | `(cn~=zhang)` |

过滤器语法本身见 [[ldap-search-filters_zh#1. 过滤器语法|VI.G.15 搜索过滤器 §1]]。

## 3. 配置索引

这是 OpenLDAP 的索引配置示例（`cn=config`）：

```text
olcDbIndex: objectClass eq
olcDbIndex: uid,mail eq,sub
olcDbIndex: member,memberOf eq
olcDbIndex: entryUUID eq
```

AD 的索引在 schema 里用 searchFlags 标记，常用属性默认已经建好。

写应用时：

- 尽量用有索引的属性过滤；
- 少用以 `*` 开头的通配；
- 只请求需要的属性（见[[ldap-operations-and-search_zh#3. 搜索参数|VI.G.14 操作与搜索 §3]]）。
