---
title: "VI-G-27 LDAP 学习路线与参考资料"
unlisted: true
permalink: ldap/ldap_learning_path_and_references_zh
---

[[ldap-learning-path-and-references_en|VI-G-27 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

这是一条循序渐进的学习路线：从第一次接触 LDAP，到把一个真实的应用接上它。每个阶段都以一项检验结尾，让你确认自己是否掌握。后面是一份值得收藏的原始资料清单。

## 1. 学习路线

```mermaid
flowchart LR
  S1["1 概念"] --> S2["2 只读探索"] --> S3["3 本地实验"] --> S4["4 应用集成"] --> S5["5 进阶"]
```

| 阶段 | 做什么 | 检验你能否做到 | 要用的笔记 |
|---|---|---|---|
| 1. 基础 | 读这些笔记：历史、设计和用途，再加上 DN、objectClass、Bind，以及 Search 的起点、深度和过滤器 | 读懂任意一段 LDIF，手写过滤器 | [[ldap-directory-concepts_zh\|VI-G-02 LDAP 与目录]]、[[ldap-data-model_zh\|VI-G-12 数据模型]]、[[ldap-operations-and-search_zh\|VI-G-13 操作与搜索]]、[[ldap-search-filters_zh\|VI-G-14 搜索过滤器]] |
| 2. 只看不改 | 用 `ldapsearch` 或 Apache Directory Studio 连上公司目录，找到你自己的条目和你所在的组 | 讲清公司怎样组织用户和组 | [[ldap-exploring-a-directory_zh\|VI-G-18 动手探索公司目录]]、[[ldap-users-and-groups_zh\|VI-G-15 用户与组]] |
| 3. 在自己电脑上练 | 用 Docker 运行一个 OpenLDAP，导入 LDIF，练习增加、修改和删除条目，建组和嵌套组，设置访问规则（ACL）和密码策略 | 自己写 LDIF 改数据 | [[ldap-data-model_zh#6. LDIF\|VI-G-12 数据模型 §6]]、[[ldap-security_zh\|VI-G-10 LDAP 安全]] |
| 4. 接上一个应用 | 做出先搜索再绑定的登录、把组变成角色、定时同步，并对着本地目录写自动化测试 | 通过上线检查清单的每一项 | [[ldap-app-integration_zh\|VI-G-16 接入应用]]、[[ldap-code-examples_zh\|VI-G-17 代码示例]]、[[ldap-go-live-checklist_zh\|VI-G-19 上线检查清单]] |
| 5. 更多主题 | 在服务器之间复制数据（syncrepl、AD 多主复制）、设计访问规则、SASL 和 Kerberos、密码策略，以及 OIDC、SAML 和 LDAP 怎样分工 | 评审别人接 LDAP 的方案 | [[ldap-distribution-and-replication_zh\|VI-G-09 分布与复制]]、[[ldap-kerberos_zh\|VI-G-23 Kerberos]]、[[ldap-identity-ecosystem_zh\|VI-G-21 身份生态]] |

## 2. 参考资料

| 资料 | 好在哪里 |
|---|---|
| [RFC 4510](https://www.rfc-editor.org/rfc/rfc4510) | LDAPv3 标准的地图。从这里再去看 4511（协议）、4512（数据怎样建模）、4513（登录和安全）、4514（DN）、4515（过滤器）和 4519（常用 schema） |
| [RFC 2849](https://www.rfc-editor.org/rfc/rfc2849) | LDIF 格式 |
| [ldap.com 的基础概念系列](https://ldap.com/basic-ldap-concepts/) | 英文，讲得清楚，适合和这些笔记一起读 |
| [OpenLDAP 管理员指南](https://www.openldap.org/doc/admin26/) | 在自己电脑上练习，以及弄懂 ACL 和叠加层（overlay，附加功能）时用 |
| [Microsoft：Search Filter Syntax](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax) | AD 的过滤器，以及它的匹配规则的 ID 号（OID） |
| [Apache Directory Studio](https://directory.apache.org/studio/) | 跨平台的 LDAP 图形客户端 |
| [RFC 1487](https://www.rfc-editor.org/rfc/rfc1487) 和 [RFC 1777](https://www.rfc-editor.org/rfc/rfc1777) | 第一份 LDAP 标准（1993 年）和 LDAPv2（1995 年）；能看出 LDAP 和它的前身 X.500 关系有多近 |
| [389 Directory Server 的历史](https://www.port389.org/docs/389ds/FAQ/history.html) | 从密歇根大学到 Netscape、再到 Red Hat 的经过 |
| [Howard Chu 讲 OpenLDAP 的历史](https://mail.openldap.org/conf/odd-tuebingen-2018/HowardHist.pdf) | PDF，英文：OpenLDAP 首席架构师的回顾 |
| [SSSD 文档](https://sssd.io/)、[Keycloak 管理指南](https://www.keycloak.org/docs/latest/server_admin/index.html) | 关于接入 Linux，以及登录服务（IdP）怎样从 LDAP 读取用户的一手资料 |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) 和 [RFC 7644（SCIM 协议）](https://www.rfc-editor.org/rfc/rfc7644) | 理解 LDAP 之外跨组织的共享登录，以及自动建账号 |
