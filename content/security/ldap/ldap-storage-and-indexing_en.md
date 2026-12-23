---
title: "VI-G-08 Storage and Indexes"
permalink: ldap/ldap_storage_and_indexing_en
---

[[ldap-storage-and-indexing_zh|VI-G-08 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

An LDAP directory answers lookups fast for two reasons: it keeps its data where it can be read almost like memory, and it builds **indexes** for the searches people actually run, the way a book's index saves you reading every page. LDAP only defines how programs talk to the server, not how data is stored, so every server has its own storage engine; all of them are built for reading.

This page covers the engines, the kinds of index, and how indexes are set up.

## 1. Storage engines

| Server | Engine | Notes |
|---|---|---|
| OpenLDAP | back-mdb back end on LMDB | Maps the database file into memory and uses a B+ tree that writes changes to new copies instead of overwriting (copy-on-write). Readers never block each other, so reads cost almost nothing extra; only one writer is allowed at a time. |
| Active Directory | Windows ESE (Extensible Storage Engine) | The data lives in the domain controller's `ntds.dit` file. |
| 389 DS | Berkeley DB for a long time | Newer versions are moving to LMDB. |

LMDB was introduced by OpenLDAP in 2011 ([[ldap-implementations_en#3. The open-source lines|VI-G-04 Implementations §3]]).

## 2. Index types

Whether a search is fast mostly depends on whether its filter can use an index. A field (attribute) without an index can only be searched by reading entry after entry, which is slow on a large directory; some servers refuse such searches outright or log a warning.

| Index type | Speeds up | Example filter |
|---|---|---|
| pres (presence) | Whether the attribute exists | `(mail=*)` |
| eq (equality) | Exact matches | `(uid=zhangsan)` |
| sub (substring) | Wildcard matches | `(cn=张*)` |
| approx (approximate) | Approximate matches | `(cn~=zhang)` |

The filter syntax itself is in [[ldap-search-filters_en#1. Filter syntax|VI-G-14 Search Filters §1]].

## 3. Configuring indexes

Index settings in OpenLDAP (`cn=config`):

```text
olcDbIndex: objectClass eq
olcDbIndex: uid,mail eq,sub
olcDbIndex: member,memberOf eq
olcDbIndex: entryUUID eq
```

Active Directory (AD) marks indexed attributes in its schema with `searchFlags`, and the common attributes are indexed out of the box.

When you write an application:

- search on indexed attributes wherever you can;
- avoid wildcards that start with `*` (like looking up every word that *ends* in "-ing": the index can't help);
- ask only for the attributes you need ([[ldap-operations-and-search_en#3. Search parameters|VI-G-13 Operations and Search §3]]).
