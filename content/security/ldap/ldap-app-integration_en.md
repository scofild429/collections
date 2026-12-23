---
title: "VI-G-16 Integrating an App"
permalink: ldap/ldap_app_integration_en
---

[[ldap-app-integration_zh|VI-G-16 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

Connecting an application to the company's LDAP comes down to three steps:

1. Find the user's full name in the directory (their **DN**), using a read-only account that belongs to the application (a **service account**).
2. Log in once (**bind**) with that DN and the password the user typed. If that works, the password is right.
3. Look up the user's groups and turn them into roles in the application.

The application never reads or stores the user's password.

This page covers choosing an approach, the full login flow, why you shouldn't build the DN by hand, turning groups into roles, an account's life from start to finish, and connection settings. Working code is in [[ldap-code-examples_en|VI-G-17 Code Examples]], commands for exploring a real directory are in [[ldap-exploring-a-directory_en|VI-G-18 Exploring a Company Directory]], and the checks before launch are in [[ldap-go-live-checklist_en|VI-G-19 Go-Live Checklist]].

## 1. Choose the approach first

| Approach | When it fits | What it means |
|---|---|---|
| Company single sign-on: use it if there is one | The company already has a central login, such as Keycloak, Microsoft Entra ID, ADFS, Okta or Authentik, often backed by this same LDAP or AD | The application uses OIDC or SAML and never sees a password. Single sign-on and multi-factor login come with it, and groups arrive as statements (claims) in the token. Ask IT before you start building. |
| Search then bind: the standard way to connect directly | Internal tools, places without single sign-on, or applications that need directory attributes | The flow in §2. The LDAP logins of GitLab, Jenkins, Grafana and similar systems work this way. |
| Comparing passwords: don't | Never | Comparing `userPassword` with the Compare operation, or reading the scrambled password (hash) and comparing it in the application, skips the password rules and lockout and needs permission to read passwords. AD doesn't allow it at all. |

The four ways a company connects things to its directory (direct LDAP, a central login service, the operating system and the network), and what each costs, are compared in [[ldap-identity-ecosystem_en#3. Choosing an integration path|VI-G-21 Identity Ecosystem §3]]. How a central login service (identity provider) itself uses LDAP is in [[ldap-identity-providers_en#1. How an IdP uses LDAP|VI-G-22 Identity Providers §1]].

## 2. The search-then-bind login flow

Solid arrows are requests and dashed arrows are replies. The highlighted step ④ is the actual password check: the LDAP server does it, and the application never reads, stores or compares the password.

```mermaid
sequenceDiagram
  participant B as Browser
  participant App as Your application
  participant L as LDAP server
  B->>App: ① User name and password
  App->>L: ② Bind as the service account
  L-->>App: Success (0)
  App->>L: ③ Search ou=People for (uid=zhangsan)
  L-->>App: Exactly 1 entry: DN, entryUUID
  rect rgb(253, 226, 236)
  App->>L: ④ Bind with the user's DN and password
  L-->>App: 0 passes, 49 is refused
  end
  App->>L: ⑤ Search ou=Groups for (member=user DN)
  L-->>App: developers, app-admins
  Note over App: ⑥ Map groups to roles<br/>update the local user by entryUUID
  App-->>B: ⑦ The application's own session
```

Each number matches a step in the diagram:

- **① Check the input.** The user name mustn't be empty and must be a sensible length. The password mustn't be empty either, which stops an unauthenticated bind ([[ldap-security_en#3. The empty-password trap|VI-G-10 Security §3]]).
- **② Log in as the service account.** This is a read-only account set up just for the application. Keep its password in a password vault (secrets manager) or an environment variable, never in the code repository.
- **③ Find the user.** Search the users' branch. Escape the user name, narrow the filter by objectClass, and leave out switched-off accounts if needed. There must be exactly one result: zero means no such user, and more than one means something's set up wrong. Treat both as a failed login. Fetch `entryUUID`, `cn` and `mail` at the same time ([[ldap-search-filters_en#4. Filter injection|VI-G-14 Search Filters §4]]).
- **④ Check the password.** On a new connection, log in with the user's DN and the password they typed. Only result 0 counts as success. The server checks the password, so the company's password rules, lockout and expiry apply automatically ([[ldap-operations-and-search_en#5. Result codes|VI-G-13 Operations and Search §5]]).
- **⑤ Look up the groups.** Do this as the service account again. If you reuse the same connection, log it back in as the service account first ([[ldap-users-and-groups_en#3. Finding a user's groups|VI-G-15 Users and Groups §3]]).
- **⑥ Turn groups into roles.** Create or update the local user at the same time, keyed by `entryUUID`. Creating the account automatically at the first login is called just-in-time (JIT) provisioning (§4; [[ldap-users-and-groups_en#7. A permanent ID for each user|VI-G-15 Users and Groups §7]]).
- **⑦ Start a session.** The application starts its own session or token. Later requests rely on the session alone and don't touch LDAP again (§5).

## 3. Why not build the DN and bind

Logging in directly with `uid=<user name>,ou=People,…` only works when every user sits in the same OU and the RDN is the login name. In AD the RDN is the display name, so you can't build the DN from the login name at all ([[ldap-data-model_en#1. DN and RDN|VI-G-12 Data Model §1]]). Searching first also lets you narrow the search, leave out switched-off accounts and fetch attributes in the same step.

AD offers one more route: log in directly with the UPN (`zhangsan@corp.example.com`), and once that works, search for the DN and the groups.

## 4. Mapping groups to roles

Keep the group-to-role list in the settings, not in the code:

```yaml
ldap:
  url: ldaps://ldap.example.com:636
  bind_dn: cn=svc-myapp,ou=Services,dc=example,dc=com
  bind_password: ${LDAP_BIND_PASSWORD}
  user_base: ou=People,dc=example,dc=com
  user_filter: (&(objectClass=inetOrgPerson)(uid={username}))
  group_base: ou=Groups,dc=example,dc=com
  group_filter: (&(objectClass=groupOfNames)(member={user_dn}))

role_mapping:              # LDAP group DN → application role
  cn=app-admins,ou=Groups,dc=example,dc=com: admin
  cn=developers,ou=Groups,dc=example,dc=com: editor
default_role: viewer       # people who can log in but are in none of the groups above
```

- Ideally, ask IT to create groups just for the application, such as `cn=app-myapp-admins`. Then it's clear who has which rights, people join and leave through the company's approval process, and the application never needs to change.
- Match by the group's DN, not just its `cn`: different OUs can have groups with the same name.
- Only fetch the groups that matter to the application. In AD one person can be in hundreds of groups, so narrow the search with `group_base` or a name prefix.
- Decide on purpose whether people who aren't in any listed group may log in: give them a default role, or turn them away.

The same settings, under the names that GitLab, Jenkins, Grafana and other products use, are listed in [[ldap-software-integration_en#1. Settings every LDAP login page asks for|VI-G-25 Software Integration §1]].

## 5. Account lifecycle

- Update the local user's name, mail address and roles at every login.
- People who have left or been switched off can't log in any more, but sessions they already have stay valid. Give sessions a sensible lifetime and recheck them every so often. Add a scheduled sync job, for example every night, that switches off in the application everyone who's been switched off or deleted in the directory. How to read account status is in [[ldap-users-and-groups_en#8. Account status|VI-G-15 Users and Groups §8]].
- A sync that only fetches changes can search for `modifyTimestamp>=<time of the last run>` (in AD, `whenChanged` or `uSNChanged`). Deletions don't show up in that kind of search, so compare everything by permanent ID now and then. OpenLDAP's syncrepl (RFC 4533) and AD's DirSync can sync as changes happen, but an ordinary application doesn't need them ([[ldap-distribution-and-replication_en#5. How the main servers replicate|VI-G-09 Distribution §5]]).

Pushing accounts into other systems, instead of having each system pull them from the directory, is the subject of [[ldap-provisioning-and-scim_en|VI-G-26 Provisioning and SCIM]].

## 6. Connections and operations

- **Encryption.** Use `ldaps://` or StartTLS and check the certificate. For a certificate issued by the company's own CA, add the CA to the application's list of trusted CAs rather than switching checking off ([[ldap-security_en#4. Encryption in transit|VI-G-10 Security §4]]).
- **Time limits.** Set both a time limit for connecting (about 5 seconds) and one for each operation (about 10 seconds). Otherwise, as soon as LDAP slows down, every login hangs.
- **Keep working if a server fails.** Set up several server addresses. AD domain controllers can be found through the DNS SRV record `_ldap._tcp.dc._msdcs.<domain>`.
- **Connection pool.** Keep the service account's connections open and reuse them. Check user passwords on separate short-lived connections, so no reused connection ends up logged in as an ordinary user.
- **Paging and referrals.** Read in pages for a full sync ([[ldap-operations-and-search_en#4. Size limits and paging|VI-G-13 Operations and Search §4]]). A search from the top of an AD domain returns referrals; usually turn off automatically following them, or use the Global Catalog ([[ldap-distribution-and-replication_en#3. Active Directory partitions and the Global Catalog|VI-G-09 Distribution §3]]).
- **Read after write.** Send a change, and any read that has to see it, to the same server ([[ldap-distribution-and-replication_en#6. What replication means for applications|VI-G-09 Distribution §6]]).
- **Caching.** Group information can be kept for a few minutes; never keep a "password correct" result.
- **Limits on attempts.** Failed logins count toward locking the employee's account, so limit login attempts by IP address and by user name, and never let a health check log in with a wrong password.
