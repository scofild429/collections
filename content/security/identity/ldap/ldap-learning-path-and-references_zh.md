---
title: "VI.G.28 LDAP 学习路线与参考资料"
unlisted: true
permalink: ldap/ldap_learning_path_and_references_zh
---

[[ldap-learning-path-and-references_en|VI.G.28 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

从概念到上线的分阶段学习路线，每一站都有可检验的结果；后面是值得收藏的原始资料。

## 1. 学习路线

```mermaid
flowchart LR
  S1["1 概念"] --> S2["2 只读探索"] --> S3["3 本地实验"] --> S4["4 应用集成"] --> S5["5 进阶"]
```

| 阶段 | 做什么 | 检验 | 对应笔记 |
|---|---|---|---|
| 1. 概念 | 读完这组笔记：来历、设计、用途，以及 DN、objectClass、Bind 和 Search 的 base、scope、filter | 能看懂任意一段 LDIF，能手写过滤器 | [[ldap-directory-concepts_zh\|VI.G.02 LDAP 与目录]]、[[ldap-data-model_zh\|VI.G.13 数据模型]]、[[ldap-operations-and-search_zh\|VI.G.14 操作与搜索]]、[[ldap-search-filters_zh\|VI.G.15 搜索过滤器]] |
| 2. 只读探索 | 用 `ldapsearch` 或 Apache Directory Studio 连上公司目录，找到自己的条目和所在的组 | 能说清公司的用户和组模型 | [[ldap-exploring-a-directory_zh\|VI.G.19 动手探索公司目录]]、[[ldap-users-and-groups_zh\|VI.G.16 用户与组]] |
| 3. 本地实验 | 用 Docker 跑一个 OpenLDAP，导入 LDIF，练增删改、建组、嵌套、ACL 和密码策略 | 能独立写 LDIF 改数据 | [[ldap-data-model_zh#6. LDIF\|VI.G.13 数据模型 §6]]、[[ldap-security_zh\|VI.G.10 LDAP 安全]] |
| 4. 应用集成 | 实现先搜索再绑定、组到角色映射、定时同步，并对着本地目录写自动化测试 | 上线检查清单全部核对通过 | [[ldap-app-integration_zh\|VI.G.17 接入应用]]、[[ldap-code-examples_zh\|VI.G.18 代码示例]]、[[ldap-go-live-checklist_zh\|VI.G.20 上线检查清单]] |
| 5. 进阶 | 复制（syncrepl、AD 多主复制）、ACL 设计、SASL 和 Kerberos、密码策略，以及 OIDC、SAML 和 LDAP 的分工 | 能评审别人的 LDAP 集成方案 | [[ldap-distribution-and-replication_zh\|VI.G.09 分布与复制]]、[[ldap-kerberos_zh\|VI.G.24 Kerberos]]、[[ldap-identity-ecosystem_zh\|VI.G.22 身份生态]] |

## 2. 参考资料

| 资料 | 用途 |
|---|---|
| [RFC 4510](https://www.rfc-editor.org/rfc/rfc4510) | LDAPv3 规范的路线图，从这里进入 4511（协议）、4512（信息模型）、4513（认证与安全）、4514（DN）、4515（过滤器）、4519（常用 schema） |
| [RFC 2849](https://www.rfc-editor.org/rfc/rfc2849) | LDIF 格式 |
| [ldap.com 的基础概念系列](https://ldap.com/basic-ldap-concepts/) | 英文，讲得清楚，适合配合这组笔记阅读 |
| [OpenLDAP 管理员指南](https://www.openldap.org/doc/admin26/) | 本地实验和理解 ACL、叠加层时用 |
| [Microsoft：Search Filter Syntax](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax) | AD 过滤器和匹配规则 OID |
| [Apache Directory Studio](https://directory.apache.org/studio/) | 跨平台的 LDAP 图形客户端 |
| [RFC 1487](https://www.rfc-editor.org/rfc/rfc1487) 和 [RFC 1777](https://www.rfc-editor.org/rfc/rfc1777) | 1993 年的第一份 LDAP 规范和 1995 年的 LDAPv2，读来能看出它和 X.500 的渊源 |
| [389 Directory Server 的历史](https://www.port389.org/docs/389ds/FAQ/history.html) | 从密歇根大学到 Netscape、再到 Red Hat 的来龙去脉 |
| [Howard Chu 讲 OpenLDAP 的历史](https://mail.openldap.org/conf/odd-tuebingen-2018/HowardHist.pdf) | PDF，英文：OpenLDAP 首席架构师的回顾 |
| [SSSD 文档](https://sssd.io/)、[Keycloak 管理指南](https://www.keycloak.org/docs/latest/server_admin/index.html) | Linux 接入和 IdP 用户联合的一手资料 |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) 和 [RFC 7644（SCIM 协议）](https://www.rfc-editor.org/rfc/rfc7644) | 理解 LDAP 之外的联合登录和账号预配 |
