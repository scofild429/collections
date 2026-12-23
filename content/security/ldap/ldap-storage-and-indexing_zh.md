---
title: "VI-G-08 存储引擎与索引"
unlisted: true
permalink: ldap/ldap_storage_and_indexing_zh
---

[[ldap-storage-and-indexing_en|VI-G-08 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

LDAP 目录查询快，有两个原因：它把数据放在几乎可以像内存一样读取的地方，并且为常用的搜索建好 **索引**（index），就像书后的索引让你不用一页页翻。LDAP 只规定程序怎样和服务器通信，不规定数据怎样存储，所以每家服务器都有自己的存储引擎；它们都是为读而设计的。

这一篇讲这些引擎、索引的种类，以及索引怎样设置。

## 1. 存储引擎

| 服务器 | 存储引擎 | 说明 |
|---|---|---|
| OpenLDAP | back-mdb 后端，底层是 LMDB | 把数据库文件映射进内存，用一棵 B+ 树，改动写到新的副本里而不是覆盖原处（写时复制，copy-on-write）。读操作互不阻塞，所以读几乎没有额外开销；同一时刻只允许一个写操作。 |
| Active Directory | Windows 的 ESE（Extensible Storage Engine） | 数据在域控制器的 `ntds.dit` 文件里。 |
| 389 DS | 长期用 Berkeley DB | 新版本正在转向 LMDB。 |

LMDB 是 OpenLDAP 在 2011 年推出的（见[[ldap-implementations_zh#3. 开源的两条主线|VI-G-04 实现 §3]]）。

## 2. 索引类型

一次搜索快不快，主要看它的过滤器能不能用上索引。没有索引的字段（属性）只能逐条扫描，在大目录里很慢；有的服务器干脆拒绝这种搜索，或者在日志里记一条警告。

| 索引类型 | 让什么变快 | 过滤器例子 |
|---|---|---|
| pres（存在） | 判断这个属性是否存在 | `(mail=*)` |
| eq（相等） | 完全相同 | `(uid=zhangsan)` |
| sub（子串） | 带通配符的匹配 | `(cn=张*)` |
| approx（近似） | 近似匹配 | `(cn~=zhang)` |

过滤器语法本身见 [[ldap-search-filters_zh#1. 过滤器语法|VI-G-14 搜索过滤器 §1]]。

## 3. 配置索引

OpenLDAP 里的索引设置（`cn=config`）：

```text
olcDbIndex: objectClass eq
olcDbIndex: uid,mail eq,sub
olcDbIndex: member,memberOf eq
olcDbIndex: entryUUID eq
```

Active Directory（AD）在它的 schema 里用 `searchFlags` 标出哪些属性有索引，常用的属性在安装后就已经有索引。

写应用时：

- 尽量按有索引的属性搜索；
- 别用以 `*` 开头的通配（就像要找所有以“-ing”*结尾*的词：索引帮不上忙）；
- 只请求你需要的属性（见[[ldap-operations-and-search_zh#3. 搜索参数|VI-G-13 操作与搜索 §3]]）。
