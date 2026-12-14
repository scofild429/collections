---
title: "VI.G.00 LDAP"
permalink: ldap/index
cssclasses: [reading-index]
---

Applications, operating systems and identity providers use LDAP to look up people and groups in a company directory and check passwords. Work through one example directory from the first search to a production login. See how LDAP shares the work with Kerberos, RADIUS, SAML, OIDC and SCIM.

- **[[ldap-overview_en|VI.G.01 LDAP Overview]]** — Locate the directory in company IT, learn five key ideas and choose a short path for a particular task. [[ldap-overview_zh|VI.G.01 LDAP 总览]] · 每篇笔记顶部都有中文版链接。
- **[[ldap-directory-concepts_en|VI.G.02 What LDAP and a Directory Are]]** — See how applications use LDAP to reach a shared directory and replace separate account tables.
- **[[ldap-history_en|VI.G.03 History of LDAP]]** — Trace LDAP from X.500 and a lightweight gateway to LDAPv3, Unix accounts and today’s cloud identity platforms.
- **[[ldap-implementations_en|VI.G.04 Implementations and Deployment Options]]** — Compare Active Directory, OpenLDAP, 389 DS and FreeIPA across six ways to run a directory. See [[security/access/freeipa/index|VI.E.00 FreeIPA]] for a running domain.
- **[[ldap-design-principles_en|VI.G.05 Design: Four Models and Trade-offs]]** — Use the information, naming, functional and security models to compare a directory with a database.
- **[[ldap-protocol_en|VI.G.06 The LDAP Protocol]]** — Read a BER-encoded message byte by byte, then follow connection state, controls, extended operations and ports.
- **[[ldap-schema-and-oids_en|VI.G.07 Schema and OIDs]]** — Read attribute and objectClass definitions, identify OID prefixes and review how to extend the schema safely.
- **[[ldap-storage-and-indexing_en|VI.G.08 Storage Engines and Indexes]]** — Compare LMDB, ESE and Berkeley DB. Identify which indexes keep filters fast.
- **[[ldap-distribution-and-replication_en|VI.G.09 Distribution and Replication]]** — Split the tree across servers and follow referrals, chaining, the AD Global Catalog and replication.
- **[[ldap-security_en|VI.G.10 Security]]** — Compare bind methods and check the empty-password trap, TLS, password storage and policy, and access control.
- **[[ldap-sample-directory_en|VI.G.11 The Example Directory]]** — Inspect the twelve entries used throughout the examples, read their LDIF and compare preset searches with their results.
- **<a href="ldap-guide.htm" data-router-ignore>VI.G.12 LDAP 全面指南</a>** — Explore the original Chinese guide with its interactive directory tree and search simulator.
- **[[ldap-data-model_en|VI.G.13 Data Model]]** — Read the LDIF for an entry and identify the DN, RDN, objectClasses, ordinary attributes and operational attributes.
- **[[ldap-operations-and-search_en|VI.G.14 Operations and Search]]** — Review the eight operations, set search parameters and size limits, then interpret paging and result codes.
- **[[ldap-search-filters_en|VI.G.15 Search Filters and Escaping]]** — Read filter syntax and AD idioms. Check how escaping user input prevents filter injection.
- **[[ldap-users-and-groups_en|VI.G.16 Users and Groups]]** — Compare group types, nesting and memberOf in AD and OpenLDAP. Check permanent IDs and account status.
- **[[ldap-app-integration_en|VI.G.17 Integrating an Application]]** — Choose an approach and trace a search-then-bind login. Review role mapping, the account lifecycle and connection settings.
- **[[ldap-code-examples_en|VI.G.18 Code Examples]]** — Implement and test the same login in Python, Java and Go.
- **[[ldap-exploring-a-directory_en|VI.G.19 Exploring a Company Directory]]** — Find out what to request from IT, then inspect the directory with read-only commands.
- **[[ldap-go-live-checklist_en|VI.G.20 Go-Live Checklist]]** — Check sixteen common pitfalls before launching the integration.
- **[[ldap-use-cases_en|VI.G.21 What Directories Are Used For]]** — Follow an employee’s day, compare uses such as address books, RADIUS and certificates, and decide what to keep outside the directory.
- **[[ldap-identity-ecosystem_en|VI.G.22 LDAP in the Identity Ecosystem]]** — Trace four paths into a directory and choose a protocol for each job.
- **[[ldap-identity-providers_en|VI.G.23 Identity Providers]]** — Compare how Keycloak, Entra ID and Okta use LDAP for single sign-on. Continue with [[security/identity/web-sso/index|VI.H.00 web single sign-on]] for federated login.
- **[[ldap-kerberos_en|VI.G.24 Kerberos and LDAP]]** — Follow a ticket through the domain controller’s two roles and troubleshoot GSSAPI binds and SPNEGO.
- **[[ldap-linux-integration_en|VI.G.25 Linux and LDAP]]** — Follow POSIX accounts, sudo rules and SSH keys from the directory to a Linux client using SSSD. See [[security/identity/unix-identity/index|VI.I.00 Unix identity]] for numeric IDs.
- **[[ldap-software-integration_en|VI.G.26 Connecting Common Software]]** — Match common LDAP login settings to the PostgreSQL, Apache and Grafana configurations.
- **[[ldap-provisioning-and-scim_en|VI.G.27 Provisioning and SCIM]]** — Trace an account from HR to SaaS applications and read the corresponding SCIM request.
- **[[ldap-learning-path-and-references_en|VI.G.28 Learning Path and References]]** — Check your progress at five stages from concepts to production and consult the primary sources.
- **[[ldap-glossary_en|VI.G.29 Glossary]]** — Look up a one-line definition and follow the link to the section that explains it.
