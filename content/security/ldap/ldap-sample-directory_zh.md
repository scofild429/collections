---
title: "VI-G-11 示例目录"
unlisted: true
permalink: ldap/ldap_sample_directory_zh
---

[[ldap-sample-directory_en|VI-G-11 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

这组笔记里的例子，用的都是同一家虚构公司的一个小目录。这一篇给出它的目录树、全部 12 个条目的 LDIF、每类条目能教你什么、八个搜索和它们的结果，以及搜索深度（scope）怎样改变这些结果。

## 1. 目录树

这棵树显示每个条目放在哪里：

```mermaid
flowchart LR
  ROOT["dc=example,dc=com"] --> PEO["ou=People"]
  ROOT --> GRP["ou=Groups"]
  ROOT --> SVC["ou=Services"]
  PEO --> ZS["uid=zhangsan<br/>张三"]
  PEO --> LS["uid=lisi<br/>李四"]
  PEO --> WW["uid=wangwu<br/>王五"]
  GRP --> DEV["cn=developers"]
  GRP --> OPS["cn=ops"]
  GRP --> ENG["cn=engineering"]
  GRP --> ADM["cn=app-admins"]
  SVC --> APP["cn=svc-myapp"]
```

组成员关系是叠加在树上的另一套连线：每个箭头是一个组的 `member` 属性里的一个值。

```mermaid
flowchart LR
  ENG["cn=engineering"] -- member --> DEV["cn=developers"]
  ENG -- member --> OPS["cn=ops"]
  DEV -- member --> ZS["uid=zhangsan"]
  DEV -- member --> LS["uid=lisi"]
  OPS -- member --> WW["uid=wangwu"]
  ADM["cn=app-admins"] -- member --> ZS
```

| 条目 | 类型 | 是什么 |
|---|---|---|
| `dc=example,dc=com` | 树根（后缀） | 公司本身，Example 公司 |
| `ou=People` | 组织单元（OU） | 全体员工的账号 |
| `uid=zhangsan` | 用户 | 张三，研发部后端工程师，正式员工 |
| `uid=lisi` | 用户 | 李四，研发部前端工程师，正式员工，有两个邮箱 |
| `uid=wangwu` | 用户 | 王五，运维部 SRE，外包 |
| `ou=Groups` | 组织单元（OU） | 部门组和权限组 |
| `cn=developers` | 组 | 研发组 |
| `cn=ops` | 组 | 运维组 |
| `cn=engineering` | 组 | 工程部，里面套着 developers 和 ops 两个组 |
| `cn=app-admins` | 组 | 你的应用的管理员 |
| `ou=Services` | 组织单元（OU） | 系统和应用用的服务账号 |
| `cn=svc-myapp` | 服务账号 | 应用专用的只读账号 |

数据里的值是中文，两种语言版本的笔记里完全一样，因为下面有几个搜索要按这些值来匹配。每个值存在哪个属性里，以及它的英文意思：

| 值 | 属性 | 英文含义 |
|---|---|---|
| 张三、李四、王五 | `cn` | Zhang San, Li Si, Wang Wu：常用的占位人名，相当于英文的 John Doe |
| 张、李、王 和 三、四、五 | `sn` 和 `givenName` | 姓（surname）和名（given name） |
| 后端工程师、前端工程师 | `title` | Backend engineer, frontend engineer |
| 研发 | `departmentNumber` | Research and development (R&D) |
| 运维 | `departmentNumber` | Operations |
| 正式、外包 | `employeeType` | Permanent employee, contractor |
| Example 公司 | `o` | Example Company |
| 全体员工账号 | `description` | Accounts of all employees |
| 部门组和权限组 | `description` | Department groups and permission groups |
| 研发组、运维组 | `description` | R&D group, operations group |
| 工程部，嵌套了 developers 和 ops | `description` | Engineering department, nests developers and ops |
| 你的应用的管理员 | `description` | Administrators of your application |
| 系统和应用用的服务账号 | `description` | Service accounts used by systems and applications |
| 应用专用的只读账号 | `description` | Read-only account dedicated to the application |

## 2. 全部条目的 LDIF

中文值照原样显示，方便你读。`ldapsearch` 实际上会把它们打印成 Base64，比如 `cn:: 5byg5LiJ`（[[ldap-data-model_zh#6. LDIF|VI-G-12 数据模型 §6]]）。用户和组条目里注释之后的那几行，是服务器维护的系统属性（[[ldap-data-model_zh#4. 操作属性|VI-G-12 数据模型 §4]]）。

```text
dn: dc=example,dc=com
objectClass: top
objectClass: dcObject
objectClass: organization
dc: example
o: Example 公司

dn: ou=People,dc=example,dc=com
objectClass: top
objectClass: organizationalUnit
ou: People
description: 全体员工账号

dn: uid=zhangsan,ou=People,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: zhangsan
cn: 张三
sn: 张
givenName: 三
mail: zhangsan@example.com
title: 后端工程师
departmentNumber: 研发
employeeNumber: 10086
employeeType: 正式
userPassword: {SSHA}…（ACL 一般不允许读取）
# 以下是操作属性：默认不返回，要点名或用 "+" 请求
entryUUID: 7c9e6679-7425-40de-944b-e07fc1f90ae7
modifyTimestamp: 20261118093012Z
memberOf: cn=developers,ou=Groups,dc=example,dc=com
memberOf: cn=app-admins,ou=Groups,dc=example,dc=com

dn: uid=lisi,ou=People,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lisi
cn: 李四
sn: 李
givenName: 四
mail: lisi@example.com
mail: si.li@example.com
title: 前端工程师
departmentNumber: 研发
employeeNumber: 10087
employeeType: 正式
userPassword: {SSHA}…（ACL 一般不允许读取）
# 以下是操作属性：默认不返回，要点名或用 "+" 请求
entryUUID: 1b4e28ba-2fa1-41d2-883f-0016d3cca427
modifyTimestamp: 20261203154407Z
memberOf: cn=developers,ou=Groups,dc=example,dc=com

dn: uid=wangwu,ou=People,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: wangwu
cn: 王五
sn: 王
givenName: 五
mail: wangwu@example.com
title: SRE
departmentNumber: 运维
employeeNumber: 20311
employeeType: 外包
userPassword: {SSHA}…（ACL 一般不允许读取）
# 以下是操作属性：默认不返回，要点名或用 "+" 请求
entryUUID: 9f1a2b3c-4d5e-4f60-8a7b-6c5d4e3f2a1b
modifyTimestamp: 20261020110258Z
memberOf: cn=ops,ou=Groups,dc=example,dc=com

dn: ou=Groups,dc=example,dc=com
objectClass: top
objectClass: organizationalUnit
ou: Groups
description: 部门组和权限组

dn: cn=developers,ou=Groups,dc=example,dc=com
objectClass: top
objectClass: groupOfNames
cn: developers
description: 研发组
member: uid=zhangsan,ou=People,dc=example,dc=com
member: uid=lisi,ou=People,dc=example,dc=com
# 以下是操作属性：默认不返回，要点名或用 "+" 请求
memberOf: cn=engineering,ou=Groups,dc=example,dc=com

dn: cn=ops,ou=Groups,dc=example,dc=com
objectClass: top
objectClass: groupOfNames
cn: ops
description: 运维组
member: uid=wangwu,ou=People,dc=example,dc=com
# 以下是操作属性：默认不返回，要点名或用 "+" 请求
memberOf: cn=engineering,ou=Groups,dc=example,dc=com

dn: cn=engineering,ou=Groups,dc=example,dc=com
objectClass: top
objectClass: groupOfNames
cn: engineering
description: 工程部，嵌套了 developers 和 ops
member: cn=developers,ou=Groups,dc=example,dc=com
member: cn=ops,ou=Groups,dc=example,dc=com

dn: cn=app-admins,ou=Groups,dc=example,dc=com
objectClass: top
objectClass: groupOfNames
cn: app-admins
description: 你的应用的管理员
member: uid=zhangsan,ou=People,dc=example,dc=com

dn: ou=Services,dc=example,dc=com
objectClass: top
objectClass: organizationalUnit
ou: Services
description: 系统和应用用的服务账号

dn: cn=svc-myapp,ou=Services,dc=example,dc=com
objectClass: top
objectClass: applicationProcess
objectClass: simpleSecurityObject
cn: svc-myapp
description: 应用专用的只读账号
userPassword: {SSHA}…（ACL 一般不允许读取）
```

## 3. 每个条目说明什么

除了最顶上的那个，每个条目都有一个 RDN（它自己那段名字）和一个父条目。比如 `uid=zhangsan,ou=People,dc=example,dc=com` 的 RDN 是 `uid=zhangsan`，父条目是 `ou=People,dc=example,dc=com`。最顶上的条目没有父条目：它就是整棵树的后缀。

| 类型 | 条目 | 说明什么 |
|---|---|---|
| 树根（后缀） | `dc=example,dc=com` | 整棵树的顶端，通常由公司的域名得来：`example.com` 变成 `dc=example,dc=com`。应用设置里的 Base DN 通常就是这个条目，或者它下面的某个 OU。 |
| 组织单元（OU） | `ou=People`、`ou=Groups`、`ou=Services` | OU 像文件夹：它决定条目放在哪里。这三个 OU 里分别直接放着 3、4、1 个条目。OU 不授予权限，组才授予权限。 |
| 用户 | `uid=zhangsan` | 登录时，应用用 `(uid=zhangsan)` 找到这个条目，再用它的 DN 和用户输入的密码登录（bind）。 |
| 组 | `cn=developers` | 直接成员以 DN 的形式存在 `member` 里。成员关系只是一个指针：这些人的条目仍然放在 `ou=People` 下面。 |
| 服务账号 | `cn=svc-myapp` | 应用的只读账号。应用先用它登录，再去搜索用户和组。不要拿员工自己的账号代替：这个人一离职、改密码或被锁定，应用就登录不了了。 |

下表列出每个用户所在的组，包括直接所在的组，以及把嵌套组也算上之后的全部组：

| 用户 | 直接所在的组（`memberOf`） | 全部的组，包括经由其他组的 |
|---|---|---|
| zhangsan | developers、app-admins | developers、app-admins、engineering（经由 developers） |
| lisi | developers | developers、engineering（经由 developers） |
| wangwu | ops | ops、engineering（经由 ops） |

下表列出每个组的成员，包括直接成员，以及把嵌套组也算上之后的全部用户：

| 组 | 直接成员（`member`，存的是 DN） | 全部用户，包括经由其他组的 |
|---|---|---|
| developers | `uid=zhangsan`、`uid=lisi` | zhangsan、lisi |
| ops | `uid=wangwu` | wangwu |
| engineering | `cn=developers`、`cn=ops` | zhangsan 和 lisi（经由 developers）、wangwu（经由 ops） |
| app-admins | `uid=zhangsan` | zhangsan |

成员关系为什么是一个指针，以及怎样查它，见[[ldap-users-and-groups_zh|VI-G-15 用户与组]]。

## 4. 可以试的搜索

下面每个搜索都从 `dc=example,dc=com` 开始，scope 为 `sub`。第一个搜索对应的 `ldapsearch` 命令是：

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "dc=example,dc=com" -s sub \
  "(objectClass=inetOrgPerson)" cn mail
```

| 搜索 | 过滤器 | 命中 | 说明什么 |
|---|---|---|---|
| 所有用户 | `(objectClass=inetOrgPerson)` | zhangsan、lisi、wangwu | `objectClass` 是最常用的“这是哪类条目”条件。 |
| 登录时找人 | `(&(objectClass=inetOrgPerson)(uid=zhangsan))` | zhangsan | 应用在登录时就是这样找用户的。结果必须恰好一条。 |
| 研发部 | `(&(objectClass=inetOrgPerson)(departmentNumber=研发))` | zhangsan、lisi | `&` 表示“并且”：两个条件都要成立。 |
| 排除外包 | `(&(objectClass=inetOrgPerson)(!(employeeType=外包)))` | zhangsan、lisi | `!` 表示“不是”：`employeeType=外包` 的人被排除。 |
| 姓张 | `(&(objectClass=inetOrgPerson)(cn=张*))` | zhangsan | `*` 代表“任何内容”：`cn` 以“张”开头。 |
| 张三在哪些组 | `(&(objectClass=groupOfNames)(member=uid=zhangsan,ou=People,dc=example,dc=com))` | developers、app-admins | 在任何服务器上，搜索组的 `member` 属性都能找到一个人所在的组。 |
| memberOf 只含直接所属的组 | `(memberOf=cn=engineering,ou=Groups,dc=example,dc=com)` | developers、ops | 命中的是两个组，不是人：`memberOf` 只记录直接成员关系。 |
| 经由嵌套组的成员关系（AD） | `(&(objectClass=inetOrgPerson)(memberOf:1.2.840.113556.1.4.1941:=cn=engineering,ou=Groups,dc=example,dc=com))` | zhangsan、lisi、wangwu | `1.2.840.113556.1.4.1941` 是 AD 自己的匹配规则，用来逐层展开嵌套组。三个人都经由 engineering 下面的小组属于它。 |

过滤器的写法见[[ldap-search-filters_zh#1. 过滤器语法|VI-G-14 搜索过滤器 §1]]。

## 5. scope 怎样改变结果

用能匹配每个条目的过滤器 `(objectClass=*)`，返回什么就只由 scope 决定：

| 起点 base | scope 为 `base` | scope 为 `one` | scope 为 `sub` |
|---|---|---|---|
| `ou=People,dc=example,dc=com` | 只有 `ou=People` | 3 个用户 | `ou=People` 和 3 个用户 |
| `dc=example,dc=com` | 只有树根 | `ou=People`、`ou=Groups`、`ou=Services` | 全部 12 个条目 |

下图画的是第二行。scope `base` 只返回深色的那个条目。scope `one` 只返回三个蓝色的 OU，不包括起点本身。scope `sub` 返回起点和它下面的所有条目。

```mermaid
flowchart TB
  R["dc=example,dc=com<br/>起点"]:::base --> P["ou=People"]:::one
  R --> G["ou=Groups"]:::one
  R --> S["ou=Services"]:::one
  P --> U["3 个用户"]:::deep
  G --> GR["4 个组"]:::deep
  S --> SV["cn=svc-myapp"]:::deep
  classDef base fill:#0b1f4b,color:#ffffff,stroke:#0b1f4b
  classDef one fill:#cfe0ff,color:#0b1f4b,stroke:#0b1f4b
  classDef deep fill:#f3f5f9,color:#0b1f4b,stroke:#8a94a6
```

一个搜索什么都没找到时，原因常常是 scope：`base` 只检查起点这一个条目，`one` 只看直接放在它下面的条目，更深层的条目都不包括在内。全部搜索设置的讲解见[[ldap-operations-and-search_zh#3. 搜索参数|VI-G-13 操作与搜索 §3]]。
