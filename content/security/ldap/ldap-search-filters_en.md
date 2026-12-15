---
title: "VI-G-14 LDAP Search Filters"
permalink: ldap/ldap_search_filters_en
---

[[ldap-search-filters_zh|VI-G-14 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

A **filter** is how you tell LDAP what you're looking for, written in brackets with the "and"/"or"/"not" coming first. Anything a user types must be made safe (**escaped**) before it goes into one. This page covers how filters are written, the special patterns Active Directory (AD) needs, the escaping rules, what an attack through a filter (filter injection) looks like with real inputs, and the mistakes people make most often.

## 1. Filter syntax

Filters (RFC 4515) are always wrapped in brackets, and the "and", "or" or "not" comes first: write `&`, then each condition in turn. Put no spaces between conditions and no extra spaces inside the brackets.

| Form | Meaning | Example |
|---|---|---|
| `(a=v)` | Equal to | `(uid=zhangsan)` |
| `(a=*)` | Has the attribute | `(mail=*)` |
| `(a=start*middle*end)` | Part of the text; `*` stands for "anything" | `(cn=张*)` |
| `(a>=v)`, `(a<=v)` | Greater than or equal, less than or equal; there's no `>` or `<` | `(modifyTimestamp>=20261201000000Z)` |
| `(a~=v)` | Roughly matches; every server does it differently, so use it sparingly | `(cn~=zhangsan)` |
| `(&(…)(…))` | And | `(&(objectClass=inetOrgPerson)(departmentNumber=研发))` |
| `(\|(…)(…))` | Or | `(\|(uid=zhangsan)(mail=zhangsan@example.com))` |
| `(!(…))` | Not | `(!(employeeType=外包))` |
| `(a:rule:=v)` | Extensible match, which names a special comparison rule | See the AD patterns in §2 |

A filter is a tree with the "and"/"or"/"not" at the branches. This is `(&(objectClass=inetOrgPerson)(!(employeeType=外包)))`, which finds everyone who isn't a contractor (外包 means contractor):

```mermaid
flowchart TB
  AND["and: &"] --> C1["(objectClass=inetOrgPerson)"]
  AND --> NOT["not: !"]
  NOT --> C2["(employeeType=外包)"]
```

More filters, with their results on real data, are in [[ldap-sample-directory_en#4. Searches to try|VI-G-11 Sample Directory §4]]. Which filters an index can speed up is in [[ldap-storage-and-indexing_en#2. Index types|VI-G-08 Storage §2]].

## 2. Active Directory idioms

| Goal | Filter | Note |
|---|---|---|
| People only, no computer accounts | `(&(objectCategory=person)(objectClass=user))` | The faster form is `(sAMAccountType=805306368)` |
| Leave out switched-off accounts | `(!(userAccountControl:1.2.840.113556.1.4.803:=2))` | Rule 803 checks single on/off switches (bits) in a number; bit 2 marks a switched-off account |
| Membership including groups inside groups | `(memberOf:1.2.840.113556.1.4.1941:=CN=engineering,OU=Groups,DC=corp,DC=example,DC=com)` | Rule 1941 makes the server follow groups inside groups ([[ldap-users-and-groups_en#5. Nested groups\|VI-G-15 Users and Groups §5]]) |

## 3. Escaping values

Five characters have to be escaped (written in a safe coded form) inside a filter value:

| Character | Write it as |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

These are the filter rules (RFC 4515). They're different from the DN escaping rules (RFC 4514, see [[ldap-data-model_en#5. Rules for working with DNs|VI-G-12 Data Model §5]]), and you mustn't mix them up. When a DN goes into a filter, as in `(member=<user DN>)`, escape it again with the filter rules.

Every programming language has a ready-made function:

| Library | How to escape |
|---|---|
| Python ldap3 | `escape_filter_chars` |
| Go go-ldap | `ldap.EscapeFilter` |
| Spring | The `{0}` placeholder escapes by itself |

## 4. Filter injection

Say the login code builds its filter by gluing text together: `(&(objectClass=inetOrgPerson)(uid=` + user name + `))`. Here's what happens to four different user names in the [[ldap-sample-directory_en|VI-G-11 example directory]], with and without escaping:

| Typed user name | Filter without escaping | Result | Filter after escaping | Result |
|---|---|---|---|---|
| `zhangsan` | `(&(objectClass=inetOrgPerson)(uid=zhangsan))` | 1 entry (zhangsan): the application goes on to log in as this DN | Unchanged | The same |
| `*` | `(&(objectClass=inetOrgPerson)(uid=*))` | 3 entries (zhangsan, lisi, wangwu): should be refused, but the query has already been changed | `(&(objectClass=inetOrgPerson)(uid=\2a))` | 0 entries: treated as "no such user" |
| `zhang*` | `(&(objectClass=inetOrgPerson)(uid=zhang*))` | 1 entry (zhangsan): the application goes on to log in as this DN | `(&(objectClass=inetOrgPerson)(uid=zhang\2a))` | 0 entries: treated as "no such user" |
| `*)(departmentNumber=研发` | `(&(objectClass=inetOrgPerson)(uid=*)(departmentNumber=研发))` | 2 entries (zhangsan, lisi): should be refused, but the query has already been changed | `(&(objectClass=inetOrgPerson)(uid=\2a\29\28departmentNumber=研发))` | 0 entries: treated as "no such user" |

What an attacker gets without escaping:

- `zhang*` "finds" zhangsan from just the first few letters, so an attacker can guess account names one letter at a time.
- An input such as `*)(departmentNumber=研发` lets them poke at other attributes (研发 is the R&D department).
- An even worse old pattern puts the password into the filter too, `(&(uid=…)(userPassword=…))`. Typing `*` then skips the password check completely. Never write this.

The defense is to escape with the library function and insist on exactly one result ([[ldap-app-integration_en#2. The search-then-bind login flow|VI-G-16 App Integration §2]]).

## 5. Common syntax errors

A badly written filter makes the server return a filter error. These are the most common mistakes:

| Mistake | Example | What to fix |
|---|---|---|
| Missing brackets | `uid=zhangsan` | Every filter starts with `(` and each condition ends with `)`, as in `(uid=zhangsan)` |
| No comparison sign | `(uid)` | A condition needs a sign such as `=`, as in `(uid=zhangsan)` |
| Invalid attribute name | `( uid=zhangsan)` | Attribute names start with a letter; don't put extra spaces inside the brackets |
| `(` inside a value | `(cn=a(b)` | Write `(` in a value as `\28` |
| A wildcard with another operator | `(cn>=张*)` | Only `=` works with the `*` wildcard |
| A broken escape | `(cn=\zz)` | A backslash must be followed by two hexadecimal digits (0–9, a–f), for example `\2a` |
| An empty `&` or `\|` | `(&)` | `&` and `\|` need at least one `(…)` condition after them |
| An empty filter | | The filter can't be empty |
| Text after the end | `(uid=a))` | Nothing may come after the last closing bracket |
