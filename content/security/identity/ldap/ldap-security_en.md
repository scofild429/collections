---
title: "VI.G.10 LDAP Security: Authentication, Encryption, Passwords and Access Control"
permalink: ldap/ldap_security_en
---

[[ldap-security_zh|VI.G.10 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

Authentication and encryption in LDAP are standardized. Authorization, meaning who may read or change what, is defined by each product in its own way. This note covers the bind methods, the empty-password trap that breaks many LDAP logins, encryption in transit, how passwords are stored and governed, and how access rules are written in OpenLDAP, 389 DS and Active Directory (AD).

## 1. What is standardized

| Part | Question it answers | Standardized? | Section |
|---|---|---|---|
| Authentication | Who are you? | Yes: anonymous, simple and SASL binds (RFC 4513) | §2, §3 |
| Encryption | Can anyone else read the traffic? | Yes: TLS, through LDAPS or StartTLS | §4 |
| Password storage and policy | How are passwords kept, locked and expired? | Only partly: the password policy used by OpenLDAP and 389 DS is still a draft | §5 |
| Authorization | Who may read or change what? | No: the IETF drafted a common access control model, but it never became a standard | §6 |

A connection meets these parts in order. Step ① is covered in §4, step ② in §2 and §3, and step ③ in §6.

```mermaid
sequenceDiagram
  participant C as Client
  participant S as LDAP server
  C->>S: ① Set up TLS, with LDAPS or StartTLS
  C->>S: ② Bind with a DN and password
  S-->>C: The connection now has this identity
  C->>S: ③ Search or Modify
  S-->>C: Only what the access rules allow
```

## 2. Authentication and bind methods

Authentication is done with the Bind operation, which sets the identity of the connection ([[ldap-protocol_en#3. Connection state, StartTLS and disconnects|VI.G.06 Protocol §3]]). There are three kinds of bind.

| Method | What the client sends | Notes |
|---|---|---|
| Anonymous | No DN and no password | Many companies have disabled it, or allow anonymous reads of the RootDSE only. |
| Simple bind | A DN and a password | The most common method. The password reaches the server exactly as typed, so a simple bind must always run inside TLS (§4). |
| SASL | Whatever the chosen mechanism needs | A framework for plugging in authentication mechanisms. An application integration rarely needs it. |

The bind name depends on the server. AD also accepts `zhangsan@corp.example.com` (the UPN) and `CORP\zhangsan` as bind names; OpenLDAP and most other servers accept only a full DN. How an application turns a user name into the DN it binds with is in [[ldap-app-integration_en#2. The search-then-bind login flow|VI.G.17 App Integration §2]], and the bytes of a simple bind request are decoded in [[ldap-protocol_en#1. A bind request byte by byte|VI.G.06 Protocol §1]].

Common SASL mechanisms:

| Mechanism | Based on | What it gives you |
|---|---|---|
| GSSAPI | A Kerberos ticket | Inside a Windows domain the user does not type a password again ([[ldap-kerberos_en#3. Binding to LDAP with Kerberos\|VI.G.24 Kerberos §3]]) |
| EXTERNAL | A TLS client certificate | A login with a certificate instead of a password |
| SCRAM | A challenge and response | The plain-text password never crosses the network |

## 3. The empty-password trap

> [!warning] The most dangerous detail in LDAP logins
> A Bind that carries a DN but an empty password is called an *unauthenticated bind* in the protocol, and it gives the connection the anonymous identity. Many servers, including AD in its default configuration, report it as a success. If the code checks only whether the Bind succeeded, anyone can log in as any account by leaving the password empty. Reject empty passwords before calling Bind.

The check belongs at the very start of the login, before any LDAP call:

```mermaid
flowchart TD
  IN["User name and password<br/>from the login form"] --> E{"Is the password empty?"}
  E -- "yes" --> NO["Refuse the login<br/>without contacting LDAP"]
  E -- "no" --> B["Bind with the user's DN and the password"]
  B -- "success" --> OK["Logged in"]
  B -- "invalidCredentials (49)" --> FAIL["Invalid user name or password"]
```

All three programs in [[ldap-code-examples_en|VI.G.18 Code Examples]] perform this check, and it is the first item in [[ldap-go-live-checklist_en#1. Authentication|VI.G.20 Go-Live Checklist §1]].

## 4. Encryption in transit

| Option | How it works | Port |
|---|---|---|
| LDAPS | The connection uses TLS from the first byte | 636 |
| StartTLS | A plain connection is upgraded to TLS with an extended operation ([[ldap-protocol_en#3. Connection state, StartTLS and disconnects\|VI.G.06 Protocol §3]]) | 389 |
| SASL signing and sealing (AD) | AD can also protect the plain port with the signing and encryption layer of SASL | 389 |

Around 2020 Microsoft published a security advisory that pushed everyone to enable LDAP signing and channel binding, as a defense against man-in-the-middle and relay attacks. All the LDAP ports are listed in [[ldap-protocol_en#5. Ports|VI.G.06 Protocol §5]].

Encryption only helps if the client checks the server's certificate:

- Without certificate verification the connection is as good as unencrypted: a man in the middle can pose as the LDAP server and collect passwords.
- If the certificate was issued by the company's internal CA, add that CA to the application's trust store instead of turning verification off.
- Some libraries do not verify by default. Python's ldap3 is one, and verification has to be switched on explicitly ([[ldap-code-examples_en#1. Python with ldap3|VI.G.18 Code Examples §1]]).
- The `ldapsearch` that ships with macOS checks certificates against the system keychain ([[ldap-exploring-a-directory_en#7. TLS on macOS|VI.G.19 Exploring §7]]).

What a TLS client checks on every connection is in [[tls-handshake-and-verification_en#3. What the client checks on every connection|VI.B.01 TLS Handshake and Verification, section 3]]; how to test an LDAPS or StartTLS endpoint with `openssl s_client` is in [[tls-handshake-and-verification_en#5. Testing a TLS endpoint|VI.B.01 its section 5]].

## 5. Password storage and policy

| Server | Where passwords are kept | Readable over LDAP? |
|---|---|---|
| OpenLDAP | `userPassword` holds a hash such as `{SSHA}`; newer versions can use stronger schemes such as `{ARGON2}` | Normally not: the access rules (§6) hide it |
| Active Directory | NT hashes and Kerberos keys in `unicodePwd` and similar attributes | No: nobody can read them over LDAP |

Users change their own password with the Password Modify extended operation (RFC 3062), listed in [[ldap-operations-and-search_en#1. The operations|VI.G.14 Operations and Search §1]]. A server may refuse a password change over an unencrypted connection with `unwillingToPerform` (53).

Lockout, expiry and password history are controlled by a password policy:

| Server | Mechanism | Example attributes or tools |
|---|---|---|
| OpenLDAP, 389 DS | The draft-behera-ldap-password-policy draft, usually called ppolicy | `pwdMaxFailure`, `pwdLockout`, `pwdMaxAge` |
| Active Directory | The domain password policy, plus fine-grained password policies | Set per domain, or per group with fine-grained policies |

How to tell whether an account is locked, disabled or expired is in [[ldap-users-and-groups_en#8. Account status|VI.G.16 Users and Groups §8]].

## 6. Authorization and access control

Take one rule: "the service account can read the People subtree, users can change their own password, and nobody else can see anything". Each server writes it differently.

OpenLDAP keeps its rules in `olcAccess` attributes in `cn=config`:

```text
# OpenLDAP (olcAccess in cn=config)
olcAccess: {0}to attrs=userPassword
  by self write
  by anonymous auth
  by * none
olcAccess: {1}to dn.subtree="ou=People,dc=example,dc=com"
  by dn.exact="cn=svc-myapp,ou=Services,dc=example,dc=com" read
  by self read
  by * none
```

| Line | Meaning |
|---|---|
| `{0}to attrs=userPassword` | Rule 0 covers the password attribute |
| `by self write` | Users can change their own password |
| `by anonymous auth` | An anonymous connection may use the password only to authenticate, that is, to Bind |
| `{1}to dn.subtree="ou=People,…"` | Rule 1 covers every entry under `ou=People` |
| `by dn.exact="cn=svc-myapp,…" read` | The service account can read |
| `by self read` | Users can read their own entry |
| `by * none` | Nobody else gets any access |

389 DS writes the rule as an `aci` attribute on the entry:

```text
# 389 DS (an aci attribute written on the entry)
aci: (targetattr="cn || mail || uid")(version 3.0; acl "svc-myapp read";
  allow (read, search, compare)
  userdn="ldap:///cn=svc-myapp,ou=Services,dc=example,dc=com";)
```

AD has no text form for rules. Every object carries a security descriptor that holds access control entries (ACEs), which are usually set with the Delegation of Control wizard or with PowerShell.

| Server | Where the rules live | Form |
|---|---|---|
| OpenLDAP | `olcAccess` in `cn=config` | Text rules, numbered in the order they are checked |
| 389 DS | `aci` attributes on entries | Text rules that apply to their entry and the entries below it |
| Active Directory | A security descriptor on every object | ACEs, edited with the Delegation of Control wizard or PowerShell |

The IETF once drafted a common access control model for LDAP, but it never became a standard. Moving to another server therefore means rewriting the permission rules ([[ldap-design-principles_en#4. What it left open|VI.G.05 Design §4]]). When the service account lacks a right, the operation fails with `insufficientAccessRights` (50), and an entry it is not allowed to see can look like `noSuchObject` (32); see [[ldap-operations-and-search_en#5. Result codes|VI.G.14 Operations and Search §5]].
