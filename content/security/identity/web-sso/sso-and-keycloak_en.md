---
title: "VI.H.02 Single Sign-On and Keycloak"
aliases:
  - SSO
  - Keycloak
  - SSO and Keycloak
permalink: infra/web_and_cross_system_identity/sso_and_keycloak_en
---

[[sso-and-keycloak_zh|VI.H.02 中文版]] · [[security/identity/web-sso/index|VI.H.00 Web single sign-on]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

Single sign-on lets one login serve many applications. This note explains how that works, how long each session and token lives, what Keycloak is made of, and how Keycloak uses FreeIPA as its user directory. The protocol underneath (the OIDC code flow, tokens, JWT validation) is in [[oauth2-oidc-and-jwt_en|VI.H.01 OAuth 2.0, OIDC and JWT]].

![VI.I.02 Unified identity workflow (A3). Steps A19–A24 in band A are the single sign-on to a second application; panel P4 is the Keycloak realm with LDAP federation to FreeIPA, P5 the OIDC clients](identity_workflow_a3.svg)

Example: Keycloak at `https://auth.example.org`, realm `hpc`; applications Portal, JupyterHub and Grafana.

## 1. What single sign-on is

**SSO** means a user authenticates once and reuses that authentication across several applications. It is a capability, not a protocol: OIDC, SAML 2.0, CAS and Kerberos (SPNEGO in browsers, GSSAPI for SSH) all provide it in their own setting. Kerberos SSO inside the cluster is described in [[freeipa-ldap-and-kerberos_en#10. Kerberos essentials|VI.E.07 Kerberos]]; this note is about web SSO through Keycloak.

## 2. How a second application reuses the login

Portal, JupyterHub and Grafana are clients of the same Keycloak realm:

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Portal
    participant K as Keycloak
    participant J as JupyterHub
    B->>P: First visit to Portal
    P-->>B: Redirect to Keycloak
    B->>K: Login (password + MFA)
    K-->>B: SSO cookies for auth.example.org, redirect with a code
    B->>P: Callback with the code
    P->>K: Exchange the code
    K-->>P: Portal's tokens
    P-->>B: Portal session cookie
    B->>J: First visit to JupyterHub
    J-->>B: Redirect to Keycloak
    B->>K: Authorisation request (the browser sends the Keycloak SSO cookie)
    K-->>B: Session valid, no prompt: redirect with a new code
    B->>J: Callback with the code
    J->>K: Exchange the code
    K-->>J: JupyterHub's own tokens (aud = jupyterhub)
    J-->>B: JupyterHub session cookie
```

- Every application has its **own** client registration, tokens and local session. Applications share no passwords and no tokens; they trust the same realm.
- The SSO cookies belong to Keycloak's host and no application can read them. They are sent because the redirect is a top-level navigation to Keycloak.
- An application can demand more than the current session offers (`prompt=login`, `max_age`, or `acr_values` for step-up to MFA); Keycloak then prompts despite SSO.
- "Silent" checks in hidden iframes (`prompt=none`, Keycloak's session-status iframe) depend on third-party cookies and break where browsers block them; top-level redirects and refresh tokens are more robust.
- SSO works across protocols: SAML and OIDC clients of one realm share the SSO session.

## 3. Session and token lifetimes

| Object | Keycloak setting | Default | In our example | Purpose |
|---|---|---|---|---|
| Authorisation code | Client login timeout | 1 minute | 60 s | One-time exchange |
| Access token | Access Token Lifespan | 5 minutes | 5 minutes | API access |
| Refresh token | Bounded by SSO Session Idle / Max (or Client Session Idle / Max) | Follows the session | — | New tokens |
| SSO session idle | SSO Session Idle | 30 minutes | 30 minutes | Ends an inactive central session |
| SSO session maximum | SSO Session Max | 10 hours | 8 hours | Caps the central session |
| Offline token | Offline Session Idle (optionally Offline Session Max) | 30 days idle | — | Long-lived refresh without an SSO session |
| Login page | Login timeout | 30 minutes | — | Time to complete the login form |
| Application session | Set by the application | — | 4 hours | The application's own login |

- An expired access token does not log the user out: the application refreshes it.
- An application session longer than the SSO session keeps the user signed in to that application after the central session ended, unless it refreshes or receives back-channel logout.
- Logging out of one application does not log out the others; global logout needs the OIDC logout mechanisms ([[oauth2-oidc-and-jwt_en#4.8 Logout (A26–A27)|VI.H.01 logout]]). Tokens already issued may live until they expire ([[identity-across-kubernetes-hpc-cephfs_en#9. Deprovisioning and revocation latency|VI.I.03 revocation latency]]).

## 4. Keycloak in one picture

Keycloak is open-source IAM software (Apache 2.0, a CNCF incubating project; the Red Hat build of Keycloak is the supported distribution) that implements OIDC, OAuth 2.0 and SAML 2.0. It has run on Quarkus since version 17.

```mermaid
flowchart TD
    A[Web applications / APIs] --> P[OIDC / OAuth 2.0 / SAML endpoints]
    AD[Administrators] --> AC[Admin console and Admin REST API]
    subgraph K[Keycloak]
        P --> F[Authentication flows: password, OTP, passkey, Kerberos, brokering]
        P --> T[Token issuance, refresh, introspection, revocation]
        P --> S[SSO sessions and logout]
        P --> R[Groups, roles, client scopes, protocol mappers]
        AC --> R
        F --> U[User storage / federation / brokering]
        R --> U
        S --> C[(Infinispan caches)]
        T --> EV[Events and admin audit log]
    end
    U --> D[(Keycloak database, e.g. PostgreSQL)]
    S --> D
    U --> E[External LDAP / FreeIPA]
    U --> I[External OIDC / SAML IdP]
```

- Since Keycloak 26, user sessions are persisted in the database by default and survive restarts; Infinispan remains a cache.
- Collect the login and admin **events** with the other identity logs (KDC, LDAP, SSSD, sshd, sudo, Kubernetes audit, Slurm accounting): authentication without accounting is only half of IAM.

## 5. Core concepts

| Concept | Meaning |
|---|---|
| Realm | Isolated domain of users, clients, keys and flows. Use `master` only to administer Keycloak itself |
| Client | A registered application. "Client authentication" on = confidential, off = public |
| User | Identity with credentials, attributes and required actions |
| Group | Hierarchical set of users; members inherit its roles and attributes |
| Role | Permission label: realm roles, client roles, composite roles; `default-roles-<realm>` goes to every user |
| Client scope | Reusable set of protocol mappers and role scope; default scopes always apply, optional ones on request |
| Authentication flow | The steps of a login (browser, direct grant, first broker login …) |
| Required action | Something the user must do at next login: update password, configure OTP, verify email, register a passkey |
| Protocol mapper | Puts attributes, groups, roles and audiences into token claims |
| User profile | Which attributes exist and who may see or edit them (e.g. `uidNumber` admin-only) |
| User federation | An external directory: LDAP (FreeIPA, Active Directory), Kerberos, custom |
| Identity brokering | Delegates login to an external OIDC/SAML IdP |
| Session | User (SSO), client and offline sessions |
| Events | Login and admin events for auditing |

One Keycloak can host several realms, each with many clients.

## 6. Endpoints

Relative to the issuer `https://auth.example.org/realms/hpc`:

| Path | Function |
|---|---|
| `/.well-known/openid-configuration` | Discovery: issuer, endpoint URLs, `jwks_uri`, capabilities. Clients should read endpoints from here |
| `/protocol/openid-connect/auth` | Authorisation endpoint |
| `/protocol/openid-connect/token` | Token endpoint: codes, refresh, client credentials, device codes |
| `/protocol/openid-connect/userinfo` | User claims for a valid access token |
| `/protocol/openid-connect/certs` | JWKS: the public signing keys |
| `/protocol/openid-connect/logout` | RP-initiated logout |
| `/protocol/openid-connect/token/introspect` | Introspection, RFC 7662 (authenticated clients only) |
| `/protocol/openid-connect/revoke` | Revocation, RFC 7009 |
| `/protocol/openid-connect/auth/device` | Device authorisation, RFC 8628 |
| `/protocol/openid-connect/ext/par/request` | Pushed authorisation requests, RFC 9126 |

Keycloak before 17 served these under `/auth/realms/…`.

## 7. Application user records

OIDC frees applications from passwords, not from user data: project memberships, quotas, preferences and application permissions may still live in the application.

```json
{
  "local_user_id": 42,
  "oidc_issuer": "https://auth.example.org/realms/hpc",
  "oidc_subject": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "project": "research-01"
}
```

- Key external identities on **`(iss, sub)`**, the only pair OIDC guarantees stable and unique, not on usernames or e-mail addresses, which can change. Pairwise subject identifiers differ per client, so correlating users across applications needs an explicit mapping.
- In Keycloak, `sub` is Keycloak's internal user ID, not the FreeIPA username or UID. For an LDAP-federated user it is assigned when Keycloak first imports or links the user, so deleting and re-creating the federation provider, or re-importing users, can change it. Also map a stable, read-only directory attribute (`uid` or `ipaUniqueID`) into a claim.
- Turning `(iss, sub)` into a Linux UID/GID is a separate, protected step: [[identity-across-kubernetes-hpc-cephfs_en#5. From (iss, sub) to UID and GID|VI.I.03 from (iss, sub) to UID/GID]].

## 8. Keycloak and FreeIPA

FreeIPA is the authoritative directory of users and groups; Keycloak is the web front door. There are several ways to connect them.

### 8.1 LDAP user federation (the usual way)

Keycloak searches FreeIPA's LDAP for users and groups and checks a password by **binding as the user** over LDAPS. FreeIPA passwords are never copied into Keycloak, and FreeIPA stays authoritative. The LDAP side of this (search, then bind as the user, groups from `memberOf`) is described in [[freeipa-ldap-and-kerberos_en#11.4 Applications in Kubernetes (JupyterHub, Keycloak)|VI.E.07 LDAP and Kerberos]].

The image draws this server as `ipa.example.org`; with the deployment of the FreeIPA notes the settings are:

| Setting | Value |
|---|---|
| Vendor | Red Hat Directory Server |
| Connection URL | `ldaps://ipa01.idm.example.com ldaps://ipa02.idm.example.com` (space-separated fallbacks) |
| Bind DN | A read-only system account, e.g. `uid=keycloak,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com`, created as in [[freeipa-ldap-and-kerberos_en#5. Application bind accounts\|VI.E.07 bind accounts]] |
| Users DN | `cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| Username / RDN attribute | `uid` |
| UUID attribute | `ipaUniqueID` |
| User object classes | `inetOrgPerson, organizationalPerson` |
| Edit mode | `READ_ONLY` |
| Mappers | Group LDAP mapper on `cn=groups,cn=accounts,dc=idm,dc=example,dc=com`; read-only attribute mappers (e.g. `uidNumber`) only if applications need them |

What each setting means, with the values for Active Directory, is in [[ldap-identity-providers_en#3. Keycloak LDAP settings|VI.G.23 Identity Providers, section 3]].

- Keycloak must trust the IdM CA for LDAPS. In Kubernetes: `KC_TRUSTSTORE_PATHS` pointing at the CA from a ConfigMap ([[kubernetes-trust-freeipa-ca_en#5. Applications that talk to FreeIPA|VI.F.01 Kubernetes trust]]). Keycloak always verifies the LDAP server's host name.
- Users with an OTP token in FreeIPA: if `EnforceLDAPOTP` is set, an LDAP bind needs password+OTP; otherwise do MFA in Keycloak's own flow ([[freeipa-users-groups-and-policy_en#9. Two-factor, passkeys and external identity providers|VI.E.06 two-factor]]).

### 8.2 Kerberos (SPNEGO)

With an `HTTP/auth.example.org` service principal and its keytab, Keycloak accepts Kerberos tickets from browsers on enrolled desktops: users who already hold a TGT log in to the web without a password. This is the Linux → web direction.

### 8.3 SSSD federation provider

Keycloak also ships a provider that uses SSSD (D-Bus InfoPipe and PAM) on the Keycloak host. It requires the Keycloak host to be an enrolled IdM client and is less common than LDAP federation.

### 8.4 Identity brokering

Keycloak delegates the login to an external OIDC or SAML IdP (a university login, for example) and trusts its result, rather than reading a directory. The *first broker login* flow links external identities to existing users; automatic linking by e-mail is safe only if the external IdP verifies addresses.

### 8.5 The reverse: FreeIPA delegating to Keycloak

FreeIPA can hand a user's authentication **to** an OAuth 2.0 IdP such as Keycloak through the device grant: at `kinit` or login the user is shown a URL and code, approves in a browser, and the KDC issues a normal Kerberos TGT. It is one of the few ways to turn a web (OIDC) login into a Linux credential. On the Keycloak side, create a client for FreeIPA with the device authorisation grant enabled; the IdM commands (`ipa idp-add`, `ipa user-mod --user-auth-type=idp`) are in [[freeipa-users-groups-and-policy_en#9. Two-factor, passkeys and external identity providers|VI.E.06 Users, Groups and Policy]]. Other bridges between web and Linux identity: [[identity-across-kubernetes-hpc-cephfs_en#2. Bridging the web and Linux paths|VI.I.03 bridging]].

## 9. References

- Keycloak [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/), [Securing applications with OIDC](https://www.keycloak.org/securing-apps/oidc-layers), [Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore).
- FreeIPA [external IdP design](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html).
- OpenID Connect [Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html).
