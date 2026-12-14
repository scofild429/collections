---
title: "VI.G.07 LDAP 的 Schema 与 OID"
unlisted: true
permalink: ldap/ldap_schema_and_oids_zh
---

[[ldap-schema-and-oids_en|VI.G.07 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

schema 定义了目录里的每个属性类型和 objectClass，并用 OID 给每一个一个全球唯一的编号。本篇讲怎样读懂定义、服务器在哪里公开 schema、OID 前缀透露了什么，以及怎样扩展 schema 才不惹麻烦。objectClass 怎样决定条目的样子（MUST 和 MAY、继承、三种类型）见 [[ldap-data-model_zh#3. objectClass|VI.G.13 数据模型 §3]]。

## 1. 每个元素都有 OID

所有属性类型和 objectClass 的定义合起来叫 schema，包括名字、OID、语法、匹配规则、是否单值。OID 是点分数字形式的全球唯一标识；schema 元素、控制、扩展操作都用它命名（见[[ldap-protocol_zh#4. 控制与扩展操作|VI.G.06 协议 §4]]）。

## 2. 读懂 schema 定义

下面是 RFC 4519 里 cn 属性和 person 类型的原始定义：

```text
( 2.5.4.3 NAME ( 'cn' 'commonName' ) SUP name )

( 2.5.6.6 NAME 'person' SUP top STRUCTURAL
    MUST ( sn $ cn )
    MAY ( userPassword $ telephoneNumber $ seeAlso $ description ) )
```

| 部分 | 含义 |
|---|---|
| `2.5.4.3`、`2.5.6.6` | `cn` 和 `person` 的 OID |
| `NAME` | 名字；`cn` 有两个，`cn` 和 `commonName` |
| `SUP` | 继承自谁：`cn` 继承 `name`，`person` 继承 `top` |
| `STRUCTURAL` | objectClass 的类型（见[[ldap-data-model_zh#3. objectClass\|VI.G.13 数据模型 §3]]） |
| `MUST`、`MAY` | 必须有和可以有的属性，用 `$` 分隔 |

属性定义里还有语法（SYNTAX，比如字符串、整数、DN）、匹配规则（EQUALITY、ORDERING、SUBSTR，决定比较时是否区分大小写），以及 SINGLE-VALUE 等标记。cn 通过 `SUP name` 继承了这些设置。

## 3. 服务器在哪里公开 schema

从 LDAPv3 起，服务器要公开自己的 schema（见[[ldap-history_zh#4. LDAPv3 的扩展设计|VI.G.03 历史 §4]]）：RootDSE 里的 `subschemaSubentry` 指向 schema 条目，可以直接读出来。读 RootDSE 的方法见 [[ldap-exploring-a-directory_zh#3. 读 RootDSE|VI.G.19 动手探索 §3]]。在 OpenLDAP 上 schema 条目通常是 `cn=Subschema`，里面的定义是操作属性，要点名请求：

```bash
ldapsearch -x -H ldaps://ldap.example.com -b "cn=Subschema" -s base \
  "(objectClass=subschema)" attributeTypes objectClasses
```

以你们服务器上 `subschemaSubentry` 的实际值作为 base；AD 的 schema 条目在别的位置。

## 4. OID 前缀里的历史

| 前缀 | 归属 | 例子 |
|---|---|---|
| `2.5.4`、`2.5.6` | X.500 的属性和对象类 | cn、sn、person |
| `0.9.2342.19200300.100` | 早期互联网目录试点（COSINE） | uid、mail、dc |
| `2.16.840.1.113730` | Netscape | inetOrgPerson |
| `1.2.840.113556` | 微软 | AD 的属性、分页控制 |
| `1.3.6.1.4.1.4203` | OpenLDAP | Who am I、syncrepl |
| `1.3.6.1.1` | IETF 登记的 LDAP 扩展 | entryUUID |

## 5. 扩展 schema 的正确做法

- **申请自己的编号。** 向 IANA 免费申请一个私有企业号（PEN），所有自定义 OID 都放在 `1.3.6.1.4.1.你的编号` 下面。
- **不改标准定义。** 新属性挂在自己的辅助型 objectClass 上。
- **名字加公司前缀，** 避免和别人撞名。
- **所有副本的 schema 必须一致。** AD 的 schema 扩展作用于整个林，加上就删不掉，只能停用。

一个自定义扩展的样子（OpenLDAP 的写法）：

```text
attributetype ( 1.3.6.1.4.1.32473.1.1 NAME 'exampleCostCenter'
    DESC '成本中心编号'
    EQUALITY caseIgnoreMatch
    SYNTAX 1.3.6.1.4.1.1466.115.121.1.15 SINGLE-VALUE )

objectclass ( 1.3.6.1.4.1.32473.2.1 NAME 'examplePerson'
    DESC '公司扩展属性' SUP top AUXILIARY
    MAY ( exampleCostCenter ) )
```

```mermaid
flowchart LR
  PEN["1.3.6.1.4.1.32473<br/>你们的企业号"] --> AT["….1<br/>属性类型"]
  PEN --> OC["….2<br/>对象类"]
  AT --> A1["….1.1<br/>exampleCostCenter"]
  OC --> O1["….2.1<br/>examplePerson，AUXILIARY"]
  O1 -.->|"MAY"| A1
```

32473 是 RFC 5612 专门留给文档示例的企业号，实际使用时换成你们自己申请的编号。examplePerson 是辅助型，所以可以直接加到已有的 inetOrgPerson 条目上，不用动它的结构型类。
