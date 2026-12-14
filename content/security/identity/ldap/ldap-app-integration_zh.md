---
title: "VI.G.17 把应用接入 LDAP"
unlisted: true
permalink: ldap/ldap_app_integration_zh
---

[[ldap-app-integration_en|VI.G.17 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

把公司 LDAP 接进你的应用，核心只有三步：先用只读服务账号搜到用户的 DN；再用这个 DN 和用户输入的密码做一次 Bind，成功就算认证通过；最后查出他属于哪些组，映射成应用里的角色。应用不读、也不存用户密码。本篇讲接入方式的选择、完整的登录流程、为什么不直接拼 DN、组到角色的映射、账号生命周期和连接设置。三种语言的代码见[[ldap-code-examples_zh|VI.G.18 代码示例]]，探索公司目录的命令见[[ldap-exploring-a-directory_zh|VI.G.19 动手探索公司目录]]，上线前的检查见[[ldap-go-live-checklist_zh|VI.G.20 上线检查清单]]。

## 1. 先选接入方式

| 方式 | 适合 | 意味着什么 |
|---|---|---|
| 接公司 SSO：有就优先 | 公司已有统一登录（Keycloak、Microsoft Entra ID、ADFS、Okta、Authentik 等，它们背后连的往往就是这套 LDAP 或 AD） | 让应用走 OIDC 或 SAML：应用碰不到密码，自带单点登录和多因素认证，组通过 Token 里的 claims 传过来。动手之前先问 IT |
| 先搜索、再绑定：直连的标准做法 | 内部工具、没有 SSO 的环境，或者需要读取目录属性的场景 | 就是 §2 的流程。GitLab、Jenkins、Grafana 等系统的 LDAP 登录也都是这样实现的 |
| 比对密码：不要用 | 任何时候都不用 | 用 Compare 操作比对 `userPassword`，或者读出哈希在应用里比较。这样绕过了密码策略和锁定，还需要读密码的权限；AD 根本不允许 |

公司把各类系统接到目录的四条路径（应用直连、身份提供方、操作系统层、网络层）及其代价，见[[ldap-identity-ecosystem_zh#3. 怎样选接入方式|VI.G.22 身份生态 §3]]；身份提供方自己怎样使用 LDAP，见[[ldap-identity-providers_zh#1. IdP 怎样使用 LDAP|VI.G.23 身份提供方 §1]]。

## 2. 先搜索再绑定的登录流程

实线是请求，虚线是返回。高亮的第 ④ 步是真正的密码校验：由 LDAP 服务器完成，应用从头到尾不读、不存、不比对密码。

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

| 步骤 | 做什么 | 细节 |
|---|---|---|
| ① | 收到用户名和密码后先检查：用户名非空、长度合理；密码非空，防止未认证绑定 | [[ldap-security_zh#3. 空密码陷阱\|VI.G.10 安全 §3]] |
| ② | 用服务账号 Bind。这是专门给应用申请的只读账号，密码放在密钥管理系统或环境变量里，不进代码仓库 | |
| ③ | 在用户子树里搜索。用户名要转义，过滤器里限定 objectClass，需要时排除禁用账号。结果必须恰好 1 条：0 条是查无此人，多条说明配置有问题，都按登录失败处理。顺便取回 `entryUUID`、`cn`、`mail` | [[ldap-search-filters_zh#4. 过滤器注入\|VI.G.15 搜索过滤器 §4]] |
| ④ | 用一条新连接，以“用户 DN + 用户输入的密码”Bind，返回 0 才算通过。密码由服务器校验，公司的密码策略、锁定和过期规则自动生效 | [[ldap-operations-and-search_zh#5. 结果码\|VI.G.14 操作与搜索 §5]] |
| ⑤ | 回到服务账号的身份查组。复用同一条连接时，要重新 Bind 成服务账号 | [[ldap-users-and-groups_zh#3. 查一个人在哪些组\|VI.G.16 用户与组 §3]] |
| ⑥ | 把组映射成应用角色，按 `entryUUID` 创建或更新本地用户。首次登录时自动建号，这叫 JIT 预配 | §4；[[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI.G.16 用户与组 §7]] |
| ⑦ | 签发应用自己的会话或 Token。之后的请求只认会话，不再访问 LDAP | §5 |

## 3. 为什么不直接拼 DN 绑定

直接用 `uid=用户名,ou=People,…` 绑定，只在所有用户都在同一个 OU、而且 RDN 就是登录名时可行；AD 的 RDN 是显示名，根本拼不出来（见[[ldap-data-model_zh#1. DN 与 RDN|VI.G.13 数据模型 §1]]）。先搜索还能顺便限定范围、排除禁用账号、拿到属性。

AD 另有一条路：直接用 UPN（`zhangsan@corp.example.com`）绑定，成功后再搜索取 DN 和组。

## 4. 把组映射成角色

组到角色的映射写进配置：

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

- 最好请 IT 为应用建专属组，比如 `cn=app-myapp-admins`。权限边界清楚，人员进出走公司的审批流程，应用不用改。
- 用组的 DN 做映射，不要只用 `cn`：不同 OU 下可能有同名组。
- 只拉和应用有关的组。AD 里一个人可能在几百个组里，用 `group_base` 或名字前缀缩小范围。
- 不在任何映射组里的人能不能登录，要明确决定：给默认角色，或者直接拒绝。

GitLab、Jenkins、Grafana 等系统的 LDAP 设置页里，这些配置项分别叫什么，见[[ldap-software-integration_zh#1. LDAP 设置页的通用配置项|VI.G.26 常见软件 §1]]。

## 5. 账号生命周期

- 每次登录时，更新本地用户的姓名、邮箱和角色。
- 离职或被禁用的人无法再登录，但手里已有的会话仍然有效。会话要设合理的有效期并定期重新校验，再加一个定时同步任务（比如每晚），把目录里已禁用或已删除的人在应用里停用。怎样判断账号状态见[[ldap-users-and-groups_zh#8. 账号状态|VI.G.16 用户与组 §8]]。
- 增量同步可以按 `modifyTimestamp>=上次时间` 搜索（AD 用 `whenChanged` 或 `uSNChanged`）。删除在增量搜索里看不到，要定期按永久 ID 做一次全量对比。OpenLDAP 的 syncrepl（RFC 4533）和 AD 的 DirSync 能做实时同步，一般应用用不着（见[[ldap-distribution-and-replication_zh#5. 各家怎样实现复制|VI.G.09 分布 §5]]）。

不是让各系统从目录拉取，而是把账号推送到其他系统，见[[ldap-provisioning-and-scim_zh|VI.G.27 预配与同步]]。

## 6. 连接与运维

| 方面 | 怎么做 |
|---|---|
| 加密 | 用 `ldaps://` 或 StartTLS，并校验证书。公司内部 CA 签发的证书，要把 CA 加进应用的信任库，不要关掉校验（见[[ldap-security_zh#4. 传输加密\|VI.G.10 安全 §4]]） |
| 超时 | 连接超时（约 5 秒）和操作超时（约 10 秒）都要设，否则 LDAP 一慢，登录接口全部卡住 |
| 高可用 | 配置多个服务器地址。AD 的域控可以从 DNS SRV 记录 `_ldap._tcp.dc._msdcs.域名` 查到 |
| 连接池 | 服务账号的连接可以池化复用；校验用户密码用单独的短连接，免得池里的连接身份被换成普通用户 |
| 分页和 referral | 全量同步用分页（见[[ldap-operations-and-search_zh#4. 返回上限与分页\|VI.G.14 操作与搜索 §4]]）；在 AD 域根搜索会收到 referral，一般关闭自动追踪，或者改用全局编录（见[[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录\|VI.G.09 分布 §3]]） |
| 写后即读 | 写入以及必须读到这次写入的查询，都发到同一台服务器（见[[ldap-distribution-and-replication_zh#6. 复制对应用的影响\|VI.G.09 分布 §6]]） |
| 缓存与限流 | 组信息可以缓存几分钟，“密码正确”的结果不要缓存。登录失败会计入员工账号的锁定次数，登录接口要按 IP 和用户名限流；健康检查不要用错误密码去 Bind |
