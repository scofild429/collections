---
title: "VI.G.29 LDAP Glossary"
permalink: ldap/ldap_glossary_en
---

[[ldap-glossary_zh|VI.G.29 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

The terms used in these notes, arranged by topic. Come back here when you meet an unfamiliar abbreviation; each term links to the section that explains it in full.

## 1. Directory and data model

| Term | Meaning | Explained in |
|---|---|---|
| Directory service | A service that stores people, groups, devices and other objects in a hierarchy and answers queries about them; optimized for many reads and few writes | [[ldap-directory-concepts_en#3. What a directory is good at\|VI.G.02 Directory Concepts §3]] |
| DIT (directory information tree) | The tree formed by all the entries in a directory | [[ldap-design-principles_en#1. The four models\|VI.G.05 Design §1]] |
| Entry | One node of the tree, made of a DN and a set of attributes | [[ldap-data-model_en\|VI.G.13 Data Model]] |
| DN | The globally unique name of an entry, written from the leaf to the root, such as `uid=zhangsan,ou=People,dc=example,dc=com` | [[ldap-data-model_en#1. DN and RDN\|VI.G.13 Data Model §1]] |
| RDN | The leftmost part of a DN; it only has to be unique under its parent entry | [[ldap-data-model_en#1. DN and RDN\|VI.G.13 Data Model §1]] |
| Suffix, naming context | The root of the subtree a server is responsible for, such as `dc=example,dc=com` | [[ldap-distribution-and-replication_en#1. Naming contexts and suffixes\|VI.G.09 Distribution §1]] |
| Base DN | The starting point of a search; almost every application's LDAP configuration has this setting | [[ldap-operations-and-search_en#3. Search parameters\|VI.G.14 Operations and Search §3]] |
| Attribute | A "name: value" pair in an entry; most attributes can hold several values | [[ldap-data-model_en#2. Attributes\|VI.G.13 Data Model §2]] |
| Operational attribute | An attribute maintained by the server, such as `entryUUID`, `modifyTimestamp` and `memberOf`; not returned by default | [[ldap-data-model_en#4. Operational attributes\|VI.G.13 Data Model §4]] |
| objectClass | The type of an entry, which lists the attributes it must and may have; structural, auxiliary or abstract | [[ldap-data-model_en#3. objectClass\|VI.G.13 Data Model §3]] |
| Schema | The definitions of all attribute types and objectClasses, including names, OIDs, syntaxes and matching rules | [[ldap-schema-and-oids_en#1. Every element has an OID\|VI.G.07 Schema §1]] |
| OID | A globally unique identifier in dotted-number form; schema elements, controls and extended operations are all named with OIDs | [[ldap-schema-and-oids_en#1. Every element has an OID\|VI.G.07 Schema §1]] |
| LDIF | The plain-text format for describing entries and changes (RFC 2849) | [[ldap-data-model_en#6. LDIF\|VI.G.13 Data Model §6]] |
| RootDSE | The special entry with an empty DN, where the server describes itself: supported versions, controls, naming contexts and more | [[ldap-exploring-a-directory_en#3. Read the RootDSE\|VI.G.19 Exploring §3]] |

## 2. Protocol and operations

| Term | Meaning | Explained in |
|---|---|---|
| BER | The binary encoding rules of ASN.1, in which every field has three parts: type, length and value. LDAP messages are encoded with it | [[ldap-protocol_en#1. A bind request byte by byte\|VI.G.06 Protocol §1]] |
| Bind | The operation that sets the identity of the current connection | [[ldap-operations-and-search_en#2. Bind\|VI.G.14 Operations and Search §2]] |
| Anonymous bind, unauthenticated bind | Binds without credentials. A bind with a DN but an empty password is the latter, and it also yields the anonymous identity | [[ldap-security_en#3. The empty-password trap\|VI.G.10 Security §3]] |
| SASL | A pluggable authentication framework; common mechanisms are GSSAPI (Kerberos) and EXTERNAL (client certificates) | [[ldap-security_en#2. Authentication and bind methods\|VI.G.10 Security §2]] |
| StartTLS, LDAPS | The former upgrades a plain connection on port 389 to TLS; the latter uses TLS from the start, on port 636 | [[ldap-security_en#4. Encryption in transit\|VI.G.10 Security §4]] |
| Control | An optional parameter attached to one operation, such as paging or sorting, identified by an OID | [[ldap-protocol_en#4. Controls and extended operations\|VI.G.06 Protocol §4]] |
| Extended operation | A custom operation the protocol leaves room for, such as StartTLS, Who am I and Password Modify | [[ldap-protocol_en#4. Controls and extended operations\|VI.G.06 Protocol §4]] |
| Referral | The server tells the client to continue the operation on another server | [[ldap-distribution-and-replication_en#2. Referrals and chaining\|VI.G.09 Distribution §2]] |
| Chaining | The server queries another server on the client's behalf and passes the result back | [[ldap-distribution-and-replication_en#2. Referrals and chaining\|VI.G.09 Distribution §2]] |

## 3. Security, replication and accounts

| Term | Meaning | Explained in |
|---|---|---|
| syncrepl | OpenLDAP's replication mechanism, based on the content synchronization operation of RFC 4533 | [[ldap-distribution-and-replication_en#5. How the main servers replicate\|VI.G.09 Distribution §5]] |
| Multi-master replication | Several servers all accept writes, replicate to each other, and resolve conflicts by rules | [[ldap-distribution-and-replication_en#4. Single-master and multi-master replication\|VI.G.09 Distribution §4]] |
| ACL, ACI | Access control rules. OpenLDAP writes them in `olcAccess`, 389 DS calls them ACIs, and AD uses security descriptors on objects | [[ldap-security_en#6. Authorization and access control\|VI.G.10 Security §6]] |
| ppolicy | The password policy based on the draft draft-behera-ldap-password-policy, covering lockout, expiry and password history | [[ldap-security_en#5. Password storage and policy\|VI.G.10 Security §5]] |
| Service account | A non-personal account used by an application or system, usually read-only | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI.G.17 App Integration §2]] |

## 4. Groups and identifiers

| Term | Meaning | Explained in |
|---|---|---|
| memberOf | An attribute on the user entry that lists the user's groups in reverse; generated by the server and holding direct groups only | [[ldap-users-and-groups_en#3. Finding a user's groups\|VI.G.16 Users and Groups §3]] |
| Nested group | A group whose members include other groups; it must be expanded recursively to get all members | [[ldap-users-and-groups_en#5. Nested groups\|VI.G.16 Users and Groups §5]] |
| entryUUID, objectGUID | The permanent unique ID of an entry, unchanged by renames and moves; the former is a standard attribute, the latter is AD's | [[ldap-users-and-groups_en#7. A permanent ID for each user\|VI.G.16 Users and Groups §7]] |

## 5. Windows and Active Directory

| Term | Meaning | Explained in |
|---|---|---|
| Domain controller (DC) | A server running AD, which provides LDAP, Kerberos and DNS at the same time | [[ldap-kerberos_en#2. One server with two roles\|VI.G.24 Kerberos §2]] |
| Global Catalog (GC) | An AD server that holds some of the attributes of every object in the whole forest; ports 3268 and 3269 | [[ldap-distribution-and-replication_en#3. Active Directory partitions and the Global Catalog\|VI.G.09 Distribution §3]] |
| UPN, sAMAccountName | AD's two login names: the form `zhangsan@corp.example.com`, and the traditional login name of at most 20 characters | [[ldap-users-and-groups_en#9. Active Directory and OpenLDAP compared\|VI.G.16 Users and Groups §9]] |
| SID, SPN | The Windows security identifier (`objectSid`); the service principal name, which Kerberos uses to find the account a service belongs to | [[ldap-users-and-groups_en#7. A permanent ID for each user\|VI.G.16 Users and Groups §7]], [[ldap-kerberos_en#5. Troubleshooting\|VI.G.24 Kerberos §5]] |
| Primary group | An AD user's default group (`primaryGroupID`, usually Domain Users), which does not appear in `memberOf` | [[ldap-users-and-groups_en#6. The AD primary group trap\|VI.G.16 Users and Groups §6]] |

## 6. Linux, network and federation

| Term | Meaning | Explained in |
|---|---|---|
| Kerberos, KDC | A ticket-based authentication protocol, and the key distribution center that issues the tickets | [[ldap-kerberos_en#1. Tickets instead of passwords\|VI.G.24 Kerberos §1]] |
| SSSD | The Linux system service that connects to LDAP, Kerberos and AD, with caching and offline login | [[ldap-linux-integration_en#3. What SSSD does\|VI.G.25 Linux §3]] |
| NSS, PAM | Linux's name service switch, which looks up users and groups, and its pluggable authentication modules | [[ldap-linux-integration_en#3. What SSSD does\|VI.G.25 Linux §3]] |
| RADIUS | The authentication protocol of network devices, common for VPN and for 802.1X authentication on Wi-Fi | [[ldap-use-cases_en#4. Network access through RADIUS\|VI.G.21 Use Cases §4]] |
| IdP | Identity provider: authenticates users and issues assertions or tokens to applications, for example Keycloak, Entra ID and Okta | [[ldap-identity-providers_en#1. How an IdP uses LDAP\|VI.G.23 Identity Providers §1]] |
| SP, RP | An application that takes part in single sign-on: a service provider in SAML, a relying party in OIDC | [[ldap-identity-providers_en#1. How an IdP uses LDAP\|VI.G.23 Identity Providers §1]] |
| SAML 2.0 | A web single sign-on standard based on XML assertions, published in 2005 | [[ldap-identity-ecosystem_en#2. Which protocol does what\|VI.G.22 Identity Ecosystem §2]] |
| OIDC | An identity layer on top of OAuth 2.0 that uses an ID token in JSON, published in 2014 | [[ldap-identity-ecosystem_en#2. Which protocol does what\|VI.G.22 Identity Ecosystem §2]] |
| SCIM 2.0 | A provisioning standard for creating, updating and deleting accounts with REST and JSON, published in 2015 (RFC 7643, 7644) | [[ldap-provisioning-and-scim_en#3. A SCIM request\|VI.G.27 Provisioning and SCIM §3]] |
| JIT provisioning | The application creates an account automatically the first time a user logs in | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI.G.17 App Integration §2]] |
