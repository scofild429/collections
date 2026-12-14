---
title: "VI.G.28 LDAP Learning Path and References"
permalink: ldap/ldap_learning_path_and_references_en
---

[[ldap-learning-path-and-references_zh|VI.G.28 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

A staged path from first concepts to a production integration, where every stage ends with a result you can check, followed by the original sources worth bookmarking.

## 1. Learning path

```mermaid
flowchart LR
  S1["1 Concepts"] --> S2["2 Read-only exploration"] --> S3["3 Local lab"] --> S4["4 Application integration"] --> S5["5 Advanced topics"]
```

| Stage | What to do | Check that you can | Notes to use |
|---|---|---|---|
| 1. Concepts | Read these notes: the history, the design and the uses, plus DN, objectClass, Bind, and the base, scope and filter of Search | Read any piece of LDIF and write filters by hand | [[ldap-directory-concepts_en\|VI.G.02 Directory Concepts]], [[ldap-data-model_en\|VI.G.13 Data Model]], [[ldap-operations-and-search_en\|VI.G.14 Operations and Search]], [[ldap-search-filters_en\|VI.G.15 Search Filters]] |
| 2. Read-only exploration | Connect to the company directory with `ldapsearch` or Apache Directory Studio, and find your own entry and your groups | Explain the company's user and group model | [[ldap-exploring-a-directory_en\|VI.G.19 Exploring a Company Directory]], [[ldap-users-and-groups_en\|VI.G.16 Users and Groups]] |
| 3. Local lab | Run OpenLDAP in Docker, import LDIF, and practice adding, changing and deleting entries, creating and nesting groups, ACLs and password policies | Write LDIF on your own to change data | [[ldap-data-model_en#6. LDIF\|VI.G.13 Data Model §6]], [[ldap-security_en\|VI.G.10 Security]] |
| 4. Application integration | Implement search then bind, group-to-role mapping and a scheduled sync, and write automated tests against the local directory | Pass every item of the go-live checklist | [[ldap-app-integration_en\|VI.G.17 App Integration]], [[ldap-code-examples_en\|VI.G.18 Code Examples]], [[ldap-go-live-checklist_en\|VI.G.20 Go-Live Checklist]] |
| 5. Advanced topics | Replication (syncrepl, AD multi-master replication), ACL design, SASL and Kerberos, password policies, and how OIDC, SAML and LDAP divide the work | Review someone else's LDAP integration design | [[ldap-distribution-and-replication_en\|VI.G.09 Distribution and Replication]], [[ldap-kerberos_en\|VI.G.24 Kerberos]], [[ldap-identity-ecosystem_en\|VI.G.22 Identity Ecosystem]] |

## 2. References

| Source | What it is good for |
|---|---|
| [RFC 4510](https://www.rfc-editor.org/rfc/rfc4510) | The road map of the LDAPv3 specification. From here go on to 4511 (the protocol), 4512 (the information model), 4513 (authentication and security), 4514 (DNs), 4515 (filters) and 4519 (the common schema) |
| [RFC 2849](https://www.rfc-editor.org/rfc/rfc2849) | The LDIF format |
| [The basic concepts series on ldap.com](https://ldap.com/basic-ldap-concepts/) | A clear explanation in English, good to read alongside these notes |
| [OpenLDAP Administrator's Guide](https://www.openldap.org/doc/admin26/) | For the local lab, and for understanding ACLs and overlays |
| [Microsoft: Search Filter Syntax](https://learn.microsoft.com/en-us/windows/win32/adsi/search-filter-syntax) | AD filters and the OIDs of its matching rules |
| [Apache Directory Studio](https://directory.apache.org/studio/) | A cross-platform graphical LDAP client |
| [RFC 1487](https://www.rfc-editor.org/rfc/rfc1487) and [RFC 1777](https://www.rfc-editor.org/rfc/rfc1777) | The first LDAP specification (1993) and LDAPv2 (1995); they show how closely LDAP is related to X.500 |
| [The history of 389 Directory Server](https://www.port389.org/docs/389ds/FAQ/history.html) | The story from the University of Michigan to Netscape and on to Red Hat |
| [Howard Chu on the history of OpenLDAP](https://mail.openldap.org/conf/odd-tuebingen-2018/HowardHist.pdf) | A PDF in English: a look back by OpenLDAP's chief architect |
| [SSSD documentation](https://sssd.io/) and the [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html) | First-hand material on connecting Linux, and on user federation in an IdP |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) and [RFC 7644, the SCIM protocol](https://www.rfc-editor.org/rfc/rfc7644) | Understanding federated login and account provisioning beyond LDAP |
