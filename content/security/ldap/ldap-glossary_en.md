---
title: "VI-G-28 LDAP Glossary"
permalink: ldap/ldap_glossary_en
---

[[ldap-glossary_zh|VI-G-28 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

The words used in these notes, grouped by topic. Come back here when you hit an unfamiliar abbreviation; each one links to the section that explains it in full.

## 1. Directory and data model

| Term | Meaning | Explained in |
|---|---|---|
| Directory service | A service that stores people, groups, devices and other things in a tree and answers questions about them; built for lots of reading and little writing | [[ldap-directory-concepts_en#3. What a directory is good at\|VI-G-02 Directory Concepts §3]] |
| DIT (directory information tree) | The tree made by all the entries in a directory | [[ldap-design-principles_en#1. The four models\|VI-G-05 Design §1]] |
| Entry | One record in the tree, made of a DN and a set of attributes | [[ldap-data-model_en\|VI-G-12 Data Model]] |
| DN | An entry's full name, unique everywhere, written from the entry up to the top, such as `uid=zhangsan,ou=People,dc=example,dc=com` | [[ldap-data-model_en#1. DN and RDN\|VI-G-12 Data Model §1]] |
| RDN | The leftmost part of a DN; it only has to be unique under its parent entry | [[ldap-data-model_en#1. DN and RDN\|VI-G-12 Data Model §1]] |
| Suffix, naming context | The top of the branch a server looks after, such as `dc=example,dc=com` | [[ldap-distribution-and-replication_en#1. Naming contexts and suffixes\|VI-G-09 Distribution §1]] |
| Base DN | Where a search starts; almost every application's LDAP settings ask for it | [[ldap-operations-and-search_en#3. Search parameters\|VI-G-13 Operations and Search §3]] |
| Attribute | A "name: value" pair in an entry; most attributes can hold several values | [[ldap-data-model_en#2. Attributes\|VI-G-12 Data Model §2]] |
| Operational attribute | A hidden attribute the server keeps up to date, such as `entryUUID`, `modifyTimestamp` and `memberOf`; only returned if you ask | [[ldap-data-model_en#4. Operational attributes\|VI-G-12 Data Model §4]] |
| objectClass | An entry's type, which lists the attributes it must and may have; structural, auxiliary (add-on) or abstract | [[ldap-data-model_en#3. objectClass\|VI-G-12 Data Model §3]] |
| Schema | The rulebook: definitions of all attribute types and objectClasses, including names, OIDs, value types and comparison rules | [[ldap-schema-and-oids_en#1. Every element has an OID\|VI-G-07 Schema §1]] |
| OID | A worldwide-unique ID written as numbers with dots; schema parts, controls and extended operations are all named with OIDs | [[ldap-schema-and-oids_en#1. Every element has an OID\|VI-G-07 Schema §1]] |
| LDIF | The plain-text format for writing down entries and changes (RFC 2849) | [[ldap-data-model_en#6. LDIF\|VI-G-12 Data Model §6]] |
| RootDSE | The special entry with an empty DN, where the server describes itself: supported versions, controls, naming contexts and more | [[ldap-exploring-a-directory_en#3. Read the RootDSE\|VI-G-18 Exploring §3]] |

## 2. Protocol and operations

| Term | Meaning | Explained in |
|---|---|---|
| BER | The way ASN.1 turns messages into bytes, where every field has three parts: type, length and value. LDAP messages use it | [[ldap-protocol_en#1. A bind request byte by byte\|VI-G-06 Protocol §1]] |
| Bind | The operation that logs in: it sets who you are on the current connection | [[ldap-operations-and-search_en#2. Bind\|VI-G-13 Operations and Search §2]] |
| Anonymous bind, unauthenticated bind | Logins without a password. A login with a DN but an empty password is the second kind, and it also ends up anonymous | [[ldap-security_en#3. The empty-password trap\|VI-G-10 Security §3]] |
| SASL | A framework for plugging in login methods; common ones are GSSAPI (Kerberos) and EXTERNAL (certificates on the user's side) | [[ldap-security_en#2. Authentication and bind methods\|VI-G-10 Security §2]] |
| StartTLS, LDAPS | The first switches an unencrypted connection on port 389 to TLS; the second is encrypted from the start, on port 636 | [[ldap-security_en#4. Encryption in transit\|VI-G-10 Security §4]] |
| Control | An optional extra attached to one operation, such as paging or sorting, named by an OID | [[ldap-protocol_en#4. Controls and extended operations\|VI-G-06 Protocol §4]] |
| Extended operation | A home-made operation the protocol leaves room for, such as StartTLS, Who am I and Password Modify | [[ldap-protocol_en#4. Controls and extended operations\|VI-G-06 Protocol §4]] |
| Referral | The server tells the program to carry on with another server ("ask over there") | [[ldap-distribution-and-replication_en#2. Referrals and chaining\|VI-G-09 Distribution §2]] |
| Chaining | The server asks another server for the program and passes the answer back | [[ldap-distribution-and-replication_en#2. Referrals and chaining\|VI-G-09 Distribution §2]] |

## 3. Security, replication and accounts

| Term | Meaning | Explained in |
|---|---|---|
| syncrepl | OpenLDAP's way of copying data between servers, based on RFC 4533's content synchronization | [[ldap-distribution-and-replication_en#5. How the main servers replicate\|VI-G-09 Distribution §5]] |
| Multi-master replication | Several servers all accept changes, copy them to each other, and settle clashes by fixed rules | [[ldap-distribution-and-replication_en#4. Single-master and multi-master replication\|VI-G-09 Distribution §4]] |
| ACL, ACI | Access rules. OpenLDAP writes them in `olcAccess`, 389 DS calls them ACIs, and AD uses security descriptors on objects | [[ldap-security_en#6. Authorization and access control\|VI-G-10 Security §6]] |
| ppolicy | The password rules based on the draft draft-behera-ldap-password-policy, covering lockout, expiry and not reusing old passwords | [[ldap-security_en#5. Password storage and policy\|VI-G-10 Security §5]] |
| Service account | An account that belongs to an application or system rather than a person, usually read-only | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI-G-16 App Integration §2]] |

## 4. Groups and identifiers

| Term | Meaning | Explained in |
|---|---|---|
| memberOf | An attribute on the user entry that lists the user's groups from the user's side; filled in by the server and holding direct groups only | [[ldap-users-and-groups_en#3. Finding a user's groups\|VI-G-15 Users and Groups §3]] |
| Nested group | A group whose members include other groups; you have to follow it all the way down to get every member | [[ldap-users-and-groups_en#5. Nested groups\|VI-G-15 Users and Groups §5]] |
| entryUUID, objectGUID | An entry's unique ID that never changes, even when it's renamed or moved; the first is a standard attribute, the second is AD's | [[ldap-users-and-groups_en#7. A permanent ID for each user\|VI-G-15 Users and Groups §7]] |

## 5. Windows and Active Directory

| Term | Meaning | Explained in |
|---|---|---|
| Domain controller (DC) | A server running AD, which provides LDAP, Kerberos and DNS all at once | [[ldap-kerberos_en#2. One server with two roles\|VI-G-23 Kerberos §2]] |
| Global Catalog (GC) | An AD server that holds some of the attributes of every object in the whole forest; ports 3268 and 3269 | [[ldap-distribution-and-replication_en#3. Active Directory partitions and the Global Catalog\|VI-G-09 Distribution §3]] |
| UPN, sAMAccountName | AD's two login names: the form `zhangsan@corp.example.com`, and the old-style login name of at most 20 characters | [[ldap-users-and-groups_en#9. Active Directory and OpenLDAP compared\|VI-G-15 Users and Groups §9]] |
| SID, SPN | The Windows security ID (`objectSid`); the service principal name, which Kerberos uses to find which account a service belongs to | [[ldap-users-and-groups_en#7. A permanent ID for each user\|VI-G-15 Users and Groups §7]], [[ldap-kerberos_en#5. Troubleshooting\|VI-G-23 Kerberos §5]] |
| Primary group | An AD user's default group (`primaryGroupID`, usually Domain Users), which doesn't show up in `memberOf` | [[ldap-users-and-groups_en#6. The AD primary group trap\|VI-G-15 Users and Groups §6]] |

## 6. Linux, network and federation

| Term | Meaning | Explained in |
|---|---|---|
| Kerberos, KDC | A login system based on tickets, and the ticket office (key distribution center) that hands them out | [[ldap-kerberos_en#1. Tickets instead of passwords\|VI-G-23 Kerberos §1]] |
| SSSD | The Linux service that connects to LDAP, Kerberos and AD, keeps a local copy and allows logging in while offline | [[ldap-linux-integration_en#3. What SSSD does\|VI-G-24 Linux §3]] |
| NSS, PAM | Linux's name service switch, which looks up users and groups, and its plug-in login modules | [[ldap-linux-integration_en#3. What SSSD does\|VI-G-24 Linux §3]] |
| RADIUS | The login protocol of network devices, common for VPN and for 802.1X logins on Wi-Fi | [[ldap-use-cases_en#4. Network access through RADIUS\|VI-G-20 Use Cases §4]] |
| IdP | Identity provider: a central login service that checks users and gives applications signed notes or tokens, for example Keycloak, Entra ID and Okta | [[ldap-identity-providers_en#1. How an IdP uses LDAP\|VI-G-22 Identity Providers §1]] |
| SP, RP | An application that takes part in single sign-on: a service provider in SAML, a relying party in OIDC | [[ldap-identity-providers_en#1. How an IdP uses LDAP\|VI-G-22 Identity Providers §1]] |
| SAML 2.0 | A single sign-on standard for websites based on signed XML notes (assertions), published in 2005 | [[ldap-identity-ecosystem_en#2. Which protocol does what\|VI-G-21 Identity Ecosystem §2]] |
| OIDC | A "who are you" layer on top of OAuth 2.0 that uses an ID token in JSON, published in 2014 | [[ldap-identity-ecosystem_en#2. Which protocol does what\|VI-G-21 Identity Ecosystem §2]] |
| SCIM 2.0 | A standard for creating, updating and deleting accounts in other systems with REST and JSON, published in 2015 (RFC 7643, 7644) | [[ldap-provisioning-and-scim_en#3. A SCIM request\|VI-G-26 Provisioning and SCIM §3]] |
| JIT provisioning | The application creates an account by itself the first time a user logs in | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI-G-16 App Integration §2]] |
