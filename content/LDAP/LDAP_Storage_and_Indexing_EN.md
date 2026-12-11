---
title: "LDAP Storage Engines and Indexes"
---

# LDAP Storage Engines and Indexes

中文版：[[LDAP_Storage_and_Indexing_ZH]] · Overview: [[LDAP_Overview_EN|LDAP Overview]]

Fast reads come from memory-mapped storage and from indexes built for the filters people actually use. LDAP specifies only the protocol, not how data is stored, so every server has its own storage engine; all of them are optimized for reading. This note covers the engines, the index types, and how indexes are configured.

## 1. Storage engines

| Server | Engine | Notes |
|---|---|---|
| OpenLDAP | back-mdb back end on LMDB | Maps the database file into memory and uses a copy-on-write B+ tree. Readers never lock each other, so reads cost almost nothing extra; only one writer is allowed at a time. |
| Active Directory | Windows ESE (Extensible Storage Engine) | The data lives in the domain controller's `ntds.dit` file. |
| 389 DS | Berkeley DB for a long time | Newer versions are moving to LMDB. |

LMDB was introduced by OpenLDAP in 2011 ([[LDAP_Implementations_EN#3. The open-source lines|Implementations §3]]).

## 2. Index types

Whether a search is fast depends mainly on whether its filter can use an index. An attribute without an index can only be searched by scanning entry after entry, which is slow on a large directory; some servers refuse such searches outright or log a warning.

| Index type | Speeds up | Example filter |
|---|---|---|
| pres (presence) | Whether the attribute exists | `(mail=*)` |
| eq (equality) | Exact matches | `(uid=zhangsan)` |
| sub (substring) | Wildcard matches | `(cn=张*)` |
| approx (approximate) | Approximate matches | `(cn~=zhang)` |

The filter syntax itself is in [[LDAP_Search_Filters_EN#1. Filter syntax|Search Filters §1]].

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
- request only the attributes you need ([[LDAP_Operations_and_Search_EN#3. Search parameters|Operations and Search §3]]).
