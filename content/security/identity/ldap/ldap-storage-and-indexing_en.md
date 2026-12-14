---
title: "VI.G.08 LDAP Storage Engines and Indexes"
permalink: ldap/ldap_storage_and_indexing_en
---

[[ldap-storage-and-indexing_zh|VI.G.08 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

Fast reads come from memory-mapped storage and from indexes built for the filters people actually use. LDAP specifies only the protocol, not how data is stored, so every server has its own storage engine; all of them are optimized for reading. This note covers the engines, the index types, and how indexes are configured.

## 1. Storage engines

| Server | Engine | Notes |
|---|---|---|
| OpenLDAP | back-mdb back end on LMDB | Maps the database file into memory and uses a copy-on-write B+ tree. Readers never lock each other, so reads cost almost nothing extra; only one writer is allowed at a time. |
| Active Directory | Windows ESE (Extensible Storage Engine) | The data lives in the domain controller's `ntds.dit` file. |
| 389 DS | Berkeley DB for a long time | Newer versions are moving to LMDB. |

LMDB was introduced by OpenLDAP in 2011 ([[ldap-implementations_en#3. The open-source lines|VI.G.04 Implementations §3]]).

## 2. Index types

Whether a search is fast depends mainly on whether its filter can use an index. An attribute without an index can only be searched by scanning entry after entry, which is slow on a large directory; some servers refuse such searches outright or log a warning.

| Index type | Speeds up | Example filter |
|---|---|---|
| pres (presence) | Whether the attribute exists | `(mail=*)` |
| eq (equality) | Exact matches | `(uid=zhangsan)` |
| sub (substring) | Wildcard matches | `(cn=张*)` |
| approx (approximate) | Approximate matches | `(cn~=zhang)` |

The filter syntax itself is in [[ldap-search-filters_en#1. Filter syntax|VI.G.15 Search Filters §1]].

## 3. Configuring indexes

An index configuration in OpenLDAP (`cn=config`):

```text
olcDbIndex: objectClass eq
olcDbIndex: uid,mail eq,sub
olcDbIndex: member,memberOf eq
olcDbIndex: entryUUID eq
```

AD marks indexed attributes in the schema with `searchFlags`, and the common attributes are indexed by default.

When writing an application:

- filter on indexed attributes wherever possible;
- avoid wildcards that start with `*`;
- request only the attributes you need ([[ldap-operations-and-search_en#3. Search parameters|VI.G.14 Operations and Search §3]]).
