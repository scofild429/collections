---
title: "VI-G-15 用户与组"
unlisted: true
permalink: ldap/ldap_users_and_groups_zh
---

[[ldap-users-and-groups_en|VI-G-15 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

组成员关系是一个指针，不是树里的一个位置。这是最让初学者困惑的一点，后面的内容都由此展开：怎样查一个人在哪些组、你会遇到的几种组、嵌套组、Active Directory（AD）的主要组陷阱、拿哪个属性当用户永远不变的 ID，以及怎样读账号状态。最后把 AD 和 OpenLDAP 并排对照。例子用的是[[ldap-sample-directory_zh|VI-G-11 示例目录]]。

## 1. OU 决定位置而组决定权限

| | 组织单元（OU） | 组 |
|---|---|---|
| 决定什么 | 条目放在哪里，像文件夹 | 条目属于什么 |
| 每个条目 | 一个条目只在一个 OU 里 | 一个人可以同时在很多组里 |
| 用来 | 限定一次搜索能找到哪些条目 | 决定一个人可以做什么 |
| 记住 | OU 跟着公司的部门走，而部门经常调整 | 不管加入哪些组，成员的条目都留在 `ou=People` 下面 |

用 OU 限定“谁能被找到”没问题。“能做什么”应该始终来自组。可以把 OU 想成一个人坐在哪间办公室，把组想成这个人带着哪些钥匙。

## 2. 成员关系是引用

成员关系存成属性值：组条目的 `member` 属性里存着成员的完整 DN。反过来，很多服务器会在用户条目上保留一个 `memberOf` 属性，列出这个用户直接所属的组。服务器根据组的 `member` 值把它填好；你不需要、通常也没法自己改它。

```mermaid
flowchart LR
  subgraph GROUPS["ou=Groups"]
    ENG["cn=engineering<br/>member: cn=developers,…<br/>member: cn=ops,…"]
    DEV["cn=developers<br/>member: uid=zhangsan,…<br/>member: uid=lisi,…"]
  end
  subgraph PEOPLE["ou=People"]
    ZS["uid=zhangsan<br/>memberOf: cn=developers,…"]
  end
  ENG -- member --> DEV
  DEV -- member --> ZS
  ZS -. "memberOf，反向生成" .-> DEV
  ENG == "间接成员：要递归才查得到" ==> ZS
  linkStyle 3 stroke:#d6336c,stroke-width:3px
```

实线箭头是 `member` 值，存着成员的 DN。虚线箭头是 `memberOf`，由服务器根据 `member` 算出来；它只列直接所属的组。张三只是通过 developers 间接属于 engineering（粉色粗箭头）。这一层关系只有逐层展开嵌套组，或者用 AD 专门的规则（§5），才能查出来。

## 3. 查一个人在哪些组

有两种办法，都只给出用户直接所属的组：

| 办法 | 怎么做 | 要求 |
|---|---|---|
| 读用户条目上的 `memberOf` | 一次查询 | 服务器必须提供这个属性（见下面） |
| 搜索存放组的分支 | `(&(objectClass=groupOfNames)(member=用户DN))` | 任何服务器都行，只要服务账号能读组 |

`memberOf` 从哪里来：

| 服务器 | memberOf |
|---|---|
| AD | 自带 |
| OpenLDAP | 默认没有。要管理员打开 memberof 叠加层（附加组件）；新版本更推荐改用 dynlist 叠加层来做 |
| 389 DS | MemberOf 插件 |
| FreeIPA | 默认就有 |

问问管理员有没有 `memberOf`。有就用第一种办法，没有就用第二种。放进过滤器的用户 DN 必须按过滤器的规则转义（[[ldap-search-filters_zh#3. 值的转义|VI-G-14 搜索过滤器 §3]]）。两种办法在真实数据上的运行结果，见[[ldap-sample-directory_zh#4. 可以试的搜索|VI-G-11 示例目录 §4]]。

## 4. 五种常见的组

| 类型 | objectClass | 成员属性 | 存的是什么 | 查某人在哪些组 | 注意 |
|---|---|---|---|---|---|
| 标准的固定名单组 | `groupOfNames` | `member` | 成员的完整 DN | `(member=用户DN)` | 至少要有一个成员（MUST），所以建不了空组 |
| 唯一名组 | `groupOfUniqueNames` | `uniqueMember` | 成员 DN，可以带一个 `#'…'B` 结尾 | `(uniqueMember=用户DN)` | 老系统里常见 |
| POSIX 组 | `posixGroup` | `memberUid` | 用户名，不是 DN | `(memberUid=zhangsan)` | Linux 用，带着 `gidNumber`（[[ldap-linux-integration_zh#1. 用户条目上的 POSIX 属性\|VI-G-24 Linux §1]]）；用户一改名，成员关系就失效 |
| AD 组 | `group` | `member` | 成员的 DN | 读 `memberOf`，或 `(member=用户DN)` | `groupType` 用来分清权限组（安全组）和发邮件用的组（通讯组） |
| 动态组 | `groupOfURLs` | `memberURL` | 一条 LDAP URL；成员按它的条件算出来 | 取决于服务器是否支持 | AD 不支持 |

## 5. 嵌套组

张三在 developers 里，developers 又在 engineering 里，所以张三间接属于 engineering。§3 的两种办法都看不到这一层。

| 服务器 | 怎样追踪嵌套组 |
|---|---|
| AD | 用匹配规则 `1.2.840.113556.1.4.1941` 查询，或者读用户的 `tokenGroups` |
| 其他服务器 | 由应用自己逐层展开，如下图 |

**匹配规则**（LDAP_MATCHING_RULE_IN_CHAIN）让服务器沿着成员链逐层展开。你可以用它问两个问题：

| 问题 | 从哪里搜 | 过滤器 |
|---|---|---|
| 这个用户属于哪些组？ | 存放组的分支 | `(member:1.2.840.113556.1.4.1941:=用户DN)` |
| 这个用户是否属于那个组？ | 用户 DN，范围 `base` | `(memberOf:1.2.840.113556.1.4.1941:=组DN)` |

这类查询在大目录里很慢，所以结果要缓存一段时间。

**`tokenGroups`** 是另一条路。服务器在被请求时才生成它，而且只有以 `base` 范围读用户条目时才返回。它包含这个用户所有权限组的安全 ID（SID），包括嵌套组和主要组。之后，你的应用还要把这些 SID 转换回组。

在应用里展开嵌套组：

```mermaid
flowchart TD
  S["从用户的直接组开始（§3）"] --> Q{"还有没访问过的组吗？"}
  Q -- "有" --> F["查哪些组的 member 里有它"]
  F --> A["记为已访问，加入新查到的组<br/>到达深度上限就停"]
  A --> Q
  Q -- "没有" --> D["算上嵌套的全部组"]
```

记住已经访问过的组，能防止无限循环；深度上限能限制工作量。先问问公司到底有没有使用嵌套组；没有的话，就不用做这一步。

## 6. AD 的主要组陷阱

> [!warning] 常规查法看不到 Domain Users
> 每个 AD 用户都有一个主要组（`primaryGroupID`，默认 513，也就是 Domain Users）。这层关系既不写在用户的 `memberOf` 里，也不写在组的 `member` 里，所以上面的办法都找不到它。不要按 Domain Users 给权限。真的需要时，读 `tokenGroups`（§5）。

## 7. 用户的永久 ID

| 服务器 | 属性 | 说明 |
|---|---|---|
| OpenLDAP 等 | `entryUUID` | RFC 4530，一个 UUID 字符串。它是隐藏的系统属性，所以要点名请求（[[ldap-data-model_zh#4. 操作属性\|VI-G-12 数据模型 §4]]） |
| AD | `objectGUID` | 16 字节的二进制。要转成常见的 GUID 文本，把前三段的字节顺序倒过来 |
| AD | `objectSid` | Windows 安全 ID；账号搬到别的域时会变 |
| 389 DS、RHDS | `nsUniqueId` | 服务器生成的唯一 ID |
| FreeIPA | `ipaUniqueID` | 服务器生成的唯一 ID |

`objectGUID` 字节顺序的一个例子：

| | 第 1 段 | 第 2 段 | 第 3 段 | 第 4、5 段 |
|---|---|---|---|---|
| LDAP 返回的原始字节 | `79 66 9e 7c` | `25 74` | `de 40` | `94 4b e0 7f c1 f9 0a e7` |
| GUID 字符串 | `7c9e6679` | `7425` | `40de` | `944b-e07fc1f90ae7` |

用这个 ID 把应用自己的用户记录和目录连起来。用户名会改，也会被重新分给新来的人；DN 会随着改名或换部门而变，所以两者都不合适。

## 8. 账号状态

| 服务器 | 怎样看出账号已停用或锁定 |
|---|---|
| AD | `userAccountControl` 的值里含 2 这一位（已停用） |
| OpenLDAP（ppolicy） | 条目有 `pwdAccountLockedTime` 属性（被锁定） |
| 389 DS、FreeIPA | `nsAccountLock: TRUE`（已停用） |

AD 还有两个属性需要了解：

- `msDS-User-Account-Control-Computed` 表示账号当前是否被锁定，由服务器在被请求时算出来。
- `accountExpires` 记录的是从 1601 年起的 100 纳秒间隔数。值为 0 或 9223372036854775807 时，表示账号永不过期。

停用或锁定的账号没法 Bind，所以登录本身不需要额外检查。不过同步任务必须根据这些属性，把应用里对应的用户停掉（[[ldap-app-integration_zh#5. 账号生命周期|VI-G-16 接入应用 §5]]）。会锁定账号的密码策略见[[ldap-security_zh#5. 密码存储与密码策略|VI-G-10 安全 §5]]。

## 9. AD 与 OpenLDAP 对照

| 项目 | OpenLDAP、389 DS 等（典型配置） | Active Directory |
|---|---|---|
| 用户的 objectClass | `inetOrgPerson`，Linux 用时再加 `posixAccount` | `user`；只挑人时加 `objectCategory=person` |
| 登录名属性 | `uid` | `sAMAccountName` 或 `userPrincipalName` |
| 用户的 RDN | `uid=zhangsan` | `CN=张三`，也就是显示名，人一改名就变 |
| 登录（bind）名 | 只认完整 DN | DN、UPN 或 `CORP\zhangsan` |
| 永久 ID | `entryUUID` | `objectGUID` |
| 组 | `groupOfNames`、`groupOfUniqueNames`、`posixGroup` | `group` |
| memberOf | 要管理员打开 | 自带；只含直接所属的组，不含主要组 |
| 嵌套组 | 应用自己逐层展开 | 规则 `1.2.840.113556.1.4.1941` 或 `tokenGroups` |
| 停用的账号 | 看服务器：ppolicy、`nsAccountLock` | `userAccountControl` 的 2 这一位 |
| 每次搜索最多返回几条 | 默认 500 条 | 每页 1000 条 |
| 端口 | 389、636 | 389、636，全局编录 3268、3269 |

FreeIPA 建在 389 DS 之上，用它自己的 `ipa` 命令管理这些条目，包括 POSIX 组、非 POSIX 组、外部（external）组和自动成员，见[[freeipa-users-groups-and-policy_zh#3. 组|VI-E-06 FreeIPA 用户、组与访问策略第 3 节]]。
