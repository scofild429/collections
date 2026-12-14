---
title: "LDAP Overview"
permalink: ldap/ldap_overview_en
---

[[ldap-overview_zh|中文版]] · [[security/identity/ldap/index|LDAP]]

LDAP is the standard protocol for reaching a *directory service*. The directory holds the company's people, groups, computers and service accounts, and almost every system that has to answer "who are you, and which groups are you in?" ends up reading it. These notes cover where LDAP came from and how it is designed, what it is used for and how to work with it day to day, how to connect your own application, and how LDAP shares the work with Kerberos, RADIUS, SAML, OIDC and SCIM. This overview gives the big picture, five ideas to keep in mind, and a reading order.

## 1. Where LDAP sits in company IT

A few sources write to the directory. Many more systems read from it, each through its own protocol.

```mermaid
flowchart LR
  subgraph W["Who writes"]
    HR["HR system<br/>joiners, movers and leavers<br/>trigger account creation and disabling"]
    ADM["IT administrators<br/>groups, permissions, password resets"]
    SELF["Employee self-service<br/>password and contact details"]
  end
  subgraph D["Directory service: AD, OpenLDAP, FreeIPA"]
    ROOT["dc=example"] --> PEOPLE["ou=People"]
    ROOT --> GROUPS["ou=Groups"]
    ROOT --> HOSTS["ou=Hosts"]
  end
  subgraph R["Who reads"]
    APPS["Applications, directly<br/>GitLab, Jenkins, Grafana, databases, your app"]
    IDP["Through an identity provider<br/>Keycloak, Entra ID, Okta, then SaaS and cloud"]
    OS["Operating systems<br/>Windows domain logon, Linux SSH and sudo"]
    NET["Network access<br/>VPN, Wi-Fi, switches, firewalls"]
    CLOUD["Cloud directory and SaaS accounts<br/>synced to Entra ID, provisioned to each SaaS"]
  end
  W -->|"write"| D
  D -->|"LDAP"| APPS
  D -->|"OIDC, SAML"| IDP
  D -->|"Kerberos, SSSD"| OS
  D -->|"RADIUS"| NET
  D -->|"sync, SCIM"| CLOUD
```

The directory (Active Directory, OpenLDAP or FreeIPA) stores people, groups, computers, service accounts and certificates in one tree. The readers on the right reach it in five ways:

