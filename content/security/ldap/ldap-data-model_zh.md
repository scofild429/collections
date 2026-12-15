---
title: "VI-G-12 LDAP 数据模型"
unlisted: true
permalink: ldap/ldap_data_model_zh
---

[[ldap-data-model_en|VI-G-12 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

目录里的每条记录是一个 **条目**（entry）：一个完整的名字（**DN**）加上一组 **属性**（attribute，名字和值成对），而它的 **objectClass** 决定它可以有哪些属性。这一篇讲 DN 和 RDN、属性、objectClass、隐藏的系统属性、代码里处理 DN 的规则、LDIF 文本格式，以及你最常遇到的属性。例子来自[[ldap-sample-directory_zh|VI-G-11 示例目录]]。

## 1. DN 与 RDN

DN（Distinguished Name）是一个条目在整棵树里唯一的名字，就像一个完整的邮寄地址。它由几个 RDN 用逗号连起来，从条目自己一直写到最顶上。`uid=zhangsan,ou=People,dc=example,dc=com` 读作：在 `dc=com` 下的 `dc=example` 下的 `ou=People` 里，uid 是 zhangsan 的那个条目。

```mermaid
flowchart TB
  C["dc=com"] --> E["dc=example"]
  E --> P["ou=People"]
  E --> G["ou=Groups"]
  P --> U["uid=zhangsan"]
  P --> L["uid=lisi"]
  classDef path fill:#0b1f4b,color:#ffffff,stroke:#0b1f4b
  class C,E,P,U path
```

从 `uid=zhangsan` 沿深色路径往上读，就是它的 DN：`uid=zhangsan` + `ou=People` + `dc=example` + `dc=com`。

RDN（Relative DN）是 DN 最左边的那一段，就像街上的门牌号。它只需要在同一个上级下面的条目里唯一。用哪个属性当 RDN，由建这棵树的人决定：

| 服务器 | 常见的用户 RDN | 说明 |
|---|---|---|
| OpenLDAP | `uid=zhangsan` | 登录名 |
| Active Directory | `CN=张三` | 显示名，所以人改了名字，它也跟着变 |

## 2. 属性

- **属性名不区分大小写。**`mail` 和 `Mail` 是同一个属性。
- **大多数属性可以放好几个值。**一个人可以有两个邮箱地址，就像示例目录里的 `lisi`。
- **比较规则决定值怎样比较。**它们来自 schema（[[ldap-schema-and-oids_zh#2. 读懂 schema 定义|VI-G-07 Schema §2]]）。大多数文字属性比较时不管大小写。

## 3. objectClass

objectClass 是贴在条目上的类型标签，一个条目可以贴好几个。每个 objectClass 列出一个条目必须有的（MUST）和可以有的（MAY）属性，还可以从另一个类继承，就像“小汽车”继承了“车辆”的所有特征。`inetOrgPerson` 继承 `organizationalPerson`，后者又继承 `person`，所以一个 `inetOrgPerson` 条目必须有 `person` 要求的 `cn` 和 `sn`。

```mermaid
flowchart BT
  IOP["inetOrgPerson<br/>结构型"] -->|SUP| OP["organizationalPerson<br/>结构型"]
  OP -->|SUP| P["person<br/>结构型，MUST cn 和 sn"]
  P -->|SUP| T["top<br/>抽象型"]
  AUX["posixAccount<br/>辅助型，增加 uidNumber、homeDirectory"] -->|SUP| T
```

objectClass 有三种：

| 种类 | 作用 | 例子 |
|---|---|---|
| 结构型（STRUCTURAL） | 说明条目*是*什么。每个条目恰好有一条结构型类的链。 | `inetOrgPerson`、`groupOfNames` |
| 辅助型（AUXILIARY） | 像一张贴纸，给条目加上额外的属性 | `posixAccount`，它加上 `uidNumber` 和 `homeDirectory` |
| 抽象型（ABSTRACT） | 只是为了让别的类继承而存在 | `top` |

所有属性类型和 objectClass 的定义合在一起就是 schema：见 [[ldap-schema-and-oids_zh|VI-G-07 Schema 与 OID]]。

## 4. 操作属性

有些属性由服务器自己保持更新（**操作属性**，operational attributes）。除非你主动要求，它们不会出现在搜索结果里。你可以点名要它们，或者用特殊的属性名 `+` 一次全部取回（[[ldap-operations-and-search_zh#3. 搜索参数|VI-G-13 操作与搜索 §3]]）。

| 属性 | 服务器在里面记什么 |
|---|---|
| `createTimestamp`、`modifyTimestamp` | 条目的创建时间和最后修改时间 |
| `entryUUID` | 条目的永久 ID（见[[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI-G-15 用户与组 §7]]） |
| `memberOf` | 条目直接所在的组，要打开这个功能才有（[[ldap-users-and-groups_zh#3. 查一个人在哪些组\|VI-G-15 用户与组 §3]]） |

## 5. DN 的几条规矩

- **大小写和空格通常不影响比较。**`CN=Zhang San, OU=People` 和 `cn=zhang san,ou=people` 通常指同一个条目，所以代码里永远不要把 DN 当普通文字比较。
- **特殊字符要转义。**值里的 `, + " \ < > ;` 这些字符、开头的空格或 `#`，以及结尾的空格，前面都要加反斜杠（RFC 4514）。在 AD 里常常看到 `CN=Zhang\, San,OU=Staff,…`。拼 DN 时一律用库的转义函数。过滤器的转义规则不一样（[[ldap-search-filters_zh#3. 值的转义|VI-G-14 搜索过滤器 §3]]）。
- **一个 RDN 可以有好几个值。**`cn=张三+employeeNumber=10086` 很少见，但允许。
- **DN 会变。**给人改名，或者调部门时把人挪到另一个 OU，都会改变 DN。可以用 DN 找条目，但不要拿它当你自己数据库里的主键；主键用 `entryUUID`（AD 里是 `objectGUID`），见[[ldap-users-and-groups_zh#7. 用户的永久 ID|VI-G-15 用户与组 §7]]。

## 6. LDIF

LDIF（RFC 2849）是导入、导出和命令行工具用的纯文本格式。每个条目是一段，以 `dn:` 开头，段与段之间用空行隔开。

```text
dn: uid=zhangsan,ou=People,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: zhangsan
cn:: 5byg5LiJ
sn:: 5byg
givenName:: 5LiJ
mail: zhangsan@example.com
title:: 5ZCO56uv5bel56iL5biI
```

**双冒号表示 Base64。**LDIF 只允许纯 ASCII（基本的英文字符），所以中文和其他非 ASCII 的值会被编码。在终端里运行 `echo 5byg5LiJ | base64 -d` 就能解开一个。

| Base64 | 解码后 | 意思 |
|---|---|---|
| `5byg5LiJ` | 张三 | 全名（`cn`） |
| `5byg` | 张 | 姓（`sn`） |
| `5LiJ` | 三 | 名（`givenName`） |
| `5ZCO56uv5bel56iL5biI` | 后端工程师 | 职位（`title`） |

**长行会被折行。**续行以一个空格开头，接在上一行后面。`ldapsearch` 加上 `-o ldif-wrap=no` 就能关掉折行。

**LDIF 也能描述改动。**下面这条记录把职位换掉，并加上第二个邮箱地址；只有一个 `-` 的行把两处改动隔开：

```text
dn: uid=zhangsan,ou=People,dc=example,dc=com
changetype: modify
replace: title
title: Tech Lead
-
add: mail
mail: san.zhang@example.com
```

示例目录全部 12 个条目都用 LDIF 列在[[ldap-sample-directory_zh#2. 全部条目的 LDIF|VI-G-11 示例目录 §2]]。

## 7. 常见属性

| 属性 | 全称 | 意思 |
|---|---|---|
| `dc` | domainComponent | 域名的一段，常用在树的顶端 |
| `ou` | organizationalUnitName | 组织单元，像一个文件夹 |
| `cn` | commonName | 人或组的通用名 |
| `sn`、`givenName` | surname、givenName | 姓、名 |
| `uid` | userid | 登录名（OpenLDAP 的习惯） |
| `mail` | | 邮箱地址；可以有好几个值 |
| `member`、`uniqueMember` | | 组成员的 DN |
| `memberUid` | | `posixGroup` 成员的用户名（不是 DN） |
| `memberOf` | | 条目所在的组，由服务器从组那一边自动填上 |
| `sAMAccountName`、`userPrincipalName` | | AD 的登录名：短名字，以及 `zhangsan@corp.example.com` 这种形式 |
| `entryUUID`、`objectGUID` | | 条目永远不变的唯一 ID（OpenLDAP、AD） |
| `userPassword`、`unicodePwd` | | 打乱后的密码（哈希），通常读不出来（OpenLDAP、AD）；见[[ldap-security_zh#5. 密码存储与密码策略\|VI-G-10 安全 §5]] |
