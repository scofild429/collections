---
title: "VI-G-23 Kerberos and LDAP"
permalink: ldap/ldap_kerberos_en
---

[[ldap-kerberos_zh|VI-G-23 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

**Kerberos** and LDAP work as a pair: Kerberos hands out tickets that prove who you are, and LDAP stores the information about people and groups. This page explains how tickets replace passwords, how one server can do both jobs, how to log in to LDAP with a Kerberos ticket, how browsers can sign you in without a password (through **SPNEGO**), and what to check first when Kerberos fails.

## 1. Tickets instead of passwords

Kerberos lets you type your password only once. When you log in, your computer trades the password for a **ticket-granting ticket (TGT)** from the **KDC** (Key Distribution Center), a bit like getting a day wristband at a festival entrance. Later, to reach a file server, a database or a website, it trades the TGT for a ticket just for that service. Your password never crosses the network again.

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

The full exchange, with the AS and TGS steps, keytabs and how long tickets last, is in [[freeipa-ldap-and-kerberos_en#10. Kerberos essentials|VI-E-07 FreeIPA LDAP and Kerberos, section 10]], with FreeIPA as the example.

## 2. One server with two roles

An Active Directory (AD) domain controller is both an LDAP server and a KDC. The accounts, the keys made from passwords and the service names (service principal names, SPNs) are all stored in the directory, and the KDC reads them from there.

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
| FreeIPA | The same combination ([[ldap-implementations_en#4. FreeIPA and the full identity stack\|VI-G-04 Implementations §4]]) |
| MIT Kerberos, set up on its own | Can use LDAP to store its data |

## 3. Binding to LDAP with Kerberos

A computer that already holds a ticket can log in to LDAP (bind) with SASL GSSAPI, without sending a password ([[ldap-security_en#2. Authentication and bind methods|VI-G-10 Security §2]]). For example, get a ticket first, then search with `-Y GSSAPI` and the usual starting point (base), filter and attributes:

```bash
kinit zhangsan
ldapsearch -Y GSSAPI -H ldap://dc01.corp.example.com …
```

## 4. Browser single sign-on with SPNEGO

When a company-internal website turns on SPNEGO (HTTP Negotiate), a computer that's logged in to the domain proves who you are with its ticket as soon as you open the page, with no password box. Keycloak, Apache and IIS all support it; for Keycloak see [[ldap-identity-providers_en#3. Keycloak LDAP settings|VI-G-22 Identity Providers §3]].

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
| Clocks | The clocks on your computer and the server can't be more than 5 minutes apart |
| DNS | Looking up a name gives the IP, and looking up the IP gives the name back; both must be right |
| SPN | The service name must exist, and must not be registered twice |

Why clocks and DNS matter so much is explained in [[freeipa-ldap-and-kerberos_en#11.7 Why DNS and time matter|VI-E-07 FreeIPA LDAP and Kerberos, section 11.7]].
