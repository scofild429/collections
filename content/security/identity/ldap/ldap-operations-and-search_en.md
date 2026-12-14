---
title: "VI.G.14 LDAP Operations and Search"
permalink: ldap/ldap_operations_and_search_en
---

[[ldap-operations-and-search_zh|VI.G.14 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

LDAP has only a handful of operations. Bind answers "who are you?", and Search does almost all of the reading. This note lists the operations, shows where Bind fits in an application, explains every search parameter, covers size limits and paging, and decodes the result codes, including the extra detail that Active Directory (AD) hides behind code 49.

## 1. The operations

| Operation | What it does | Will your application use it? |
|---|---|---|
| Bind | Sets the identity of the current connection | Yes: to log in as the service account, and to check user passwords |
| Search | Finds entries by base, scope and filter | Yes: to find users, read attributes and look up groups |
| Compare | Checks whether an attribute has a given value | Rarely |
| Add, Delete | Creates or removes an entry | Usually not; it normally lacks the permission |
| Modify | Adds, deletes or replaces attribute values | Only for self-service profile changes |
| ModifyDN | Renames or moves an entry | Only administration tools do this |
| Extended | Extended operations such as StartTLS, Who am I (RFC 4532) and Password Modify (RFC 3062) | StartTLS for encryption; Password Modify when users change their password |
| Unbind, Abandon | Closes the connection; abandons an operation in progress | Connection management |

How these operations travel on the wire, and how controls and extended operations extend them, is in [[ldap-protocol_en|VI.G.06 The LDAP Protocol]].

## 2. Bind

After a successful Bind, every later operation on the connection runs with that identity; binding again switches the identity ([[ldap-protocol_en#3. Connection state, StartTLS and disconnects|VI.G.06 Protocol §3]]). An application binds for two different reasons:

| Bind as | Why | Detail |
|---|---|---|
| Its own service account | To search for users and groups | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI.G.17 App Integration §2]] |
| The user, with the user's DN and the password they typed | To check that password | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI.G.17 App Integration §2]] |

The bind methods (anonymous, simple, SASL), the bind names each server accepts, and the empty-password trap are covered in [[ldap-security_en#2. Authentication and bind methods|VI.G.10 Security §2]] and [[ldap-security_en#3. The empty-password trap|VI.G.10 Security §3]].

## 3. Search parameters

| Parameter | Meaning | Example |
|---|---|---|
| base | The entry where the search starts | `ou=People,dc=example,dc=com` |
| scope | `base`: only the starting entry itself; `one`: only its direct children; `sub`: the starting entry and all its descendants | `sub` |
| filter | The matching condition ([[ldap-search-filters_en\|VI.G.15 Search Filters]]) | `(uid=zhangsan)` |
| attributes | The attributes to return. None listed returns all ordinary attributes; `+` returns the operational attributes; `1.1` returns only the DN | `cn mail entryUUID` |
| sizeLimit, timeLimit | The most entries to return and the most seconds to spend; the server has its own upper limits | `2`, `10` |
| derefAliases | Whether to follow alias entries | `never` |
| controls | Extra controls, such as paging (RFC 2696) or sorting | 500 entries per page |

How each scope plays out on real data is shown in [[ldap-sample-directory_en#5. How scope changes the result|VI.G.11 Sample Directory §5]]. Searches are fastest when the filter uses indexed attributes ([[ldap-storage-and-indexing_en#2. Index types|VI.G.08 Storage §2]]).

## 4. Size limits and paging

Servers have hard limits on how much one search returns:

| Server | Limit |
|---|---|
| OpenLDAP | At most 500 entries per search by default |
| Active Directory | At most 1000 entries per page (`MaxPageSize`) |

A full read must use paging. Without it you get only the first part of the result, together with `sizeLimitExceeded` (code 4). With the paging control (RFC 2696), each page comes back with a cookie, and the client sends the same search again with that cookie until the cookie comes back empty:

```mermaid
sequenceDiagram
  participant App as Application
  participant S as LDAP server
  App->>S: Search with the paging control, page size 500
  S-->>App: Entries 1 to 500, plus a cookie
  App->>S: The same search, with the cookie
  S-->>App: Entries 501 to 1000, plus a cookie
  App->>S: The same search, with the cookie
  S-->>App: The last entries, plus an empty cookie
```

The OID of the paging control is listed in [[ldap-protocol_en#4. Controls and extended operations|VI.G.06 Protocol §4]].

## 5. Result codes

| Code | Name | Common cause |
|---|---|---|
| 0 | success | Success |
| 4 | sizeLimitExceeded | More results than the limit allows; use paging (§4) |
| 10 | referral | A search across AD domains; turn off automatic referral chasing, or use the Global Catalog ([[ldap-distribution-and-replication_en#3. Active Directory partitions and the Global Catalog\|VI.G.09 Distribution §3]]) |
| 32 | noSuchObject | The base DN is wrong, or you have no permission to see it |
| 34 | invalidDNSyntax | The DN is malformed, for example a comma that was not escaped ([[ldap-data-model_en#5. Rules for working with DNs\|VI.G.13 Data Model §5]]) |
| 49 | invalidCredentials | Wrong password, unknown user, or a locked or expired account |
| 50 | insufficientAccessRights | The service account lacks the permission |
| 53 | unwillingToPerform | The server refuses, for example to change a password over an unencrypted connection |
| -1 | Can't contact LDAP server | The client cannot connect: check the address, the port, the firewall or the TLS handshake |

## 6. Active Directory error details

AD adds a `data` code to the error message of result code 49, for example `AcceptSecurityContext error, data 52e, v4563`.

| data | Meaning |
|---|---|
| 525 | The user does not exist |
| 52e | Wrong password |
| 530 | Logon is not allowed at this time |
| 531 | Logon is not allowed from this computer |
| 532 | The password has expired |
| 533 | The account is disabled |
| 701 | The account has expired |
| 773 | The user must change the password first |
| 775 | The account is locked |

> [!warning] Keep these details out of the login page
> Write them to the log only. Always tell the user "invalid user name or password"; showing the real reason tells strangers who works at the company.
