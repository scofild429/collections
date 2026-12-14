---
title: "VI.G.15 LDAP Search Filters and Escaping"
permalink: ldap/ldap_search_filters_en
---

[[ldap-search-filters_zh|VI.G.15 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

A filter is a prefix expression wrapped in parentheses, and any user input must be escaped before it goes into one. This note covers the filter syntax, the idioms that Active Directory (AD) needs, the escaping rules, what filter injection looks like with real inputs, and the syntax errors people make most often.

## 1. Filter syntax

Filters (RFC 4515) are always wrapped in parentheses, and the logical operator comes first: write `&`, then each condition in turn. Put no spaces between conditions and no extra spaces inside the parentheses.

| Form | Meaning | Example |
|---|---|---|
| `(a=v)` | Equal to | `(uid=zhangsan)` |
| `(a=*)` | Has the attribute | `(mail=*)` |
| `(a=start*middle*end)` | Substring; `*` is a wildcard | `(cn=张*)` |
| `(a>=v)`, `(a<=v)` | Greater than or equal, less than or equal; there is no `>` or `<` | `(modifyTimestamp>=20261201000000Z)` |
| `(a~=v)` | Approximate match; each server implements it differently, so use it sparingly | `(cn~=zhangsan)` |
| `(&(…)(…))` | And | `(&(objectClass=inetOrgPerson)(departmentNumber=研发))` |
| `(\|(…)(…))` | Or | `(\|(uid=zhangsan)(mail=zhangsan@example.com))` |
| `(!(…))` | Not | `(!(employeeType=外包))` |
| `(a:rule:=v)` | Extensible match, which names a matching rule | See the AD idioms in §2 |

A filter is a tree with the operators at the branches. This is `(&(objectClass=inetOrgPerson)(!(employeeType=外包)))`, which finds everyone who is not a contractor (外包 means contractor):

```mermaid
flowchart TB
  AND["and: &"] --> C1["(objectClass=inetOrgPerson)"]
  AND --> NOT["not: !"]
  NOT --> C2["(employeeType=外包)"]
```

More filters, with their results on real data, are in [[ldap-sample-directory_en#4. Searches to try|VI.G.11 Sample Directory §4]]. Which filters an index can speed up is in [[ldap-storage-and-indexing_en#2. Index types|VI.G.08 Storage §2]].

## 2. Active Directory idioms

| Goal | Filter | Note |
|---|---|---|
| People only, no computer accounts | `(&(objectCategory=person)(objectClass=user))` | The faster form is `(sAMAccountType=805306368)` |
| Leave out disabled accounts | `(!(userAccountControl:1.2.840.113556.1.4.803:=2))` | Rule 803 is a bitwise AND; bit 2 marks a disabled account |
| Recursive group membership | `(memberOf:1.2.840.113556.1.4.1941:=CN=engineering,OU=Groups,DC=corp,DC=example,DC=com)` | Rule 1941 makes the server follow nested groups ([[ldap-users-and-groups_en#5. Nested groups\|VI.G.16 Users and Groups §5]]) |

## 3. Escaping values

Five characters must be escaped inside a filter value:

| Character | Write it as |
|---|---|
| `*` | `\2a` |
| `(` | `\28` |
| `)` | `\29` |
| `\` | `\5c` |
| NUL | `\00` |

These are the filter rules (RFC 4515). They differ from the DN escaping rules (RFC 4514, see [[ldap-data-model_en#5. Rules for working with DNs|VI.G.13 Data Model §5]]), and the two must not be mixed. When a DN goes into a filter, as in `(member=<user DN>)`, escape it again with the filter rules.

Every language has a ready-made function:

| Library | How to escape |
|---|---|
| Python ldap3 | `escape_filter_chars` |
| Go go-ldap | `ldap.EscapeFilter` |
| Spring | The `{0}` placeholder escapes automatically |

## 4. Filter injection

Suppose the login code builds its filter like this: `(&(objectClass=inetOrgPerson)(uid=` + user name + `))`. Here is what happens to four different user names in the [[ldap-sample-directory_en|VI.G.11 example directory]], with and without escaping:

| Typed user name | Filter without escaping | Result | Filter after escaping | Result |
|---|---|---|---|---|
| `zhangsan` | `(&(objectClass=inetOrgPerson)(uid=zhangsan))` | 1 entry (zhangsan): the application goes on to bind with this DN | Unchanged | The same |
| `*` | `(&(objectClass=inetOrgPerson)(uid=*))` | 3 entries (zhangsan, lisi, wangwu): should be refused, but the query has already been rewritten | `(&(objectClass=inetOrgPerson)(uid=\2a))` | 0 entries: treated as "no such user" |
| `zhang*` | `(&(objectClass=inetOrgPerson)(uid=zhang*))` | 1 entry (zhangsan): the application goes on to bind with this DN | `(&(objectClass=inetOrgPerson)(uid=zhang\2a))` | 0 entries: treated as "no such user" |
| `*)(departmentNumber=研发` | `(&(objectClass=inetOrgPerson)(uid=*)(departmentNumber=研发))` | 2 entries (zhangsan, lisi): should be refused, but the query has already been rewritten | `(&(objectClass=inetOrgPerson)(uid=\2a\29\28departmentNumber=研发))` | 0 entries: treated as "no such user" |

What the attacks achieve without escaping:

- `zhang*` "finds" zhangsan from a prefix alone, so an attacker can guess account names one letter at a time.
- An input such as `*)(departmentNumber=研发` probes other attributes (研发 is the R&D department).
- An even worse old pattern puts the password into the filter as well, `(&(uid=…)(userPassword=…))`. Typing `*` then bypasses authentication completely. Never write this.

The defense is to escape with the library function and to require exactly one result ([[ldap-app-integration_en#2. The search-then-bind login flow|VI.G.17 App Integration §2]]).

## 5. Common syntax errors

A malformed filter makes the server return a filter error. The mistakes below are the ones the original page's filter checker reported:

| Mistake | Example | What to fix |
|---|---|---|
| Missing parentheses | `uid=zhangsan` | Every filter starts with `(` and each condition ends with `)`, as in `(uid=zhangsan)` |
| No comparison operator | `(uid)` | A condition needs an operator, as in `(uid=zhangsan)` |
| Invalid attribute name | `( uid=zhangsan)` | Attribute names start with a letter; do not put extra spaces inside the parentheses |
| `(` inside a value | `(cn=a(b)` | Write `(` in a value as `\28` |
| A wildcard with another operator | `(cn>=张*)` | Only `=` works with the `*` wildcard |
| A broken escape | `(cn=\zz)` | A backslash must be followed by two hex digits, for example `\2a` |
| An empty `&` or `\|` | `(&)` | `&` and `\|` need at least one `(…)` condition after them |
| An empty filter | | The filter cannot be empty |
| Text after the end | `(uid=a))` | Nothing may follow the outermost closing parenthesis |
