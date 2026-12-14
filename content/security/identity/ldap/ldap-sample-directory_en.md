---
title: "VI.G.11 The Example Directory dc=example,dc=com"
permalink: ldap/ldap_sample_directory_en
---

[[ldap-sample-directory_zh|VI.G.11 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

The examples in these notes use one small directory for a fictitious company. This note shows its tree, the LDIF of all 12 entries, what each kind of entry teaches, eight searches with their results, and how the search scope changes those results. <a href="ldap-guide.htm" data-router-ignore>VI.G.12 The original page</a> let you click the entries and run searches on this tree; here the results are written out.

## 1. The tree

The tree shows where each entry is placed:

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

Group membership is a second set of links on top of the tree: each arrow is one value of a group's `member` attribute.

```mermaid
flowchart LR
  ENG["cn=engineering"] -- member --> DEV["cn=developers"]
  ENG -- member --> OPS["cn=ops"]
  DEV -- member --> ZS["uid=zhangsan"]
  DEV -- member --> LS["uid=lisi"]
  OPS -- member --> WW["uid=wangwu"]
  ADM["cn=app-admins"] -- member --> ZS
```

| Entry | Kind | What it is |
|---|---|---|
| `dc=example,dc=com` | Root (suffix) | The company, Example 公司 |
| `ou=People` | Organizational unit | The accounts of all employees |
| `uid=zhangsan` | User | 张三, backend engineer in R&D, permanent employee |
| `uid=lisi` | User | 李四, frontend engineer in R&D, permanent employee, two mail addresses |
| `uid=wangwu` | User | 王五, SRE in operations, contractor |
| `ou=Groups` | Organizational unit | Department groups and permission groups |
| `cn=developers` | Group | The R&D group |
| `cn=ops` | Group | The operations group |
| `cn=engineering` | Group | The engineering department, which nests developers and ops |
| `cn=app-admins` | Group | The administrators of your application |
| `ou=Services` | Organizational unit | Service accounts used by systems and applications |
| `cn=svc-myapp` | Service account | The read-only account dedicated to the application |

The data values are in Chinese, and they are the same in both language versions of these notes because several searches below match on them. Where each value is stored, and what it means:

| Value | Attribute | Meaning |
|---|---|---|
| 张三, 李四, 王五 | `cn` | Zhang San, Li Si, Wang Wu: stock placeholder names, like John Doe |
| 张, 李, 王 and 三, 四, 五 | `sn` and `givenName` | Their surnames and given names |
| 后端工程师, 前端工程师 | `title` | Backend engineer, frontend engineer |
| 研发 | `departmentNumber` | Research and development (R&D) |
| 运维 | `departmentNumber` | Operations |
| 正式, 外包 | `employeeType` | Permanent employee, contractor |
| Example 公司 | `o` | Example Company |
| 全体员工账号 | `description` | Accounts of all employees |
| 部门组和权限组 | `description` | Department groups and permission groups |
| 研发组, 运维组 | `description` | R&D group, operations group |
| 工程部，嵌套了 developers 和 ops | `description` | Engineering department, nests developers and ops |
| 你的应用的管理员 | `description` | Administrators of your application |
| 系统和应用用的服务账号 | `description` | Service accounts used by systems and applications |
| 应用专用的只读账号 | `description` | Read-only account dedicated to the application |

## 2. All entries in LDIF

The Chinese values are shown as they are so that they stay readable. `ldapsearch` actually prints them in Base64, for example `cn:: 5byg5LiJ` ([[ldap-data-model_en#6. LDIF|VI.G.13 Data Model §6]]). The lines after the comment in a user or group entry are operational attributes ([[ldap-data-model_en#4. Operational attributes|VI.G.13 Data Model §4]]).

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
userPassword: {SSHA}… (access rules normally forbid reading it)
# operational attributes below: not returned by default; request them by name or with "+"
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
userPassword: {SSHA}… (access rules normally forbid reading it)
# operational attributes below: not returned by default; request them by name or with "+"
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
userPassword: {SSHA}… (access rules normally forbid reading it)
# operational attributes below: not returned by default; request them by name or with "+"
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
# operational attributes below: not returned by default; request them by name or with "+"
memberOf: cn=engineering,ou=Groups,dc=example,dc=com

dn: cn=ops,ou=Groups,dc=example,dc=com
objectClass: top
objectClass: groupOfNames
cn: ops
description: 运维组
member: uid=wangwu,ou=People,dc=example,dc=com
# operational attributes below: not returned by default; request them by name or with "+"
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
userPassword: {SSHA}… (access rules normally forbid reading it)
```

## 3. What each entry shows

Every entry except the root has an RDN and a parent. For `uid=zhangsan,ou=People,dc=example,dc=com` the RDN is `uid=zhangsan` and the parent is `ou=People,dc=example,dc=com`. The root has no parent: it is itself the suffix of the whole tree.

| Kind | Entry | What it shows |
|---|---|---|
| Root (suffix) | `dc=example,dc=com` | The suffix of the whole tree, usually derived from the company's domain name: `example.com` becomes `dc=example,dc=com`. The Base DN in an application's configuration is usually this entry or an OU below it. |
| Organizational unit | `ou=People`, `ou=Groups`, `ou=Services` | An OU is like a folder: it decides where an entry is placed. These three have 3, 4 and 1 direct children. An OU does not grant permissions; groups do. |
| User | `uid=zhangsan` | At login the application finds this entry with `(uid=zhangsan)`, then binds with its DN and the password the user typed. |
| Group | `cn=developers` | The direct members are stored in `member` as DNs. Membership is only a reference: the people's entries stay under `ou=People`. |
| Service account | `cn=svc-myapp` | The application's read-only account. The application binds with it first, then searches for users and groups. Do not use an employee's personal account instead: if that person leaves, changes their password or gets locked out, the application can no longer log in. |

Group membership of each user, directly and after expanding nested groups:

| User | Direct groups (`memberOf`) | All groups, counting nesting |
|---|---|---|
| zhangsan | developers, app-admins | developers, app-admins, engineering (through developers) |
| lisi | developers | developers, engineering (through developers) |
| wangwu | ops | ops, engineering (through ops) |

Members of each group, directly and after expanding nested groups:

| Group | Direct members (`member`, stored as DNs) | All users after expanding nesting |
|---|---|---|
| developers | `uid=zhangsan`, `uid=lisi` | zhangsan, lisi |
| ops | `uid=wangwu` | wangwu |
| engineering | `cn=developers`, `cn=ops` | zhangsan and lisi (through developers), wangwu (through ops) |
| app-admins | `uid=zhangsan` | zhangsan |

Why membership is a reference, and how to query it, is explained in [[ldap-users-and-groups_en|VI.G.16 Users and Groups]].

## 4. Searches to try

Every search below starts at `dc=example,dc=com` with scope `sub`. This is the equivalent `ldapsearch` command for the first one:

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "dc=example,dc=com" -s sub \
  "(objectClass=inetOrgPerson)" cn mail
```

| Search | Filter | Matches | What it shows |
|---|---|---|---|
| All users | `(objectClass=inetOrgPerson)` | zhangsan, lisi, wangwu | `objectClass` is the most common "type" condition. |
| Find the user at login | `(&(objectClass=inetOrgPerson)(uid=zhangsan))` | zhangsan | This is how an application finds the user at login. The result must be exactly one entry. |
| R&D department | `(&(objectClass=inetOrgPerson)(departmentNumber=研发))` | zhangsan, lisi | `&` means "and": both conditions must hold. |
| Leave out contractors | `(&(objectClass=inetOrgPerson)(!(employeeType=外包)))` | zhangsan, lisi | `!` means "not": people with `employeeType=外包` are left out. |
| Surname Zhang | `(&(objectClass=inetOrgPerson)(cn=张*))` | zhangsan | `*` is a wildcard: `cn` starts with 张. |
| zhangsan's groups | `(&(objectClass=groupOfNames)(member=uid=zhangsan,ou=People,dc=example,dc=com))` | developers, app-admins | Searching the groups' `member` attribute finds someone's groups on any server. |
| memberOf holds direct groups only | `(memberOf=cn=engineering,ou=Groups,dc=example,dc=com)` | developers, ops | The matches are two groups, not people: `memberOf` records only direct membership. |
| Recursive membership (AD) | `(&(objectClass=inetOrgPerson)(memberOf:1.2.840.113556.1.4.1941:=cn=engineering,ou=Groups,dc=example,dc=com))` | zhangsan, lisi, wangwu | `1.2.840.113556.1.4.1941` is a recursive matching rule of AD's own, which the original page simulated on this data. All three people belong to engineering through its subgroups. |

The filter syntax is explained in [[ldap-search-filters_en#1. Filter syntax|VI.G.15 Search Filters §1]].

## 5. How scope changes the result

With the filter `(objectClass=*)`, which matches every entry, the scope alone decides what comes back:

| Base | Scope `base` | Scope `one` | Scope `sub` |
|---|---|---|---|
| `ou=People,dc=example,dc=com` | `ou=People` only | The 3 users | `ou=People` and the 3 users |
| `dc=example,dc=com` | The root only | `ou=People`, `ou=Groups`, `ou=Services` | All 12 entries |

The diagram shows the second row. Scope `base` returns only the dark entry. Scope `one` returns only the three blue OUs, not the base itself. Scope `sub` returns the base and everything below it.

```mermaid
flowchart TB
  R["dc=example,dc=com<br/>the base"]:::base --> P["ou=People"]:::one
  R --> G["ou=Groups"]:::one
  R --> S["ou=Services"]:::one
  P --> U["3 users"]:::deep
  G --> GR["4 groups"]:::deep
  S --> SV["cn=svc-myapp"]:::deep
  classDef base fill:#0b1f4b,color:#ffffff,stroke:#0b1f4b
  classDef one fill:#cfe0ff,color:#0b1f4b,stroke:#0b1f4b
  classDef deep fill:#f3f5f9,color:#0b1f4b,stroke:#8a94a6
```

When a search returns nothing, the scope is often the reason: `base` checks only the starting entry itself, and `one` looks only at its direct children, so deeper levels do not count. All the search parameters are explained in [[ldap-operations-and-search_en#3. Search parameters|VI.G.14 Operations and Search §3]].
