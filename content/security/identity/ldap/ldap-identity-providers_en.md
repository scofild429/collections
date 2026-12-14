---
title: "VI.G.23 Identity Providers: Single Sign-On on Top of LDAP"
permalink: ldap/ldap_identity_providers_en
---

[[ldap-identity-providers_zh|VI.G.23 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

An identity provider (IdP) turns an LDAP directory into single sign-on. This note shows how an IdP uses the directory and how groups travel from LDAP into an application, surveys the common identity providers, and lists the key settings for connecting Keycloak to LDAP. Where IdPs sit among the other protocols is in [[ldap-identity-ecosystem_en|VI.G.22 LDAP in the Identity Ecosystem]].

## 1. How an IdP uses LDAP

An IdP takes authentication out of the individual applications and does it in one place. The user types the password on the IdP's login page, the IdP checks it against LDAP, and the IdP then issues a SAML assertion or an OIDC token to the application. The application only has to trust the IdP's signature and never touches the password.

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

In step ④ the IdP talks LDAP to the directory, much like the search-then-bind flow in [[ldap-app-integration_en#2. The search-then-bind login flow|VI.G.17 App Integration §2]]. The group information travels along this chain:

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
| Microsoft Entra ID | Entra Connect or Cloud Sync synchronizes the on-premises AD to the cloud. There are three ways to sign in: password hash synchronization, pass-through authentication, and federation with AD FS |
| Okta | An AD Agent or LDAP Agent installed inside the network imports the users and hands password checks back to the directory |
| Authentik | Open source. Can import users from LDAP, and can also offer an LDAP interface of its own |
| Authelia | Open source. Uses LDAP as its user back end |
| Dex | Open source. Its LDAP connector is often used to give Kubernetes an OIDC login |

## 3. Keycloak LDAP settings

| Setting | Meaning | Example |
|---|---|---|
| Vendor | The directory type, which sets the default attributes | Active Directory or Other |
| Connection URL | The address of the directory | `ldaps://ldap.example.com` |
| Bind DN, Bind credentials | The service account | `cn=svc-keycloak,ou=Services,…` |
| Edit mode | READ_ONLY: read only; WRITABLE: may write back to the directory; UNSYNCED: changes stay in Keycloak | READ_ONLY |
| Users DN | The subtree that holds the users | `ou=People,dc=example,dc=com` |
| Username, RDN and UUID attributes | Which attributes hold the login name, the RDN and the permanent ID | `uid`, `uid`, `entryUUID`; for AD `sAMAccountName`, `cn`, `objectGUID` |
| Import users, Sync | Whether to import users into Keycloak's database, and whether to sync them periodically, in full or incrementally | Import, full sync daily |
| Mappers | Map LDAP attributes and groups into Keycloak | group-ldap-mapper, role-ldap-mapper, msad-user-account-control-mapper |

How Keycloak itself works (realms, clients, sessions and tokens) is in [[sso-and-keycloak_en|VI.H.02 SSO and Keycloak]]; the same settings filled in for a FreeIPA directory are in [[sso-and-keycloak_en#8.1 LDAP user federation (the usual way)|VI.H.02 its section 8.1]].

Keycloak can also use Kerberos for SPNEGO, so that a computer already logged in to the Windows domain signs in automatically when it opens the page ([[ldap-kerberos_en#4. Browser single sign-on with SPNEGO|VI.G.24 Kerberos §4]]).
