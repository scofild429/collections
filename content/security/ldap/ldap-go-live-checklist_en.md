---
title: "VI-G-19 Go-Live Checklist"
permalink: ldap/ldap_go_live_checklist_en
---

[[ldap-go-live-checklist_zh|VI-G-19 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

Go through these traps one by one before an application that logs people in with LDAP goes live. They fall into three groups: logging in, directory data and day-to-day running. Each row says what goes wrong and how to avoid it, and links to the section with the full explanation. The numbers run through all three tables, so a review can refer to them.

## 1. Authentication

| # | Trap | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 1 | An empty password logs in | The server treats a login with no password (an unauthenticated bind) as a success | Reject empty passwords before the Bind | [[ldap-security_en#3. The empty-password trap\|VI-G-10 Security §3]] |
| 2 | Filter injection | If special characters aren't neutralized (escaped), wildcards and brackets typed into the user name change the query | Use the library's escape function, and insist on exactly one result | [[ldap-search-filters_en#4. Filter injection\|VI-G-14 Search Filters §4]] |
| 3 | Passwords sent in plain text | A simple bind straight on port 389 sends the password across the network unencrypted | Use LDAPS or StartTLS | [[ldap-security_en#4. Encryption in transit\|VI-G-10 Security §4]] |
| 4 | The certificate isn't checked | As good as no encryption: someone in between can pretend to be the LDAP server and collect passwords. Python's ldap3 doesn't check by default | Switch checking on yourself | [[ldap-security_en#4. Encryption in transit\|VI-G-10 Security §4]] |
| 5 | Error messages that say too much | Saying "no such user" and "wrong password" differently reveals who works at the company | Show users one message; put the details in the log, and never a password | [[ldap-operations-and-search_en#6. Active Directory error details\|VI-G-13 Operations and Search §6]] |

## 2. Directory data

| # | Trap | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 6 | The DN or user name used as the record's key | After a name change or a move to another department, the person becomes a "new user", or gets mixed up with someone else's history | Use `entryUUID` or `objectGUID` | [[ldap-users-and-groups_en#7. A permanent ID for each user\|VI-G-15 Users and Groups §7]] |
| 7 | Only direct groups are checked | Where the company puts groups inside groups, people get fewer permissions than they should | Find out first, then decide whether to follow the groups all the way down | [[ldap-users-and-groups_en#5. Nested groups\|VI-G-15 Users and Groups §5]] |
| 8 | The AD primary group is forgotten | Domain Users doesn't show up in `memberOf`, so permissions given through it never apply | Don't give permissions through Domain Users | [[ldap-users-and-groups_en#6. The AD primary group trap\|VI-G-15 Users and Groups §6]] |
| 9 | Results cut short | Anything past 500 or 1000 entries is cut off | Read in pages when you need everything | [[ldap-operations-and-search_en#4. Size limits and paging\|VI-G-13 Operations and Search §4]] |
| 10 | DNs compared as plain text | Differences in capitals, spaces or escaping make one person look like two | Tidy them into a standard form first, or compare permanent IDs instead | [[ldap-data-model_en#5. Rules for working with DNs\|VI-G-12 Data Model §5]] |
| 11 | Treated as holding one value | `mail`, `memberOf` and many other attributes can have several values | Treat every attribute as a list | [[ldap-data-model_en#2. Attributes\|VI-G-12 Data Model §2]] |
| 12 | Special formats | Values that aren't plain text get misread (see the table below) | Decode each format on purpose | See below |

The special formats behind trap 12:

| Format | Where it appears | Detail |
|---|---|---|
| Binary | `objectGUID`, `objectSid` | [[ldap-users-and-groups_en#7. A permanent ID for each user\|VI-G-15 Users and Groups §7]] |
| GeneralizedTime, such as `20261209083000.0Z` | One of AD's two time formats | |
| A count of 100-nanosecond steps since 1601 | AD's other time format, used by `pwdLastSet` and `accountExpires` | [[ldap-users-and-groups_en#8. Account status\|VI-G-15 Users and Groups §8]] |
| Base64 | Values with characters outside plain English (non-ASCII) in LDIF | [[ldap-data-model_en#6. LDIF\|VI-G-12 Data Model §6]] |

## 3. Operations

| # | Trap | What goes wrong | Fix | Detail |
|---|---|---|---|---|
| 13 | No time limits | When LDAP gets stuck, the login page hangs with it | Set time limits for connecting and for each operation | [[ldap-app-integration_en#6. Connections and operations\|VI-G-16 App Integration §6]] |
| 14 | No limit on login attempts | When attackers try stolen passwords in bulk (credential stuffing), real employees' accounts get locked | Limit attempts per IP address and per user name | [[ldap-app-integration_en#6. Connections and operations\|VI-G-16 App Integration §6]] |
| 15 | People who left stay logged in | Switching off the account doesn't end sessions that already exist | Limit how long a session lasts and run a scheduled sync | [[ldap-app-integration_en#5. Account lifecycle\|VI-G-16 App Integration §5]] |
| 16 | A person's own account used as the service account | When that person leaves, the application can't log in any more | Ask for a dedicated account and agree how its password gets changed | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI-G-16 App Integration §2]] |
