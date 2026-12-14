---
title: "VI.G.21 目录的用途与场景"
unlisted: true
permalink: ldap/ldap_use_cases_zh
---

[[ldap-use-cases_en|VI.G.21 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

目录本身不显眼，但公司里“你是谁、你能做什么”的问题，大多最后都落到它身上。本篇先跟着虚构员工张三过一天，看目录被读了多少次；再按用途归类，细看通讯录、网络接入和证书，最后列出不该放进 LDAP 的东西。Linux 账号和 sudo 规则也是一大用途，单独成篇：[[ldap-linux-integration_zh|VI.G.25 Linux 接入 LDAP]]。

## 1. 一个员工的一天

跟着张三过一天（示例），看看每一步背后是谁在查目录、查的是什么。

| 时间 | 事件 | 背后发生了什么 | 协议 | 读到或写入 | 详见 |
|---|---|---|---|---|---|
| 08:50 | 开机，登录 Windows | 电脑用域账号向域控申请 Kerberos 票据；登录后再通过 LDAP 读取他所在的组和组策略 | Kerberos、LDAP | 读到：`sAMAccountName`、`memberOf`、组策略链接 `gPLink` | [[ldap-kerberos_zh#1. 用票据代替密码\|VI.G.24 Kerberos §1]] |
| 08:55 | 连上办公室 Wi-Fi | 无线接入点把 802.1X 认证交给 RADIUS 服务器，RADIUS 再去查 AD，按所在的组把他分进办公网的 VLAN | RADIUS、LDAP | 读到：账号状态、所在组 | §4 |
| 09:05 | 在 Outlook 里查同事李四 | 全局地址列表（GAL）显示李四的部门、电话和直属上级，这些都来自目录 | LDAP | 读到：`displayName`、`mail`、`telephoneNumber`、`department`、`manager` | §3 |
| 09:30 | SSH 登录 Linux 服务器，用 sudo 重启服务 | 服务器上的 SSSD 查到他的 UID、家目录和 SSH 公钥；sudo 规则同样存放在目录里 | SSSD、LDAP | 读到：`uidNumber`、`homeDirectory`、`sshPublicKey`、`sudoRole` | [[ldap-linux-integration_zh\|VI.G.25 Linux 接入 LDAP]] |
| 10:15 | 打开 GitLab 和 Jenkins | 这两个系统直连 LDAP：先搜到他的 DN，再用他输入的密码做 Bind，然后按组授权 | LDAP | 读到：`uid`、`mail`、所在组 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI.G.17 接入应用 §2]] |
| 11:00 | 打开公司订阅的 SaaS | 浏览器跳到公司的统一登录页（Keycloak 或 Entra ID）。身份提供方查目录验证他，再签发 SAML 断言或 OIDC 令牌，组信息随令牌一起带过去 | SAML、OIDC、LDAP | 读到：账号、所在组，转成令牌里的声明 | [[ldap-identity-providers_zh#1. IdP 怎样使用 LDAP\|VI.G.23 身份提供方 §1]] |
| 15:00 | 新同事赵六入职 | 人事系统建档后，身份管理工具在目录里建号、加组；账号同步到云目录，再用 SCIM 推到各个 SaaS | 同步、SCIM | 写入：新条目、组成员关系 | [[ldap-provisioning-and-scim_zh#1. 从人事系统到每个 SaaS\|VI.G.27 预配 §1]] |
| 17:30 | 在家连 VPN 加班 | VPN 网关经 RADIUS 或直接用 LDAP 验证账号，再按组决定他能访问哪些网段 | RADIUS、LDAP | 读到：账号状态、所在组 | §4 |
| 18:00 | 在自助门户修改密码 | 新密码写入目录，所有依赖目录的系统立刻都改用新密码 | LDAP | 写入：`userPassword`，或 AD 的 `unicodePwd` | [[ldap-security_zh#5. 密码存储与密码策略\|VI.G.10 安全 §5]] |
| 离职日 | 管理员禁用账号 | Windows、Wi-Fi、服务器、GitLab、SaaS 的入口同时关闭 | | 写入：AD 的 `userAccountControl`，或 OpenLDAP 的锁定属性 | [[ldap-users-and-groups_zh#8. 账号状态\|VI.G.16 用户与组 §8]] |

最后一行正是集中目录最大的价值：只改一处，就全部生效。

## 2. 按用途归类

目录里存的远不止“人”：

| 用途 | 目录里存什么 | 谁来读 | 协议 |
|---|---|---|---|
| 统一认证 | 账号、密码哈希、账号状态 | 应用、操作系统、网络设备 | LDAP Bind、Kerberos、RADIUS |
| 授权 | 组和成员关系 | 应用、sudo、VPN、文件共享 | LDAP |
| 通讯录与组织架构 | 姓名、邮箱、电话、部门、直属上级 | 邮件客户端、内网门户、人事系统 | LDAP、Exchange 地址簿 |
| Linux 账号与配置 | UID 和 GID、家目录、sudo 规则、自动挂载表、SSH 公钥 | SSSD、sudo、autofs、sshd | LDAP |
| Windows 域 | 计算机账号、组策略、服务主体名称（SPN） | Windows 客户端和服务器 | LDAP、Kerberos |
| 邮件系统 | 邮箱地址、别名、投递目标 | Postfix、Dovecot、Exchange | LDAP |
| 网络接入 | 账号和组，对应 VLAN 与访问策略 | RADIUS 服务器 | RADIUS 加 LDAP |
| 证书 | 用户证书、CA 证书、证书吊销列表（CRL） | 邮件加密、PKI 客户端 | LDAP |
| 基础设施配置 | AD 集成的 DNS 区域、打印机、Samba 共享 | DNS、打印、Samba | LDAP |
| 身份平台的后端 | 全部用户和组 | Keycloak、Entra Connect、Okta 代理 | LDAP |

## 3. 通讯录与组织架构

Outlook 的全局地址列表来自 AD；Thunderbird、macOS 通讯录等客户端可以直接配置 LDAP 地址簿。每个人条目上的 `manager` 属性指向上级的 DN，AD 还会自动维护反向的 `directReports`，一棵组织架构树可以直接从目录画出来。

```mermaid
flowchart LR
  E1["员工条目<br/>manager：上级的 DN"] -- manager --> M["上级条目"]
  E2["另一个员工条目"] -- manager --> M
  M -. "directReports，AD 自动维护" .-> E1
  M -. "directReports" .-> E2
```

## 4. 经 RADIUS 的网络接入

交换机、无线控制器、VPN 网关只会说 RADIUS，由 RADIUS 服务器（FreeRADIUS、微软 NPS）在中间去查目录。

```mermaid
sequenceDiagram
  participant U as 笔记本
  participant D as 无线接入点或 VPN 网关
  participant R as RADIUS 服务器
  participant L as 目录
  U->>D: ① 用用户名和密码接入
  D->>R: ② RADIUS 请求
  R->>L: ③ 校验账号，读取所在组
  L-->>R: 账号状态和所在组
  R-->>D: ④ 允许接入，并给出这些组对应的 VLAN
```

要注意认证方式和密码存储的搭配：

| 认证方式 | 需要什么 | 最适合 |
|---|---|---|
| PEAP-MSCHAPv2，Windows 客户端常用 | 密码的 NT 哈希 | AD，用 NPS 或 Samba 的 `ntlm_auth` |
| EAP-TTLS 加 PAP | TLS 隧道里的明文密码，由 RADIUS 拿着它去做 LDAP Bind | 纯 OpenLDAP 环境 |

## 5. 证书

目录也是发布证书的地方：

| 属性 | 存什么 |
|---|---|
| `userCertificate` | 用户证书 |
| `cACertificate` | CA 证书 |
| `certificateRevocationList` | 吊销列表 |

AD 证书服务会把 CA 证书和吊销列表发布到 AD，证书里的吊销列表地址常常就是 `ldap:///CN=…` 形式的 LDAP URL。

## 6. 哪些东西不该放进 LDAP

| 数据 | 为什么不放 | 该放哪里 |
|---|---|---|
| 频繁变化的数据：会话、在线状态、计数器、最后访问时间 | 每次写入都要复制到所有副本，代价很高（见[[ldap-distribution-and-replication_zh#4. 单主复制与多主复制\|VI.G.09 分布 §4]]） | |
| 业务数据和大文件：订单、工单、文档、原尺寸照片 | | 数据库和对象存储 |
| 需要事务和复杂查询的数据：报表、统计、多表关联 | LDAP 都做不了（见[[ldap-design-principles_zh#2. 目录不是数据库\|VI.G.05 设计 §2]]） | 数据库 |
| 应用内部的细粒度权限 | 目录里放粗粒度的组，比如“谁是管理员”；具体到某个项目、某条记录的权限，留在应用里 | 应用 |
| 面向互联网用户的大规模注册登录 | LDAP 不该直接暴露在公网 | 专门的客户身份平台 |
| 秘密：API 密钥、证书私钥 | | 密钥管理系统 |
