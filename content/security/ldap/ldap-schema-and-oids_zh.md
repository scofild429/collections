---
title: "VI-G-07 LDAP 的 Schema 与 OID"
unlisted: true
permalink: ldap/ldap_schema_and_oids_zh
---

[[ldap-schema-and-oids_en|VI-G-07 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

**schema** 是目录的规则手册：它定义每一种字段（属性类型）和每一种条目（objectClass），并给每一种都分配一个全世界唯一的编号，叫 **OID**。这一篇讲怎样读懂一条定义、服务器在哪里公开它的 schema、OID 的开头能说明什么，以及怎样安全地加入自己的定义。objectClass 怎样决定条目的样子（MUST 和 MAY、继承、三种类型）见 [[ldap-data-model_zh#3. objectClass|VI-G-12 数据模型 §3]]。

## 1. 每个元素都有 OID

schema 就是所有属性类型和 objectClass 的定义的总和：它们的名字、OID、存放什么样的值、值怎样比较，以及一个属性是否只能有一个值。OID 是一个全世界唯一的标识，写成用点隔开的数字，有点像带国家码和区号的电话号码。schema 的各个部分、控制和扩展操作都用 OID 命名（见[[ldap-protocol_zh#4. 控制与扩展操作|VI-G-06 协议 §4]]）。

## 2. 读懂 schema 定义

下面是 RFC 4519 里 `cn` 属性和 `person` objectClass 的原始定义：

```text
( 2.5.4.3 NAME ( 'cn' 'commonName' ) SUP name )

( 2.5.6.6 NAME 'person' SUP top STRUCTURAL
    MUST ( sn $ cn )
    MAY ( userPassword $ telephoneNumber $ seeAlso $ description ) )
```

| 部分 | 意思 |
|---|---|
| `2.5.4.3`、`2.5.6.6` | `cn` 和 `person` 的 OID |
| `NAME` | 名字；`cn` 有两个，`cn` 和 `commonName` |
| `SUP` | 从哪个上级继承：`cn` 继承 `name`，`person` 继承 `top` |
| `STRUCTURAL` | objectClass 的类型（见[[ldap-data-model_zh#3. objectClass\|VI-G-12 数据模型 §3]]） |
| `MUST`、`MAY` | 必须有的和可以有的属性，用 `$` 隔开 |

属性定义还可以写明它存放什么样的值（`SYNTAX`，比如文本、整数或 DN）、值怎样比较（`EQUALITY`、`ORDERING`、`SUBSTR`，比较时是否区分大小写也由它们决定），以及 `SINGLE-VALUE` 这样的标记。`cn` 通过 `SUP name` 从 `name` 继承了这一切。

## 3. 服务器在哪里公开 schema

从 LDAPv3 起，服务器必须公开自己的 schema（见[[ldap-history_zh#4. LDAPv3 的扩展设计|VI-G-03 历史 §4]]）。RootDSE（服务器的“自我介绍”条目）里的 `subschemaSubentry` 属性指向 schema 条目，你可以直接读这个条目。怎样读 RootDSE，见 [[ldap-exploring-a-directory_zh#3. 读 RootDSE|VI-G-18 动手探索 §3]]。在 OpenLDAP 上 schema 条目通常是 `cn=Subschema`，里面的定义是隐藏的系统属性（操作属性，operational attributes），必须点名请求才会返回：

```bash
ldapsearch -x -H ldaps://ldap.example.com -b "cn=Subschema" -s base \
  "(objectClass=subschema)" attributeTypes objectClasses
```

用你自己服务器上 `subschemaSubentry` 的值作为起点（base）；AD 把它的 schema 条目放在别处。

## 4. OID 前缀里的历史

| 前缀 | 属于谁 | 例子 |
|---|---|---|
| `2.5.4`、`2.5.6` | X.500 的属性和对象类 | cn、sn、person |
| `0.9.2342.19200300.100` | 早期的一个互联网目录试验（COSINE） | uid、mail、dc |
| `2.16.840.1.113730` | Netscape | inetOrgPerson |
| `1.2.840.113556` | 微软 | AD 的属性、分页控制 |
| `1.3.6.1.4.1.4203` | OpenLDAP | Who am I、syncrepl |
| `1.3.6.1.1` | 在 IETF 登记的 LDAP 扩展 | entryUUID |

## 5. 扩展 schema 的正确做法

怎样正确地扩展 schema：

- **申请一个自己的编号。**向 IANA 免费申请一个私有企业号（Private Enterprise Number，PEN），把你自己的所有 OID 都放在 `1.3.6.1.4.1.你的编号` 下面。
- **不要改动标准。**不要修改标准定义；把新属性挂在你自己的附加型（auxiliary）objectClass 上。
- **名字以你公司的名字开头**，这样就不会和别人重名。
- **每个副本都要一样。**每个副本上的 schema 必须完全相同。在 AD 里，schema 的扩展对整个林（forest）生效，加上之后就再也删不掉，只能停用。

下面是按 OpenLDAP 的写法定义的一个自有扩展：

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

32473 是 RFC 5612 专门留给文档示例的企业号；实际使用时换成你拿到的编号。因为 `examplePerson` 是附加型（auxiliary）的类，它可以加到已有的 `inetOrgPerson` 条目上，不用动它们的主类（结构型，structural）。
