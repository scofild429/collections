---
title: "VI-G-16 把应用接入 LDAP"
unlisted: true
permalink: ldap/ldap_app_integration_zh
---

[[ldap-app-integration_en|VI-G-16 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

把一个应用接到公司的 LDAP，归根到底是三步。第一步，用一个属于这个应用的只读账号（**服务账号**，service account），在目录里找到用户的完整名字（他们的 **DN**）。第二步，用这个 DN 和用户输入的密码登录一次（**bind**）；成功了，密码就是对的。最后，查出用户所在的组，把它们变成应用里的角色。应用从不读、也不存用户的密码。这一篇讲怎样选接入方式、完整的登录流程、为什么不该手工拼 DN、怎样把组变成角色、一个账号从创建到停用的整个过程，以及连接设置。能用的代码见[[ldap-code-examples_zh|VI-G-17 代码示例]]，探索公司目录的命令见[[ldap-exploring-a-directory_zh|VI-G-18 动手探索公司目录]]，上线前的检查见[[ldap-go-live-checklist_zh|VI-G-19 上线检查清单]]。

## 1. 先选接入方式

| 方式 | 什么时候合适 | 意味着什么 |
|---|---|---|
| 公司的单点登录：有就用它 | 公司已经有一个集中的登录，比如 Keycloak、Microsoft Entra ID、ADFS、Okta 或 Authentik，背后往往就是这同一个 LDAP 或 AD | 应用用 OIDC 或 SAML，永远看不到密码。单点登录和多因素登录也一并获得；组信息作为令牌里的声明（claims）传过来。动手之前先问 IT。 |
| 先搜索再绑定：直接连接的标准做法 | 内部工具、没有单点登录的地方，或者需要目录属性的应用 | 就是 §2 的流程。GitLab、Jenkins、Grafana 等系统的 LDAP 登录都是这样做的。 |
| 比对密码：别用 | 任何时候都不用 | 用 Compare 操作比对 `userPassword`，或者读出打乱后的密码（哈希）在应用里比较，会绕开密码规则和锁定，还需要读密码的权限。AD 根本不允许。 |

公司把系统接入目录有四种方式（直接 LDAP、集中的登录服务、操作系统和网络），它们的比较和各自的代价见[[ldap-identity-ecosystem_zh#3. 怎样选接入方式|VI-G-21 身份生态 §3]]。集中的登录服务（身份提供方）自己怎样用 LDAP，见[[ldap-identity-providers_zh#1. IdP 怎样使用 LDAP|VI-G-22 身份提供方 §1]]。

## 2. 先搜索再绑定的登录流程

实线箭头是请求，虚线箭头是回复。高亮的第 ④ 步才是真正的密码检查：由 LDAP 服务器来做，应用从不读、不存、也不比对密码。

```mermaid
sequenceDiagram
  participant B as 浏览器
  participant App as 你的应用
  participant L as LDAP 服务器
  B->>App: ① 用户名 + 密码
  App->>L: ② Bind：服务账号
  L-->>App: 成功（0）
  App->>L: ③ Search ou=People，(uid=zhangsan)
  L-->>App: 恰好 1 条：DN、entryUUID
  rect rgb(253, 226, 236)
  App->>L: ④ Bind：用户 DN + 用户的密码
  L-->>App: 0 通过，49 拒绝
  end
  App->>L: ⑤ Search ou=Groups，(member=用户 DN)
  L-->>App: developers、app-admins
  Note over App: ⑥ 组映射成角色<br/>按 entryUUID 更新本地用户
  App-->>B: ⑦ 应用自己的会话
```

| 步骤 | 发生什么 | 更多 |
|---|---|---|
| ① | 先检查输入：用户名不能空、长度要合理，密码不能空，这能挡住未认证绑定。 | [[ldap-security_zh#3. 空密码陷阱\|VI-G-10 安全 §3]] |
| ② | 以服务账号登录。这是专门为应用设的只读账号。它的密码放在密码保险库（secrets manager）或环境变量里，永远不放进代码仓库。 | |
| ③ | 在存放用户的那个分支下搜索。给用户名转义，用 objectClass 缩小过滤器，需要时去掉已停用的账号。结果必须恰好一条：零条表示没有这个用户，不止一条说明哪里设错了；两种都当作登录失败。顺便取回 `entryUUID`、`cn` 和 `mail`。 | [[ldap-search-filters_zh#4. 过滤器注入\|VI-G-14 搜索过滤器 §4]] |
| ④ | 在一个新连接上，用用户的 DN 和用户输入的密码登录。只有结果 0 才算成功。密码由服务器检查，所以公司的密码规则、锁定和过期都自动生效。 | [[ldap-operations-and-search_zh#5. 结果码\|VI-G-13 操作与搜索 §5]] |
| ⑤ | 再以服务账号的身份查组。如果重复用同一个连接，先让它重新以服务账号登录。 | [[ldap-users-and-groups_zh#3. 查一个人在哪些组\|VI-G-15 用户与组 §3]] |
| ⑥ | 把组变成应用角色，并以 `entryUUID` 为键建立或更新本地用户。第一次登录时自动建账号，叫 JIT 预配（just-in-time，即时开通）。 | §4；[[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI-G-15 用户与组 §7]] |
| ⑦ | 开启应用自己的会话或令牌。之后的请求只靠会话，不再访问 LDAP。 | §5 |

## 3. 为什么不直接拼 DN 绑定

直接用 `uid=用户名,ou=People,…` 登录，只有在所有用户都在同一个 OU、而且 RDN 就是登录名时才行。在 AD 里 RDN 是显示名，所以根本没法从登录名拼出 DN（[[ldap-data-model_zh#1. DN 与 RDN|VI-G-12 数据模型 §1]]）。先搜索还能在同一步里缩小搜索范围、去掉已停用的账号、取回属性。

AD 还有一条路：直接用 UPN（`zhangsan@corp.example.com`）登录，成功后再去搜 DN 和组。

## 4. 把组映射成角色

把组到角色的对应表放在设置里，不放在代码里：

```yaml
ldap:
  url: ldaps://ldap.example.com:636
  bind_dn: cn=svc-myapp,ou=Services,dc=example,dc=com
  bind_password: ${LDAP_BIND_PASSWORD}
  user_base: ou=People,dc=example,dc=com
  user_filter: (&(objectClass=inetOrgPerson)(uid={username}))
  group_base: ou=Groups,dc=example,dc=com
  group_filter: (&(objectClass=groupOfNames)(member={user_dn}))

role_mapping:              # LDAP 组 DN → 应用角色
  cn=app-admins,ou=Groups,dc=example,dc=com: admin
  cn=developers,ou=Groups,dc=example,dc=com: editor
default_role: viewer       # 能登录、但不在上述组里的人
```

- 最好请 IT 专门为这个应用建组，比如 `cn=app-myapp-admins`。这样谁有什么权限一目了然，人员加入或离开走公司的审批流程，应用不用改。
- 按组的 DN 匹配，不要只按 `cn`：不同的 OU 里可能有同名的组。
- 只取和应用有关的组。在 AD 里一个人可能在几百个组里，所以用 `group_base` 或名字前缀缩小搜索范围。
- 不在任何列出的组里的人能不能登录，要有意识地决定：给他们一个默认角色，或者拒之门外。

同样这些设置，在 GitLab、Jenkins、Grafana 等产品里叫什么名字，列在[[ldap-software-integration_zh#1. LDAP 设置页的通用配置项|VI-G-25 常见软件 §1]]。

## 5. 账号生命周期

- 每次登录都更新本地用户的名字、邮箱地址和角色。
- 离职或被停用的人不能再登录了，但他们已有的会话仍然有效。给会话设一个合理的有效期，并时常重新检查。再加一个定时同步任务（比如每晚），把目录里已停用或已删除的每个人在应用里也停掉。怎样读账号状态，见[[ldap-users-and-groups_zh#8. 账号状态|VI-G-15 用户与组 §8]]。
- 如果只同步有改动的条目，可以按 `modifyTimestamp>=上次时间` 搜索（AD 里用 `whenChanged` 或 `uSNChanged`）。删除在这种搜索里看不到，所以时不时要按永久 ID 全部对比一次。OpenLDAP 的 syncrepl（RFC 4533）和 AD 的 DirSync 能在改动发生时就同步，但一般的应用用不着（[[ldap-distribution-and-replication_zh#5. 各家怎样实现复制|VI-G-09 分布 §5]]）。

把账号推到其他系统里，而不是让每个系统自己从目录拉，是另一篇的主题：[[ldap-provisioning-and-scim_zh|VI-G-26 预配与同步]]。

## 6. 连接与运维

| 方面 | 怎么做 |
|---|---|
| 加密 | 用 `ldaps://` 或 StartTLS，并检查证书。公司自己的 CA 签发的证书，要把这个 CA 加进应用信任的 CA 名单，而不是关掉检查（[[ldap-security_zh#4. 传输加密\|VI-G-10 安全 §4]]） |
| 时间上限 | 连接的时间上限（大约 5 秒）和每个操作的时间上限（大约 10 秒）都要设。不然 LDAP 一变慢，每次登录都会卡住。 |
| 一台服务器坏了也能接着用 | 设好几个服务器地址。AD 的域控制器可以通过 DNS SRV 记录 `_ldap._tcp.dc._msdcs.域名` 找到。 |
| 连接池 | 服务账号的连接保持打开、反复使用。用户密码在单独的短连接上检查，这样，反复使用的连接就不会停留在普通用户的登录身份上。 |
| 分页和引用（referral） | 全部同步时分页读（[[ldap-operations-and-search_zh#4. 返回上限与分页\|VI-G-13 操作与搜索 §4]]）。从 AD 域的顶端搜索会收到引用；通常关掉自动跟随，或者改用全局编录（[[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录\|VI-G-09 分布 §3]]） |
| 写完马上读 | 把改动，以及必须看到这次改动的读，都发到同一台服务器（[[ldap-distribution-and-replication_zh#6. 复制对应用的影响\|VI-G-09 分布 §6]]） |
| 缓存和尝试次数限制 | 组信息可以缓存几分钟；“密码正确”这个结果永远不要缓存。登录失败会算进员工账号的锁定次数，所以要按 IP 地址和按用户名限制登录尝试，也绝不要让健康检查用错误的密码登录。 |
