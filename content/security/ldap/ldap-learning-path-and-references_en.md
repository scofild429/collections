---
title: "VI-G-27 LDAP Learning Path"
permalink: ldap/ldap_learning_path_and_references_en
---

[[ldap-learning-path-and-references_zh|VI-G-27 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

A step-by-step path from your first look at LDAP to connecting a real application to it. Every stage ends with something you can check you can do. After that comes a list of original sources worth bookmarking.

## 1. Learning path

```mermaid
flowchart LR
  S1["1 Concepts"] --> S2["2 Read-only exploration"] --> S3["3 Local lab"] --> S4["4 Application integration"] --> S5["5 Advanced topics"]
```

| Stage | What to do | Check that you can | Notes to use |
|---|---|---|---|
| 1. The basics | Read these notes: the history, the design and the uses, plus DN, objectClass, Bind, and the starting point, depth and filter of a Search | Read any piece of LDIF and write filters by hand | [[ldap-directory-concepts_en\|VI-G-02 Directory Concepts]], [[ldap-data-model_en\|VI-G-12 Data Model]], [[ldap-operations-and-search_en\|VI-G-13 Operations and Search]], [[ldap-search-filters_en\|VI-G-14 Search Filters]] |
| 2. Look around, without changing anything | Connect to the company directory with `ldapsearch` or Apache Directory Studio, and find your own entry and your groups | Explain how the company organizes users and groups | [[ldap-exploring-a-directory_en\|VI-G-18 Exploring a Company Directory]], [[ldap-users-and-groups_en\|VI-G-15 Users and Groups]] |
| 3. Practice on your own computer | Run OpenLDAP in Docker, load LDIF, and practice adding, changing and deleting entries, creating groups and groups inside groups, access rules (ACLs) and password policies | Write LDIF yourself to change data | [[ldap-data-model_en#6. LDIF\|VI-G-12 Data Model §6]], [[ldap-security_en\|VI-G-10 Security]] |
| 4. Connect an application | Build the search-then-bind login, turning groups into roles and a scheduled sync, and write automated tests against your local directory | Pass every item on the go-live checklist | [[ldap-app-integration_en\|VI-G-16 App Integration]], [[ldap-code-examples_en\|VI-G-17 Code Examples]], [[ldap-go-live-checklist_en\|VI-G-19 Go-Live Checklist]] |
| 5. Further topics | Copying data between servers (syncrepl, AD multi-master replication), designing access rules, SASL and Kerberos, password policies, and how OIDC, SAML and LDAP split the work | Review someone else's plan for connecting to LDAP | [[ldap-distribution-and-replication_en\|VI-G-09 Distribution and Replication]], [[ldap-kerberos_en\|VI-G-23 Kerberos]], [[ldap-identity-ecosystem_en\|VI-G-21 Identity Ecosystem]] |

## 2. References

| Source | What it's good for |
|---|---|
| [RFC 4510](https://www.rfc-editor.org/rfc/rfc4510) | The map of the LDAPv3 standard. From here go on to 4511 (the protocol), 4512 (how data is modeled), 4513 (logging in and security), 4514 (DNs), 4515 (filters) and 4519 (the common schema) |
| [RFC 2849](https://www.rfc-editor.org/rfc/rfc2849) | The LDIF format |
| [The basic concepts series on ldap.com](https://ldap.com/basic-ldap-concepts/) | A clear explanation, good to read alongside these notes |
| [OpenLDAP Administrator's Guide](https://www.openldap.org/doc/admin26/) | For practicing on your own computer, and for understanding ACLs and overlays (add-on features) |
| [Microsoft: Search Filter Syntax](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax) | AD filters and the ID numbers (OIDs) of its matching rules |
| [Apache Directory Studio](https://directory.apache.org/studio/) | A cross-platform graphical LDAP client |
| [RFC 1487](https://www.rfc-editor.org/rfc/rfc1487) and [RFC 1777](https://www.rfc-editor.org/rfc/rfc1777) | The first LDAP standard (1993) and LDAPv2 (1995); they show how closely LDAP is related to its parent, X.500 |
| [The history of 389 Directory Server](https://www.port389.org/docs/389ds/FAQ/history.html) | The story from the University of Michigan to Netscape and on to Red Hat |
| [Howard Chu on the history of OpenLDAP](https://mail.openldap.org/conf/odd-tuebingen-2018/HowardHist.pdf) | A PDF: a look back by OpenLDAP's chief architect |
| [SSSD documentation](https://sssd.io/) and the [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html) | Straight from the source on connecting Linux, and on how a login service (IdP) borrows users from LDAP |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) and [RFC 7644, the SCIM protocol](https://www.rfc-editor.org/rfc/rfc7644) | Understanding shared logins across organizations, and creating accounts automatically, beyond LDAP |
