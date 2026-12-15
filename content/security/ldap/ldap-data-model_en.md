---
title: "VI-G-12 LDAP Data Model"
permalink: ldap/ldap_data_model_en
---

[[ldap-data-model_zh|VI-G-12 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

Each record in a directory is an **entry**: a full name (**DN**) plus a set of **attributes** (name–value pairs), and its **objectClasses** decide which attributes it may have. This page explains DNs and RDNs, attributes, objectClasses, the hidden system attributes, the rules for handling DNs in code, the LDIF text format, and the attributes you'll meet most often. The examples come from [[ldap-sample-directory_en|VI-G-11 the example directory]].

## 1. DN and RDN

A DN (Distinguished Name) is an entry's unique name in the whole tree, like a full postal address. It's made of several RDNs joined by commas, written from the entry itself all the way up to the top. `uid=zhangsan,ou=People,dc=example,dc=com` reads: the entry whose uid is zhangsan, in `ou=People`, under `dc=example`, under `dc=com`.

```mermaid
flowchart TB
  C["dc=com"] --> E["dc=example"]
  E --> P["ou=People"]
  E --> G["ou=Groups"]
  P --> U["uid=zhangsan"]
  P --> L["uid=lisi"]
  classDef path fill:#0b1f4b,color:#ffffff,stroke:#0b1f4b
  class C,E,P,U path
```

Reading the dark path upward from `uid=zhangsan` gives its DN: `uid=zhangsan` + `ou=People` + `dc=example` + `dc=com`.

An RDN (Relative DN) is the leftmost part of a DN, like a house number on a street. It only has to be unique among the entries directly under the same parent. Whoever builds the tree decides which attribute makes up the RDN:

| Server | Typical user RDN | Note |
|---|---|---|
| OpenLDAP | `uid=zhangsan` | The login name |
| Active Directory | `CN=张三` | The display name, so it changes when the person's name changes |

## 2. Attributes

- **Capital letters don't matter in names.** `mail` and `Mail` are the same attribute.
- **Most attributes can hold several values.** One person can have two mail addresses, like `lisi` in the example directory.
- **Comparison rules decide how values are compared.** They come from the schema ([[ldap-schema-and-oids_en#2. Reading a schema definition|VI-G-07 Schema §2]]). Most text attributes ignore capital letters when compared.

## 3. objectClass

An objectClass is a type label on an entry, and an entry can carry several of them. Each objectClass lists the attributes an entry must have (MUST) and may have (MAY), and it can inherit from another class, the way "car" inherits everything a "vehicle" has. `inetOrgPerson` inherits from `organizationalPerson`, which inherits from `person`, so an `inetOrgPerson` entry must have the `cn` and `sn` that `person` requires.

```mermaid
flowchart BT
  IOP["inetOrgPerson<br/>STRUCTURAL"] -->|SUP| OP["organizationalPerson<br/>STRUCTURAL"]
  OP -->|SUP| P["person<br/>STRUCTURAL, MUST cn and sn"]
  P -->|SUP| T["top<br/>ABSTRACT"]
  AUX["posixAccount<br/>AUXILIARY, adds uidNumber and homeDirectory"] -->|SUP| T
```

There are three kinds of objectClass:

| Kind | Role | Examples |
|---|---|---|
| STRUCTURAL | Says what the entry *is*. Every entry has exactly one chain of structural classes. | `inetOrgPerson`, `groupOfNames` |
| AUXILIARY | Adds extra attributes to an entry, like a sticker | `posixAccount`, which adds `uidNumber` and `homeDirectory` |
| ABSTRACT | Only exists for others to inherit from | `top` |

The definitions of all attribute types and objectClasses together form the schema: see [[ldap-schema-and-oids_en|VI-G-07 Schema and OIDs]].

## 4. Operational attributes

Some attributes are kept up to date by the server itself (**operational attributes**). They don't show up in search results unless you ask: request them by name, or use the special attribute name `+` to get all of them at once ([[ldap-operations-and-search_en#3. Search parameters|VI-G-13 Operations and Search §3]]).

| Attribute | What the server keeps in it |
|---|---|
| `createTimestamp`, `modifyTimestamp` | When the entry was created and last changed |
| `entryUUID` | The entry's permanent ID ([[ldap-users-and-groups_en#7. A permanent ID for each user\|VI-G-15 Users and Groups §7]]) |
| `memberOf` | The groups the entry belongs to directly, if the feature is switched on ([[ldap-users-and-groups_en#3. Finding a user's groups\|VI-G-15 Users and Groups §3]]) |

## 5. Rules for working with DNs

- **Capitals and spaces don't matter.** `CN=Zhang San, OU=People` and `cn=zhang san,ou=people` usually name the same entry, so never compare DNs as plain text in code.
- **Special characters must be escaped.** The characters `, + " \ < > ;` in a value, a space or `#` at the start, and a space at the end all need a backslash in front (RFC 4514). In AD you often see `CN=Zhang\, San,OU=Staff,…`. Always build DNs with your library's escape function. Filters have different escaping rules ([[ldap-search-filters_en#3. Escaping values|VI-G-14 Search Filters §3]]).
- **An RDN can have several values.** `cn=张三+employeeNumber=10086` is rare but allowed.
- **DNs change.** Renaming a person, or moving them to another OU when they change department, changes the DN. Use the DN to find an entry, not as the key for your own records; for the key use `entryUUID` (`objectGUID` in AD), see [[ldap-users-and-groups_en#7. A permanent ID for each user|VI-G-15 Users and Groups §7]].

## 6. LDIF

LDIF (RFC 2849) is the plain-text format used for importing, exporting and command-line tools. Each entry is one block that starts with `dn:`, and blocks are separated by blank lines.

```text
dn: uid=zhangsan,ou=People,dc=example,dc=com
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: zhangsan
cn:: 5byg5LiJ
sn:: 5byg
givenName:: 5LiJ
mail: zhangsan@example.com
title:: 5ZCO56uv5bel56iL5biI
```

**A double colon means Base64.** LDIF only allows plain ASCII (basic English characters), so Chinese and other non-ASCII values are encoded. Run `echo 5byg5LiJ | base64 -d` in a terminal to decode one.

| Base64 | Decoded | Meaning |
|---|---|---|
| `5byg5LiJ` | 张三 | Zhang San, the full name (`cn`) |
| `5byg` | 张 | Zhang, the surname (`sn`) |
| `5LiJ` | 三 | San, the given name (`givenName`) |
| `5ZCO56uv5bel56iL5biI` | 后端工程师 | Backend engineer (`title`) |

**Long lines are wrapped.** A line that continues the one before starts with a single space. `ldapsearch -o ldif-wrap=no` turns wrapping off.

**LDIF can also describe changes.** This record replaces the job title and adds a second mail address; a line with a single `-` separates the two changes:

```text
dn: uid=zhangsan,ou=People,dc=example,dc=com
changetype: modify
replace: title
title: Tech Lead
-
add: mail
mail: san.zhang@example.com
```

All 12 entries of the example directory are listed in LDIF in [[ldap-sample-directory_en#2. All entries in LDIF|VI-G-11 Sample Directory §2]].

## 7. Common attributes

| Attribute | Full name | Meaning |
|---|---|---|
| `dc` | domainComponent | One part of a domain name, often used at the top of the tree |
| `ou` | organizationalUnitName | An organizational unit, which works like a folder |
| `cn` | commonName | The common name of a person or a group |
| `sn`, `givenName` | surname, givenName | Surname and given name |
| `uid` | userid | The login name (OpenLDAP convention) |
| `mail` | | Mail address; can have several values |
| `member`, `uniqueMember` | | The DNs of a group's members |
| `memberUid` | | The user names, not DNs, of a `posixGroup`'s members |
| `memberOf` | | The groups the entry belongs to, filled in automatically by the server from the groups' side |
| `sAMAccountName`, `userPrincipalName` | | AD login names: the short name, and the form `zhangsan@corp.example.com` |
| `entryUUID`, `objectGUID` | | An entry's unique ID that never changes (OpenLDAP, AD) |
| `userPassword`, `unicodePwd` | | Scrambled passwords (hashes), normally unreadable (OpenLDAP, AD); see [[ldap-security_en#5. Password storage and policy\|VI-G-10 Security §5]] |
