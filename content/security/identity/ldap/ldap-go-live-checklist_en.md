---
title: "VI.G.20 LDAP Go-Live Checklist"
permalink: ldap/ldap_go_live_checklist_en
---

[[ldap-go-live-checklist_zh|VI.G.20 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

Check these pitfalls one by one before an LDAP integration goes live. They fall into three groups: authentication, directory data and operations. Each row says what goes wrong and how to avoid it, and links to the section with the full explanation. The numbers run through all three tables so a review can refer to them.

## 1. Authentication

| # | Pitfall | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 1 | An empty password logs in | The server treats an unauthenticated bind as a success | Reject empty passwords before the Bind | [[ldap-security_en#3. The empty-password trap\|VI.G.10 Security §3]] |
| 2 | Filter injection | Without escaping, wildcards and parentheses in the user name rewrite the query | Use the library's escape function, and require exactly one result | [[ldap-search-filters_en#4. Filter injection\|VI.G.15 Search Filters §4]] |
| 3 | Passwords sent in plain text | A simple bind straight on port 389 sends the password across the network unencrypted | Use LDAPS or StartTLS | [[ldap-security_en#4. Encryption in transit\|VI.G.10 Security §4]] |
| 4 | The certificate is not verified | As good as no encryption: a man in the middle can pose as the LDAP server and collect passwords. Python's ldap3 does not verify by default | Turn verification on explicitly | [[ldap-security_en#4. Encryption in transit\|VI.G.10 Security §4]] |
| 5 | Error messages that say too much | Telling "no such user" apart from "wrong password" reveals who works at the company | Show one message to users; put the details in the log, and never a password | [[ldap-operations-and-search_en#6. Active Directory error details\|VI.G.14 Operations and Search §6]] |

## 2. Directory data

| # | Pitfall | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 6 | The DN or user name as primary key | After a rename or a move to another department the person becomes a "new user", or gets mixed up with someone else's history | Use `entryUUID` or `objectGUID` | [[ldap-users-and-groups_en#7. A permanent ID for each user\|VI.G.16 Users and Groups §7]] |
| 7 | Only direct groups are checked | Where the company uses nested groups, people get fewer permissions than they should | Find out first, then decide whether to expand recursively | [[ldap-users-and-groups_en#5. Nested groups\|VI.G.16 Users and Groups §5]] |
| 8 | The AD primary group is forgotten | Domain Users does not appear in `memberOf`, so permissions granted through it never apply | Do not grant permissions through Domain Users | [[ldap-users-and-groups_en#6. The AD primary group trap\|VI.G.16 Users and Groups §6]] |
| 9 | Incomplete results | Results beyond 500 or 1000 entries are cut off | Use paging for full reads | [[ldap-operations-and-search_en#4. Size limits and paging\|VI.G.14 Operations and Search §4]] |
| 10 | DNs compared as strings | Differences in case, spaces or escaping make one person look like two | Normalize first, or compare permanent IDs instead | [[ldap-data-model_en#5. Rules for working with DNs\|VI.G.13 Data Model §5]] |
| 11 | Treated as single-valued | `mail`, `memberOf` and many other attributes can have several values | Handle every attribute as a list | [[ldap-data-model_en#2. Attributes\|VI.G.13 Data Model §2]] |
| 12 | Special formats | Values that are not plain text are misread (see the table below) | Decode each format explicitly | See below |

The special formats behind pitfall 12:

| Format | Where it appears | Detail |
|---|---|---|
| Binary | `objectGUID`, `objectSid` | [[ldap-users-and-groups_en#7. A permanent ID for each user\|VI.G.16 Users and Groups §7]] |
| GeneralizedTime, such as `20261209083000.0Z` | One of AD's two time formats | |
| A count of 100-nanosecond intervals since 1601 | AD's other time format, used by `pwdLastSet` and `accountExpires` | [[ldap-users-and-groups_en#8. Account status\|VI.G.16 Users and Groups §8]] |
| Base64 | Non-ASCII values in LDIF | [[ldap-data-model_en#6. LDIF\|VI.G.13 Data Model §6]] |

## 3. Operations

| # | Pitfall | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 13 | No timeouts | When LDAP stalls, the login endpoint hangs with it | Set connection and operation timeouts | [[ldap-app-integration_en#6. Connections and operations\|VI.G.17 App Integration §6]] |
| 14 | No rate limit on the login endpoint | During a credential-stuffing attack, real employees' accounts get locked | Rate-limit by IP address and user name | [[ldap-app-integration_en#6. Connections and operations\|VI.G.17 App Integration §6]] |
| 15 | Sessions of people who left stay alive | Disabling the account does not end sessions that already exist | Limit session lifetime and run a scheduled sync | [[ldap-app-integration_en#5. Account lifecycle\|VI.G.17 App Integration §5]] |
| 16 | A personal account used as the service account | When that person leaves, the application can no longer log in | Request a dedicated account and agree on a password rotation process | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI.G.17 App Integration §2]] |
