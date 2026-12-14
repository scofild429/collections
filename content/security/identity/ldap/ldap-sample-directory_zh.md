---
title: "VI.G.11 示例目录 dc=example,dc=com"
unlisted: true
permalink: ldap/ldap_sample_directory_zh
---

[[ldap-sample-directory_en|VI.G.11 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

这组笔记里的例子都用同一个虚构公司的小目录。本篇给出它的目录树、全部 12 个条目的 LDIF、每类条目说明什么、八个搜索及其结果，以及 scope 怎样改变搜索结果。<a href="ldap-guide.htm" data-router-ignore>VI.G.12 原页面</a>可以点选条目、在这棵树上执行搜索；这里把那些结果直接写了出来。

## 1. 目录树

树线表示条目放在哪：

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

组成员关系是叠在树上的另一套连线：每个箭头是组的 `member` 属性里的一个值。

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
| `ou=People` | 组织单元 OU | 全体员工账号 |
| `uid=zhangsan` | 用户 | 张三，研发部后端工程师，正式员工 |
| `uid=lisi` | 用户 | 李四，研发部前端工程师，正式员工，有两个邮箱 |
| `uid=wangwu` | 用户 | 王五，运维部 SRE，外包 |
| `ou=Groups` | 组织单元 OU | 部门组和权限组 |
| `cn=developers` | 组 | 研发组 |
| `cn=ops` | 组 | 运维组 |
| `cn=engineering` | 组 | 工程部，嵌套了 developers 和 ops |
| `cn=app-admins` | 组 | 你的应用的管理员 |
| `ou=Services` | 组织单元 OU | 系统和应用用的服务账号 |
| `cn=svc-myapp` | 服务账号 | 应用专用的只读账号 |

示例数据里的值是中文，两种语言版本完全相同，因为下面有几个搜索按这些值匹配。每个值存放在哪个属性里，以及它的英文含义：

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

为便于阅读，中文值直接显示；`ldapsearch` 实际会输出 Base64，例如 `cn:: 5byg5LiJ`（见[[ldap-data-model_zh#6. LDIF|VI.G.13 数据模型 §6]]）。用户和组条目里注释行之后的是操作属性（见[[ldap-data-model_zh#4. 操作属性|VI.G.13 数据模型 §4]]）。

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

除树根外，每个条目都有 RDN 和父条目。比如 `uid=zhangsan,ou=People,dc=example,dc=com` 的 RDN 是 `uid=zhangsan`，父条目是 `ou=People,dc=example,dc=com`。树根没有父条目，它本身就是整棵树的后缀。

| 类型 | 条目 | 说明什么 |
|---|---|---|
| 树根（后缀） | `dc=example,dc=com` | 整棵树的后缀，通常由公司域名得来：`example.com` 变成 `dc=example,dc=com`。应用配置里的 Base DN 一般是它，或它下面的某个 OU |
| 组织单元 OU | `ou=People`、`ou=Groups`、`ou=Services` | OU 像文件夹，决定条目放在哪。这三个 OU 分别有 3、4、1 个直接子条目。OU 不代表权限，授权要看组 |
| 用户 | `uid=zhangsan` | 登录时，应用用 `(uid=zhangsan)` 搜到这个条目，再用它的 DN 加上用户输入的密码做 Bind |
| 组 | `cn=developers` | 直接成员存在 `member` 里，存的是 DN。成员关系只是引用：这些人的条目仍然在 `ou=People` 下面 |
| 服务账号 | `cn=svc-myapp` | 应用专用的只读账号：应用先用它 Bind，再去搜索用户和组。不要拿员工个人账号代替：人离职、改密码或账号被锁，应用就跟着无法登录 |

每个人所在的组，直接的和算上嵌套的：

| 用户 | 直接所在的组（`memberOf`） | 算上嵌套后的全部组 |
|---|---|---|
| zhangsan | developers、app-admins | developers、app-admins、engineering（经由 developers） |
| lisi | developers | developers、engineering（经由 developers） |
| wangwu | ops | ops、engineering（经由 ops） |

每个组的成员，直接的和展开嵌套后的：

| 组 | 直接成员（`member`，存的是 DN） | 展开嵌套后的全部用户 |
|---|---|---|
| developers | `uid=zhangsan`、`uid=lisi` | zhangsan、lisi |
| ops | `uid=wangwu` | wangwu |
| engineering | `cn=developers`、`cn=ops` | zhangsan 和 lisi（经由 developers）、wangwu（经由 ops） |
| app-admins | `uid=zhangsan` | zhangsan |

成员关系为什么是引用、怎样查询，见[[ldap-users-and-groups_zh|VI.G.16 用户与组]]。

## 4. 可以试的搜索

下面的搜索都从 `dc=example,dc=com` 开始，scope 为 `sub`。第一个搜索对应的 `ldapsearch` 命令：

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "dc=example,dc=com" -s sub \
  "(objectClass=inetOrgPerson)" cn mail
```

| 搜索 | 过滤器 | 命中 | 说明 |
|---|---|---|---|
| 所有用户 | `(objectClass=inetOrgPerson)` | zhangsan、lisi、wangwu | `objectClass` 是最常用的“类型”条件 |
| 登录时找人 | `(&(objectClass=inetOrgPerson)(uid=zhangsan))` | zhangsan | 应用登录时就是这样找用户的，结果必须恰好 1 条 |
| 研发部 | `(&(objectClass=inetOrgPerson)(departmentNumber=研发))` | zhangsan、lisi | `&` 表示“并且”，两个条件都要满足 |
| 排除外包 | `(&(objectClass=inetOrgPerson)(!(employeeType=外包)))` | zhangsan、lisi | `!` 表示“非”，把 `employeeType=外包` 的人排除掉 |
| 姓张 | `(&(objectClass=inetOrgPerson)(cn=张*))` | zhangsan | `*` 是通配符：`cn` 以“张”开头 |
| 张三在哪些组 | `(&(objectClass=groupOfNames)(member=uid=zhangsan,ou=People,dc=example,dc=com))` | developers、app-admins | 在组上反查 `member`：任何服务器都支持的“查某人所在组”的方法 |
| memberOf 只含直接组 | `(memberOf=cn=engineering,ou=Groups,dc=example,dc=com)` | developers、ops | 命中的是两个组，而不是人：`memberOf` 只记录直接所属的组 |
| 递归成员（AD） | `(&(objectClass=inetOrgPerson)(memberOf:1.2.840.113556.1.4.1941:=cn=engineering,ou=Groups,dc=example,dc=com))` | zhangsan、lisi、wangwu | `1.2.840.113556.1.4.1941` 是 AD 专有的递归匹配规则，原页面在这份数据上模拟了它：三个人都经由子组属于 engineering |

过滤器语法见[[ldap-search-filters_zh#1. 过滤器语法|VI.G.15 搜索过滤器 §1]]。

## 5. scope 怎样改变结果

用匹配所有条目的过滤器 `(objectClass=*)`，返回什么完全由 scope 决定：

| 起点 base | scope 为 `base` | scope 为 `one` | scope 为 `sub` |
|---|---|---|---|
| `ou=People,dc=example,dc=com` | 只有 `ou=People` | 3 个用户 | `ou=People` 和 3 个用户 |
| `dc=example,dc=com` | 只有树根 | `ou=People`、`ou=Groups`、`ou=Services` | 全部 12 个条目 |

下图是第二行的情形：`base` 只返回深色的起点；`one` 只返回三个蓝色的 OU，不含起点本身；`sub` 返回起点和它下面的全部条目。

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

搜索没有结果时，常常是 scope 的原因：`base` 只检查起点这一个条目，`one` 只看起点的直接子条目，更深的层级不算。全部搜索参数见[[ldap-operations-and-search_zh#3. 搜索参数|VI.G.14 操作与搜索 §3]]。
