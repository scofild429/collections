---
title: "VI.G.16 LDAP 的用户与组"
unlisted: true
permalink: ldap/ldap_users_and_groups_zh
---

[[ldap-users-and-groups_en|VI.G.16 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

组成员关系是“引用”，不是树的层级。这是初学者最容易混淆的一点，后面的内容都由它而来：怎样查一个人在哪些组、常见的几种组、嵌套组、AD 的主要组陷阱、用什么当用户的永久 ID，以及怎样判断账号状态。最后是 AD 与 OpenLDAP 的对照表。例子取自[[ldap-sample-directory_zh|VI.G.11 示例目录]]。

## 1. OU 决定位置而组决定权限

| | 组织单元（OU） | 组 |
|---|---|---|
| 决定什么 | 条目“放在哪”，像文件夹 | 条目“属于谁” |
| 一个条目能有几个 | 一个条目只能在一个 OU 里 | 一个人可以同时在很多组里 |
| 适合用来 | 限定“哪些人能被搜到” | 决定“能做什么” |
| 注意 | OU 反映的是管理上的划分，经常调整 | 不管加入哪些组，人的条目始终住在 `ou=People` 下面 |

用 OU 限定“哪些人能被搜到”没问题，“能做什么”要看组。

## 2. 成员关系是引用

成员关系存成属性值：组条目的 `member` 属性里写着成员的完整 DN。反过来，很多服务器会在用户条目上维护一个 `memberOf`，列出他直接所属的组。它由服务器根据组的 `member` 自动生成，你不需要、通常也不能去改它。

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

组条目的 `member` 存着成员的 DN（实线）。用户条目上的 `memberOf` 由服务器根据 `member` 反向生成（虚线），只包含直接所属的组。张三经由 developers 间接属于 engineering（粉色粗线），这一层要递归展开，或在 AD 里用递归匹配规则才查得到（见 §5）。

## 3. 查一个人在哪些组

有两种办法，都只返回直接所属的组：

| 办法 | 怎么查 | 前提 |
|---|---|---|
| 读用户条目上的 `memberOf` | 一次查询就够 | 服务器要有这个属性（见下表） |
| 在组的子树里反查 | `(&(objectClass=groupOfNames)(member=用户DN))` | 任何服务器都能用，只要服务账号能读组 |

`memberOf` 从哪里来：

| 服务器 | memberOf |
|---|---|
| AD | 自带 |
| OpenLDAP | 默认没有，要管理员启用 memberof 叠加层；新版本更推荐用 dynlist 叠加层提供 |
| 389 DS | MemberOf 插件 |
| FreeIPA | 默认就有 |

先问管理员有没有 `memberOf`：有就用第一种，没有就用第二种。把用户 DN 放进过滤器时要按过滤器规则转义（见[[ldap-search-filters_zh#3. 值的转义|VI.G.15 搜索过滤器 §3]]）。两种办法在示例数据上的结果见[[ldap-sample-directory_zh#4. 可以试的搜索|VI.G.11 示例目录 §4]]。

## 4. 五种常见的组

| 类型 | objectClass | 成员属性 | 存的是什么 | 查某人在哪些组 | 注意 |
|---|---|---|---|---|---|
| 标准静态组 | `groupOfNames` | `member` | 成员的完整 DN | `(member=用户DN)` | 至少要有一个成员（MUST），空组建不出来 |
| 唯一名组 | `groupOfUniqueNames` | `uniqueMember` | 成员 DN，可带 `#'…'B` 后缀 | `(uniqueMember=用户DN)` | 老系统里常见 |
| POSIX 组 | `posixGroup` | `memberUid` | 用户名，不是 DN | `(memberUid=zhangsan)` | 给 Linux 用，带 `gidNumber`（见[[ldap-linux-integration_zh#1. 用户条目上的 POSIX 属性\|VI.G.25 Linux §1]]）；用户改名就断 |
| AD 组 | `group` | `member` | 成员的 DN | 读 `memberOf`，或 `(member=用户DN)` | 安全组和通讯组由 `groupType` 区分 |
| 动态组 | `groupOfURLs` | `memberURL` | 一条 LDAP URL，成员按条件自动算出 | 依赖服务器支持 | AD 不支持 |

## 5. 嵌套组

张三在 developers 里，developers 又在 engineering 里，那么张三间接属于 engineering。§3 的两种查法都看不到这一层。

| 服务器 | 怎样展开嵌套 |
|---|---|
| AD | 用匹配规则 `1.2.840.113556.1.4.1941`（LDAP_MATCHING_RULE_IN_CHAIN）让服务器递归。在组的子树里搜 `(member:1.2.840.113556.1.4.1941:=用户DN)` 得到他的全部组；在用户 DN 上以 scope=base 搜 `(memberOf:1.2.840.113556.1.4.1941:=组DN)`，可以判断他是否间接属于某组。大目录里这类查询偏慢，结果要缓存 |
| AD 的另一条路 | 读用户的 `tokenGroups`。这是构造属性，要以 scope=base 读用户条目才会返回，内容是全部安全组（含嵌套和主要组）的 SID，需要再换成组 |
| 其他服务器 | 应用自己逐层展开，见下图 |

应用自己展开嵌套组：

```mermaid
flowchart TD
  S["从用户的直接组开始（§3）"] --> Q{"还有没访问过的组吗？"}
  Q -- "有" --> F["查哪些组的 member 里有它"]
  F --> A["记为已访问，加入新查到的组<br/>到达深度上限就停"]
  A --> Q
  Q -- "没有" --> D["算上嵌套的全部组"]
```

记录已访问的组可以防止成环，限制深度可以控制开销。先问清楚公司有没有在用嵌套组，没有就不要实现这一层。

## 6. AD 的主要组陷阱

> [!warning] 常规查法看不到 Domain Users
> AD 用户有一个主要组（`primaryGroupID`，默认 513，即 Domain Users）。这层关系不写在用户的 `memberOf` 里，也不写在组的 `member` 里，所以前面的方法都查不到。不要拿 Domain Users 做授权；确实需要时读 `tokenGroups`（见 §5）。

## 7. 用户的永久 ID

| 服务器 | 属性 | 说明 |
|---|---|---|
| OpenLDAP 等 | `entryUUID` | RFC 4530，UUID 字符串；是操作属性，要点名请求（见[[ldap-data-model_zh#4. 操作属性\|VI.G.13 数据模型 §4]]） |
| AD | `objectGUID` | 16 字节二进制；转成常见的 GUID 字符串时，前三段要按字节反序 |
| AD | `objectSid` | Windows 安全标识；账号迁到别的域时会变 |
| 389 DS、RHDS | `nsUniqueId` | 服务器生成的唯一 ID |
| FreeIPA | `ipaUniqueID` | 服务器生成的唯一 ID |

`objectGUID` 字节顺序的例子：

| | 第 1 段 | 第 2 段 | 第 3 段 | 第 4、5 段 |
|---|---|---|---|---|
| LDAP 返回的原始字节 | `79 66 9e 7c` | `25 74` | `de 40` | `94 4b e0 7f c1 f9 0a e7` |
| GUID 字符串 | `7c9e6679` | `7425` | `40de` | `944b-e07fc1f90ae7` |

应用里的本地用户表用它做外键。用户名会改、会被回收再分配，DN 会随改名和调部门变化，都不适合。

## 8. 账号状态

| 服务器 | 怎么判断 |
|---|---|
| AD | `userAccountControl` 的值含 2 这一位表示已禁用；当前是否锁定看构造属性 `msDS-User-Account-Control-Computed`；`accountExpires` 是从 1601 年起的 100 纳秒计数，0 或 9223372036854775807 表示永不过期 |
| OpenLDAP（ppolicy） | 有 `pwdAccountLockedTime` 表示被锁定 |
| 389 DS、FreeIPA | `nsAccountLock: TRUE` 表示停用 |

禁用或锁定的账号 Bind 会失败，所以登录这一步不用额外判断；但同步任务要据此停用应用里的本地用户（见[[ldap-app-integration_zh#5. 账号生命周期|VI.G.17 接入应用 §5]]）。锁定账号的密码策略见[[ldap-security_zh#5. 密码存储与密码策略|VI.G.10 安全 §5]]。

## 9. AD 与 OpenLDAP 对照

| 项目 | OpenLDAP、389 DS 等（典型配置） | Active Directory |
|---|---|---|
| 用户的 objectClass | `inetOrgPerson`，Linux 场景再加 `posixAccount` | `user`，筛人时加 `objectCategory=person` |
| 登录名属性 | `uid` | `sAMAccountName` 或 `userPrincipalName` |
| 用户的 RDN | `uid=zhangsan` | `CN=张三`，显示名，改名就变 |
| 绑定名 | 只认完整 DN | DN、UPN、`CORP\zhangsan` 都可以 |
| 永久 ID | `entryUUID` | `objectGUID` |
| 组 | `groupOfNames`、`groupOfUniqueNames`、`posixGroup` | `group` |
| memberOf | 要管理员启用 | 自带；只含直接组，不含主要组 |
| 嵌套组 | 应用自己展开 | 规则 `1.2.840.113556.1.4.1941` 或 `tokenGroups` |
| 禁用账号 | 看实现：ppolicy、`nsAccountLock` | `userAccountControl` 的 2 这一位 |
| 单次返回上限 | 默认 500 条 | 每页 1000 条 |
| 端口 | 389、636 | 389、636，全局编录 3268、3269 |

FreeIPA 基于 389 DS，用自己的 `ipa` 命令管理这些条目，包括 POSIX 组、非 POSIX 组、外部组和自动成员，见[[freeipa-users-groups-and-policy_zh#3. 组|VI.E.06 FreeIPA 用户、组与访问策略第 3 节]]。
