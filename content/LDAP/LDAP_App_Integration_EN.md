---
title: "Integrating an Application with LDAP"
---

# Integrating an Application with LDAP

中文版：[[LDAP_App_Integration_ZH]] · Overview: [[LDAP_Overview_EN|LDAP Overview]]

Connecting an application to the company's LDAP comes down to three steps. First, find the user's DN with a read-only service account. Then bind once with that DN and the password the user typed; success means the user is authenticated. Finally, look up the user's groups and map them to roles in the application. The application never reads or stores the user's password. This note covers the choice of approach, the full login flow, why the DN should not be built by hand, group-to-role mapping, the account lifecycle, and connection settings. Working code is in [[LDAP_Code_Examples_EN|Code Examples]], commands for exploring a real directory are in [[LDAP_Exploring_a_Directory_EN|Exploring a Company Directory]], and the checks before launch are in [[LDAP_Go_Live_Checklist_EN|Go-Live Checklist]].

## 1. Choose the approach first

| Approach | When it fits | What it means |
|---|---|---|
| Company SSO: use it if it exists | The company already has a central login, such as Keycloak, Microsoft Entra ID, ADFS, Okta or Authentik, which is often backed by this same LDAP or AD | The application uses OIDC or SAML and never touches a password. Single sign-on and multi-factor authentication come with it, and groups arrive as claims in the token. Ask IT before you start building. |
| Search then bind: the standard way to connect directly | Internal tools, places without SSO, or applications that need directory attributes | The flow in §2. The LDAP logins of GitLab, Jenkins, Grafana and similar systems work this way. |
| Password comparison: do not use | Never | Comparing `userPassword` with the Compare operation, or reading the hash and comparing it in the application, bypasses the password policy and lockout and needs permission to read passwords. AD does not allow it at all. |

