---
title: "VI.G.19 动手探索公司的 LDAP 目录"
unlisted: true
permalink: ldap/ldap_exploring_a_directory_zh
---

[[ldap-exploring-a-directory_en|VI.G.19 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

动手之前，先向 IT 要齐信息，再用 `ldapsearch` 只读地看一看。本篇给出向 IT 要的清单、探索时的规矩，以及几条命令：读服务器的自我介绍、查一个人和他所在的组、校验密码、在 AD 上做同样的事。最后是 macOS 自带 `ldapsearch` 在 TLS 上的特殊之处。

```mermaid
flowchart LR
  A["§1 向 IT 要齐信息"] --> B["§3 读 RootDSE"]
  B --> C["§4 查一个人<br/>和他所在的组"]
  C --> D["§5 用 ldapwhoami<br/>校验密码"]
```

## 1. 向 IT 要的清单

- [ ] 服务器类型：AD、OpenLDAP、FreeIPA，还是别的
- [ ] 地址和端口，用 LDAPS 还是 StartTLS，以及公司 CA 证书
- [ ] Base DN，以及用户和组分别在哪个子树
- [ ] 给应用的只读服务账号（Bind DN 和密码），它能读哪些属性
- [ ] 用户的 objectClass、登录名属性、永久 ID 属性
- [ ] 组的 objectClass 和成员属性；有没有 `memberOf`；有没有嵌套组
- [ ] 禁用、锁定、过期在目录里怎么表示；密码输错几次会锁定
- [ ] 能否为应用建专属组，比如 `cn=app-myapp-admins`
- [ ] 公司有没有 SSO（OIDC 或 SAML），应用能否直接接 SSO
- [ ] 一个用于测试的普通账号

每一项为什么重要：服务器类型见[[ldap-implementations_zh|VI.G.04 实现与部署形态]]，TLS 见[[ldap-security_zh#4. 传输加密|VI.G.10 安全 §4]]，组和账号状态见[[ldap-users-and-groups_zh|VI.G.16 用户与组]]，SSO 见[[ldap-app-integration_zh#1. 先选接入方式|VI.G.17 接入应用 §1]]。

## 2. 探索时的规矩

- **只读。** 探索阶段只用 Search，不要拿 `ldapmodify`、`ldapadd`、`ldapdelete` 碰公司目录。
- **密码别写在命令行上。** `-w 密码` 会留在 shell 历史里，也能被 `ps` 看到。用 `-W` 交互输入，或者 `-y` 指向一个权限为 600 的文件。
- **小心锁定。** 用服务账号反复试错可能把它锁住，整个应用都会登录失败。
- **想放手练习**增删改、建组、试嵌套，就在本机用 Docker 跑一个 OpenLDAP 或 389 DS，随便折腾。图形界面可以用 Apache Directory Studio 浏览树、看 schema、导出 LDIF。

## 3. 读 RootDSE

RootDSE 是服务器的自我介绍，通常匿名就能读：

```bash
ldapsearch -x -H ldaps://ldap.example.com -b "" -s base "(objectClass=*)" "*" "+"
```

| 输出里的属性 | 告诉你什么 |
|---|---|
| `namingContexts` | 有哪些 Base DN（见[[ldap-distribution-and-replication_zh#1. 命名上下文与后缀\|VI.G.09 分布 §1]]） |
| `supportedControl` | 服务器支持哪些控制（见[[ldap-protocol_zh#4. 控制与扩展操作\|VI.G.06 协议 §4]]） |
| `supportedSASLMechanisms` | 能用哪些 SASL 机制绑定（见[[ldap-security_zh#2. 认证与绑定方式\|VI.G.10 安全 §2]]） |
| `subschemaSubentry` | 到哪里读 schema（见[[ldap-schema-and-oids_zh#3. 服务器在哪里公开 schema\|VI.G.07 Schema §3]]） |
| `defaultNamingContext`、`forestFunctionality`、`dnsHostName` | 出现这些的是 AD |
| `vendorName` | 有这个属性的会直接写着厂商 |

## 4. 查一个人和他所在的组

用服务账号查一个人：

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "ou=People,dc=example,dc=com" -LLL -o ldif-wrap=no \
  "(uid=zhangsan)" cn mail memberOf entryUUID
```

查他直接所在的组：

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "ou=Groups,dc=example,dc=com" -LLL \
  "(member=uid=zhangsan,ou=People,dc=example,dc=com)" cn
```

各个选项的意思：

| 选项 | 含义 |
|---|---|
| `-x` | 用简单绑定，不用 SASL |
| `-H` | 服务器 URL |
| `-D`、`-W` | 绑定 DN，以及交互输入它的密码 |
| `-b`、`-s` | 搜索起点和范围（见[[ldap-operations-and-search_zh#3. 搜索参数\|VI.G.14 操作与搜索 §3]]） |
| `-LLL` | 输出纯 LDIF，不带注释和版本行 |
| `-o ldif-wrap=no` | 不折断长行（见[[ldap-data-model_zh#6. LDIF\|VI.G.13 数据模型 §6]]） |
| 过滤器后面的词 | 要返回的属性 |

## 5. 用 ldapwhoami 校验密码

校验某个账号的密码，相当于应用登录流程的第 ④ 步（见[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI.G.17 接入应用 §2]]）：

```bash
ldapwhoami -x -H ldaps://ldap.example.com -D "uid=zhangsan,ou=People,dc=example,dc=com" -W
```

| 结果 | 输出 |
|---|---|
| OpenLDAP 成功 | `dn:uid=zhangsan,…` |
| AD 成功 | `u:CORP\zhangsan` |
| 失败 | `Invalid credentials (49)` |

## 6. AD 版本

在 AD 上分页查人，带上 AD 特有属性：

```bash
ldapsearch -x -H ldaps://dc01.corp.example.com \
  -D "svc-myapp@corp.example.com" -W \
  -b "DC=corp,DC=example,DC=com" -LLL -E pr=500/noprompt \
  "(&(sAMAccountType=805306368)(sAMAccountName=zhangsan))" \
  cn mail memberOf objectGUID userAccountControl
```

- `-D` 用的是 UPN，AD 接受它作为绑定名（见[[ldap-security_zh#2. 认证与绑定方式|VI.G.10 安全 §2]]）。
- `-E pr=500/noprompt` 表示每页 500 条、页与页之间不暂停（见[[ldap-operations-and-search_zh#4. 返回上限与分页|VI.G.14 操作与搜索 §4]]）。
- `(sAMAccountType=805306368)` 只选人（见[[ldap-search-filters_zh#2. AD 常用写法|VI.G.15 搜索过滤器 §2]]）。
- `objectGUID` 和 `userAccountControl` 的含义见[[ldap-users-and-groups_zh#7. 用户的永久 ID|VI.G.16 用户与组 §7]]和[[ldap-users-and-groups_zh#8. 账号状态|VI.G.16 §8]]。

## 7. macOS 上的 TLS

macOS 自带的 `ldapsearch` 是苹果编译的 OpenLDAP 2.4.28 客户端，它用系统钥匙串判断服务器证书是否可信，不读 `LDAPTLS_CACERT`。

- 公司 CA 已经在钥匙串里的话（统一管理的 Mac 往往如此），`ldaps://` 直接能用。
- 报证书错误时，把公司 CA 导入钥匙串，或者用 Homebrew 装新版客户端，再指定 CA 文件：

```bash
brew install openldap
export PATH="$(brew --prefix openldap)/bin:$PATH"
export LDAPTLS_CACERT=/path/to/ca.pem
```

Linux 上的 `ldapsearch` 直接认 `LDAPTLS_CACERT`。
