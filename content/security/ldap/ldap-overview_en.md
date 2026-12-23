---
title: "VI-G-01 LDAP Overview"
permalink: ldap/ldap_overview_en
---

[[ldap-overview_zh|VI-G-01 中文版]] · [[security/ldap/index|VI-G LDAP]]

A **directory service** is a company's central list of people, groups, computers and service accounts, a bit like an electronic phone book that every system can look things up in. **LDAP** is the standard way programs talk to it. Almost every system that has to answer "who are you, and which groups are you in?" ends up reading it.

These notes cover where LDAP came from and how it's designed, what it's used for and how to work with it day to day, how to connect your own application, and how LDAP shares the work with Kerberos, RADIUS, SAML, OIDC and SCIM. This overview gives the big picture, five ideas to keep in mind, and a reading order.

## 1. Where LDAP sits in company IT

A few sources write to the directory. Many more systems read from it, each in its own way (protocol).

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

The directory (Active Directory, OpenLDAP or FreeIPA) stores people, groups, computers, service accounts and certificates in one tree. The readers on the right get to it in five ways:

| Reader | Protocol | Details |
|---|---|---|
| Applications that connect directly: GitLab, Jenkins, Grafana, databases, your app | LDAP | [[ldap-app-integration_en\|VI-G-16 Integrating an Application]] |
| Central login services (identity providers: Keycloak, Entra ID, Okta), and behind them online services and cloud platforms | OIDC, SAML | [[ldap-identity-providers_en\|VI-G-22 Identity Providers]] |
| Operating systems: Windows company login, Linux SSH and sudo | Kerberos, SSSD | [[ldap-kerberos_en\|VI-G-23 Kerberos and LDAP]], [[ldap-linux-integration_en\|VI-G-24 Linux and LDAP]] |
| Network access: VPN, Wi-Fi, switches and firewalls | RADIUS | [[ldap-use-cases_en#4. Network access through RADIUS\|VI-G-20 Use Cases §4]] |
| Cloud directory and online-service accounts | sync, SCIM | [[ldap-provisioning-and-scim_en\|VI-G-26 Provisioning and SCIM]] |

Which protocol solves which problem is compared in [[ldap-identity-ecosystem_en|VI-G-21 LDAP in the Identity Ecosystem]].

## 2. Five ideas to remember

1. **LDAP is the language; the directory is the data.** Directory servers (AD, OpenLDAP and others) store the data; LDAP defines how programs connect, prove who they are, look things up and make changes. See [[ldap-directory-concepts_en#2. LDAP is a protocol, not a product|VI-G-02 Directory Concepts §2]].
2. **The data is a tree.** Every entry has a unique full name (DN) and a set of attributes, and its objectClass decides which attributes it may have. See [[ldap-data-model_en|VI-G-12 Data Model]].
3. **Two operations matter most.** Bind checks who someone is and Search reads data. The standard way for an application to log users in is "search, then bind". See [[ldap-operations-and-search_en|VI-G-13 Operations and Search]] and [[ldap-app-integration_en#2. The search-then-bind login flow|VI-G-16 App Integration §2]].
4. **Groups are pointers, not folders.** A group's `member` attribute points to the members' DNs. Give access by group, not by the folder (OU) a person's entry sits in. See [[ldap-users-and-groups_en|VI-G-15 Users and Groups]].
5. **These days it often works behind the scenes.** Central login services (identity providers, IdPs) use LDAP as their data source and speak SAML and OIDC to applications; accounts are then pushed to each online service with SCIM. See [[ldap-identity-providers_en|VI-G-22 Identity Providers]] and [[ldap-provisioning-and-scim_en|VI-G-26 Provisioning and SCIM]].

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

Each topic is explained in exactly one note. Other notes give at most a one-line summary and link to the section with the detail. All examples use the same [[ldap-sample-directory_en|VI-G-11 example directory]], and every term is defined once in the [[ldap-glossary_en|VI-G-28 glossary]].

Two neighboring subjects have their own notes. FreeIPA, which combines an LDAP directory with Kerberos and a certificate authority (CA), is set up and run in [[freeipa-overview-and-planning_en|VI-E-01 FreeIPA Overview and Planning]]. How a directory identity reaches web applications and Linux (OAuth 2.0, OIDC, Keycloak, SSSD), and the TLS underneath, are mapped in the [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]].

## 4. Reading order

### 4.1 If you only need one thing

These notes are enough:

| If you want to | Read |
|---|---|
| Understand what LDAP is | [[ldap-directory-concepts_en\|VI-G-02 Directory Concepts]], then [[ldap-data-model_en\|VI-G-12 Data Model]] |
| Log users in to your own application | [[ldap-app-integration_en\|VI-G-16 App Integration]], [[ldap-code-examples_en\|VI-G-17 Code Examples]], [[ldap-go-live-checklist_en\|VI-G-19 Go-Live Checklist]] |
| Connect ready-made software or Linux servers | [[ldap-software-integration_en\|VI-G-25 Common Software]], [[ldap-linux-integration_en\|VI-G-24 Linux and LDAP]] |
| Put single sign-on in front of the directory | [[ldap-identity-ecosystem_en\|VI-G-21 Identity Ecosystem]], [[ldap-identity-providers_en\|VI-G-22 Identity Providers]] |
| Look up an unfamiliar term | [[ldap-glossary_en\|VI-G-28 Glossary]] |

### 4.2 All notes in order

**Foundations**

1. [[ldap-directory-concepts_en|VI-G-02 What LDAP and a Directory Are]]: why one shared directory beats a separate account list in every system, LDAP as a protocol, and a comparison with folders and files.
2. [[ldap-history_en|VI-G-03 History of LDAP]]: X.500, the go-between that became a server, LDAPv3, Unix accounts, and the move behind cloud login platforms.
3. [[ldap-implementations_en|VI-G-04 Implementations and Deployment Options]]: the product family tree, Active Directory, OpenLDAP, 389 DS and FreeIPA, and six ways to run a directory.

**Design and internals**

4. [[ldap-design-principles_en|VI-G-05 Design: Four Models and Trade-offs]]: the information, naming, functional and security models, why a directory isn't a database, and what the design got right and left open.
5. [[ldap-protocol_en|VI-G-06 The LDAP Protocol]]: a login request byte by byte, message numbers, controls, extended operations and ports.
6. [[ldap-schema-and-oids_en|VI-G-07 Schema and OIDs]]: reading attribute and objectClass definitions, what OID numbers start with, and adding your own definitions safely.
7. [[ldap-storage-and-indexing_en|VI-G-08 Storage Engines and Indexes]]: LMDB, ESE and Berkeley DB, and the indexes that make searches fast.
8. [[ldap-distribution-and-replication_en|VI-G-09 Distribution and Replication]]: naming contexts, referrals and chaining, the AD Global Catalog, and copying data between one or many main servers.
9. [[ldap-security_en|VI-G-10 Security]]: ways to log in, the empty-password trap, TLS, password storage and rules, and access rules.

**Working with directory data**

10. [[ldap-sample-directory_en|VI-G-11 The Example Directory]]: the tree used by every example, its LDIF, and ready-made searches with their results.
11. [[ldap-data-model_en|VI-G-12 Data Model]]: DNs, attributes, objectClasses, hidden system attributes and LDIF.
12. [[ldap-operations-and-search_en|VI-G-13 Operations and Search]]: the operations, search settings, size limits and result codes.
13. [[ldap-search-filters_en|VI-G-14 Search Filters and Escaping]]: how filters are written, AD patterns, escaping and filter injection attacks.
14. [[ldap-users-and-groups_en|VI-G-15 Users and Groups]]: memberOf, kinds of group, groups inside groups, IDs that never change, account status, and AD compared with OpenLDAP.

**Integrating an application**

15. [[ldap-app-integration_en|VI-G-16 Integrating an Application]]: the search-then-bind login, turning groups into roles, an account's life from start to finish, and connection settings.
16. [[ldap-code-examples_en|VI-G-17 Code Examples]]: the same login in Python, Java and Go, plus testing.
17. [[ldap-exploring-a-directory_en|VI-G-18 Exploring a Company Directory]]: what to ask IT for, and look-but-don't-touch `ldapsearch` commands.
18. [[ldap-go-live-checklist_en|VI-G-19 Go-Live Checklist]]: sixteen traps to check before launch.

**Uses and the identity ecosystem**

19. [[ldap-use-cases_en|VI-G-20 What Directories Are Used For]]: one employee's day, uses by group, address books, RADIUS, certificates, and what not to store.
20. [[ldap-identity-ecosystem_en|VI-G-21 LDAP in the Identity Ecosystem]]: four ways in, which protocol does what, and how to choose.
21. [[ldap-identity-providers_en|VI-G-22 Identity Providers]]: how Keycloak, Entra ID and Okta put single sign-on in front of LDAP.
22. [[ldap-kerberos_en|VI-G-23 Kerberos and LDAP]]: tickets, the domain controller's two jobs, logging in to LDAP with a ticket (GSSAPI) and SPNEGO.
23. [[ldap-linux-integration_en|VI-G-24 Linux and LDAP]]: Linux (POSIX) accounts, sudo rules, SSH keys and SSSD.
24. [[ldap-software-integration_en|VI-G-25 Connecting Common Software]]: the settings every LDAP login page asks for, a table of software, and PostgreSQL, Apache and Grafana setups.
25. [[ldap-provisioning-and-scim_en|VI-G-26 Provisioning and SCIM]]: how accounts flow from HR to every online service, and a SCIM request.

**Reference**

26. [[ldap-learning-path-and-references_en|VI-G-27 Learning Path and References]]: five stages with a check for each, and original sources.
27. [[ldap-glossary_en|VI-G-28 Glossary]]: every term in one line, linked to its details.

## 5. Conventions in these notes

- The example company uses the domain `example.com` and the directory suffix `dc=example,dc=com`; its LDAP server is `ldap.example.com`. Active Directory examples use the domain `corp.example.com` (`DC=corp,DC=example,DC=com`, short domain name `CORP`) and the domain controller `dc01.corp.example.com`.
- The people are 张三 (Zhang San, `zhangsan`), 李四 (Li Si, `lisi`) and 王五 (Wang Wu, `wangwu`); 赵六 (Zhao Liu) is a new starter. The application's read-only service account is `cn=svc-myapp,ou=Services,dc=example,dc=com`. All of them are in the [[ldap-sample-directory_en|VI-G-11 example directory]].
- Directory values stay in their original Chinese, because they show how data outside plain English (non-ASCII) behaves (for example Base64 in LDIF). Translations: 研发 = R&D, 运维 = operations, 正式 = permanent staff, 外包 = contractor, 后端工程师 = backend engineer, 前端工程师 = frontend engineer.
- The company CA certificate is `/etc/ssl/corp-ca.pem` unless a setup needs another path. Passwords shown as `********` or `secret` are just stand-ins.
- Home-made OIDs use the enterprise number 32473, which RFC 5612 sets aside for examples ([[ldap-schema-and-oids_en#5. Extending the schema|VI-G-07 Schema §5]]). Replace it, and every other example value, with your own.
