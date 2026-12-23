---
title: "VI-G-15 Users and Groups"
permalink: ldap/ldap_users_and_groups_en
---

[[ldap-users-and-groups_zh|VI-G-15 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

Being in a group is a pointer, not a place in the tree. That's the point that confuses beginners most, and the rest follows from it: how to find someone's groups, the kinds of group you'll meet, groups inside groups, the primary-group trap in Active Directory (AD), which attribute to use as a user's ID that never changes, and how to read account status. The page ends with AD and OpenLDAP side by side. The examples use [[ldap-sample-directory_en|VI-G-11 the example directory]].

## 1. OUs place entries and groups grant access

| | Organizational unit (OU) | Group |
|---|---|---|
| Decides | Where an entry sits, like a folder | What an entry belongs to |
| Per entry | An entry sits in exactly one OU | A person can be in many groups at once |
| Use it for | Limiting which entries a search can reach | Deciding what someone may do |
| Keep in mind | OUs follow the company's departments, which get reorganized often | A member's entry stays under `ou=People` whatever groups they join |

Using an OU to limit "who can be found" is fine. "What they may do" should always come from groups. Think of an OU as which office someone sits in, and a group as which keys they carry.

## 2. Membership is a reference

Membership is stored as attribute values: a group entry's `member` attribute holds the full DNs of its members. In the other direction, many servers keep a `memberOf` attribute on the user entry that lists the groups the user belongs to directly. The server fills it in from the groups' `member` values; you don't need to, and usually can't, change it yourself.

```mermaid
flowchart LR
  subgraph GROUPS["ou=Groups"]
    ENG["cn=engineering<br/>member: cn=developers,…<br/>member: cn=ops,…"]
    DEV["cn=developers<br/>member: uid=zhangsan,…<br/>member: uid=lisi,…"]
  end
  subgraph PEOPLE["ou=People"]
    ZS["uid=zhangsan<br/>memberOf: cn=developers,…"]
  end
  ENG -- member --> DEV
  DEV -- member --> ZS
  ZS -. "memberOf, generated in reverse" .-> DEV
  ENG == "indirect membership: needs recursion" ==> ZS
  linkStyle 3 stroke:#d6336c,stroke-width:3px
```

The solid arrows are `member` values, which hold the members' DNs. The dashed arrow is `memberOf`, which the server works out from `member`; it only lists direct groups. Zhang San belongs to engineering only indirectly, through developers (the thick pink arrow). That level only shows up if you follow the groups all the way down, or with AD's special rule for that (§5).

## 3. Finding a user's groups

There are two ways, and both only give the groups the user belongs to directly:

| Method | How | Requirement |
|---|---|---|
| Read `memberOf` on the user entry | A single query | The server must provide the attribute (see below) |
| Search the groups' branch | `(&(objectClass=groupOfNames)(member=<user DN>))` | Works on any server, as long as the service account can read the groups |

Where `memberOf` comes from:

| Server | memberOf |
|---|---|
| Active Directory | Built in |
| OpenLDAP | Not there by default. An administrator has to switch on the memberof overlay (add-on); newer versions recommend the dynlist overlay for this instead |
| 389 DS | The MemberOf plugin |
| FreeIPA | There by default |

Ask the administrator whether `memberOf` is available. If it is, use the first method; if not, use the second. A user DN put into a filter must be escaped with the filter rules ([[ldap-search-filters_en#3. Escaping values|VI-G-14 Search Filters §3]]). Both methods are run on real data in [[ldap-sample-directory_en#4. Searches to try|VI-G-11 Sample Directory §4]].

## 4. Five kinds of group

| Kind | objectClass | Member attribute | What it stores | Finding someone's groups | Note |
|---|---|---|---|---|---|
| Standard fixed-list group | `groupOfNames` | `member` | The members' full DNs | `(member=<user DN>)` | Needs at least one member (MUST), so you can't create an empty group |
| Unique-name group | `groupOfUniqueNames` | `uniqueMember` | Member DNs, optionally with a `#'…'B` ending | `(uniqueMember=<user DN>)` | Common in older systems |
| POSIX group | `posixGroup` | `memberUid` | User names, not DNs | `(memberUid=zhangsan)` | Used by Linux and carries a `gidNumber` ([[ldap-linux-integration_en#1. POSIX attributes on the user entry\|VI-G-24 Linux §1]]); breaks when a user's name changes |
| AD group | `group` | `member` | Member DNs | Read `memberOf`, or `(member=<user DN>)` | `groupType` tells permission (security) groups and mailing (distribution) groups apart |
| Dynamic group | `groupOfURLs` | `memberURL` | An LDAP URL; members are worked out from its condition | Depends on whether the server supports it | AD doesn't support it |

## 5. Nested groups

Zhang San is in developers, and developers is in engineering, so Zhang San belongs to engineering indirectly. Neither method in §3 sees that level.

| Server | How to follow groups inside groups |
|---|---|
| Active Directory | Ask with the matching rule `1.2.840.113556.1.4.1941`, or read the user's `tokenGroups` |
| Other servers | The application follows the levels itself, as in the diagram below |

**The matching rule** (LDAP_MATCHING_RULE_IN_CHAIN) makes the server follow the chain all the way down. You can ask it two questions:

| Question | Search from | Filter |
|---|---|---|
| Which groups does this user belong to? | The groups' branch | `(member:1.2.840.113556.1.4.1941:=<user DN>)` |
| Does this user belong to that group? | The user's DN, scope `base` | `(memberOf:1.2.840.113556.1.4.1941:=<group DN>)` |

These queries are slow in large directories, so keep the results for a while.

**`tokenGroups`** is the other way. The server builds it on request, and only returns it when the user entry is read with scope `base`. It holds the security IDs (SIDs) of all the user's permission groups, including groups inside groups and the primary group. Your application then has to turn those SIDs back into groups.

Following groups inside groups in the application:

```mermaid
flowchart TD
  S["Start with the user's direct groups (§3)"] --> Q{"Any group not yet visited?"}
  Q -- "yes" --> F["Search for the groups that list it<br/>in their member attribute"]
  F --> A["Mark it visited and add any new groups<br/>stop at the depth limit"]
  A --> Q
  Q -- "no" --> D["All groups, nesting included"]
```

Remembering the groups already visited stops endless loops, and the depth limit caps the work. First ask whether the company puts groups inside groups at all; if it doesn't, don't build this.

## 6. The AD primary group trap

> [!warning] Domain Users is invisible to the usual queries
> Every AD user has a primary group (`primaryGroupID`, by default 513, which is Domain Users). This link isn't written in the user's `memberOf` or in the group's `member`, so none of the methods above finds it. Don't give permissions based on Domain Users. If you really need it, read `tokenGroups` (§5).

## 7. A permanent ID for each user

| Server | Attribute | Note |
|---|---|---|
| OpenLDAP and others | `entryUUID` | RFC 4530, a UUID string. It's a hidden system attribute, so ask for it by name ([[ldap-data-model_en#4. Operational attributes\|VI-G-12 Data Model §4]]) |
| Active Directory | `objectGUID` | 16 bytes of binary. To turn it into the usual GUID text, reverse the byte order of the first three groups |
| Active Directory | `objectSid` | The Windows security ID; it changes when the account moves to another domain |
| 389 DS, RHDS | `nsUniqueId` | A unique ID generated by the server |
| FreeIPA | `ipaUniqueID` | A unique ID generated by the server |

An example of the `objectGUID` byte order:

| | Group 1 | Group 2 | Group 3 | Groups 4 and 5 |
|---|---|---|---|---|
| Raw bytes from LDAP | `79 66 9e 7c` | `25 74` | `de 40` | `94 4b e0 7f c1 f9 0a e7` |
| GUID string | `7c9e6679` | `7425` | `40de` | `944b-e07fc1f90ae7` |

Use this ID to link the application's own user records to the directory. User names change and get reused for new people, and DNs change when people's names change or they move department, so neither is suitable.

## 8. Account status

| Server | Disabled or locked when |
|---|---|
| Active Directory | `userAccountControl` has bit 2 switched on (disabled) |
| OpenLDAP (ppolicy) | The entry has a `pwdAccountLockedTime` attribute (locked) |
| 389 DS, FreeIPA | `nsAccountLock: TRUE` (switched off) |

Active Directory has two more attributes to know:

- `msDS-User-Account-Control-Computed` tells you whether the account is locked right now. The server works it out on request.
- `accountExpires` counts 100-nanosecond steps since 1601. A value of 0 or 9223372036854775807 means the account never expires.

A switched-off or locked account can't Bind, so the login itself needs no extra check. A sync job, though, has to use these attributes to switch off the matching users in the application ([[ldap-app-integration_en#5. Account lifecycle|VI-G-16 App Integration §5]]). The password policies that lock accounts are in [[ldap-security_en#5. Password storage and policy|VI-G-10 Security §5]].

## 9. Active Directory and OpenLDAP compared

| Item | OpenLDAP, 389 DS and others (typical setup) | Active Directory |
|---|---|---|
| objectClass of a user | `inetOrgPerson`, plus `posixAccount` for Linux | `user`; add `objectCategory=person` to pick out people |
| Login name attribute | `uid` | `sAMAccountName` or `userPrincipalName` |
| User RDN | `uid=zhangsan` | `CN=张三`, the display name, which changes when the person's name changes |
| Login (bind) name | Only the full DN | The DN, the UPN or `CORP\zhangsan` |
| Permanent ID | `entryUUID` | `objectGUID` |
| Groups | `groupOfNames`, `groupOfUniqueNames`, `posixGroup` | `group` |
| memberOf | An administrator has to switch it on | Built in; direct groups only, without the primary group |
| Groups inside groups | The application follows them | Rule `1.2.840.113556.1.4.1941` or `tokenGroups` |
| Switched-off accounts | Depends on the server: ppolicy, `nsAccountLock` | Bit 2 of `userAccountControl` |
| Most entries per search | 500 by default | 1000 per page |
| Ports | 389, 636 | 389, 636, plus 3268 and 3269 for the Global Catalog |

FreeIPA, built on 389 DS, manages these entries with its own `ipa` commands, including POSIX, non-POSIX and outside (external) groups and automatic membership; see [[freeipa-users-groups-and-policy_en#3. Groups|VI-E-06 FreeIPA Users, Groups and Access Policy, section 3]].
