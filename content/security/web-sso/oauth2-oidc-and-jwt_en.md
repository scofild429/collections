---
title: "VI-H-01 OAuth 2.0, OIDC, JWT"
aliases:
  - OAuth 2.0 and OIDC
  - OIDC
  - JWT
permalink: infra/web_and_cross_system_identity/oauth2_oidc_and_jwt_en
---

[[oauth2-oidc-and-jwt_zh|VI-H-01 中文版]] · [[security/web-sso/index|VI-H Web single sign-on]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

When you click "Log in with your university account", a web application hands the login to a central login service (an **identity provider**) and then has to trust the answer it gets back.

This page explains how that works, and how the APIs behind the application can trust it too. It covers three standards: **OAuth 2.0** (letting an app act for you with limited rights), **OpenID Connect** (a "who logged in" layer on top of it) and **JWT** (the format of the tokens they pass around). The identity provider in the examples is Keycloak; Keycloak itself and single sign-on are in [[sso-and-keycloak_en|VI-H-02 SSO and Keycloak]], and the Linux side of identity is in [[linux-identity-sssd-nss-pam_en|VI-I-01 Linux Identity]].

![VI-I-02 Unified identity workflow (A3). Band A, the web path, is the subject of this note: steps A1–A15 are the login of section 4, A16–A18 the API call, A25–A27 refresh and logout. The table at the bottom right lists every token and its lifetime](identity_workflow_a3.svg)

Example (it matches the image): Keycloak at `https://auth.example.org`, realm `hpc`; web application `portal` at `https://portal.example.org`; API `hpc-api`; user `alice`. Defaults are those of Keycloak 26.x; Keycloak 17 and later serve paths without the old `/auth` prefix.

## 1. Identity and access: the vocabulary

| Concept | Abbreviation | Question | Example |
|---|---|---|---|
| Identification | — | Who do you say you are? | The user name alice |
| Authentication | AuthN | How do you prove it? | Password, passkey, Kerberos ticket, multi-factor login |
| Authorisation | AuthZ | What may you do? | Open a project, use GPUs, submit jobs |
| Identity management | IdM | How are accounts looked after from start to finish? | Create, switch off, delete users; put them in groups |
| Accounting / auditing | — | What did you do, when, from where? | Login events, records of tokens handed out, sudo logs, Slurm accounting |

**Logging in doesn't open every door.** It proves who someone is; the system that owns a resource still decides, giving no more than needed, what they may do there.

**One central login.** When every application keeps its own list of users and scrambled passwords, accounts get duplicated, password changes don't spread, multi-factor login gets built again and again, people reuse passwords, and some systems get forgotten when someone leaves. Instead, applications **hand the login to a trusted identity provider (IdP)**: they never check passwords themselves, they check a **signed "this person logged in" note** from the IdP and then decide for themselves what the user may do.

In browser protocols (OIDC, SAML) the user's browser carries redirects back and forth between the application and the IdP (the **front channel**), and the application may also call the IdP directly over TLS (the **back channel**).

```mermaid
flowchart TD
    U[User browser] -->|visit| A[Application A]
    U -->|visit| B[Application B]
    A -.->|redirect the browser to log in| I[Central identity provider]
    B -.->|redirect the browser to log in| I
    U -->|authenticate once| I
    I -->|check credentials| D[(User directory)]
    I -->|signed authentication result| A
    I -->|signed result, existing SSO session reused| B
```

Where OAuth, OIDC, SAML, Keycloak, FreeIPA, SSSD and the rest each fit is mapped in [[identity-and-pki-overview_en|VI-A-01 the overview]]; how the same protocols divide the work around an LDAP directory, together with Kerberos, RADIUS and SCIM, is in [[ldap-identity-ecosystem_en#2. Which protocol does what|VI-G-21 LDAP in the Identity Ecosystem, section 2]].

## 2. OAuth 2.0: delegated authorisation

OAuth 2.0 (RFC 6749, bearer token use in RFC 6750) lets an app (the **client**) get limited access to a web service, for a person or for itself, without ever getting the person's password. Think of a hotel key card: the front desk gives you a card that opens only your room, only until checkout, and you never get the master key. The current security advice is RFC 9700 (OAuth 2.0 Security Best Current Practice, 2025); OAuth 2.1, still an IETF draft, builds it into the core.

Example: a photo editor reads files from your cloud storage. You log in and say yes at the authorisation server; the editor gets an **access token** and calls the storage API with it. It never sees your storage password.

### 2.1 Four roles and the authorisation code grant

| Role | Responsibility |
|---|---|
| Resource owner | Can give access to a protected resource; a person: the end user |
| Client | The application asking for access |
| Authorisation server | Logs the resource owner in, asks for their OK, hands out access tokens (and optionally refresh tokens) |
| Resource server | Holds the resources, checks access tokens, enforces who gets in |

```mermaid
sequenceDiagram
    participant U as User (resource owner) and browser
    participant C as Client application
    participant A as Authorisation server
    participant R as Resource server
    U->>C: Start
    C-->>U: Redirect to the authorisation endpoint
    U->>A: Authenticate, consent if required
    A-->>U: Redirect back with an authorisation code
    U->>C: Browser delivers the code
    C->>A: Back channel: exchange the code
    A-->>C: Access token (and optional refresh token)
    C->>R: API request with the access token
    R->>R: Validate token and permissions
    R-->>C: Resources
```

### 2.2 Client types

| Type | Examples | Authenticates to the token endpoint with |
|---|---|---|
| Confidential | Web apps that run on a server, backend services | Client secret (`client_secret_basic` / `client_secret_post`), signed JWT (`private_key_jwt`) or mutual TLS |
| Public | Single-page apps, phone and desktop apps, command-line tools | Nothing: it can't keep a secret, so PKCE is required and tokens should be short-lived or tied to the sender |

### 2.3 Grant types

| Grant | Use | Status |
|---|---|---|
| Authorisation code + PKCE | Any client acting for a user in a browser or app | Recommended for every client that users touch (RFC 9700) |
| Client credentials | Service to service, no user | The token stands for the client (a Keycloak "service account") |
| Device authorisation (RFC 8628) | Command-line tools and devices without a usable browser, for example HPC login shells | The user says yes on a second device by typing in a code |
| Refresh token | New access tokens without bothering the user | Replacing it each time (rotation) or tying it to the sender is recommended, especially for public clients |
| Token exchange (RFC 8693) | A service swaps one token for another (acting for someone, new audience) | Keycloak supports it; switch it on and limit it per client |
| Implicit | Tokens in the URL fragment | **Outdated, don't use** |
| Resource owner password credentials | The client collects the password | **Outdated**: exposes the password, skips multi-factor login and SSO |

### 2.4 Access tokens and scopes

```http
GET /api/files HTTP/1.1
Host: storage.example.org
Authorization: Bearer <access_token>
```

- **Scope:** a list of permissions, separated by spaces, that the client asks for (`files.read`). The server may give fewer; the resource server enforces them.
- **Format:** a JWT (profile in RFC 9068) or a meaningless string the resource server checks by asking the server (introspection, RFC 7662). OAuth doesn't say which; Keycloak issues JWTs.
- **Bearer tokens:** whoever holds the token can use it, like cash. Only send it over TLS, never in a URL, and keep it short-lived. Tokens tied to the sender, DPoP (RFC 9449) and tokens bound to mutual TLS (RFC 8705), link it to a key the client holds; recent Keycloak supports both.

**An access token isn't proof that someone logged in.** It's meant for the API, not the client, and a token issued to another client could be slipped in instead. Using one as a login result is a well-known mistake; this is the gap OIDC fills.

## 3. OpenID Connect: authentication on top of OAuth

OpenID Connect Core 1.0 (OpenID Foundation 2014, corrections 2023; also ISO/IEC 26131:2024) adds a "who are you" layer: the client learns *that* the user logged in, *when* and *how*, and gets standard details about them (claims).

```text
+--------------------------------------------------------------+
| OpenID Connect: ID token, UserInfo, standard claims,         |
|                 discovery, session management, logout        |
+--------------------------------------------------------------+
| OAuth 2.0: access token, refresh token, scope,               |
|            authorisation code, PKCE, grant types             |
+--------------------------------------------------------------+
| HTTPS (TLS)                                                  |
+--------------------------------------------------------------+
```

| Function | OAuth 2.0 | OIDC |
|---|---|---|
| Access to resources on someone's behalf | Yes | Yes |
| Standard login result | Not defined | **ID token** (always a JWT) |
| Standard user details | Not defined | Standard claims, UserInfo endpoint |
| Discovery metadata | RFC 8414 | `/.well-known/openid-configuration` |
| Logout | Only token revocation (RFC 7009) | RP-initiated, front-channel and back-channel logout |
| Web single sign-on | Not enough on its own | The usual basis |

The `openid` scope turns a request for access into a request to log in:

| Scope | Requests |
|---|---|
| `openid` | Required: an ID token and the `sub` claim |
| `profile` | Name, preferred username, locale and similar |
| `email` | `email`, `email_verified` |
| `address`, `phone` | Postal address, phone number |
| `offline_access` | A refresh token that outlives the SSO session (a Keycloak "offline token") |

What actually comes back depends on the server. In Keycloak, scopes are **client scopes**: default ones (`profile`, `email`, `roles`, `web-origins`, `acr`, `basic`) are always added, optional ones only when asked for. OIDC defines three flows (authorisation code, implicit, hybrid); for anything new use only the **authorisation code flow with PKCE**.

### 3.1 Three tokens, not interchangeable

| Token | Meant for | Format | Purpose |
|---|---|---|---|
| ID token | The client (`aud` = its `client_id`) | Always a signed JWT, optionally encrypted | Tells the application who logged in and how |
| Access token | The resource server / API | Meaningless string or JWT (Keycloak: JWT) | Carries the access that was given |
| Refresh token | Only the issuer's token endpoint | Meaningless to the client (Keycloak: a JWT signed with a realm HMAC key) | Gets new tokens |

Don't use an ID token for API calls (Kubernetes OIDC login is a deliberate, documented exception with its own audience: [[identity-across-kubernetes-hpc-cephfs_en#6. Kubernetes API access with Keycloak|VI-I-03 Kubernetes API]]). Only send a refresh token to the server that issued it, and keep it as carefully as a password.

## 4. The authorisation code flow with PKCE, step by step

`portal` is a **confidential** client that proves who it is with a client secret. The step numbers A1–A15 refer to band A of the image.

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as portal backend
    participant K as Keycloak (realm hpc)
    participant F as FreeIPA LDAP (optional)
    B->>P: Visit, no local session
    P->>P: Generate state, nonce and PKCE code_verifier, kept in a pre-login session
    P-->>B: 302 to the authorisation endpoint (code_challenge, state, nonce)
    B->>K: Authorisation request
    alt No valid SSO session, or re-authentication demanded
        K-->>B: Login page
        B->>K: Password, then OTP or passkey
        opt LDAP user federation
            K->>F: LDAPS search for the user, then bind as the user
            F-->>K: Result, attributes, groups
        end
        K->>K: Create SSO session, set Keycloak cookies
    else Valid SSO session
        K->>K: Reuse it, no prompt
    end
    opt Consent required
        K-->>B: Consent screen
        B->>K: Consent
    end
    K-->>B: 302 to redirect_uri with code, state, iss
    B->>P: Callback
    P->>P: Check state and iss against the pre-login session
    P->>K: Back channel: POST /token (code, code_verifier, client authentication)
    K->>K: Check client, code (single use, unexpired, same client and redirect_uri), PKCE
    K-->>P: ID token, access token, optional refresh token
    P->>P: Validate the ID token, map (iss, sub) to a local user
    P-->>B: New application session cookie
```

### 4.1 Start: state, nonce and PKCE (A1–A4)

With no local session, the application makes three one-time secrets and keeps them on the server (or in a short-lived encrypted cookie):

```text
state          = unpredictable random value     (ties the callback to this browser and request)
nonce          = unpredictable random value     (comes back inside the ID token)
code_verifier  = 43–128 random characters [A-Z a-z 0-9 - . _ ~]
code_challenge = BASE64URL( SHA-256( ASCII(code_verifier) ) )   (method S256)
```

It answers `302 Found` with a `Location` pointing at the authorisation endpoint (shown decoded and on several lines; what's actually sent is one URL-encoded line):

```text
https://auth.example.org/realms/hpc/protocol/openid-connect/auth
    ?client_id=portal
    &response_type=code
    &scope=openid profile email
    &redirect_uri=https://portal.example.org/callback
    &state=<random_state>
    &nonce=<random_nonce>
    &code_challenge=<challenge>
    &code_challenge_method=S256
```

| Parameter | Purpose |
|---|---|
| `client_id` | The application registered in the realm |
| `response_type=code` | Ask for an authorisation code |
| `scope` | Must contain `openid` |
| `redirect_uri` | Must exactly match a registered redirect address (avoid wildcards in Keycloak's "Valid redirect URIs") |
| `state` | Ties the answer to this request and browser; stops forged requests (CSRF) and slipped-in logins |
| `nonce` | Copied into the ID token; ties it to this request, stops it being reused |
| `code_challenge` | Made from the secret verifier; ties the later exchange to this copy of the client |
| `code_challenge_method=S256` | SHA-256; never `plain`. Keycloak can require PKCE per client ("PKCE method") |
| Optional `prompt`, `max_age`, `login_hint`, `acr_values` | Force or skip asking the user, require a recent login, fill in the user name, ask for a stronger method (step-up) |
| Optional `kc_idp_hint` | Keycloak: go straight to a particular outside login provider |

Read the endpoint addresses from the discovery document instead of writing them into the code ([[sso-and-keycloak_en#6. Endpoints|VI-H-02 Keycloak endpoints]]).

### 4.2 Keycloak authenticates the user (A5–A8)

The realm's *browser* flow decides: a valid SSO cookie means the session is reused; otherwise the user types a password and, depending on the flow, a one-time code or passkey. Keycloak checks the password against its own database or against FreeIPA through LDAP (by logging in to LDAP as the user), accepts a Kerberos ticket (SPNEGO), or hands off to another IdP (brokering). It then creates or reuses its SSO session, tracked by cookies that only `auth.example.org` can see. **The application never gets the password.**

### 4.3 The code comes back (A9–A10)

```text
https://portal.example.org/callback?state=<random_state>
    &session_state=<sso_session_id>
    &iss=https%3A%2F%2Fauth.example.org%2Frealms%2Fhpc
    &code=<authorization_code>
```

- The code lasts a very short time (Keycloak "Client login timeout", 1 minute) and **works once**; shown twice, it's refused and any tokens already issued from it are cancelled.
- `iss` (RFC 9207) lets a client that trusts several issuers spot attacks that mix them up.
- If the login fails or is cancelled, the answer carries `error` (`access_denied`, `login_required`) and `state` instead of `code`.

### 4.4 Exchange the code for tokens (A11–A13)

The backend checks `state` and `iss`, then calls the token endpoint directly over TLS, proving who it is as a confidential client:

```http
POST /realms/hpc/protocol/openid-connect/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=authorization_code
&code=<authorization_code>
&redirect_uri=https%3A%2F%2Fportal.example.org%2Fcallback
&code_verifier=<original_verifier>
```

Keycloak checks that the client is genuine; that the code is unused, hasn't run out and was issued to this client; that `redirect_uri` is the same as before; and that `BASE64URL(SHA-256(code_verifier))` equals the stored challenge. Thanks to PKCE, a code that's stolen or slipped in is useless without the verifier. A public client only sends `client_id` and relies on PKCE.

```json
{
  "access_token": "<access_token>",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "refresh_token": "<refresh_token>",
  "token_type": "Bearer",
  "id_token": "<id_token>",
  "session_state": "<sso_session_id>",
  "scope": "openid profile email"
}
```

`expires_in` 300 s is how long Keycloak's access tokens last by default; `refresh_expires_in` follows the SSO session idle timeout (30 minutes). All lifetimes: [[sso-and-keycloak_en#3. Session and token lifetimes|VI-H-02 lifetimes]].

### 4.5 Validate the ID token and open a local session (A14–A15)

Before trusting the ID token (OIDC Core §3.1.3.7):

1. If it's encrypted, decrypt it.
2. `iss` exactly equals the issuer from discovery (`https://auth.example.org/realms/hpc`).
3. `aud` contains the `client_id`; with several audiences, `azp` is there and equals the `client_id`.
4. The signature checks out with the JWKS key named by `kid`, using an algorithm from an approved list (section 6).
5. `exp` is in the future, `iat` is recent (allow for clocks being a little off).
6. `nonce` equals the stored value.
7. If `max_age` or `acr_values` were asked for, check `auth_time` and `acr`.

The application then knows the user by **`(iss, sub)`** (the reason is in [[sso-and-keycloak_en#7. Application user records|VI-H-02 SSO and Keycloak §7]]), creates a **new** session ID (so an attacker can't plant one in advance, session fixation), keeps the tokens on the server and only gives the browser a random ID:

```http
Set-Cookie: __Host-portal_session=<random_id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`SameSite=Lax` rather than `Strict` is needed for cookies that must survive the full-page redirect back from the IdP (such as the state cookie set before login); the `__Host-` prefix stops subdomains from overwriting the cookie.

### 4.6 Calling APIs and UserInfo (A16–A18)

The backend sends `Authorization: Bearer <access_token>`; the API checks the token itself (section 6) and decides by scopes, roles and its own rules: `401` for a bad or expired token, `403` for a missing scope or role. In Keycloak an API only shows up in `aud` through an *Audience* mapper or a client scope made for it; by default `aud` often only holds `account`. `GET …/protocol/openid-connect/userinfo` with the access token returns the current claims; its `sub` must equal the ID token's.

### 4.7 Refreshing (A25)

```http
POST /realms/hpc/protocol/openid-connect/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=refresh_token&refresh_token=<refresh_token>
```

A normal Keycloak refresh token only works while the SSO session is alive, and each refresh resets the idle timer. Replacing it on every use and catching reuse ("Revoke Refresh Token") is off by default. `offline_access` tokens outlive the SSO session. Tokens can be cancelled at the revocation endpoint (RFC 7009).

### 4.8 Logout (A26–A27)

| Mechanism | Effect |
|---|---|
| Local logout | The application ends its own session; the SSO session and other applications aren't touched |
| Logout started by the application (RP-initiated) | Redirect to `…/logout?id_token_hint=<id_token>&post_logout_redirect_uri=<uri>`; Keycloak ends the SSO session (without a hint it asks the user to confirm) |
| Back-channel logout | Keycloak POSTs a signed `logout_token` (`sid`, `sub`) to each client's registered address; **recommended** for applications that run on a server |
| Front-channel logout | Hidden iframes load each client's logout address; unreliable when browsers block third-party cookies |

Access tokens that carry everything inside them stay valid until `exp` once issued, unless APIs ask Keycloak each time (introspection).

### 4.9 Other kinds of client

- **Single-page apps** are public clients; the recommended pattern is a Backend-for-Frontend: a small server part runs the flow as a confidential client and keeps tokens away from JavaScript.
- **Desktop and command-line apps** use the code flow with PKCE and a redirect to the local machine or to a claimed HTTPS address (RFC 8252), or the **device grant**. On an HPC login node a command-line tool POSTs to `…/protocol/openid-connect/auth/device`, shows the user a `verification_uri` and `user_code`, and keeps asking the token endpoint with `grant_type=urn:ietf:params:oauth:grant-type:device_code` until the user says yes in a browser.
- **Services** with no user use client credentials; the token stands for the client's service account.

## 5. JWT: the token format

A JWT (RFC 7519, often said "jot") is a compact set of statements (claims), like a signed note.

### 5.1 Three parts, readable by anyone

A JWT is either a **JWS** (signed or protected with a MAC; three parts) or a **JWE** (encrypted; five parts). Signed:

```text
BASE64URL(Header) . BASE64URL(Payload) . BASE64URL(Signature)
Signature = Sign( private_key, ASCII( BASE64URL(Header) + "." + BASE64URL(Payload) ) )
```

```json
{ "alg": "RS256", "typ": "JWT", "kid": "<key id>" }
```

Header and payload are only **written in a different form (encoded), not encrypted**: anyone holding the token can read them, like a postcard. Never put passwords, secrets or personal data you don't need into claims, and don't log tokens. The signature lets anyone with the public key check that header and payload came from the key owner and weren't changed ([[cryptography-fundamentals_en|VI-A-02 digital signatures]]).

### 5.2 An ID token and an access token

ID token issued to `portal` (`iat` = 2026-11-25 14:00:00 UTC):

```json
{
  "exp": 1795615500, "iat": 1795615200, "auth_time": 1795615190,
  "jti": "<unique token id>",
  "iss": "https://auth.example.org/realms/hpc",
  "aud": "portal",
  "sub": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "typ": "ID", "azp": "portal",
  "nonce": "<random_nonce>", "sid": "<sso_session_id>", "acr": "1",
  "email_verified": true, "name": "Alice Example",
  "preferred_username": "alice", "email": "alice@example.org"
}
```

Access token from the same login, with Keycloak's role and group structure:

```json
{
  "exp": 1795615500, "iat": 1795615200, "jti": "<unique token id>",
  "iss": "https://auth.example.org/realms/hpc",
  "aud": ["hpc-api", "account"],
  "sub": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "typ": "Bearer", "azp": "portal", "sid": "<sso_session_id>",
  "scope": "openid profile email",
  "realm_access": { "roles": ["student", "default-roles-hpc"] },
  "resource_access": { "hpc-api": { "roles": ["submit-jobs"] } },
  "groups": ["researchers"],
  "preferred_username": "alice"
}
```

### 5.3 What the claims mean

| Claim | Meaning |
|---|---|
| `iss` | Issuer; must exactly match the expected address |
| `sub` | Subject; unique within the issuer, never given to anyone else |
| `aud` | Who it's meant for: the `client_id` (ID token) or the API (access token); a string or a list |
| `exp` / `iat` / `nbf` | Runs out at / issued at / not valid before |
| `jti` | Unique token ID (spotting reuse, cancel lists) |
| `auth_time` | When the user actually logged in (earlier than `iat` with SSO) |
| `nonce` | The request's nonce sent back (ID token) |
| `azp` | Authorised party: the client the token was issued to |
| `sid` | SSO session ID; used by back-channel logout |
| `acr` / `amr` | How strong the login was / which methods were used |
| `at_hash` | Hash of the access token, tying it to the ID token (only needed in some flows) |
| `scope` | Scopes that were given (access token) |
| `typ` (claim) | Keycloak token kind: `ID`, `Bearer`, `Refresh`, `Offline`; APIs refuse anything but `Bearer` |
| `preferred_username` | Can change and isn't guaranteed unique: **never use it as the main key** |
| `email`, `email_verified` | Address and whether the IdP checked it |
| `realm_access.roles`, `resource_access.<client>.roles` | Keycloak realm and client roles |
| `groups` | Only with a *Group Membership* mapper (full paths like `/researchers` if "Full group path" is on) |

## 6. Verifying a token: signatures and JWKS

```mermaid
flowchart LR
    K[Keycloak realm] --> P[Private key: signs]
    P --> T[Signed JWT, kid in the header]
    K --> J[Public keys: JWKS at jwks_uri]
    T --> V[Application or API: validate signature and claims]
    J -->|cached; refetched when kid is unknown| V
    V --> D{Valid?}
    D -->|yes| A[Accept, then authorise]
    D -->|no| R[Reject]
```

Keycloak signs with the realm's active public-key-pair key (RS256 by default; ES256, PS256 and others can be set up). Checkers find the JWKS (the published list of public keys) through `jwks_uri` in discovery and pick the key by `kid`. When keys are being replaced, old and new keys are published together, so a checker fetches the JWKS again (not too often) when it meets an unknown `kid`. This JWKS has **nothing to do with** TLS trust: the CA bundle that lets the client reach `auth.example.org` over HTTPS ([[tls-handshake-and-verification_en|VI-B-01 TLS]]) and the signing keys in the JWKS are two separate things you trust.

A resource server checks every token in this order (RFC 8725, JWT best practices):

1. Only accept algorithms on an approved list. Never `alg: none`; never HMAC (HS256) for keys meant to be public/private pairs (algorithm confusion).
2. Pick the key by `kid` from the trusted JWKS and check the signature.
3. Check `iss`, `aud` (the API's own name), `exp`/`nbf` allowing for a little clock difference, and the token type.
4. Only then decide what's allowed: scopes, roles, groups, resource rules.

**Reading a JWT isn't the same as checking it.** Change `student` to `admin` in the payload and the signature no longer matches, but only a receiver that checks will notice.

Checking tokens locally with saved keys saves a call to Keycloak for every request, at a price: **cancelling isn't instant**. A logged-out or switched-off user's access token stays valid until `exp`. Short lifetimes, introspection (`active: false` for cancelled tokens) or meaningless-string tokens close the gap; the full picture of how long it takes to take access away is in [[identity-across-kubernetes-hpc-cephfs_en#9. Deprovisioning and revocation latency|VI-I-03 deprovisioning]].

## 7. References

- OAuth 2.0: [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749), [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) (bearer), [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700) (security BCP), [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636) (PKCE), [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) (revocation), [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) (introspection), [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414) (metadata), [RFC 8252](https://www.rfc-editor.org/rfc/rfc8252) (native apps), [RFC 8628](https://www.rfc-editor.org/rfc/rfc8628) (device grant), [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693) (token exchange), [RFC 9126](https://www.rfc-editor.org/rfc/rfc9126) (PAR), [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207) (issuer identification), [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) (DPoP).
- JWT: [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725) (best practices), [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068) (JWT access tokens).
- OpenID Connect: [Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), [Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html), [RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html), [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html).
- Keycloak: [Securing applications with OIDC](https://www.keycloak.org/securing-apps/oidc-layers).
