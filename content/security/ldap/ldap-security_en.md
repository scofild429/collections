---
title: "VI-G-10 LDAP Security"
permalink: ldap/ldap_security_en
---

[[ldap-security_zh|VI-G-10 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

In LDAP, checking who you are (**authentication**) and encrypting the connection follow a common standard. Deciding who may read or change what (**authorization**) doesn't: every product does it its own way. This page covers the ways to log in (bind), the empty-password trap that breaks many LDAP logins, encrypting the connection, how passwords are stored and what rules apply to them, and how access rules are written in OpenLDAP, 389 DS and Active Directory (AD).

## 1. What is standardized

| Part | Question it answers | Standardized? | Section |
|---|---|---|---|
| Authentication | Who are you? | Yes: anonymous, simple and SASL binds (RFC 4513) | §2, §3 |
| Encryption | Can anyone else read the traffic? | Yes: TLS, through LDAPS or StartTLS | §4 |
| Password storage and rules | How are passwords kept, locked and expired? | Only partly: the password rules used by OpenLDAP and 389 DS are still a draft | §5 |
| Authorization | Who may read or change what? | No: the IETF drafted a common model for access rules, but it never became a standard | §6 |

A connection goes through these parts in order. Step ① is covered in §4, step ② in §2 and §3, and step ③ in §6.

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

You log in with the Bind operation, which sets who you are on that connection ([[ldap-protocol_en#3. Connection state, StartTLS and disconnects|VI-G-06 Protocol §3]]). There are three kinds of bind.

| Method | What the program sends | Notes |
|---|---|---|
| Anonymous | No DN and no password | Many companies have switched it off, or only let anonymous users read the RootDSE. |
| Simple bind | A DN and a password | The most common method. The password reaches the server exactly as typed, so a simple bind must always run inside TLS (§4). |
| SASL | Whatever the chosen method needs | A framework for plugging in other login methods. Connecting an application rarely needs it. |

The login name depends on the server. AD also accepts `zhangsan@corp.example.com` (the UPN) and `CORP\zhangsan`; OpenLDAP and most other servers only accept a full DN. How an application turns a user name into the DN it logs in with is in [[ldap-app-integration_en#2. The search-then-bind login flow|VI-G-16 App Integration §2]], and the bytes of a simple bind request are decoded in [[ldap-protocol_en#1. A bind request byte by byte|VI-G-06 Protocol §1]].

Common SASL methods:

| Method | Based on | What it gives you |
|---|---|---|
| GSSAPI | A Kerberos ticket | Inside a Windows domain the user doesn't type a password again ([[ldap-kerberos_en#3. Binding to LDAP with Kerberos\|VI-G-23 Kerberos §3]]) |
| EXTERNAL | A TLS certificate on the user's side | Logging in with a certificate instead of a password |
| SCRAM | A challenge and response, like a secret handshake | The readable password never crosses the network |

## 3. The empty-password trap

> [!warning] The most dangerous detail in LDAP logins
> A Bind that carries a DN but an empty password is called an *unauthenticated bind* in the protocol, and it makes the connection anonymous. Many servers, including AD with its default settings, report it as a success. If the code only checks whether the Bind succeeded, anyone can log in as any account by leaving the password empty. Reject empty passwords before calling Bind.

The check belongs at the very start of the login, before any LDAP call:

```mermaid
flowchart TD
  IN["User name and password<br/>from the login form"] --> E{"Is the password empty?"}
  E -- "yes" --> NO["Refuse the login<br/>without contacting LDAP"]
  E -- "no" --> B["Bind with the user's DN and the password"]
  B -- "success" --> OK["Logged in"]
  B -- "invalidCredentials (49)" --> FAIL["Invalid user name or password"]
```

All three programs in [[ldap-code-examples_en|VI-G-17 Code Examples]] do this check, and it's the first item in [[ldap-go-live-checklist_en#1. Authentication|VI-G-19 Go-Live Checklist §1]].

## 4. Encryption in transit

| Option | How it works | Port |
|---|---|---|
| LDAPS | The connection is encrypted (TLS) from the very first byte | 636 |
| StartTLS | An unencrypted connection is switched to TLS with an extended operation ([[ldap-protocol_en#3. Connection state, StartTLS and disconnects\|VI-G-06 Protocol §3]]) | 389 |
| SASL signing and sealing (AD) | AD can also protect the unencrypted port with SASL's signing and encryption layer | 389 |

Around 2020 Microsoft published a security advisory that pushed everyone to switch on LDAP signing and channel binding, to defend against attackers sitting in the middle or passing logins on (relay attacks). All the LDAP ports are listed in [[ldap-protocol_en#5. Ports|VI-G-06 Protocol §5]].

Encryption only helps if the program checks the server's certificate, the way you'd check an ID card, not just that someone has one:

- Without checking the certificate, the connection is as good as unencrypted: someone in the middle can pretend to be the LDAP server and collect passwords.
- If the certificate was issued by the company's own CA, add that CA to the application's list of trusted CAs instead of switching checking off.
- Some libraries don't check by default. Python's ldap3 is one, and you have to switch checking on yourself ([[ldap-code-examples_en#1. Python with ldap3|VI-G-17 Code Examples §1]]).
- The `ldapsearch` that comes with macOS checks certificates against the system keychain ([[ldap-exploring-a-directory_en#7. TLS on macOS|VI-G-18 Exploring §7]]).

What a TLS program checks on every connection is in [[tls-handshake-and-verification_en#3. What the client checks on every connection|VI-B-01 TLS Handshake and Verification, section 3]]; how to test an LDAPS or StartTLS endpoint with `openssl s_client` is in [[tls-handshake-and-verification_en#5. Testing a TLS endpoint|VI-B-01 TLS Handshake §5]].

## 5. Password storage and policy

| Server | Where passwords are kept | Readable over LDAP? |
|---|---|---|
| OpenLDAP | `userPassword` holds a one-way scrambled form (hash) such as `{SSHA}`; newer versions can use stronger schemes such as `{ARGON2}` | Normally not: the access rules (§6) hide it |
| Active Directory | NT hashes and Kerberos keys in `unicodePwd` and similar attributes | No: nobody can read them over LDAP |

Users change their own password with the Password Modify extended operation (RFC 3062), listed in [[ldap-operations-and-search_en#1. The operations|VI-G-13 Operations and Search §1]]. A server may refuse a password change over an unencrypted connection with `unwillingToPerform` (53).

Lockout, expiry and "don't reuse old passwords" are controlled by a password policy:

| Server | Mechanism | Example attributes or tools |
|---|---|---|
| OpenLDAP, 389 DS | The draft-behera-ldap-password-policy draft, usually called ppolicy | `pwdMaxFailure`, `pwdLockout`, `pwdMaxAge` |
| Active Directory | The domain password policy, plus fine-grained password policies | Set for the whole domain, or per group with fine-grained policies |

How to tell whether an account is locked, switched off or expired is in [[ldap-users-and-groups_en#8. Account status|VI-G-15 Users and Groups §8]].

## 6. Authorization and access control

Take one rule: "the service account can read the People branch, users can change their own password, and nobody else can see anything". Each server writes it differently.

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
| `by anonymous auth` | An anonymous connection may only use the password to check a login, that is, to Bind |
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

AD has no text form for rules. Every object carries a security descriptor holding access control entries (ACEs), which are usually set with the Delegation of Control wizard or with PowerShell.

| Server | Where the rules live | Form |
|---|---|---|
| OpenLDAP | `olcAccess` in `cn=config` | Text rules, numbered in the order they're checked |
| 389 DS | `aci` attributes on entries | Text rules that apply to their own entry and everything below it |
| Active Directory | A security descriptor on every object | ACEs, edited with the Delegation of Control wizard or PowerShell |

The IETF once drafted a common model for LDAP access rules, but it never became a standard. So moving to another server means rewriting the permission rules ([[ldap-design-principles_en#4. What it left open|VI-G-05 Design §4]]). When the service account isn't allowed to do something, the operation fails with `insufficientAccessRights` (50), and an entry it isn't allowed to see can look like `noSuchObject` (32); see [[ldap-operations-and-search_en#5. Result codes|VI-G-13 Operations and Search §5]].
