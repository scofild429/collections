---
title: "LDAP"
permalink: ldap/index
---

Applications, operating systems and identity providers use LDAP to look up people and groups in a company directory and check passwords. Work through one example directory from the first search to a production login.

The later notes show how LDAP shares the work with Kerberos, RADIUS, SAML, OIDC and SCIM.

中文：从 [[ldap-overview_zh|LDAP 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[ldap-overview_en|LDAP Overview]]: where the directory sits in company IT, five ideas to keep in mind, and a reading order through the notes below, with short paths for common tasks.

Open <a href="ldap-guide.htm" data-router-ignore>LDAP 全面指南</a> for the original Chinese guide, including its interactive directory tree and search simulator.

## Foundations

What a directory is, where LDAP came from, and which products implement it.

1. [[ldap-directory-concepts_en|What LDAP and a Directory Are]] — one shared directory instead of an account table in every system, and LDAP as the protocol that reaches it.
2. [[ldap-history_en|History of LDAP]] — from X.500 and a lightweight gateway to LDAPv3, Unix accounts and today's cloud identity platforms.
3. [[ldap-implementations_en|Implementations and Deployment Options]] — Active Directory, OpenLDAP, 389 DS and FreeIPA, and six ways to run a directory.

## Design and internals

How the protocol and the server work underneath. Read these to understand why LDAP behaves the way it does.

1. [[ldap-design-principles_en|Design: Four Models and Trade-offs]] — the information, naming, functional and security models, and why a directory is not a database.
2. [[ldap-protocol_en|The LDAP Protocol]] — messages and BER encoding byte by byte, connection state, controls, extended operations and ports.
3. [[ldap-schema-and-oids_en|Schema and OIDs]] — reading attribute and objectClass definitions, OID prefixes, and extending the schema safely.
4. [[ldap-storage-and-indexing_en|Storage Engines and Indexes]] — LMDB, ESE and Berkeley DB, and the indexes that keep filters fast.
5. [[ldap-distribution-and-replication_en|Distribution and Replication]] — splitting the tree across servers, referrals and chaining, the AD Global Catalog, and replication.
6. [[ldap-security_en|Security]] — bind methods, the empty-password trap, TLS, password storage and policy, and access control.

## Working with directory data

The entries, searches and groups that every integration reads. All of them are shown on the same example directory.

1. [[ldap-sample-directory_en|The Example Directory]] — the twelve entries behind every example, their LDIF, and preset searches with their results.
2. [[ldap-data-model_en|Data Model]] — DNs and RDNs, attributes, objectClasses, operational attributes and LDIF.
3. [[ldap-operations-and-search_en|Operations and Search]] — the eight operations, search parameters, size limits, paging and result codes.
4. [[ldap-search-filters_en|Search Filters and Escaping]] — filter syntax, AD idioms, escaping user input, and filter injection.
5. [[ldap-users-and-groups_en|Users and Groups]] — memberOf, kinds of group, nested groups, permanent IDs, account status, and AD compared with OpenLDAP.

## Integrating an application

From the login flow to production: what to build, how it looks in code, and what to check before launch.

1. [[ldap-app-integration_en|Integrating an Application]] — choosing an approach, the search-then-bind login flow, role mapping, account lifecycle and connection settings.
2. [[ldap-code-examples_en|Code Examples]] — the same login in Python, Java and Go, and how to test it.
3. [[ldap-exploring-a-directory_en|Exploring a Company Directory]] — what to ask IT for, and read-only commands to find your way around.
4. [[ldap-go-live-checklist_en|Go-Live Checklist]] — sixteen pitfalls to check before launch.

## Uses and the identity ecosystem

What else reads the directory, and how LDAP divides the work with the other identity protocols.

1. [[ldap-use-cases_en|What Directories Are Used For]] — one employee's day, the uses by category, address books, RADIUS, certificates, and what not to store.
2. [[ldap-identity-ecosystem_en|LDAP in the Identity Ecosystem]] — four paths into the directory, which protocol does what, and how to choose.
3. [[ldap-identity-providers_en|Identity Providers]] — how Keycloak, Entra ID and Okta build single sign-on on top of LDAP.
4. [[ldap-kerberos_en|Kerberos and LDAP]] — tickets, the domain controller's two roles, GSSAPI binds, SPNEGO, and troubleshooting.
5. [[ldap-linux-integration_en|Linux and LDAP]] — POSIX accounts, sudo rules and SSH keys in the directory, and SSSD.
6. [[ldap-software-integration_en|Connecting Common Software]] — the settings every LDAP login page asks for, and configurations for PostgreSQL, Apache and Grafana.
7. [[ldap-provisioning-and-scim_en|Provisioning and SCIM]] — how accounts flow from HR to every SaaS, and what a SCIM request looks like.

## Reference

Where to go next, and every term in one place.

1. [[ldap-learning-path-and-references_en|Learning Path and References]] — five stages from concepts to production, each with a check, and the primary sources.
2. [[ldap-glossary_en|Glossary]] — every term in one line, linked to the section that explains it.

## Related

See [[security/access/freeipa/index|FreeIPA]] for a running domain, [[security/identity/web-sso/index|web single sign-on]] for federated login and [[security/identity/unix-identity/index|Unix identity]] for numeric IDs.