| Reader | Protocol | Details |
|---|---|---|
| Applications that connect directly: GitLab, Jenkins, Grafana, databases, your app | LDAP | [[ldap-app-integration_en\|Integrating an Application]] |
| Identity providers (Keycloak, Entra ID, Okta), and behind them SaaS and cloud platforms | OIDC, SAML | [[ldap-identity-providers_en\|Identity Providers]] |
| Operating systems: Windows domain logon, Linux SSH and sudo | Kerberos, SSSD | [[ldap-kerberos_en\|Kerberos and LDAP]], [[ldap-linux-integration_en\|Linux and LDAP]] |
| Network access: VPN, Wi-Fi, switches and firewalls | RADIUS | [[ldap-use-cases_en#4. Network access through RADIUS\|Use Cases §4]] |
| Cloud directory and SaaS accounts | sync, SCIM | [[ldap-provisioning-and-scim_en\|Provisioning and SCIM]] |

Which protocol solves which problem is compared in [[ldap-identity-ecosystem_en|LDAP in the Identity Ecosystem]].

## 2. Five ideas to remember

1. **LDAP is a protocol; the directory is the data.** Directory servers (AD, OpenLDAP and others) store the data; LDAP defines how clients connect, authenticate, query and modify it. See [[ldap-directory-concepts_en#2. LDAP is a protocol, not a product|Directory Concepts §2]].
2. **The data is a tree.** Every entry has a globally unique DN and a set of attributes, and its objectClass decides which attributes it may have. See [[ldap-data-model_en|Data Model]].
3. **Two operations matter most.** Bind checks an identity and Search reads data. The standard way for an application to log users in is "search, then bind". See [[ldap-operations-and-search_en|Operations and Search]] and [[ldap-app-integration_en#2. The search-then-bind login flow|App Integration §2]].
4. **Groups are references, not hierarchy.** A group's `member` attribute points to the members' DNs. Grant access by group, not by the OU a person's entry sits in. See [[ldap-users-and-groups_en|Users and Groups]].
5. **Today it often works behind the scenes.** Identity providers (IdPs) use LDAP as their data source and speak SAML and OIDC to applications; accounts are then pushed to each SaaS with SCIM. See [[ldap-identity-providers_en|Identity Providers]] and [[ldap-provisioning-and-scim_en|Provisioning and SCIM]].

## 3. How the notes fit together

```mermaid
flowchart TD
  F["Foundations<br/>concepts, history, implementations"] --> DS["Design and internals<br/>models, protocol, schema, storage, replication, security"]
  F --> DATA["Working with directory data<br/>example directory, data model, operations, filters, users and groups"]
  DS --> DATA
  DATA --> APP["Integrating an application<br/>login flow, code, exploration, go-live checklist"]
  DATA --> ECO["Uses and the identity ecosystem<br/>use cases, IdP, Kerberos, Linux, software, SCIM"]
  APP --> ECO
  REF["Reference<br/>learning path, glossary"] -.-> F
```

Each topic is explained in exactly one note. Other notes give at most a one-line summary and link to the section that holds the detail. All examples use the same [[ldap-sample-directory_en|example directory]], and every term is defined once in the [[ldap-glossary_en|glossary]]. FreeIPA, which combines an LDAP directory with Kerberos and a CA, is deployed and operated in [[freeipa-overview-and-planning_en|FreeIPA Overview and Planning]]; how a directory identity reaches web applications and Linux (OAuth 2.0, OIDC, Keycloak, SSSD), and the TLS underneath, are mapped in the [[identity-and-pki-overview_en|Identity and PKI Overview]].

## 4. Reading order

**Foundations**

1. [[ldap-directory-concepts_en|What LDAP and a Directory Are]]: why one shared directory beats an account table per system, LDAP as a protocol, and a file-system analogy.
2. [[ldap-history_en|History of LDAP]]: X.500, the gateway that became a server, LDAPv3, Unix accounts, and the move behind cloud identity platforms.
3. [[ldap-implementations_en|Implementations and Deployment Options]]: the product family tree, Active Directory, OpenLDAP, 389 DS and FreeIPA, and six ways to run a directory.

**Design and internals**

4. [[ldap-design-principles_en|Design: Four Models and Trade-offs]]: the information, naming, functional and security models, why a directory is not a database, and what the design got right and left open.
5. [[ldap-protocol_en|The LDAP Protocol]]: a bind request byte by byte, message IDs, controls, extended operations and ports.
6. [[ldap-schema-and-oids_en|Schema and OIDs]]: reading attribute and objectClass definitions, OID prefixes, and extending the schema safely.
7. [[ldap-storage-and-indexing_en|Storage Engines and Indexes]]: LMDB, ESE and Berkeley DB, and the indexes that make filters fast.
8. [[ldap-distribution-and-replication_en|Distribution and Replication]]: naming contexts, referrals and chaining, the AD Global Catalog, and single- and multi-master replication.
9. [[ldap-security_en|Security]]: bind methods, the empty-password trap, TLS, password storage and policy, and access control rules.

**Working with directory data**

10. [[ldap-sample-directory_en|The Example Directory]]: the tree used by every example, its LDIF, and preset searches with their results.
11. [[ldap-data-model_en|Data Model]]: DNs, attributes, objectClasses, operational attributes and LDIF.
12. [[ldap-operations-and-search_en|Operations and Search]]: the operations, search parameters, size limits and result codes.
13. [[ldap-search-filters_en|Search Filters and Escaping]]: filter syntax, AD idioms, escaping and filter injection.
14. [[ldap-users-and-groups_en|Users and Groups]]: memberOf, group types, nested groups, permanent IDs, account status, and AD compared with OpenLDAP.

**Integrating an application**

15. [[ldap-app-integration_en|Integrating an Application]]: the search-then-bind login flow, group-to-role mapping, account lifecycle and connection settings.
16. [[ldap-code-examples_en|Code Examples]]: the same login in Python, Java and Go, plus testing.
17. [[ldap-exploring-a-directory_en|Exploring a Company Directory]]: what to ask IT for, and read-only `ldapsearch` commands.
18. [[ldap-go-live-checklist_en|Go-Live Checklist]]: sixteen pitfalls to check before launch.

**Uses and the identity ecosystem**

19. [[ldap-use-cases_en|What Directories Are Used For]]: one employee's day, uses by category, address books, RADIUS, certificates, and what not to store.
20. [[ldap-identity-ecosystem_en|LDAP in the Identity Ecosystem]]: four access paths, which protocol does what, and how to choose.
21. [[ldap-identity-providers_en|Identity Providers]]: how Keycloak, Entra ID and Okta put single sign-on in front of LDAP.
22. [[ldap-kerberos_en|Kerberos and LDAP]]: tickets, the domain controller's two roles, GSSAPI binds and SPNEGO.
23. [[ldap-linux-integration_en|Linux and LDAP]]: POSIX accounts, sudo rules, SSH keys and SSSD.
24. [[ldap-software-integration_en|Connecting Common Software]]: the settings every LDAP login page asks for, a table of software, and PostgreSQL, Apache and Grafana configurations.
25. [[ldap-provisioning-and-scim_en|Provisioning and SCIM]]: how accounts flow from HR to every SaaS, and a SCIM request.

**Reference**

26. [[ldap-learning-path-and-references_en|Learning Path and References]]: five stages with a check for each, and primary sources.
27. [[ldap-glossary_en|Glossary]]: every term in one line, linked to its details.

**Short paths.** If you need only one thing, these notes are enough:

| If you want to | Read |
|---|---|
| Understand what LDAP is | [[ldap-directory-concepts_en\|Directory Concepts]], then [[ldap-data-model_en\|Data Model]] |
| Log users in to your own application | [[ldap-app-integration_en\|App Integration]], [[ldap-code-examples_en\|Code Examples]], [[ldap-go-live-checklist_en\|Go-Live Checklist]] |
| Connect off-the-shelf software or Linux servers | [[ldap-software-integration_en\|Common Software]], [[ldap-linux-integration_en\|Linux and LDAP]] |
| Put single sign-on in front of the directory | [[ldap-identity-ecosystem_en\|Identity Ecosystem]], [[ldap-identity-providers_en\|Identity Providers]] |
| Look up an unfamiliar term | [[ldap-glossary_en\|Glossary]] |

## 5. Conventions in these notes

- The example company uses the domain `example.com` and the directory suffix `dc=example,dc=com`; its LDAP server is `ldap.example.com`. Active Directory examples use the domain `corp.example.com` (`DC=corp,DC=example,DC=com`, short domain name `CORP`) and the domain controller `dc01.corp.example.com`.
- The people are 张三 (Zhang San, `zhangsan`), 李四 (Li Si, `lisi`) and 王五 (Wang Wu, `wangwu`); 赵六 (Zhao Liu) is a new hire. The application's read-only service account is `cn=svc-myapp,ou=Services,dc=example,dc=com`. All of them are in the [[ldap-sample-directory_en|example directory]].
- Directory values keep their original Chinese, because they show how non-ASCII data behaves (for example Base64 in LDIF). Translations: 研发 = R&D, 运维 = operations, 正式 = permanent staff, 外包 = contractor, 后端工程师 = backend engineer, 前端工程师 = frontend engineer.
- The company CA certificate is `/etc/ssl/corp-ca.pem` unless a configuration needs another path. Passwords shown as `********` or `secret` are placeholders.
- Custom OIDs use the enterprise number 32473, which RFC 5612 reserves for documentation ([[ldap-schema-and-oids_en#5. Extending the schema|Schema §5]]). Replace it, and every other example value, with your own.

## 6. About these notes

The notes were converted from a single-page HTML guide in Chinese, *<a href="ldap-guide.htm" data-router-ignore>LDAP 全面指南</a>* (a complete guide to LDAP), with eight chapters: overview, history, design, uses, usage, application integration, ecosystem, and learning path with glossary. The conversion:

- split the chapters into 27 topic notes plus this overview, and merged explanations that the guide repeated (bind methods and the empty-password trap, memberOf, permanent IDs, ports, OID prefixes, AD differences), so each lives in one note and the others link to it;
- turned the interactive parts into static content: the clickable directory tree became a diagram plus the complete LDIF, the search simulator became a table of preset searches whose results were computed with the page's own search code, the filter-injection tester became a table of four inputs, the code tabs became three sections, and the list of what to ask IT became a task list (the page saved ticks in the browser; that was dropped);
- redrew the page's figures as Mermaid diagrams or tables, since the folder contains no image files: the position map, the before-and-after comparison, the timeline, the family tree, the byte layout, referral and chaining, replication, group membership, the login sequence, the four access paths and the provisioning flow;
- moved the table of generic LDAP settings from the login-flow chapter to [[ldap-software-integration_en#1. Settings every LDAP login page asks for|Software Integration §1]], next to the software it describes;
- translated code comments and messages in the English notes; the Chinese notes keep the original wording;
- added a folder page, `index.md`, that groups the notes by topic with a one-line description of each.
