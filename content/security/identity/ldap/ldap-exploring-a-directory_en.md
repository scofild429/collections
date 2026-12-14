---
title: "VI.G.19 Exploring a Company LDAP Directory"
permalink: ldap/ldap_exploring_a_directory_en
---

[[ldap-exploring-a-directory_zh|VI.G.19 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

Before writing any code, collect the details from IT, then take a read-only look at the directory with `ldapsearch`. This note gives the checklist for IT, the ground rules for exploring, and the commands to read the server's self-description, look up a user and their groups, check a password, and do the same on Active Directory (AD). It ends with the TLS quirk of the `ldapsearch` that ships with macOS.

```mermaid
flowchart LR
  A["§1 Get the details<br/>from IT"] --> B["§3 Read the RootDSE"]
  B --> C["§4 Look up a user<br/>and their groups"]
  C --> D["§5 Check a password<br/>with ldapwhoami"]
```

## 1. What to ask IT for

- [ ] The server type: AD, OpenLDAP, FreeIPA or something else
- [ ] The address and port, whether to use LDAPS or StartTLS, and the company CA certificate
- [ ] The Base DN, and which subtrees hold the users and the groups
- [ ] A read-only service account for the application (Bind DN and password), and which attributes it may read
- [ ] The users' objectClass, login name attribute and permanent ID attribute
- [ ] The groups' objectClass and member attribute; whether `memberOf` exists; whether nested groups are used
- [ ] How disabled, locked and expired accounts are marked in the directory, and how many wrong passwords lock an account
- [ ] Whether groups can be created just for the application, such as `cn=app-myapp-admins`
- [ ] Whether the company has SSO (OIDC or SAML), and whether the application can use it directly
- [ ] An ordinary account for testing

Why each item matters: the server types in [[ldap-implementations_en|VI.G.04 Implementations]], TLS in [[ldap-security_en#4. Encryption in transit|VI.G.10 Security §4]], groups and account status in [[ldap-users-and-groups_en|VI.G.16 Users and Groups]], and SSO in [[ldap-app-integration_en#1. Choose the approach first|VI.G.17 App Integration §1]].

## 2. Ground rules

- **Read only.** While exploring, use Search and nothing else. Do not touch the company directory with `ldapmodify`, `ldapadd` or `ldapdelete`.
- **Keep passwords off the command line.** `-w <password>` stays in the shell history and is visible to `ps`. Use `-W` to type it at a prompt, or `-y` with a file whose permissions are 600.
- **Beware of lockout.** Repeated failed attempts with the service account can lock it, and then the whole application fails to log anyone in.
- **Practice somewhere else.** To try adding, deleting and changing entries, creating groups or nesting them, run OpenLDAP or 389 DS in Docker on your own machine and experiment freely. For a graphical tool, Apache Directory Studio can browse the tree, show the schema and export LDIF.

## 3. Read the RootDSE

The RootDSE is the server's self-description, and it can usually be read anonymously:

```bash
ldapsearch -x -H ldaps://ldap.example.com -b "" -s base "(objectClass=*)" "*" "+"
```

| Attribute in the output | What it tells you |
|---|---|
| `namingContexts` | Which Base DNs exist ([[ldap-distribution-and-replication_en#1. Naming contexts and suffixes\|VI.G.09 Distribution §1]]) |
| `supportedControl` | The controls the server supports ([[ldap-protocol_en#4. Controls and extended operations\|VI.G.06 Protocol §4]]) |
| `supportedSASLMechanisms` | The SASL mechanisms you can bind with ([[ldap-security_en#2. Authentication and bind methods\|VI.G.10 Security §2]]) |
| `subschemaSubentry` | Where the schema can be read ([[ldap-schema-and-oids_en#3. Where the server publishes its schema\|VI.G.07 Schema §3]]) |
| `defaultNamingContext`, `forestFunctionality`, `dnsHostName` | Present only on AD |
| `vendorName` | Where present, names the vendor outright |

## 4. Look up a user and their groups

Look up one person with the service account:

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "ou=People,dc=example,dc=com" -LLL -o ldif-wrap=no \
  "(uid=zhangsan)" cn mail memberOf entryUUID
```

Look up the groups the person belongs to directly:

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "ou=Groups,dc=example,dc=com" -LLL \
  "(member=uid=zhangsan,ou=People,dc=example,dc=com)" cn
```

What the options mean:

| Option | Meaning |
|---|---|
| `-x` | Simple bind instead of SASL |
| `-H` | The server URL |
| `-D`, `-W` | The bind DN, and a prompt for its password |
| `-b`, `-s` | The search base and scope ([[ldap-operations-and-search_en#3. Search parameters\|VI.G.14 Operations and Search §3]]) |
| `-LLL` | Plain LDIF output, without comments or a version line |
| `-o ldif-wrap=no` | Do not fold long lines ([[ldap-data-model_en#6. LDIF\|VI.G.13 Data Model §6]]) |
| The words after the filter | The attributes to return |

## 5. Check a password with ldapwhoami

This does what step ④ of the application's login flow does ([[ldap-app-integration_en#2. The search-then-bind login flow|VI.G.17 App Integration §2]]):

```bash
ldapwhoami -x -H ldaps://ldap.example.com -D "uid=zhangsan,ou=People,dc=example,dc=com" -W
```

| Outcome | Output |
|---|---|
| Success on OpenLDAP | `dn:uid=zhangsan,…` |
| Success on AD | `u:CORP\zhangsan` |
| Failure | `Invalid credentials (49)` |

## 6. The Active Directory version

On AD, search page by page and ask for the AD-specific attributes:

```bash
ldapsearch -x -H ldaps://dc01.corp.example.com \
  -D "svc-myapp@corp.example.com" -W \
  -b "DC=corp,DC=example,DC=com" -LLL -E pr=500/noprompt \
  "(&(sAMAccountType=805306368)(sAMAccountName=zhangsan))" \
  cn mail memberOf objectGUID userAccountControl
```

- `-D` takes the UPN, which AD accepts as a bind name ([[ldap-security_en#2. Authentication and bind methods|VI.G.10 Security §2]]).
- `-E pr=500/noprompt` asks for pages of 500 entries without pausing between pages ([[ldap-operations-and-search_en#4. Size limits and paging|VI.G.14 Operations and Search §4]]).
- `(sAMAccountType=805306368)` selects people only ([[ldap-search-filters_en#2. Active Directory idioms|VI.G.15 Search Filters §2]]).
- `objectGUID` and `userAccountControl` are explained in [[ldap-users-and-groups_en#7. A permanent ID for each user|VI.G.16 Users and Groups §7]] and [[ldap-users-and-groups_en#8. Account status|VI.G.16 §8]].

## 7. TLS on macOS

The `ldapsearch` that comes with macOS is an OpenLDAP 2.4.28 client built by Apple. It decides whether to trust the server certificate from the system keychain and does not read `LDAPTLS_CACERT`.

- If the company CA is already in the keychain, as it often is on centrally managed Macs, `ldaps://` simply works.
- If you get a certificate error, import the company CA into the keychain, or install a newer client with Homebrew and point it at the CA file:

```bash
brew install openldap
export PATH="$(brew --prefix openldap)/bin:$PATH"
export LDAPTLS_CACERT=/path/to/ca.pem
```

On Linux, `ldapsearch` reads `LDAPTLS_CACERT` directly.
