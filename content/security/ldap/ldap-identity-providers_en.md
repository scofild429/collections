---
title: "VI-G-22 Identity Providers"
permalink: ldap/ldap_identity_providers_en
---

[[ldap-identity-providers_zh|VI-G-22 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

An **identity provider (IdP)** is a central login service: it turns an LDAP directory into **single sign-on**, where you log in once and get into many applications. This page shows how an IdP uses the directory and how group memberships travel from LDAP into an application, looks at the common identity providers, and lists the key settings for connecting Keycloak to LDAP. Where IdPs sit among the other protocols is in [[ldap-identity-ecosystem_en|VI-G-21 LDAP in the Identity Ecosystem]].

## 1. How an IdP uses LDAP

An IdP takes the job of checking who you are away from each application and does it in one place. You type your password on the IdP's login page, the IdP checks it against LDAP, and then gives the application a signed note saying who you are (a SAML assertion or an OIDC token). It's like a hotel front desk checking your ID once and giving you a key card that every door accepts. The application only has to trust the IdP's signature and never sees your password.

```mermaid
sequenceDiagram
  participant B as Browser
  participant App as Application
  participant IdP as Identity provider
  participant L as LDAP directory
  B->>App: ① Open the application
  App-->>B: ② Redirect to the IdP's login page
  B->>IdP: ③ User name and password
  IdP->>L: ④ Check the password and read the groups
  L-->>IdP: Valid, with the groups
  IdP-->>B: ⑤ A signed SAML assertion or OIDC token
  B->>App: ⑥ Hand over the assertion or token
  Note over App: ⑦ Check the IdP's signature<br/>and map the groups to roles
```

In step ④ the IdP talks LDAP to the directory, much like the search-then-bind login in [[ldap-app-integration_en#2. The search-then-bind login flow|VI-G-16 App Integration §2]]. The group memberships travel along this chain:

```mermaid
flowchart LR
  G1["LDAP group"] --> G2["Group or role in the IdP"]
  G2 --> G3["groups claim in the token<br/>or a SAML attribute"]
  G3 --> G4["Role in the application"]
```

## 2. Common identity providers

| Product | How it connects to the directory |
|---|---|
| Keycloak | Open source. Its User Federation feature connects to LDAP or AD; the key settings are in §3 |
| Microsoft Entra ID | Entra Connect or Cloud Sync copies the company's own AD up to the cloud. There are three ways to sign in: copying password hashes to the cloud, passing each check through to AD, and federation with AD FS |
| Okta | An AD Agent or LDAP Agent installed inside the company network brings in the users and passes password checks back to the directory |
| Authentik | Open source. Can bring in users from LDAP, and can also act as an LDAP server itself |
| Authelia | Open source. Uses LDAP as its user back end |
| Dex | Open source. Its LDAP connector is often used to give Kubernetes an OIDC login |

## 3. Keycloak LDAP settings

| Setting | Meaning | Example |
|---|---|---|
| Vendor | The kind of directory, which sets the default attributes | Active Directory or Other |
| Connection URL | The directory's address | `ldaps://ldap.example.com` |
| Bind DN, Bind credentials | The service account Keycloak logs in with | `cn=svc-keycloak,ou=Services,…` |
| Edit mode | READ_ONLY: only reads; WRITABLE: may write changes back to the directory; UNSYNCED: changes stay in Keycloak | READ_ONLY |
| Users DN | The branch of the directory tree that holds the users | `ou=People,dc=example,dc=com` |
| Username, RDN and UUID attributes | Which attributes hold the login name, the entry's own name part (RDN) and the permanent ID | `uid`, `uid`, `entryUUID`; for AD `sAMAccountName`, `cn`, `objectGUID` |
| Import users, Sync | Whether to copy users into Keycloak's database, and whether to re-sync them regularly, all at once or just the changes | Import, full sync daily |
| Mappers | Turn LDAP attributes and groups into Keycloak ones | group-ldap-mapper, role-ldap-mapper, msad-user-account-control-mapper |

How Keycloak itself works (realms, clients, sessions and tokens) is in [[sso-and-keycloak_en|VI-H-02 SSO and Keycloak]]; the same settings filled in for a FreeIPA directory are in [[sso-and-keycloak_en#8.1 LDAP user federation (the usual way)|VI-H-02 SSO and Keycloak §8.1]].

Keycloak can also use Kerberos for SPNEGO, so a computer already logged in to the Windows domain is signed in as soon as it opens the page ([[ldap-kerberos_en#4. Browser single sign-on with SPNEGO|VI-G-23 Kerberos §4]]).
