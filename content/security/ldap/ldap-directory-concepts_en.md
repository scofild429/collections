---
title: "VI-G-02 LDAP and Directories"
permalink: ldap/ldap_directory_concepts_en
---

[[ldap-directory-concepts_zh|VI-G-02 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

A **directory** keeps the list of people and groups in one place so that every system can look them up, and **LDAP** is the standard way of talking to it. This page explains why directories exist, what LDAP is and isn't, what a directory is good at, and compares LDAP's words with the folders and files you already know. The design reasons behind these properties are in [[ldap-design-principles_en|VI-G-05 LDAP Design]].

## 1. Why a directory

In the early days every system managed its own users: the mail system had a list of users, the file server had another, the VPN a third. A new employee needed several accounts, a password change had to be made in several places, and when someone left there was always a system or two where the account got forgotten. The more systems, the more copies and the more gaps.

A directory service takes "people and groups" out of the separate systems and stores them once, in one central place, and every system looks them up there. It works like an electronic phone book: looked up all the time, changed rarely, arranged by the organization's structure, with one page per person holding a set of "attribute: value" pairs (like `mail: zhangsan@example.com`).

For systems from different makers to use the same directory, they need a standard way to talk to it. LDAP is the standard that won.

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

Without a directory, every system keeps its own accounts and someone who leaves has to be deleted several times. With a directory, one account works everywhere and is switched off once.

## 2. LDAP is a protocol, not a product

LDAP (Lightweight Directory Access Protocol) defines how a program connects to a directory server, proves who it is, and looks up and changes data. It runs over TCP. The current version is LDAPv3, written down in RFC 4510–4519 from 2006; how it got there is in [[ldap-history_en#4. LDAPv3 and its extension points|VI-G-03 History §4]].

LDAP isn't a product. Microsoft Active Directory (AD), OpenLDAP, 389 Directory Server (also the base of Red Hat Directory Server and FreeIPA), and the directory products of Oracle and Ping (ForgeRock) all speak LDAP; see [[ldap-implementations_en|VI-G-04 Implementations]]. Learn this shared language once and it still works at your next company. Products mainly differ in their schema (which attributes exist) and in a few add-ons; the differences between AD and OpenLDAP are collected in [[ldap-users-and-groups_en#9. Active Directory and OpenLDAP compared|VI-G-15 Users and Groups §9]].

The "Lightweight" in the name is compared with DAP, the much heavier protocol of the older X.500 directory. DN, objectClass and short forms such as cn, ou and dc all come from X.500, which is why they look a bit old-fashioned; the background is in [[ldap-history_en#2. X.500 and the data model LDAP inherited|VI-G-03 History §2]].

## 3. What a directory is good at

Think of the directory as the company's electronic phone book: read far more often than it's written, arranged as a tree, each record a set of "attribute: value" pairs.

| Good at | Not good at |
|---|---|
| Finding people quickly by conditions | All-or-nothing groups of changes (transactions) |
| Checking passwords | Queries that combine records from different lists (joins) |
| Copying itself between many servers | Data that changes all the time, or bulky business data ([[ldap-use-cases_en#6. What not to put in LDAP\|VI-G-20 Use Cases §6]]) |

LDAP can't combine lists in one query (it has no join). "Which groups is this person in?" is answered either by a back-pointing attribute on the person or by a second query ([[ldap-users-and-groups_en#3. Finding a user's groups|VI-G-15 Users and Groups §3]]). Why the design makes these trade-offs is explained in [[ldap-design-principles_en#2. A directory is not a database|VI-G-05 Design §2]].

A company's LDAP usually does several jobs at once: it's the one source of employee accounts and passwords, it holds departments and permission groups, it fills the mail address book, it controls logins to Linux servers, and it gives one login for the internal systems. Your application is just one more reader. The full list of uses is in [[ldap-use-cases_en|VI-G-20 What Directories Are Used For]].

## 4. A file-system analogy

| File system | LDAP | Example |
|---|---|---|
| File or folder | Entry | An employee, a group, a department |
| Full path `/home/zhangsan` | DN | `uid=zhangsan,ou=People,dc=example,dc=com` |
| File name | RDN | `uid=zhangsan` |
| File contents | Attributes, most of which can hold several values | `mail: zhangsan@example.com` |
| File type | objectClass | `inetOrgPerson` requires `cn` and `sn` |
| Root directory `/` | Suffix, often used as the Base DN | `dc=example,dc=com` |
| The `find` command | Search | starting point (base) + depth (scope) + filter |
| File permissions | Access control (ACL) | The service account may only read; nobody can read passwords |

The order is backwards: a path is written from the top down to the file, a DN from the entry up to the top, just like a domain name or an email address.

Where each row is explained: entries, DNs, RDNs, attributes and objectClass in [[ldap-data-model_en|VI-G-12 Data Model]]; Search in [[ldap-operations-and-search_en#3. Search parameters|VI-G-13 Operations and Search §3]]; access control in [[ldap-security_en#6. Authorization and access control|VI-G-10 Security §6]].
