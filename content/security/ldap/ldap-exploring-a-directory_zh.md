---
title: "VI-G-18 探索 LDAP 目录"
unlisted: true
permalink: ldap/ldap_exploring_a_directory_zh
---

[[ldap-exploring-a-directory_en|VI-G-18 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

写任何代码之前，先找 IT 要齐细节，再用 `ldapsearch` 在目录里看一看，什么都不改。这一篇给出要问 IT 的问题清单、浏览目录时要遵守的规则，以及几条命令：读服务器的自我介绍、查一个用户和他们所在的组、检查密码，以及在 Active Directory（AD）上做同样的事。最后讲 macOS 自带的 `ldapsearch` 在加密（TLS）上的一个怪癖。

```mermaid
flowchart LR
  A["§1 向 IT 要齐信息"] --> B["§3 读 RootDSE"]
  B --> C["§4 查一个用户<br/>和所在的组"]
  C --> D["§5 用 ldapwhoami<br/>校验密码"]
```

## 1. 向 IT 要的清单

- [ ] 是哪种服务器：AD、OpenLDAP、FreeIPA，还是别的
- [ ] 地址和端口，用 LDAPS 还是 StartTLS，以及公司的 CA 证书
- [ ] Base DN，以及用户和组分别在哪个分支
- [ ] 给应用的一个只读账号（服务账号：Bind DN 和密码），以及它能读哪些属性
- [ ] 用户的 objectClass，哪个属性放登录名，哪个放永远不变的 ID
- [ ] 组的 objectClass 和成员属性；有没有 `memberOf`；组会不会放进别的组里
- [ ] 停用、锁定和过期的账号在目录里怎样标记，输错几次密码会锁定账号
- [ ] 能不能专门为这个应用建组，比如 `cn=app-myapp-admins`
- [ ] 公司有没有单点登录（OIDC 或 SAML），应用能不能直接用它
- [ ] 一个用来测试的普通账号

每一项为什么重要：服务器种类见[[ldap-implementations_zh|VI-G-04 实现与部署形态]]，TLS 见[[ldap-security_zh#4. 传输加密|VI-G-10 安全 §4]]，组和账号状态见[[ldap-users-and-groups_zh|VI-G-15 用户与组]]，单点登录见[[ldap-app-integration_zh#1. 先选接入方式|VI-G-16 接入应用 §1]]。

## 2. 探索时的规矩

- **只读。**浏览目录时只用 Search，别的操作都不用。不要用 `ldapmodify`、`ldapadd` 或 `ldapdelete` 改动公司的目录。
- **不要把密码写在命令行上。**`-w 密码` 会留在 shell 历史里，别的用户也能用 `ps` 看到。用 `-W` 在提示时输入，或者用 `-y` 指向一个只有你能读的文件（权限 600）。
- **小心锁定。**服务账号登录失败太多次可能会被锁定，那样整个应用就没法让任何人登录了。
- **到别处去练。**想试试增删改条目、建组、把组放进组里，就在自己电脑上用 Docker 运行一个 OpenLDAP 或 389 DS，随便练习。如果你更喜欢用鼠标操作而不是敲命令，Apache Directory Studio 可以浏览目录树、看 schema、导出 LDIF。

## 3. 读 RootDSE

RootDSE 是服务器对自己的介绍，通常不用登录就能读：

```bash
ldapsearch -x -H ldaps://ldap.example.com -b "" -s base "(objectClass=*)" "*" "+"
```

| 输出里的属性 | 告诉你什么 |
|---|---|
| `namingContexts` | 有哪些 Base DN（见[[ldap-distribution-and-replication_zh#1. 命名上下文与后缀\|VI-G-09 分布 §1]]） |
| `supportedControl` | 服务器支持哪些控制（见[[ldap-protocol_zh#4. 控制与扩展操作\|VI-G-06 协议 §4]]） |
| `supportedSASLMechanisms` | 你能用哪些 SASL 登录方式（见[[ldap-security_zh#2. 认证与绑定方式\|VI-G-10 安全 §2]]） |
| `subschemaSubentry` | 到哪里读 schema（见[[ldap-schema-and-oids_zh#3. 服务器在哪里公开 schema\|VI-G-07 Schema §3]]） |
| `defaultNamingContext`、`forestFunctionality`、`dnsHostName` | 只有 AD 上才有 |
| `vendorName` | 如果有，直接写着厂商的名字 |

## 4. 查一个用户和所在的组

用服务账号查一个人：

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "ou=People,dc=example,dc=com" -LLL -o ldif-wrap=no \
  "(uid=zhangsan)" cn mail memberOf entryUUID
```

查这个人直接所在的组（不算通过其他组加入的）：

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "ou=Groups,dc=example,dc=com" -LLL \
  "(member=uid=zhangsan,ou=People,dc=example,dc=com)" cn
```

各个选项的意思：

| 选项 | 意思 |
|---|---|
| `-x` | 用名字和密码简单登录，不用 SASL |
| `-H` | 服务器的地址（URL） |
| `-D`、`-W` | 以谁的身份登录（bind DN），并提示输入它的密码 |
| `-b`、`-s` | 从哪里开始搜、搜多深（base 和 scope）（[[ldap-operations-and-search_zh#3. 搜索参数\|VI-G-13 操作与搜索 §3]]） |
| `-LLL` | 只输出 LDIF，不带注释和版本行 |
| `-o ldif-wrap=no` | 长行不折行（[[ldap-data-model_zh#6. LDIF\|VI-G-12 数据模型 §6]]） |
| 过滤器后面的词 | 要返回的属性 |

## 5. 用 ldapwhoami 校验密码

这和应用登录流程的第 ④ 步做的是同一件事（[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI-G-16 接入应用 §2]]）：

```bash
ldapwhoami -x -H ldaps://ldap.example.com -D "uid=zhangsan,ou=People,dc=example,dc=com" -W
```

| 结果 | 输出 |
|---|---|
| OpenLDAP 成功 | `dn:uid=zhangsan,…` |
| AD 成功 | `u:CORP\zhangsan` |
| 失败 | `Invalid credentials (49)` |

## 6. AD 版本

在 AD 上，要分页搜索，并请求那些只有 AD 才有的属性：

```bash
ldapsearch -x -H ldaps://dc01.corp.example.com \
  -D "svc-myapp@corp.example.com" -W \
  -b "DC=corp,DC=example,DC=com" -LLL -E pr=500/noprompt \
  "(&(sAMAccountType=805306368)(sAMAccountName=zhangsan))" \
  cn mail memberOf objectGUID userAccountControl
```

- `-D` 用的是 UPN（`名字@域` 的写法），AD 接受它作为登录名（[[ldap-security_zh#2. 认证与绑定方式|VI-G-10 安全 §2]]）。
- `-E pr=500/noprompt` 要求每页 500 条，翻页时不暂停（[[ldap-operations-and-search_zh#4. 返回上限与分页|VI-G-13 操作与搜索 §4]]）。
- `(sAMAccountType=805306368)` 只挑出人（[[ldap-search-filters_zh#2. AD 常用写法|VI-G-14 搜索过滤器 §2]]）。
- `objectGUID` 和 `userAccountControl` 的解释见[[ldap-users-and-groups_zh#7. 用户的永久 ID|VI-G-15 用户与组 §7]]和[[ldap-users-and-groups_zh#8. 账号状态|VI-G-15 §8]]。

## 7. macOS 上的 TLS

macOS 自带的 `ldapsearch` 是苹果编译的 OpenLDAP 2.4.28 客户端。它用系统钥匙串来决定是否信任服务器的证书，并且会忽略 `LDAPTLS_CACERT`。

- 如果公司 CA 已经在钥匙串里（IT 统一管理的 Mac 往往如此），`ldaps://` 直接就能用。
- 如果报证书错误，就把公司 CA 导入钥匙串，或者用 Homebrew 装一个新版客户端，再让它指向 CA 文件：

```bash
brew install openldap
export PATH="$(brew --prefix openldap)/bin:$PATH"
export LDAPTLS_CACERT=/path/to/ca.pem
```

在 Linux 上，`ldapsearch` 直接读 `LDAPTLS_CACERT`。