The four ways a company connects things to its directory (direct LDAP, an identity provider, the operating system and the network), with their costs, are compared in [[LDAP_Identity_Ecosystem_EN#3. Choosing an integration path|Identity Ecosystem §3]]. How an identity provider itself uses LDAP is in [[LDAP_Identity_Providers_EN#1. How an IdP uses LDAP|Identity Providers §1]].

## 2. The search-then-bind login flow

Solid arrows are requests and dashed arrows are responses. The highlighted step ④ is the actual password check: the LDAP server performs it, and the application never reads, stores or compares the password.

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

| Step | What happens | More |
|---|---|---|
| ① | Check the input as soon as it arrives: the user name must not be empty and must have a sensible length, and the password must not be empty, which prevents an unauthenticated bind. | [[LDAP_Security_EN#3. The empty-password trap\|Security §3]] |
| ② | Bind as the service account. This is a read-only account requested just for the application. Keep its password in a secrets manager or an environment variable, never in the code repository. | |
| ③ | Search the user subtree. Escape the user name, restrict the filter by objectClass, and exclude disabled accounts if needed. The result must be exactly one entry: zero means no such user, and more than one means a configuration problem; treat both as a failed login. Fetch `entryUUID`, `cn` and `mail` at the same time. | [[LDAP_Search_Filters_EN#4. Filter injection\|Search Filters §4]] |
| ④ | On a new connection, bind with the user's DN and the password the user typed. Only result 0 counts as success. The server checks the password, so the company's password policy, lockout and expiry rules apply automatically. | [[LDAP_Operations_and_Search_EN#5. Result codes\|Operations and Search §5]] |
| ⑤ | Look up the groups as the service account again. If you reuse the same connection, bind it as the service account again first. | [[LDAP_Users_and_Groups_EN#3. Finding a user's groups\|Users and Groups §3]] |
| ⑥ | Map the groups to application roles, and create or update the local user keyed by `entryUUID`. Creating the account automatically at the first login is called just-in-time (JIT) provisioning. | §4; [[LDAP_Users_and_Groups_EN#7. A permanent ID for each user\|Users and Groups §7]] |
| ⑦ | Issue the application's own session or token. Later requests rely on the session alone and no longer touch LDAP. | §5 |

## 3. Why not build the DN and bind

Binding directly with `uid=<user name>,ou=People,…` only works when every user sits in the same OU and the RDN is the login name. In AD the RDN is the display name, so the DN cannot be built from the login name at all ([[LDAP_Data_Model_EN#1. DN and RDN|Data Model §1]]). Searching first also lets you limit the scope, exclude disabled accounts and fetch attributes in the same step.

AD offers one more route: bind directly with the UPN (`zhangsan@corp.example.com`), and after the bind succeeds, search for the DN and the groups.

## 4. Mapping groups to roles

Keep the mapping in configuration:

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

- Ideally, ask IT to create groups just for the application, such as `cn=app-myapp-admins`. The permission boundary is then clear, people join and leave through the company's approval process, and the application never needs to change.
- Map by the group's DN, not just its `cn`: different OUs can contain groups with the same name.
- Fetch only the groups that matter to the application. In AD one person can be in hundreds of groups, so narrow the search with `group_base` or a name prefix.
- Decide explicitly whether people who are in none of the mapped groups may log in: give them a default role, or refuse them.

The same settings, under the names that GitLab, Jenkins, Grafana and other products give them, are listed in [[LDAP_Software_Integration_EN#1. Settings every LDAP login page asks for|Software Integration §1]].

## 5. Account lifecycle

- Update the local user's name, mail address and roles at every login.
- People who have left or been disabled can no longer log in, but sessions they already hold stay valid. Give sessions a sensible lifetime and recheck them periodically. Add a scheduled sync job, for example every night, that deactivates in the application everyone who has been disabled or deleted in the directory. How to read account status is in [[LDAP_Users_and_Groups_EN#8. Account status|Users and Groups §8]].
- An incremental sync can search for `modifyTimestamp>=<time of the last run>` (in AD, `whenChanged` or `uSNChanged`). Deletions do not show up in an incremental search, so compare everything by permanent ID from time to time. OpenLDAP's syncrepl (RFC 4533) and AD's DirSync can sync in real time, but an ordinary application does not need them ([[LDAP_Distribution_and_Replication_EN#5. How the main servers replicate|Distribution §5]]).

Pushing accounts into other systems, instead of having each system pull them from the directory, is the subject of [[LDAP_Provisioning_and_SCIM_EN|Provisioning and SCIM]].

## 6. Connections and operations

| Topic | What to do |
|---|---|
| Encryption | Use `ldaps://` or StartTLS and verify the certificate. For a certificate issued by the company's internal CA, add the CA to the application's trust store rather than turning verification off ([[LDAP_Security_EN#4. Encryption in transit\|Security §4]]). |
| Timeouts | Set both a connection timeout (about 5 seconds) and an operation timeout (about 10 seconds). Otherwise, as soon as LDAP slows down, every login request hangs. |
| High availability | Configure several server addresses. AD domain controllers can be found through the DNS SRV record `_ldap._tcp.dc._msdcs.<domain>`. |
| Connection pool | Pool and reuse the service account's connections. Check user passwords on separate short-lived connections, so that no pooled connection ends up with an ordinary user's identity. |
| Paging and referrals | Use paging for a full sync ([[LDAP_Operations_and_Search_EN#4. Size limits and paging\|Operations and Search §4]]). A search from an AD domain root returns referrals; usually turn off automatic referral chasing, or use the Global Catalog ([[LDAP_Distribution_and_Replication_EN#3. Active Directory partitions and the Global Catalog\|Distribution §3]]). |
| Read after write | Send a write, and any read that must see it, to the same server ([[LDAP_Distribution_and_Replication_EN#6. What replication means for applications\|Distribution §6]]). |
| Caching and rate limits | Group information can be cached for a few minutes; never cache a "password correct" result. Failed logins count toward the lockout of the employee's account, so rate-limit the login endpoint by IP address and by user name, and never let a health check bind with a wrong password. |
