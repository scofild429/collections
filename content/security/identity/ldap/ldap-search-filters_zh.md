---
title: "VI.G.15 LDAP 搜索过滤器与转义"
unlisted: true
permalink: ldap/ldap_search_filters_zh
---

[[ldap-search-filters_en|VI.G.15 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

过滤器是括号里的前缀表达式；拼接用户输入之前必须转义。本篇讲过滤器语法、AD 的常用写法、转义规则、用真实输入演示过滤器注入，以及最常见的语法错误。

## 1. 过滤器语法

过滤器（RFC 4515）总是包在括号里，逻辑运算符写在最前面：先写 `&`，再依次写各个条件。条件之间不加空格，括号里也不要多余的空格。

| 写法 | 含义 | 例子 |
|---|---|---|
| `(a=v)` | 等于 | `(uid=zhangsan)` |
| `(a=*)` | 有这个属性 | `(mail=*)` |
| `(a=前*中*后)` | 子串，`*` 是通配 | `(cn=张*)` |
| `(a>=v)`、`(a<=v)` | 大于等于、小于等于；没有 `>` 和 `<` | `(modifyTimestamp>=20261201000000Z)` |
| `(a~=v)` | 近似匹配，各家实现不同，少用 | `(cn~=zhangsan)` |
| `(&(…)(…))` | 并且 | `(&(objectClass=inetOrgPerson)(departmentNumber=研发))` |
| `(\|(…)(…))` | 或者 | `(\|(uid=zhangsan)(mail=zhangsan@example.com))` |
| `(!(…))` | 非 | `(!(employeeType=外包))` |
| `(a:规则:=v)` | 扩展匹配，指定匹配规则 | 见 §2 的 AD 写法 |

过滤器是一棵树，运算符在分叉处。下图是 `(&(objectClass=inetOrgPerson)(!(employeeType=外包)))`，即所有不是外包的人：

```mermaid
flowchart TB
  AND["并且：&"] --> C1["(objectClass=inetOrgPerson)"]
  AND --> NOT["非：!"]
  NOT --> C2["(employeeType=外包)"]
```

更多过滤器及其在示例数据上的结果见[[ldap-sample-directory_zh#4. 可以试的搜索|VI.G.11 示例目录 §4]]；哪些过滤器能用上索引见[[ldap-storage-and-indexing_zh#2. 索引类型|VI.G.08 存储 §2]]。

## 2. AD 常用写法

| 目的 | 过滤器 | 说明 |
|---|---|---|
| 只要人，不要计算机账号 | `(&(objectCategory=person)(objectClass=user))` | 更快的写法是 `(sAMAccountType=805306368)` |
| 排除已禁用账号 | `(!(userAccountControl:1.2.840.113556.1.4.803:=2))` | 规则 803 表示按位与；2 这一位表示已禁用 |
| 递归查组成员 | `(memberOf:1.2.840.113556.1.4.1941:=CN=engineering,OU=Groups,DC=corp,DC=example,DC=com)` | 规则 1941 让服务器沿嵌套组递归（见[[ldap-users-and-groups_zh#5. 嵌套组\|VI.G.16 用户与组 §5]]） |

## 3. 值的转义

过滤器的值里有五个字符必须转义：

| 字符 | 写成 |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

这是过滤器的规则（RFC 4515），和 DN 的转义规则（RFC 4514，见[[ldap-data-model_zh#5. DN 的几条规矩|VI.G.13 数据模型 §5]]）不同，不能混用。把 DN 放进过滤器时，比如 `(member=用户DN)`，要再按过滤器规则转义一次。

各语言的库都有现成函数：

| 库 | 怎样转义 |
|---|---|
| Python ldap3 | `escape_filter_chars` |
| Go go-ldap | `ldap.EscapeFilter` |
| Spring | `{0}` 占位符会自动转义 |

## 4. 过滤器注入

假设登录代码这样拼过滤器：`(&(objectClass=inetOrgPerson)(uid=` + 用户名 + `))`。下面是四个用户名在[[ldap-sample-directory_zh|VI.G.11 示例目录]]上的结果，对比转义前后：

| 登录框里输入的用户名 | 直接拼接的过滤器 | 结果 | 转义之后的过滤器 | 结果 |
|---|---|---|---|---|
| `zhangsan` | `(&(objectClass=inetOrgPerson)(uid=zhangsan))` | 1 条（zhangsan）→ 应用会接着用这个 DN 去 Bind | 不变 | 相同 |
| `*` | `(&(objectClass=inetOrgPerson)(uid=*))` | 3 条（zhangsan、lisi、wangwu）→ 应该拒绝，但查询已经被改写 | `(&(objectClass=inetOrgPerson)(uid=\2a))` | 0 条 → 按查无此人处理 |
| `zhang*` | `(&(objectClass=inetOrgPerson)(uid=zhang*))` | 1 条（zhangsan）→ 应用会接着用这个 DN 去 Bind | `(&(objectClass=inetOrgPerson)(uid=zhang\2a))` | 0 条 → 按查无此人处理 |
| `*)(departmentNumber=研发` | `(&(objectClass=inetOrgPerson)(uid=*)(departmentNumber=研发))` | 2 条（zhangsan、lisi）→ 应该拒绝，但查询已经被改写 | `(&(objectClass=inetOrgPerson)(uid=\2a\29\28departmentNumber=研发))` | 0 条 → 按查无此人处理 |

不转义时，攻击能做到什么：

- `zhang*` 只靠前缀就“找到”了 zhangsan，攻击者可以借此逐字猜出账号名。
- `*)(departmentNumber=研发` 这样的输入能探测别的属性。
- 更糟的老写法是把密码也拼进过滤器 `(&(uid=…)(userPassword=…))`，输入 `*` 就直接绕过认证。永远不要这样写。

防御办法：用库的转义函数，并要求结果恰好 1 条（见[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI.G.17 接入应用 §2]]）。

## 5. 常见语法错误

过滤器写错时，服务器会返回 filter error。下面是原页面的过滤器检查器会报出的错误：

| 错误 | 例子 | 怎样改 |
|---|---|---|
| 缺少括号 | `uid=zhangsan` | 过滤器以 `(` 开头，每个条件以 `)` 结束，如 `(uid=zhangsan)` |
| 缺少比较符号 | `(uid)` | 条件里要有比较符号，应该像 `(uid=zhangsan)` 这样 |
| 属性名不合法 | `( uid=zhangsan)` | 属性名以字母开头；括号里不能有多余的空格 |
| 值里有 `(` | `(cn=a(b)` | 值里的 `(` 要写成 `\28` |
| 通配配了别的比较符 | `(cn>=张*)` | 只有 `=` 能配合 `*` 通配 |
| 转义写错 | `(cn=\zz)` | 反斜杠后面要跟两位十六进制数，例如 `\2a` |
| `&` 或 `\|` 后面是空的 | `(&)` | `&` 或 `\|` 后面至少要跟一个 `(…)` 条件 |
| 过滤器为空 | | 过滤器不能为空 |
| 结尾多了字符 | `(uid=a))` | 最外层括号后面不能还有多余的字符 |
