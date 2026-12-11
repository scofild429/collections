---
title: "LDAP Go-Live Checklist"
---

# LDAP Go-Live Checklist

中文版：[[LDAP_Go_Live_Checklist_ZH]] · Overview: [[LDAP_Overview_EN|LDAP Overview]]

Check these pitfalls one by one before an LDAP integration goes live. They fall into three groups: authentication, directory data and operations. Each row says what goes wrong and how to avoid it, and links to the section with the full explanation. The numbers run through all three tables so a review can refer to them.

## 1. Authentication

| # | Pitfall | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 1 | An empty password logs in | The server treats an unauthenticated bind as a success | Reject empty passwords before the Bind | [[LDAP_Security_EN#3. The empty-password trap\|Security §3]] |
| 2 | Filter injection | Without escaping, wildcards and parentheses in the user name rewrite the query | Use the library's escape function, and require exactly one result | [[LDAP_Search_Filters_EN#4. Filter injection\|Search Filters §4]] |
| 3 | Passwords sent in plain text | A simple bind straight on port 389 sends the password across the network unencrypted | Use LDAPS or StartTLS | [[LDAP_Security_EN#4. Encryption in transit\|Security §4]] |
| 4 | The certificate is not verified | As good as no encryption: a man in the middle can pose as the LDAP server and collect passwords. Python's ldap3 does not verify by default | Turn verification on explicitly | [[LDAP_Security_EN#4. Encryption in transit\|Security §4]] |
| 5 | Error messages that say too much | Telling "no such user" apart from "wrong password" reveals who works at the company | Show one message to users; put the details in the log, and never a password | [[LDAP_Operations_and_Search_EN#6. Active Directory error details\|Operations and Search §6]] |

## 2. Directory data

| # | Pitfall | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 6 | The DN or user name as primary key | After a rename or a move to another department the person becomes a "new user", or gets mixed up with someone else's history | Use `entryUUID` or `objectGUID` | [[LDAP_Users_and_Groups_EN#7. A permanent ID for each user\|Users and Groups §7]] |
| 7 | Only direct groups are checked | Where the company uses nested groups, people get fewer permissions than they should | Find out first, then decide whether to expand recursively | [[LDAP_Users_and_Groups_EN#5. Nested groups\|Users and Groups §5]] |
| 8 | The AD primary group is forgotten | Domain Users does not appear in `memberOf`, so permissions granted through it never apply | Do not grant permissions through Domain Users | [[LDAP_Users_and_Groups_EN#6. The AD primary group trap\|Users and Groups §6]] |
| 9 | Incomplete results | Results beyond 500 or 1000 entries are cut off | Use paging for full reads | [[LDAP_Operations_and_Search_EN#4. Size limits and paging\|Operations and Search §4]] |
| 10 | DNs compared as strings | Differences in case, spaces or escaping make one person look like two | Normalize first, or compare permanent IDs instead | [[LDAP_Data_Model_EN#5. Rules for working with DNs\|Data Model §5]] |
| 11 | Treated as single-valued | `mail`, `memberOf` and many other attributes can have several values | Handle every attribute as a list | [[LDAP_Data_Model_EN#2. Attributes\|Data Model §2]] |
| 12 | Special formats | Values that are not plain text are misread (see the table below) | Decode each format explicitly | See below |

The special formats behind pitfall 12:

| Format | Where it appears | Detail |
|---|---|---|
| Binary | `objectGUID`, `objectSid` | [[LDAP_Users_and_Groups_EN#7. A permanent ID for each user\|Users and Groups §7]] |
| GeneralizedTime, such as `20261209083000.0Z` | One of AD's two time formats | |
| A count of 100-nanosecond intervals since 1601 | AD's other time format, used by `pwdLastSet` and `accountExpires` | [[LDAP_Users_and_Groups_EN#8. Account status\|Users and Groups §8]] |
| Base64 | Non-ASCII values in LDIF | [[LDAP_Data_Model_EN#6. LDIF\|Data Model §6]] |

## 3. Operations

| # | Pitfall | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 13 | No timeouts | When LDAP stalls, the login endpoint hangs with it | Set connection and operation timeouts | [[LDAP_App_Integration_EN#6. Connections and operations\|App Integration §6]] |
| 14 | No rate limit on the login endpoint | During a credential-stuffing attack, real employees' accounts get locked | Rate-limit by IP address and user name | [[LDAP_App_Integration_EN#6. Connections and operations\|App Integration §6]] |
| 15 | Sessions of people who left stay alive | Disabling the account does not end sessions that already exist | Limit session lifetime and run a scheduled sync | [[LDAP_App_Integration_EN#5. Account lifecycle\|App Integration §5]] |
| 16 | A personal account used as the service account | When that person leaves, the application can no longer log in | Request a dedicated account and agree on a password rotation process | [[LDAP_App_Integration_EN#2. The search-then-bind login flow\|App Integration §2]] |
