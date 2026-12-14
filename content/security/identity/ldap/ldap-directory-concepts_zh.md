---
title: "VI.G.02 LDAP 与目录是什么"
unlisted: true
permalink: ldap/ldap_directory_concepts_zh
---

[[ldap-directory-concepts_en|VI.G.02 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

目录把人和组集中存一份，让所有系统都来这里查；LDAP 是访问它的标准协议。本篇讲为什么需要目录、LDAP 是什么不是什么、目录擅长什么，并用文件系统来类比 LDAP 的概念。这些特点背后的设计取舍见 [[ldap-design-principles_zh|VI.G.05 LDAP 的设计]]。

## 1. 为什么需要目录

同一个人，不该在十个系统里各有一份账号。早期每个系统自己管用户：邮件系统有一张用户表，文件服务器有一张，VPN 又有一张。员工入职要建好几次账号，改密码要改好几处，离职时总有一两个系统忘了删。系统越多，重复和遗漏越严重。

目录服务的思路，是把“人和组”单独拿出来集中存一份，所有系统都来这里查。它像一本电子通讯录：大家频繁查阅，偶尔才改；内容按组织层级排列；每个人一页，上面是一组“属性: 值”。

要让不同厂商的系统都能来查，就需要一个标准的访问协议。LDAP 就是在这个需求下胜出的标准。

```mermaid
flowchart LR
  subgraph BEFORE["没有目录时"]
    direction TB
    M1["邮件<br/>自己的账号表"]
    V1["VPN<br/>自己的账号表"]
    W1["Wiki<br/>自己的账号表"]
    C1["代码仓库<br/>自己的账号表"]
  end
  subgraph AFTER["有了目录"]
    direction TB
    M2["邮件"] --> DIR[("目录<br/>LDAP / AD")]
    V2["VPN"] --> DIR
    W2["Wiki"] --> DIR
    C2["代码库"] --> DIR
  end
  BEFORE ~~~ AFTER
```

没有目录时，每个系统一份账号，离职要删好几遍；有了目录，一份账号处处可用，离职只需禁用一次。

## 2. LDAP 是协议而不是产品

LDAP（Lightweight Directory Access Protocol，轻量目录访问协议）规定了客户端怎样连上目录服务器、怎样认证、怎样查询和修改数据。它跑在 TCP 上，现行版本是 LDAPv3，标准是 2006 年发布的 RFC 4510–4519；来龙去脉见 [[ldap-history_zh#4. LDAPv3 的扩展设计|VI.G.03 历史 §4]]。

它不是某个产品。Microsoft Active Directory（AD）、OpenLDAP、389 Directory Server（也是 Red Hat Directory Server 和 FreeIPA 的底层）、Oracle 和 Ping（ForgeRock）的目录产品，都说 LDAP，见 [[ldap-implementations_zh|VI.G.04 实现与部署形态]]。学会这套“通用语”，换一家公司照样用得上；各家不同的主要是 schema（有哪些属性）和少数扩展，AD 和 OpenLDAP 的差异单独列在 [[ldap-users-and-groups_zh#9. AD 与 OpenLDAP 对照|VI.G.16 用户与组 §9]]。

名字里的 Lightweight 是相对 X.500 目录的 DAP 协议而言。DN、objectClass，以及 cn、ou、dc 这些缩写都继承自 X.500，所以看上去有点古老，来龙去脉见 [[ldap-history_zh#2. X.500 与它留下的数据模型|VI.G.03 历史 §2]]。

## 3. 目录擅长什么

“目录”可以理解成公司的电子通讯录：读多写少，数据按层级组织，每条记录是一组“属性: 值”。

| 擅长 | 不擅长 |
|---|---|
| 按条件快速找人 | 事务 |
| 校验密码 | 关联查询 |
| 在多台服务器之间复制 | 频繁变化的数据和大块业务数据（见[[ldap-use-cases_zh#6. 哪些东西不该放进 LDAP\|VI.G.21 用途 §6]]） |

LDAP 没有 join，“查某人在哪些组”要么靠反向属性，要么再查一次（见 [[ldap-users-and-groups_zh#3. 查一个人在哪些组|VI.G.16 用户与组 §3]]）。为什么要这样取舍，见 [[ldap-design-principles_zh#2. 目录不是数据库|VI.G.05 设计 §2]]。

公司的 LDAP 通常同时承担好几件事：员工账号和密码的唯一来源、部门和权限组、邮件通讯录、Linux 服务器登录、各个内部系统的统一认证。你的应用只是又多了一个读者。完整的用途清单见 [[ldap-use-cases_zh|VI.G.21 目录的用途与场景]]。

## 4. 用文件系统来类比

| 文件系统 | LDAP | 例子 |
|---|---|---|
| 文件或文件夹 | 条目 entry | 一个员工、一个组、一个部门 |
| 完整路径 `/home/zhangsan` | DN | `uid=zhangsan,ou=People,dc=example,dc=com` |
| 文件名 | RDN | `uid=zhangsan` |
| 文件内容 | 属性，多数可以多值 | `mail: zhangsan@example.com` |
| 文件类型 | objectClass | `inetOrgPerson` 规定必须有 `cn` 和 `sn` |
| 根目录 `/` | 后缀，常作 Base DN | `dc=example,dc=com` |
| `find` 命令 | Search | base + scope + filter |
| 文件权限 | ACL 访问控制 | 服务账号只读，密码不可读 |

顺序正好相反：路径从根写到叶，DN 从叶写到根，和域名、邮箱地址的写法一样。

每一行的细节：条目、DN、RDN、属性和 objectClass 见 [[ldap-data-model_zh|VI.G.13 数据模型]]；Search 见 [[ldap-operations-and-search_zh#3. 搜索参数|VI.G.14 操作与搜索 §3]]；访问控制见 [[ldap-security_zh#6. 授权与访问控制|VI.G.10 安全 §6]]。
