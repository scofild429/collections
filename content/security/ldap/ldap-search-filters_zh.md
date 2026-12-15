---
title: "VI-G-14 LDAP 搜索过滤器"
unlisted: true
permalink: ldap/ldap_search_filters_zh
---

[[ldap-search-filters_en|VI-G-14 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

**过滤器**（filter）是你告诉 LDAP 要找什么的方式，写在括号里，“并且”/“或者”/“非”写在最前面。用户输入的任何东西，放进过滤器之前都必须先处理安全（**转义**，escape）。这一篇讲过滤器怎么写、Active Directory（AD）需要的特殊写法、转义规则、用真实输入看看通过过滤器的攻击（过滤器注入）是什么样，以及大家最常犯的错误。

## 1. 过滤器语法

过滤器（RFC 4515）总是包在括号里，“并且”“或者”“非”写在最前面：先写 `&`，再一个接一个写各个条件。条件之间不加空格，括号里面也别加多余的空格。

| 写法 | 意思 | 例子 |
|---|---|---|
| `(a=v)` | 等于 | `(uid=zhangsan)` |
| `(a=*)` | 有这个属性 | `(mail=*)` |
| `(a=前*中*后)` | 文字的一部分；`*` 代表“任何东西” | `(cn=张*)` |
| `(a>=v)`、`(a<=v)` | 大于等于、小于等于；没有 `>` 和 `<` | `(modifyTimestamp>=20261201000000Z)` |
| `(a~=v)` | 大致匹配；每家服务器做法都不一样，所以少用 | `(cn~=zhangsan)` |
| `(&(…)(…))` | 并且 | `(&(objectClass=inetOrgPerson)(departmentNumber=研发))` |
| `(\|(…)(…))` | 或者 | `(\|(uid=zhangsan)(mail=zhangsan@example.com))` |
| `(!(…))` | 非 | `(!(employeeType=外包))` |
| `(a:规则:=v)` | 扩展匹配，指定一种特殊的比较规则 | 见 §2 的 AD 写法 |

过滤器是一棵树，“并且”/“或者”/“非”在分叉处。这是 `(&(objectClass=inetOrgPerson)(!(employeeType=外包)))`，它找出所有不是外包的人：

```mermaid
flowchart TB
  AND["并且：&"] --> C1["(objectClass=inetOrgPerson)"]
  AND --> NOT["非：!"]
  NOT --> C2["(employeeType=外包)"]
```

更多过滤器，以及它们在真实数据上的结果，见[[ldap-sample-directory_zh#4. 可以试的搜索|VI-G-11 示例目录 §4]]。哪些过滤器能被索引加速，见[[ldap-storage-and-indexing_zh#2. 索引类型|VI-G-08 存储 §2]]。

## 2. AD 常用写法

| 目的 | 过滤器 | 说明 |
|---|---|---|
| 只要人，不要计算机账号 | `(&(objectCategory=person)(objectClass=user))` | 更快的写法是 `(sAMAccountType=805306368)` |
| 去掉已停用的账号 | `(!(userAccountControl:1.2.840.113556.1.4.803:=2))` | 规则 803 检查一个数字里单个的开关（bit）；2 这一位表示账号已停用 |
| 成员关系，包括组里套的组 | `(memberOf:1.2.840.113556.1.4.1941:=CN=engineering,OU=Groups,DC=corp,DC=example,DC=com)` | 规则 1941 让服务器顺着组里套的组一路查下去（[[ldap-users-and-groups_zh#5. 嵌套组\|VI-G-15 用户与组 §5]]） |

## 3. 值的转义

过滤器的值里，有五个字符必须转义（写成一种安全的编码形式）：

| 字符 | 写成 |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

这些是过滤器的规则（RFC 4515）。它们和 DN 的转义规则（RFC 4514，见[[ldap-data-model_zh#5. DN 的几条规矩|VI-G-12 数据模型 §5]]）不一样，千万别混着用。把一个 DN 放进过滤器时，比如 `(member=用户DN)`，要再按过滤器的规则转义一次。

每种编程语言都有现成的函数：

| 库 | 怎样转义 |
|---|---|
| Python ldap3 | `escape_filter_chars` |
| Go go-ldap | `ldap.EscapeFilter` |
| Spring | `{0}` 占位符会自己转义 |

## 4. 过滤器注入

假设登录代码靠把文字粘在一起来拼过滤器：`(&(objectClass=inetOrgPerson)(uid=` + 用户名 + `))`。下面是四个不同的用户名在[[ldap-sample-directory_zh|VI-G-11 示例目录]]上会怎样，转义和不转义各是什么结果：

| 输入的用户名 | 不转义的过滤器 | 结果 | 转义后的过滤器 | 结果 |
|---|---|---|---|---|
| `zhangsan` | `(&(objectClass=inetOrgPerson)(uid=zhangsan))` | 1 条（zhangsan）：应用接着以这个 DN 登录 | 不变 | 一样 |
| `*` | `(&(objectClass=inetOrgPerson)(uid=*))` | 3 条（zhangsan、lisi、wangwu）：本该拒绝，但查询已经被改了 | `(&(objectClass=inetOrgPerson)(uid=\2a))` | 0 条：当作“没有这个用户” |
| `zhang*` | `(&(objectClass=inetOrgPerson)(uid=zhang*))` | 1 条（zhangsan）：应用接着以这个 DN 登录 | `(&(objectClass=inetOrgPerson)(uid=zhang\2a))` | 0 条：当作“没有这个用户” |
| `*)(departmentNumber=研发` | `(&(objectClass=inetOrgPerson)(uid=*)(departmentNumber=研发))` | 2 条（zhangsan、lisi）：本该拒绝，但查询已经被改了 | `(&(objectClass=inetOrgPerson)(uid=\2a\29\28departmentNumber=研发))` | 0 条：当作“没有这个用户” |

不转义时，攻击者能得到什么：

- `zhang*` 只凭开头几个字母就“找到”了 zhangsan，所以攻击者可以一个字母一个字母地猜出账号名。
- `*)(departmentNumber=研发` 这样的输入让他们能去试探别的属性。
- 更糟糕的一种老写法连密码也放进过滤器，`(&(uid=…)(userPassword=…))`。这时输入 `*` 就把密码检查整个跳过了。永远不要这样写。

防御办法是用库函数转义，并要求恰好一个结果（[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI-G-16 接入应用 §2]]）。

## 5. 常见语法错误

过滤器写错了，服务器会回一个 filter error。下面是最常见的几种错误：

| 错误 | 例子 | 怎样改 |
|---|---|---|
| 少了括号 | `uid=zhangsan` | 每个过滤器以 `(` 开头，每个条件以 `)` 结尾，比如 `(uid=zhangsan)` |
| 没有比较符号 | `(uid)` | 条件里要有 `=` 这样的符号，比如 `(uid=zhangsan)` |
| 属性名不合法 | `( uid=zhangsan)` | 属性名以字母开头；括号里别放多余的空格 |
| 值里有 `(` | `(cn=a(b)` | 值里的 `(` 要写成 `\28` |
| 通配符配了别的比较符号 | `(cn>=张*)` | 只有 `=` 能和 `*` 通配符一起用 |
| 转义写坏了 | `(cn=\zz)` | 反斜杠后面必须跟两位十六进制数字（0–9、a–f），比如 `\2a` |
| `&` 或 `\|` 后面是空的 | `(&)` | `&` 或 `\|` 后面至少要跟一个 `(…)` 条件 |
| 过滤器为空 | | 过滤器不能为空 |
| 结尾后面还有字 | `(uid=a))` | 最后一个右括号后面什么都不能有 |
