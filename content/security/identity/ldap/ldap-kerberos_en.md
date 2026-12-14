---
title: "VI.G.24 Kerberos and LDAP"
permalink: ldap/ldap_kerberos_en
---

[[ldap-kerberos_zh|VI.G.24 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

Kerberos and LDAP are partners: one issues tickets, the other stores the data. This note explains how tickets replace passwords, how one server plays both roles, how to bind to LDAP with a Kerberos ticket, how browsers sign in without a password through SPNEGO, and what to check first when Kerberos fails.

## 1. Tickets instead of passwords

Kerberos solves the problem of typing a password only once. At login the client exchanges the password for a ticket-granting ticket (TGT) from the KDC (Key Distribution Center). Later, to reach a file server, a database or a website, it exchanges the TGT for a service ticket for that service. The password never appears on the network again.

```mermaid
sequenceDiagram
  participant C as Client
  participant K as KDC
  participant S as Service
  C->>K: ① Log in once
  K-->>C: Ticket-granting ticket (TGT)
  C->>K: ② Ask for a service ticket with the TGT
  K-->>C: Service ticket for this service
  C->>S: ③ Present the service ticket
  S-->>C: Access granted, no password sent
```

The exchange in full, with the AS and TGS steps, keytabs and ticket lifetimes, is in [[freeipa-ldap-and-kerberos_en#10. Kerberos essentials|VI.E.07 FreeIPA LDAP and Kerberos, section 10]], with FreeIPA as the example.

## 2. One server with two roles

An AD domain controller is both an LDAP server and a KDC. The accounts, the keys derived from passwords and the service principal names (SPN) are all stored in the directory, and the KDC reads them from there.

```mermaid
flowchart LR
  subgraph DC["AD domain controller"]
    KDC["KDC<br/>issues tickets"] -- "reads" --> D[("Directory<br/>accounts, password-derived keys, SPNs")]
    LS["LDAP server<br/>answers searches and binds"] --- D
  end
  C1["Clients asking for tickets"] --> KDC
  C2["Applications using LDAP"] --> LS
```

| Product | LDAP and KDC |
|---|---|
| Active Directory | One domain controller provides both |
| FreeIPA | The same combination ([[ldap-implementations_en#4. FreeIPA and the full identity stack\|VI.G.04 Implementations §4]]) |
| MIT Kerberos, deployed on its own | Can use LDAP as its storage back end |

## 3. Binding to LDAP with Kerberos

A client that already holds a ticket can bind to LDAP with SASL GSSAPI, without sending a password ([[ldap-security_en#2. Authentication and bind methods|VI.G.10 Security §2]]). For example, get a ticket first, then search with `-Y GSSAPI` and the usual base, filter and attributes:

```bash
kinit zhangsan
ldapsearch -Y GSSAPI -H ldap://dc01.corp.example.com …
```

## 4. Browser single sign-on with SPNEGO

When an intranet website turns on SPNEGO (HTTP Negotiate), a computer that is logged in to the domain authenticates with its ticket automatically when it opens the page. Keycloak, Apache and IIS all support it; for Keycloak see [[ldap-identity-providers_en#3. Keycloak LDAP settings|VI.G.23 Identity Providers §3]].

```mermaid
sequenceDiagram
  participant B as Browser on a domain computer
  participant W as Intranet website
  participant K as KDC
  B->>W: ① Request the page
  W-->>B: ② 401, WWW-Authenticate: Negotiate
  B->>K: ③ Ask for a service ticket for the website
  K-->>B: Service ticket
  B->>W: ④ Request again, Authorization: Negotiate with the ticket
  W-->>B: ⑤ The page, already logged in
```

## 5. Troubleshooting

Check these three things first:

| Check | Requirement |
|---|---|
| Clocks | Client and server clocks may differ by no more than 5 minutes |
| DNS | Forward and reverse DNS lookups must both be correct |
| SPN | The service principal name must exist, and must not be registered twice |

Why clocks and DNS matter so much is explained in [[freeipa-ldap-and-kerberos_en#11.7 Why DNS and time matter|VI.E.07 FreeIPA LDAP and Kerberos, section 11.7]].
