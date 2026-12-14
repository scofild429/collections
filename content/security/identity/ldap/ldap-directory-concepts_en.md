---
title: "VI.G.02 What LDAP and a Directory Are"
permalink: ldap/ldap_directory_concepts_en
---

[[ldap-directory-concepts_zh|VI.G.02 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

A directory keeps people and groups in one place so that every system can look them up, and LDAP is the standard protocol for doing so. This note explains why directories exist, what LDAP is and is not, what a directory is good at, and maps LDAP's vocabulary onto a file system. The design reasons behind these properties are in [[ldap-design-principles_en|VI.G.05 LDAP Design]].

## 1. Why a directory

In the early days every system managed its own users: the mail system had a user table, the file server had another, the VPN a third. A new employee needed several accounts, a password change had to be made in several places, and when someone left there was always a system or two where the account was forgotten. The more systems, the worse the duplication and the omissions.

A directory service takes "people and groups" out of the individual systems and stores them once, centrally, and every system looks them up there. It works like an electronic phone book: consulted constantly, changed rarely, arranged by the organization's hierarchy, with one page per person holding a set of "attribute: value" pairs.

For systems from different vendors to use the same directory, they need a standard access protocol. LDAP is the standard that won.

```mermaid
flowchart LR
  subgraph BEFORE["Without a directory"]
    direction TB
    M1["Mail<br/>own account table"]
    V1["VPN<br/>own account table"]
    W1["Wiki<br/>own account table"]
    C1["Code repository<br/>own account table"]
  end
  subgraph AFTER["With a directory"]
    direction TB
    M2["Mail"] --> DIR[("Directory<br/>LDAP / AD")]
    V2["VPN"] --> DIR
    W2["Wiki"] --> DIR
    C2["Code repository"] --> DIR
  end
  BEFORE ~~~ AFTER
```

Without a directory, every system keeps its own accounts and a departing employee has to be deleted several times. With a directory, one account works everywhere and is disabled once.

## 2. LDAP is a protocol, not a product

LDAP (Lightweight Directory Access Protocol) defines how a client connects to a directory server, authenticates, and queries and modifies data. It runs over TCP. The current version is LDAPv3, specified in RFC 4510–4519 from 2006; how it got there is in [[ldap-history_en#4. LDAPv3 and its extension points|VI.G.03 History §4]].

LDAP is not a product. Microsoft Active Directory (AD), OpenLDAP, 389 Directory Server (also the base of Red Hat Directory Server and FreeIPA), and the directory products of Oracle and Ping (ForgeRock) all speak LDAP; see [[ldap-implementations_en|VI.G.04 Implementations]]. Learn this common language once and it still works at your next company. Products differ mainly in their schema (which attributes exist) and in a few extensions; the differences between AD and OpenLDAP are collected in [[ldap-users-and-groups_en#9. Active Directory and OpenLDAP compared|VI.G.16 Users and Groups §9]].

The "Lightweight" in the name is relative to DAP, the access protocol of the X.500 directory. DN, objectClass and abbreviations such as cn, ou and dc all come from X.500, which is why they look a little old-fashioned; the background is in [[ldap-history_en#2. X.500 and the data model LDAP inherited|VI.G.03 History §2]].

## 3. What a directory is good at

Think of the directory as the company's electronic phone book: read far more often than it is written, organized as a hierarchy, each record a set of "attribute: value" pairs.

| Good at | Not good at |
|---|---|
| Finding people quickly by conditions | Transactions |
| Checking passwords | Queries that join records |
| Replicating between many servers | Data that changes all the time, or bulky business data ([[ldap-use-cases_en#6. What not to put in LDAP\|VI.G.21 Use Cases §6]]) |

LDAP has no join. "Which groups is this person in?" is answered either by a reverse attribute or by a second query ([[ldap-users-and-groups_en#3. Finding a user's groups|VI.G.16 Users and Groups §3]]). Why the design makes these trade-offs is explained in [[ldap-design-principles_en#2. A directory is not a database|VI.G.05 Design §2]].

A company's LDAP usually does several jobs at once: it is the single source of employee accounts and passwords, it holds departments and permission groups, it feeds the mail address book, it controls logins to Linux servers, and it provides one login for the internal systems. Your application is simply one more reader. The full list of uses is in [[ldap-use-cases_en|VI.G.21 What Directories Are Used For]].

## 4. A file-system analogy

| File system | LDAP | Example |
|---|---|---|
| File or folder | Entry | An employee, a group, a department |
| Full path `/home/zhangsan` | DN | `uid=zhangsan,ou=People,dc=example,dc=com` |
| File name | RDN | `uid=zhangsan` |
| File contents | Attributes, most of which can hold several values | `mail: zhangsan@example.com` |
| File type | objectClass | `inetOrgPerson` requires `cn` and `sn` |
| Root directory `/` | Suffix, often used as the Base DN | `dc=example,dc=com` |
| The `find` command | Search | base + scope + filter |
| File permissions | Access control (ACL) | The service account may only read; passwords cannot be read |

The order is reversed: a path is written from the root to the leaf, a DN from the leaf to the root, just like a domain name or an e-mail address.

Where each row is explained: entries, DNs, RDNs, attributes and objectClass in [[ldap-data-model_en|VI.G.13 Data Model]]; Search in [[ldap-operations-and-search_en#3. Search parameters|VI.G.14 Operations and Search §3]]; access control in [[ldap-security_en#6. Authorization and access control|VI.G.10 Security §6]].
