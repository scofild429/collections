---
title: "VI-G-02 LDAP 与目录"
unlisted: true
permalink: ldap/ldap_directory_concepts_zh
---

[[ldap-directory-concepts_en|VI-G-02 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

**目录**（directory）把人和组的名单放在一个地方，让每个系统都能来查；**LDAP** 是和目录通信的标准方式。这一篇讲为什么会有目录、LDAP 是什么又不是什么、目录擅长什么，并把 LDAP 的用词和你已经熟悉的文件夹、文件做对比。这些特点背后的设计原因见 [[ldap-design-principles_zh|VI-G-05 LDAP 的设计]]。

## 1. 为什么需要目录

早年每个系统自己管用户：邮件系统有一张用户名单，文件服务器有另一张，VPN 又有第三张。新员工要好几个账号，改一次密码要改好几处，有人离职时，总有一两个系统里的账号被忘掉。系统越多，副本越多，漏洞也越多。

目录服务把“人和组”从各个系统里拿出来，只存一份，放在一个中心位置，每个系统都去那里查。它就像一本电子电话簿：一直有人查，很少有人改，按组织的结构排好，每个人一页，上面是一组“属性: 值”（比如 `mail: zhangsan@example.com`）。

要让不同厂商的系统都用同一个目录，就需要一种标准的通信方式。LDAP 就是胜出的那个标准。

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

没有目录时，每个系统各有自己的账号，一个人离职要删好几次。有了目录，一个账号到处能用，停用一次就行。

## 2. LDAP 是协议而不是产品

LDAP（Lightweight Directory Access Protocol，轻量目录访问协议）规定了一个程序怎样连上目录服务器、怎样证明自己是谁，以及怎样查找和修改数据。它运行在 TCP 上。现在的版本是 LDAPv3，定义在 2006 年的 RFC 4510–4519 里；它是怎样发展到今天的，见 [[ldap-history_zh#4. LDAPv3 的扩展设计|VI-G-03 历史 §4]]。

LDAP 不是一个产品。Microsoft Active Directory（AD）、OpenLDAP、389 Directory Server（也是 Red Hat Directory Server 和 FreeIPA 的基础），以及 Oracle 和 Ping（ForgeRock）的目录产品，都支持 LDAP；见 [[ldap-implementations_zh|VI-G-04 实现与部署形态]]。这门通用的语言学一次，到了下一家公司照样能用。各家产品的不同主要在 schema（有哪些属性）和少数附加功能；AD 和 OpenLDAP 的差别集中列在 [[ldap-users-and-groups_zh#9. AD 与 OpenLDAP 对照|VI-G-15 用户与组 §9]]。

名字里的“Lightweight”（轻量）是相对 DAP 而言的。DAP 是更老的 X.500 目录用的协议，比 LDAP 重得多。DN、objectClass，以及 cn、ou、dc 这些缩写都来自 X.500，所以看上去有点老派；背景见 [[ldap-history_zh#2. X.500 与它留下的数据模型|VI-G-03 历史 §2]]。

## 3. 目录擅长什么

把目录想成公司的电子电话簿：读的次数远多于写，排成一棵树，每条记录是一组“属性: 值”。

| 擅长 | 不擅长 |
|---|---|
| 按条件快速找人 | 要么全做、要么全不做的一组改动（事务） |
| 核对密码 | 把不同名单里的记录合在一起查（join） |
| 在许多台服务器之间复制自己 | 一直在变的数据，或者大块的业务数据（见[[ldap-use-cases_zh#6. 哪些东西不该放进 LDAP\|VI-G-20 用途 §6]]） |

LDAP 不能在一次查询里把几张名单合起来（它没有 join）。要回答“这个人在哪些组里？”，要么靠这个人条目上一个反向指向组的属性，要么再查一次（见 [[ldap-users-and-groups_zh#3. 查一个人在哪些组|VI-G-15 用户与组 §3]]）。设计上为什么做这些取舍，见 [[ldap-design-principles_zh#2. 目录不是数据库|VI-G-05 设计 §2]]。

一家公司的 LDAP 通常同时承担好几项工作：它是员工账号和密码唯一的来源，存着部门和权限组，为邮件通讯录提供数据，管理 Linux 服务器的登录，还给各个内部系统提供统一的登录。你的应用只是又多了一个读者。完整的用途清单见 [[ldap-use-cases_zh|VI-G-20 目录的用途与场景]]。

## 4. 用文件系统来类比

| 文件系统 | LDAP | 例子 |
|---|---|---|
| 文件或文件夹 | 条目（entry） | 一个员工、一个组、一个部门 |
| 完整路径 `/home/zhangsan` | DN | `uid=zhangsan,ou=People,dc=example,dc=com` |
| 文件名 | RDN | `uid=zhangsan` |
| 文件内容 | 属性，大多数能放好几个值 | `mail: zhangsan@example.com` |
| 文件类型 | objectClass | `inetOrgPerson` 规定必须有 `cn` 和 `sn` |
| 根目录 `/` | 后缀，常用作 Base DN | `dc=example,dc=com` |
| `find` 命令 | Search | 起点（base）+ 深度（scope）+ 过滤器（filter） |
| 文件权限 | 访问控制（ACL） | 服务账号只能读；谁也读不到密码 |

顺序是反的：路径从最上面一直写到文件，DN 从条目一直写到最上面，就像域名或邮箱地址那样。

每一行在哪里讲：条目、DN、RDN、属性和 objectClass 见 [[ldap-data-model_zh|VI-G-12 数据模型]]；Search 见 [[ldap-operations-and-search_zh#3. 搜索参数|VI-G-13 操作与搜索 §3]]；访问控制见 [[ldap-security_zh#6. 授权与访问控制|VI-G-10 安全 §6]]。
