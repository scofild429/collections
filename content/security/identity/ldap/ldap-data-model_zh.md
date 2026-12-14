---
title: "VI.G.13 LDAP 数据模型：条目、DN、属性与 LDIF"
unlisted: true
permalink: ldap/ldap_data_model_zh
---

[[ldap-data-model_en|VI.G.13 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

条目 = DN + 一组属性；objectClass 决定它能有哪些属性。本篇讲 DN 和 RDN、属性、objectClass、操作属性、代码里处理 DN 的规矩、LDIF 文本格式，以及最常见的属性。例子取自[[ldap-sample-directory_zh|VI.G.11 示例目录]]。

## 1. DN 与 RDN

DN（Distinguished Name）是条目在整棵树里的唯一名字，由若干 RDN 用逗号连接，从叶子一直写到根。`uid=zhangsan,ou=People,dc=example,dc=com` 读作：`dc=com` 下的 `dc=example` 下的 `ou=People` 里，uid 为 zhangsan 的那个条目。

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

RDN（Relative DN）是 DN 最左边的一段，只要求在同一个父条目下唯一。用哪个属性做 RDN 由建树的人决定：

| 服务器 | 用户 RDN 的习惯写法 | 说明 |
|---|---|---|
| OpenLDAP | `uid=zhangsan` | 登录名 |
| AD | `CN=张三` | 显示名，改名就变 |

## 2. 属性

- **属性名不区分大小写。** `mail` 和 `Mail` 是同一个。
- **大多数属性可以有多个值。** 比如一个人有两个邮箱，就像示例目录里的 `lisi`。
- **值怎么比较由匹配规则决定。** 匹配规则来自 schema（见[[ldap-schema-and-oids_zh#2. 读懂 schema 定义|VI.G.07 Schema §2]]），多数字符串属性比较时不区分大小写。

## 3. objectClass

objectClass 是条目的类型标签，一个条目可以有好几个。每个 objectClass 规定必须有（MUST）和可以有（MAY）的属性，而且可以继承：`inetOrgPerson` 继承 `organizationalPerson`，后者再继承 `person`，所以 `inetOrgPerson` 条目必须有 `person` 要求的 `cn` 和 `sn`。

```mermaid
flowchart BT
  IOP["inetOrgPerson<br/>结构型"] -->|SUP| OP["organizationalPerson<br/>结构型"]
  OP -->|SUP| P["person<br/>结构型，MUST cn 和 sn"]
  P -->|SUP| T["top<br/>抽象型"]
  AUX["posixAccount<br/>辅助型，增加 uidNumber、homeDirectory"] -->|SUP| T
```

objectClass 分三种：

| 种类 | 作用 | 例子 |
|---|---|---|
| 结构型（STRUCTURAL） | 决定条目“是什么”，每个条目恰好有一条结构型继承链 | `inetOrgPerson`、`groupOfNames` |
| 辅助型（AUXILIARY） | 给条目挂上额外属性 | `posixAccount`，增加 `uidNumber`、`homeDirectory` |
| 抽象型（ABSTRACT） | 只用来被继承 | `top` |

所有属性类型和 objectClass 的定义合起来就是 schema，见 [[ldap-schema-and-oids_zh|VI.G.07 Schema 与 OID]]。

## 4. 操作属性

有些属性由服务器自己维护。它们默认不出现在搜索结果里，要么点名要，要么用特殊的属性名 `+` 一次全要（见[[ldap-operations-and-search_zh#3. 搜索参数|VI.G.14 操作与搜索 §3]]）。

| 属性 | 服务器在里面记什么 |
|---|---|
| `createTimestamp`、`modifyTimestamp` | 条目的创建时间和最后修改时间 |
| `entryUUID` | 条目的永久 ID（见[[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI.G.16 用户与组 §7]]） |
| `memberOf` | 条目直接所属的组，要启用了才有（见[[ldap-users-and-groups_zh#3. 查一个人在哪些组\|VI.G.16 用户与组 §3]]） |

## 5. DN 的几条规矩

- **大小写和空格不敏感。** `CN=Zhang San, OU=People` 和 `cn=zhang san,ou=people` 通常是同一个条目，代码里比较 DN 不要直接比字符串。
- **特殊字符要转义。** 值里出现 `, + " \ < > ;`，以及开头的空格或 `#`、结尾的空格，要加反斜杠（RFC 4514）。AD 里常见 `CN=Zhang\, San,OU=Staff,…`。拼 DN 一律用库的转义函数。过滤器的转义规则与此不同，见[[ldap-search-filters_zh#3. 值的转义|VI.G.15 搜索过滤器 §3]]。
- **RDN 可以是多值的。** 如 `cn=张三+employeeNumber=10086`，少见但合法。
- **DN 会变。** 改名、调部门挪 OU 都会改 DN。DN 用来定位，不要当主键；主键用 `entryUUID`（AD 是 `objectGUID`），见[[ldap-users-and-groups_zh#7. 用户的永久 ID|VI.G.16 用户与组 §7]]。

## 6. LDIF

LDIF（RFC 2849）是导入导出和命令行工具使用的纯文本格式。一个条目是一段，以 `dn:` 开头，条目之间用空行分隔。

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

**双冒号后面是 Base64。** LDIF 只允许 ASCII 明文，中文等值会被编码。终端里用 `echo 5byg5LiJ | base64 -d` 就能看。

| Base64 | 解码后 | 属性 |
|---|---|---|
| `5byg5LiJ` | 张三 | 姓名 `cn` |
| `5byg` | 张 | 姓 `sn` |
| `5LiJ` | 三 | 名 `givenName` |
| `5ZCO56uv5bel56iL5biI` | 后端工程师 | 职位 `title` |

**长行会被折断。** 续行以一个空格开头；`ldapsearch` 加 `-o ldif-wrap=no` 可以关掉折行。

**LDIF 也能描述修改。** 下面这段把职位换成 Tech Lead，再加一个邮箱；只有一个 `-` 的行分隔两处修改：

```text
dn: uid=zhangsan,ou=People,dc=example,dc=com
changetype: modify
replace: title
title: Tech Lead
-
add: mail
mail: san.zhang@example.com
```

示例目录全部 12 个条目的 LDIF 见[[ldap-sample-directory_zh#2. 全部条目的 LDIF|VI.G.11 示例目录 §2]]。

## 7. 常见属性

| 属性 | 全称 | 含义 |
|---|---|---|
| `dc` | domainComponent | 域名的一段，常用在树根 |
| `ou` | organizationalUnitName | 组织单元，相当于文件夹 |
| `cn` | commonName | 通用名：人名或组名 |
| `sn`、`givenName` | surname、givenName | 姓、名 |
| `uid` | userid | 登录名（OpenLDAP 习惯） |
| `mail` | | 邮箱，可以多值 |
| `member`、`uniqueMember` | | 组成员的 DN |
| `memberUid` | | `posixGroup` 成员的用户名，不是 DN |
| `memberOf` | | 所属的组，由服务器反向生成 |
| `sAMAccountName`、`userPrincipalName` | | AD 的登录名，以及 `zhangsan@corp.example.com` 形式的登录名 |
| `entryUUID`、`objectGUID` | | 条目永久不变的唯一 ID（OpenLDAP、AD） |
| `userPassword`、`unicodePwd` | | 密码哈希，通常不可读（OpenLDAP、AD），见[[ldap-security_zh#5. 密码存储与密码策略\|VI.G.10 安全 §5]] |
