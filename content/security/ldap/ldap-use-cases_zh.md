---
title: "VI-G-20 目录的用途与场景"
unlisted: true
permalink: ldap/ldap_use_cases_zh
---

[[ldap-use-cases_en|VI-G-20 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

目录很容易被人忽视，可公司里大多数“你是谁、你可以做什么”的问题，最后都要由它来回答。这一篇跟随一位虚构的员工度过一个工作日，看目录被读了多少次；然后把它的用途分组，细看通讯录、网络接入和证书，并列出不该放进 LDAP 的东西。Linux 账号和 sudo 规则是另一大用途，有单独的一篇：[[ldap-linux-integration_zh|VI-G-24 Linux 接入 LDAP]]。

## 1. 一个员工的一天

跟随张三度过一个示例工作日，看看每一步是谁在向目录查询什么、为了什么。

| 时间 | 事件 | 背后发生了什么 | 协议 | 读到或写入 | 更多 |
|---|---|---|---|---|---|
| 08:50 | 开机，登录 Windows | 电脑用他的公司（域）账号向域控制器拿一张 Kerberos 票据；登录后再通过 LDAP 读他所在的组和组策略 | Kerberos、LDAP | 读：`sAMAccountName`、`memberOf` 和组策略链接 `gPLink` | [[ldap-kerberos_zh#1. 用票据代替密码\|VI-G-23 Kerberos §1]] |
| 08:55 | 连上办公室 Wi-Fi | 无线接入点把 802.1X 登录检查交给 RADIUS 服务器，RADIUS 去查 AD，再按他所在的组把他放进办公网段（VLAN） | RADIUS、LDAP | 读：账号状态和所在组 | §4 |
| 09:05 | 在 Outlook 里查同事李四 | 全局地址列表（GAL）显示李四的部门、电话和直属上级，这些全都来自目录 | LDAP | 读：`displayName`、`mail`、`telephoneNumber`、`department`、`manager` | §3 |
| 09:30 | 用 SSH 登录一台 Linux 服务器，用 sudo 重启一个服务 | 服务器上的 SSSD 查到他的用户 ID、家目录和 SSH 公钥；sudo 规则也存在目录里 | SSSD、LDAP | 读：`uidNumber`、`homeDirectory`、`sshPublicKey`、`sudoRole` | [[ldap-linux-integration_zh\|VI-G-24 Linux 接入 LDAP]] |
| 10:15 | 打开 GitLab 和 Jenkins | 两个都直接连 LDAP：先搜到他的 DN，用他输入的密码登录（bind），再按组给权限 | LDAP | 读：`uid`、`mail` 和所在组 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI-G-16 接入应用 §2]] |
| 11:00 | 打开公司付费订的一个在线服务（SaaS） | 浏览器跳到公司的集中登录页（Keycloak 或 Entra ID）。这个登录服务（身份提供方）拿目录核对他，然后发一份签了名、带着他所在组的凭证（SAML 断言或 OIDC 令牌） | SAML、OIDC、LDAP | 读：账号和所在组，变成令牌里的声明（claims） | [[ldap-identity-providers_zh#1. IdP 怎样使用 LDAP\|VI-G-22 身份提供方 §1]] |
| 15:00 | 新同事赵六入职 | 人事建好档案后，身份管理工具在目录里建账号、加组；账号被复制到云目录，再用 SCIM 推到每个在线服务 | 同步、SCIM | 写：一个新条目和组成员关系 | [[ldap-provisioning-and-scim_zh#1. 从人事系统到每个 SaaS\|VI-G-26 预配 §1]] |
| 17:30 | 在家用 VPN 加班 | VPN 网关通过 RADIUS 或直接用 LDAP 检查账号，再按组决定他能去网络的哪些部分 | RADIUS、LDAP | 读：账号状态和所在组 | §4 |
| 18:00 | 在自助页面改密码 | 新密码写进目录，每个依赖目录的系统马上就用上它 | LDAP | 写：`userPassword`，或 AD 里的 `unicodePwd` | [[ldap-security_zh#5. 密码存储与密码策略\|VI-G-10 安全 §5]] |
| 最后一天 | 管理员停用账号 | Windows、Wi-Fi、服务器、GitLab 和在线服务的访问一下子全部关闭 | | 写：AD 里的 `userAccountControl`，或 OpenLDAP 里的锁定属性 | [[ldap-users-and-groups_zh#8. 账号状态\|VI-G-15 用户与组 §8]] |

最后一行就是集中目录最大的好处：在一个地方改，处处都生效。

## 2. 按用途归类

目录里存的远不止人：

| 用途 | 目录存什么 | 谁来读 | 协议 |
|---|---|---|---|
| 在一个地方检查你是谁 | 账号、打乱后的密码（哈希）、账号状态 | 应用、操作系统、网络设备 | LDAP Bind、Kerberos、RADIUS |
| 决定你能做什么 | 组，以及谁在组里 | 应用、sudo、VPN、文件共享 | LDAP |
| 通讯录和组织架构 | 名字、邮箱、电话、部门、直属上级 | 邮件程序、公司内网页面、人事系统 | LDAP、Exchange 地址簿 |
| Linux 账号和设置 | 用户和组的 ID 号、家目录、sudo 规则、自动挂载表、SSH 公钥 | SSSD、sudo、autofs、sshd | LDAP |
| Windows 域 | 计算机账号、组策略、服务名（SPN） | Windows 电脑和服务器 | LDAP、Kerberos |
| 邮件系统 | 邮箱地址、别名、投递位置 | Postfix、Dovecot、Exchange | LDAP |
| 网络接入 | 账号和组，与网段（VLAN）和访问规则关联 | RADIUS 服务器 | RADIUS 加 LDAP |
| 证书 | 用户证书、CA 证书、已吊销证书的列表（CRL） | 邮件加密、证书（PKI）工具 | LDAP |
| 基础设施设置 | 存在 AD 里的 DNS 区域、打印机、Samba 共享 | DNS、打印、Samba | LDAP |
| 在登录平台背后 | 所有用户和组 | Keycloak、Entra Connect、Okta 代理 | LDAP |

## 3. 通讯录与组织架构

Outlook 的全局地址列表来自 AD，Thunderbird 和 macOS 通讯录这类程序可以直接用 LDAP 地址簿。每个人的 `manager` 属性存着上级的 DN，AD 还会自己填上反方向的属性 `directReports`，所以你可以直接从目录画出组织架构图。

```mermaid
flowchart LR
  E1["员工条目<br/>manager：上级的 DN"] -- manager --> M["上级条目"]
  E2["另一个员工条目"] -- manager --> M
  M -. "directReports，AD 自动维护" .-> E1
  M -. "directReports" .-> E2
```

## 4. 经 RADIUS 的网络接入

交换机、Wi-Fi 控制器和 VPN 网关只支持 RADIUS。一台 RADIUS 服务器（比如 FreeRADIUS 或微软 NPS）位于中间，替它们查询目录。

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

登录方式必须和密码的存储方式匹配：

| 方式 | 需要什么 | 最适合 |
|---|---|---|
| PEAP-MSCHAPv2，Windows 电脑上常见 | 密码的 NT 哈希 | AD，经过 NPS 或 Samba 的 `ntlm_auth` |
| EAP-TTLS 加 PAP | 加密（TLS）隧道里的原始密码；RADIUS 服务器用它去登录 LDAP | 纯 OpenLDAP 环境 |

## 5. 证书

目录也是发布证书的地方：

| 属性 | 存放什么 |
|---|---|
| `userCertificate` | 用户证书 |
| `cACertificate` | CA 证书 |
| `certificateRevocationList` | 已吊销证书的列表 |

AD 证书服务把它的 CA 证书和吊销列表发布到 AD 里，而证书里写的那个列表地址，常常是 `ldap:///CN=…` 这种形式的 LDAP URL。

## 6. 哪些东西不该放进 LDAP

| 数据 | 为什么不放 | 该放哪里 |
|---|---|---|
| 一直在变的数据：会话、在线状态、计数器、最后访问时间 | 每次改动都要复制到每台服务器，代价很高（[[ldap-distribution-and-replication_zh#4. 单主复制与多主复制\|VI-G-09 分布 §4]]） | |
| 业务数据和大文件：订单、工单、文档、原尺寸照片 | | 数据库和对象存储 |
| 需要“要么全做、要么全不做”的改动和复杂查询的数据：报表、统计、把表合起来查 | LDAP 这些都做不了（[[ldap-design-principles_zh#2. 目录不是数据库\|VI-G-05 设计 §2]]） | 数据库 |
| 应用内部的细粒度权限 | 目录应该放“谁是管理员”这种粗粒度的组；某个项目或某条记录上的权限留在应用里 | 应用 |
| 海量互联网用户的注册和登录 | LDAP 不该直接面对互联网 | 专门的客户登录平台 |
| 秘密：API 密钥、证书的私钥 | | 密码保险库（密钥管理系统） |
