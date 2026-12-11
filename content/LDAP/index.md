---
title: "LDAP"
---

# LDAP

LDAP is the protocol that applications, operating systems and identity providers use to read a company directory: who people are, which groups they belong to, and whether a password is right. These notes build the subject up from the ground: where LDAP came from and how it is designed, how its entries, searches and groups work, how to connect an application safely, and how LDAP shares the work with Kerberos, RADIUS, SAML, OIDC and SCIM. All examples use one small example directory, and every note links to its Chinese version at the top.

中文：从 [[LDAP_Overview_ZH|LDAP 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[LDAP_Overview_EN|LDAP Overview]]: where the directory sits in company IT, five ideas to keep in mind, and a reading order through the notes below.

## Where to start

| If you want to | Read |
|---|---|
| Understand what LDAP is | [[LDAP_Directory_Concepts_EN\|Directory Concepts]], then [[LDAP_Data_Model_EN\|Data Model]] |
| Log users in to your own application | [[LDAP_App_Integration_EN\|App Integration]], [[LDAP_Code_Examples_EN\|Code Examples]], [[LDAP_Go_Live_Checklist_EN\|Go-Live Checklist]] |
| Connect off-the-shelf software or Linux servers | [[LDAP_Software_Integration_EN\|Common Software]], [[LDAP_Linux_Integration_EN\|Linux and LDAP]] |
| Put single sign-on in front of the directory | [[LDAP_Identity_Ecosystem_EN\|Identity Ecosystem]], [[LDAP_Identity_Providers_EN\|Identity Providers]] |
| Look up an unfamiliar term | [[LDAP_Glossary_EN\|Glossary]] |

## Foundations

What a directory is, where LDAP came from, and which products implement it.

1. [[LDAP_Directory_Concepts_EN|What LDAP and a Directory Are]]: one shared directory instead of an account table in every system, and LDAP as the protocol that reaches it.
2. [[LDAP_History_EN|History of LDAP]]: from X.500 and a lightweight gateway to LDAPv3, Unix accounts and today's cloud identity platforms.
3. [[LDAP_Implementations_EN|Implementations and Deployment Options]]: Active Directory, OpenLDAP, 389 DS and FreeIPA, and six ways to run a directory.

## Design and internals

How the protocol and the server work underneath. Read these to understand why LDAP behaves the way it does.

1. [[LDAP_Design_Principles_EN|Design: Four Models and Trade-offs]]: the information, naming, functional and security models, and why a directory is not a database.
2. [[LDAP_Protocol_EN|The LDAP Protocol]]: messages and BER encoding byte by byte, connection state, controls, extended operations and ports.
3. [[LDAP_Schema_and_OIDs_EN|Schema and OIDs]]: reading attribute and objectClass definitions, OID prefixes, and extending the schema safely.
4. [[LDAP_Storage_and_Indexing_EN|Storage Engines and Indexes]]: LMDB, ESE and Berkeley DB, and the indexes that keep filters fast.
5. [[LDAP_Distribution_and_Replication_EN|Distribution and Replication]]: splitting the tree across servers, referrals and chaining, the AD Global Catalog, and replication.
6. [[LDAP_Security_EN|Security]]: bind methods, the empty-password trap, TLS, password storage and policy, and access control.

## Working with directory data

The entries, searches and groups that every integration reads. All of them are shown on the same example directory.

1. [[LDAP_Sample_Directory_EN|The Example Directory]]: the twelve entries behind every example, their LDIF, and preset searches with their results.
2. [[LDAP_Data_Model_EN|Data Model]]: DNs and RDNs, attributes, objectClasses, operational attributes and LDIF.
3. [[LDAP_Operations_and_Search_EN|Operations and Search]]: the eight operations, search parameters, size limits, paging and result codes.
4. [[LDAP_Search_Filters_EN|Search Filters and Escaping]]: filter syntax, AD idioms, escaping user input, and filter injection.
5. [[LDAP_Users_and_Groups_EN|Users and Groups]]: memberOf, kinds of group, nested groups, permanent IDs, account status, and AD compared with OpenLDAP.

## Integrating an application

From the login flow to production: what to build, how it looks in code, and what to check before launch.

1. [[LDAP_App_Integration_EN|Integrating an Application]]: choosing an approach, the search-then-bind login flow, role mapping, account lifecycle and connection settings.
2. [[LDAP_Code_Examples_EN|Code Examples]]: the same login in Python, Java and Go, and how to test it.
3. [[LDAP_Exploring_a_Directory_EN|Exploring a Company Directory]]: what to ask IT for, and read-only commands to find your way around.
4. [[LDAP_Go_Live_Checklist_EN|Go-Live Checklist]]: sixteen pitfalls to check before launch.

## Uses and the identity ecosystem

What else reads the directory, and how LDAP divides the work with the other identity protocols.

1. [[LDAP_Use_Cases_EN|What Directories Are Used For]]: one employee's day, the uses by category, address books, RADIUS, certificates, and what not to store.
2. [[LDAP_Identity_Ecosystem_EN|LDAP in the Identity Ecosystem]]: four paths into the directory, which protocol does what, and how to choose.
3. [[LDAP_Identity_Providers_EN|Identity Providers]]: how Keycloak, Entra ID and Okta build single sign-on on top of LDAP.
4. [[LDAP_Kerberos_EN|Kerberos and LDAP]]: tickets, the domain controller's two roles, GSSAPI binds, SPNEGO, and troubleshooting.
5. [[LDAP_Linux_Integration_EN|Linux and LDAP]]: POSIX accounts, sudo rules and SSH keys in the directory, and SSSD.
6. [[LDAP_Software_Integration_EN|Connecting Common Software]]: the settings every LDAP login page asks for, and configurations for PostgreSQL, Apache and Grafana.
7. [[LDAP_Provisioning_and_SCIM_EN|Provisioning and SCIM]]: how accounts flow from HR to every SaaS, and what a SCIM request looks like.

## Reference

Where to go next, and every term in one place.

1. [[LDAP_Learning_Path_and_References_EN|Learning Path and References]]: five stages from concepts to production, each with a check, and the primary sources.
2. [[LDAP_Glossary_EN|Glossary]]: every term in one line, linked to the section that explains it.
