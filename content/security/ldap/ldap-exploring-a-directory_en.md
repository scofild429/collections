---
title: "VI-G-18 Exploring LDAP"
permalink: ldap/ldap_exploring_a_directory_en
---

[[ldap-exploring-a-directory_zh|VI-G-18 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

Before you write any code, get the details from IT, then have a look around the directory with `ldapsearch`, without changing anything. This page gives the list of questions for IT, the house rules for looking around, and the commands to read the server's description of itself, look up a user and their groups, check a password, and do the same on Active Directory (AD). It ends with an encryption (TLS) quirk of the `ldapsearch` that comes with macOS.

```mermaid
flowchart LR
  A["§1 Get the details<br/>from IT"] --> B["§3 Read the RootDSE"]
  B --> C["§4 Look up a user<br/>and their groups"]
  C --> D["§5 Check a password<br/>with ldapwhoami"]
```

## 1. What to ask IT for

- [ ] What kind of server it is: AD, OpenLDAP, FreeIPA or something else
- [ ] The address and port, whether to use LDAPS or StartTLS, and the company's CA certificate
- [ ] The Base DN, and which branches hold the users and the groups
- [ ] A read-only account for the application (service account: Bind DN and password), and which attributes it may read
- [ ] The users' objectClass, which attribute holds the login name, and which holds the ID that never changes
- [ ] The groups' objectClass and member attribute; whether `memberOf` exists; whether groups are put inside other groups
- [ ] How switched-off, locked and expired accounts are marked in the directory, and how many wrong passwords lock an account
- [ ] Whether groups can be created just for the application, such as `cn=app-myapp-admins`
- [ ] Whether the company has single sign-on (OIDC or SAML), and whether the application can use it directly
- [ ] An ordinary account for testing

Why each item matters: the kinds of server in [[ldap-implementations_en|VI-G-04 Implementations]], TLS in [[ldap-security_en#4. Encryption in transit|VI-G-10 Security §4]], groups and account status in [[ldap-users-and-groups_en|VI-G-15 Users and Groups]], and single sign-on in [[ldap-app-integration_en#1. Choose the approach first|VI-G-16 App Integration §1]].

## 2. Ground rules

- **Only read.** While looking around, use Search and nothing else. Don't touch the company directory with `ldapmodify`, `ldapadd` or `ldapdelete`.
- **Keep passwords off the command line.** `-w <password>` stays in the shell history and other users can see it with `ps`. Use `-W` to type it when asked, or `-y` with a file only you can read (permissions 600).
- **Watch out for lockouts.** Too many failed attempts with the service account can lock it, and then the whole application can't log anyone in.
- **Practice somewhere else.** To try adding, deleting and changing entries, or creating groups and putting groups inside groups, run OpenLDAP or 389 DS in Docker on your own computer and experiment freely. If you prefer clicking to typing, Apache Directory Studio can browse the tree, show the schema and export LDIF.

## 3. Read the RootDSE

The RootDSE is the server's description of itself, and you can usually read it without logging in:

```bash
ldapsearch -x -H ldaps://ldap.example.com -b "" -s base "(objectClass=*)" "*" "+"
```

| Attribute in the output | What it tells you |
|---|---|
| `namingContexts` | Which Base DNs exist ([[ldap-distribution-and-replication_en#1. Naming contexts and suffixes\|VI-G-09 Distribution §1]]) |
| `supportedControl` | The controls the server supports ([[ldap-protocol_en#4. Controls and extended operations\|VI-G-06 Protocol §4]]) |
| `supportedSASLMechanisms` | The SASL login methods you can use ([[ldap-security_en#2. Authentication and bind methods\|VI-G-10 Security §2]]) |
| `subschemaSubentry` | Where the schema can be read ([[ldap-schema-and-oids_en#3. Where the server publishes its schema\|VI-G-07 Schema §3]]) |
| `defaultNamingContext`, `forestFunctionality`, `dnsHostName` | Present only on AD |
| `vendorName` | If it's there, names the maker outright |

## 4. Look up a user and their groups

Look up one person with the service account:

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "ou=People,dc=example,dc=com" -LLL -o ldif-wrap=no \
  "(uid=zhangsan)" cn mail memberOf entryUUID
```

Look up the groups the person belongs to directly (not through other groups):

```bash
ldapsearch -x -H ldaps://ldap.example.com \
  -D "cn=svc-myapp,ou=Services,dc=example,dc=com" -W \
  -b "ou=Groups,dc=example,dc=com" -LLL \
  "(member=uid=zhangsan,ou=People,dc=example,dc=com)" cn
```

What the options mean:

| Option | Meaning |
|---|---|
| `-x` | Simple login with name and password, instead of SASL |
| `-H` | The server's address (URL) |
| `-D`, `-W` | Who to log in as (bind DN), and ask for its password |
| `-b`, `-s` | Where to start searching and how deep (base and scope) ([[ldap-operations-and-search_en#3. Search parameters\|VI-G-13 Operations and Search §3]]) |
| `-LLL` | Plain LDIF output, without comments or a version line |
| `-o ldif-wrap=no` | Don't wrap long lines ([[ldap-data-model_en#6. LDIF\|VI-G-12 Data Model §6]]) |
| The words after the filter | The attributes to return |

## 5. Check a password with ldapwhoami

This does the same as step ④ of the application's login flow ([[ldap-app-integration_en#2. The search-then-bind login flow|VI-G-16 App Integration §2]]):

```bash
ldapwhoami -x -H ldaps://ldap.example.com -D "uid=zhangsan,ou=People,dc=example,dc=com" -W
```

| Outcome | Output |
|---|---|
| Success on OpenLDAP | `dn:uid=zhangsan,…` |
| Success on AD | `u:CORP\zhangsan` |
| Failure | `Invalid credentials (49)` |

## 6. The Active Directory version

On AD, search page by page and ask for the attributes only AD has:

```bash
ldapsearch -x -H ldaps://dc01.corp.example.com \
  -D "svc-myapp@corp.example.com" -W \
  -b "DC=corp,DC=example,DC=com" -LLL -E pr=500/noprompt \
  "(&(sAMAccountType=805306368)(sAMAccountName=zhangsan))" \
  cn mail memberOf objectGUID userAccountControl
```

- `-D` takes the UPN (the `name@domain` form), which AD accepts as a login name ([[ldap-security_en#2. Authentication and bind methods|VI-G-10 Security §2]]).
- `-E pr=500/noprompt` asks for pages of 500 entries without stopping between pages ([[ldap-operations-and-search_en#4. Size limits and paging|VI-G-13 Operations and Search §4]]).
- `(sAMAccountType=805306368)` picks out people only ([[ldap-search-filters_en#2. Active Directory idioms|VI-G-14 Search Filters §2]]).
- `objectGUID` and `userAccountControl` are explained in [[ldap-users-and-groups_en#7. A permanent ID for each user|VI-G-15 Users and Groups §7]] and [[ldap-users-and-groups_en#8. Account status|VI-G-15 §8]].

## 7. TLS on macOS

The `ldapsearch` that comes with macOS is an OpenLDAP 2.4.28 client built by Apple. It uses the system keychain to decide whether to trust the server's certificate, and ignores `LDAPTLS_CACERT`.

- If the company CA is already in the keychain, as it often is on Macs that IT manages, `ldaps://` just works.
- If you get a certificate error, import the company CA into the keychain, or install a newer client with Homebrew and point it at the CA file:

```bash
brew install openldap
export PATH="$(brew --prefix openldap)/bin:$PATH"
export LDAPTLS_CACERT=/path/to/ca.pem
```

On Linux, `ldapsearch` reads `LDAPTLS_CACERT` directly.
