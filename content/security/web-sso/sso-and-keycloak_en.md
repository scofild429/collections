---
title: "VI-H-02 SSO and Keycloak"
aliases:
  - SSO
  - Keycloak
  - SSO and Keycloak
permalink: infra/web_and_cross_system_identity/sso_and_keycloak_en
---

[[sso-and-keycloak_zh|VI-H-02 中文版]] · [[security/web-sso/index|VI-H Web single sign-on]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

**Single sign-on (SSO)** lets one login work for many applications, the way one wristband gets you into every stage at a festival. This page explains how that works, how long each session and token lasts, what **Keycloak** (the login server we use) is made of, and how Keycloak uses FreeIPA as its list of users. The protocol underneath (the OIDC code flow, tokens, checking a JWT) is in [[oauth2-oidc-and-jwt_en|VI-H-01 OAuth 2.0, OIDC and JWT]].

![VI-I-02 Unified identity workflow (A3). Steps A19–A24 in band A are the single sign-on to a second application; panel P4 is the Keycloak realm with LDAP federation to FreeIPA, P5 the OIDC clients](identity_workflow_a3.svg)

Example: Keycloak at `https://auth.example.org`, realm `hpc`; applications Portal, JupyterHub and Grafana.

## 1. What single sign-on is

**SSO** means a user logs in once and reuses that login across several applications. It's something a system can do, not one particular protocol: OIDC, SAML 2.0, CAS and Kerberos (SPNEGO in browsers, GSSAPI for SSH) all offer it in their own setting. Kerberos SSO inside the cluster is described in [[freeipa-ldap-and-kerberos_en#10. Kerberos essentials|VI-E-07 Kerberos]]; this page is about web SSO through Keycloak.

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

- Every application has its **own** registration, tokens and local session. Applications share no passwords and no tokens; they all trust the same realm.
- The SSO cookies belong to Keycloak's site and no application can read them. The browser sends them because the redirect takes the whole page to Keycloak.
- An application can ask for more than the current session gives (`prompt=login`, `max_age`, or `acr_values` to step up to multi-factor login); Keycloak then asks the user again despite SSO.
- "Silent" checks in hidden iframes (`prompt=none`, Keycloak's session-status iframe) rely on third-party cookies and break where browsers block them; full-page redirects and refresh tokens hold up better.
- SSO works across protocols: SAML and OIDC clients of one realm share the SSO session.

## 3. Session and token lifetimes

| Object | Keycloak setting | Default | In our example | Purpose |
|---|---|---|---|---|
| Authorisation code | Client login timeout | 1 minute | 60 s | Swapped once for tokens |
| Access token | Access Token Lifespan | 5 minutes | 5 minutes | Using APIs |
| Refresh token | Limited by SSO Session Idle / Max (or Client Session Idle / Max) | Follows the session | — | Getting new tokens |
| SSO session idle | SSO Session Idle | 30 minutes | 30 minutes | Ends a central session nobody is using |
| SSO session maximum | SSO Session Max | 10 hours | 8 hours | Upper limit on the central session |
| Offline token | Offline Session Idle (optionally Offline Session Max) | 30 days unused | — | Getting new tokens for a long time without an SSO session |
| Login page | Login timeout | 30 minutes | — | Time to fill in the login form |
| Application session | Set by the application | — | 4 hours | The application's own login |

- An access token running out doesn't log the user out: the application quietly gets a new one.
- An application session longer than the SSO session keeps the user signed in to that application after the central session has ended, unless it refreshes or receives a back-channel logout.
- Logging out of one application doesn't log you out of the others; logging out everywhere needs the OIDC logout mechanisms ([[oauth2-oidc-and-jwt_en#4.8 Logout (A26–A27)|VI-H-01 logout]]). Tokens already handed out may keep working until they run out ([[identity-across-kubernetes-hpc-cephfs_en#9. Deprovisioning and revocation latency|VI-I-03 revocation latency]]).

## 4. Keycloak in one picture

Keycloak is open-source software for logins and access (IAM) (Apache 2.0, a CNCF incubating project; the Red Hat build of Keycloak is the supported version) that implements OIDC, OAuth 2.0 and SAML 2.0. It has run on Quarkus since version 17.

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

- Since Keycloak 26, user sessions are saved in the database by default and survive restarts; Infinispan is still a cache.
- Gather the login and admin **events** together with the other identity logs (KDC, LDAP, SSSD, sshd, sudo, Kubernetes audit, Slurm accounting): checking logins without keeping records is only half the job.

## 5. Core concepts

| Concept | Meaning |
|---|---|
| Realm | A walled-off space with its own users, clients, keys and login steps. Only use `master` to manage Keycloak itself |
| Client | A registered application. "Client authentication" on = confidential (can keep a secret), off = public |
| User | An account with passwords or other credentials, attributes and required actions |
| Group | A set of users that can contain other groups; members get its roles and attributes |
| Role | A permission label: realm roles, client roles, composite roles; `default-roles-<realm>` goes to every user |
| Client scope | A reusable bundle of protocol mappers and roles; default scopes always apply, optional ones when asked for |
| Authentication flow | The steps of a login (browser, direct grant, first broker login …) |
| Required action | Something the user must do at their next login: change password, set up a one-time-code app, confirm email, register a passkey |
| Protocol mapper | Puts attributes, groups, roles and audiences into token claims |
| User profile | Which attributes exist and who may see or change them (for example `uidNumber` admin-only) |
| User federation | An outside directory: LDAP (FreeIPA, Active Directory), Kerberos, custom |
| Identity brokering | Hands the login off to an outside OIDC/SAML login provider |
| Session | User (SSO), client and offline sessions |
| Events | Login and admin events, kept as a record |

One Keycloak can host several realms, each with many clients.

## 6. Endpoints

Relative to the issuer `https://auth.example.org/realms/hpc`:

| Path | Function |
|---|---|
| `/.well-known/openid-configuration` | Discovery: issuer, endpoint addresses, `jwks_uri`, what it supports. Clients should read the addresses from here |
| `/protocol/openid-connect/auth` | Authorisation endpoint (where the login starts) |
| `/protocol/openid-connect/token` | Token endpoint: codes, refresh, client credentials, device codes |
| `/protocol/openid-connect/userinfo` | User claims for a valid access token |
| `/protocol/openid-connect/certs` | JWKS: the public signing keys |
| `/protocol/openid-connect/logout` | Logout started by the application |
| `/protocol/openid-connect/token/introspect` | Asking whether a token is still good (introspection), RFC 7662 (logged-in clients only) |
| `/protocol/openid-connect/revoke` | Cancelling a token, RFC 7009 |
| `/protocol/openid-connect/auth/device` | Device authorisation, RFC 8628 |
| `/protocol/openid-connect/ext/par/request` | Pushed authorisation requests, RFC 9126 |

Keycloak before 17 served these under `/auth/realms/…`.

## 7. Application user records

OIDC takes passwords off an application's hands, but not user data: project memberships, quotas, preferences and application permissions may still live in the application.

```json
{
  "local_user_id": 42,
  "oidc_issuer": "https://auth.example.org/realms/hpc",
  "oidc_subject": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "project": "research-01"
}
```

- Identify outside users by **`(iss, sub)`**, the only pair OIDC promises will stay the same and be unique, not by user names or email addresses, which can change. Pairwise subject IDs differ for each client, so matching up users across applications needs a list you keep on purpose.
- In Keycloak, `sub` is Keycloak's own internal user ID, not the FreeIPA user name or UID. For a user read from LDAP it's created when Keycloak first imports or links the user, so deleting and re-creating the LDAP connection, or importing users again, can change it. Also put a directory attribute that never changes and can't be edited (`uid` or `ipaUniqueID`) into a claim.
- Turning `(iss, sub)` into a Linux UID/GID is a separate, protected step: [[identity-across-kubernetes-hpc-cephfs_en#5. From (iss, sub) to UID and GID|VI-I-03 from (iss, sub) to UID/GID]].

## 8. Keycloak and FreeIPA

FreeIPA is the master list of users and groups; Keycloak is the front door for the web. There are several ways to connect them.

### 8.1 LDAP user federation (the usual way)

Keycloak searches FreeIPA's LDAP for users and groups and checks a password by **logging in to LDAP as the user** over LDAPS. FreeIPA passwords are never copied into Keycloak, and FreeIPA stays the master list. The LDAP side of this (search, then log in as the user, groups from `memberOf`) is described in [[freeipa-ldap-and-kerberos_en#11.4 Applications in Kubernetes (JupyterHub, Keycloak)|VI-E-07 LDAP and Kerberos]].

The image shows this server as `ipa.example.org`; with the setup from the FreeIPA notes the settings are:

| Setting | Value |
|---|---|
| Vendor | Red Hat Directory Server |
| Connection URL | `ldaps://ipa01.idm.example.com ldaps://ipa02.idm.example.com` (backups separated by spaces) |
| Bind DN | A read-only system account, e.g. `uid=keycloak,cn=sysaccounts,cn=etc,dc=idm,dc=example,dc=com`, created as in [[freeipa-ldap-and-kerberos_en#5. Application bind accounts\|VI-E-07 bind accounts]] |
| Users DN | `cn=users,cn=accounts,dc=idm,dc=example,dc=com` |
| Username / RDN attribute | `uid` |
| UUID attribute | `ipaUniqueID` |
| User object classes | `inetOrgPerson, organizationalPerson` |
| Edit mode | `READ_ONLY` |
| Mappers | Group LDAP mapper on `cn=groups,cn=accounts,dc=idm,dc=example,dc=com`; read-only attribute mappers (for example `uidNumber`) only if applications need them |

What each setting means, with the values for Active Directory, is in [[ldap-identity-providers_en#3. Keycloak LDAP settings|VI-G-22 Identity Providers, section 3]].

- Keycloak has to trust the IdM CA for LDAPS. In Kubernetes: `KC_TRUSTSTORE_PATHS` pointing at the CA from a ConfigMap ([[kubernetes-trust-freeipa-ca_en#5. Applications that talk to FreeIPA|VI-F-01 Kubernetes trust]]). Keycloak always checks the LDAP server's host name.
- Users with a one-time-code token in FreeIPA: if `EnforceLDAPOTP` is set, an LDAP login needs password + code; otherwise do multi-factor login in Keycloak's own login steps ([[freeipa-users-groups-and-policy_en#9. Two-factor, passkeys and external identity providers|VI-E-06 two-factor]]).

### 8.2 Kerberos (SPNEGO)

With an `HTTP/auth.example.org` service principal and its keytab, Keycloak accepts Kerberos tickets from browsers on joined desktops: users who already hold a TGT log in to the web without a password. This is the Linux → web direction.

### 8.3 SSSD federation provider

Keycloak also comes with a provider that uses SSSD (D-Bus InfoPipe and PAM) on the Keycloak machine. It needs the Keycloak machine to have joined IdM as a client, and it's less common than reading users from LDAP.

### 8.4 Identity brokering

Keycloak hands the login off to an outside OIDC or SAML login provider (a university login, for example) and trusts its answer, instead of reading a directory. The *first broker login* steps link outside identities to existing users; linking them automatically by email is only safe if the outside provider checks that addresses are real.

### 8.5 The reverse: FreeIPA delegating to Keycloak

FreeIPA can hand a user's login **to** an OAuth 2.0 login provider such as Keycloak through the device grant: at `kinit` or login the user is shown a web address and a code, approves in a browser, and the KDC issues an ordinary Kerberos TGT. It's one of the few ways to turn a web (OIDC) login into a Linux login. On the Keycloak side, create a client for FreeIPA with the device authorisation grant switched on; the IdM commands (`ipa idp-add`, `ipa user-mod --user-auth-type=idp`) are in [[freeipa-users-groups-and-policy_en#9. Two-factor, passkeys and external identity providers|VI-E-06 Users, Groups and Policy]]. Other bridges between web and Linux identity: [[identity-across-kubernetes-hpc-cephfs_en#2. Bridging the web and Linux paths|VI-I-03 bridging]].

## 9. References

- Keycloak [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/), [Securing applications with OIDC](https://www.keycloak.org/securing-apps/oidc-layers), [Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore).
- FreeIPA [external IdP design](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html).
- OpenID Connect [Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html).
