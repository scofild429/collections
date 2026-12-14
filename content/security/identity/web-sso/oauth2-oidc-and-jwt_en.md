---
title: "VI.H.01 OAuth 2.0, OpenID Connect and JWT"
aliases:
  - OAuth 2.0 and OIDC
  - OIDC
  - JWT
permalink: infra/web_and_cross_system_identity/oauth2_oidc_and_jwt_en
---

[[oauth2-oidc-and-jwt_zh|VI.H.01 中文版]] · [[security/identity/web-sso/index|VI.H.00 Web single sign-on]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

How a web application lets a central identity provider log the user in, and how it, and the APIs behind it, can trust the result. This note covers the protocols: OAuth 2.0 (delegated authorisation), OpenID Connect (authentication on top of it) and JWT (the token format). The identity provider in the examples is Keycloak; Keycloak itself and single sign-on are in [[sso-and-keycloak_en|VI.H.02 SSO and Keycloak]], and the Linux side of identity is in [[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity]].

![VI.I.02 Unified identity workflow (A3). Band A, the web path, is the subject of this note: steps A1–A15 are the login of section 4, A16–A18 the API call, A25–A27 refresh and logout. The table at the bottom right lists every token and its lifetime](identity_workflow_a3.svg)

Example (it matches the image): Keycloak at `https://auth.example.org`, realm `hpc`; web application `portal` at `https://portal.example.org`; API `hpc-api`; user `alice`. Defaults refer to Keycloak 26.x; Keycloak 17 and later serve paths without the old `/auth` prefix.

## 1. Identity and access: the vocabulary

| Concept | Abbreviation | Question | Example |
|---|---|---|---|
| Identification | — | Who do you claim to be? | The username alice |
| Authentication | AuthN | How do you prove it? | Password, passkey, Kerberos ticket, MFA |
| Authorisation | AuthZ | What may you do? | Access a project, use GPUs, submit jobs |
| Identity management | IdM | How are identities and their life cycle managed? | Create, disable, delete users; assign groups |
| Accounting / auditing | — | What did you do, when, from where? | Login events, token issuance logs, sudo logs, Slurm accounting |

**Authentication does not grant access to everything.** It establishes who someone is; the system that owns a resource still decides, with least privilege, what they may do there.

**Centralised authentication.** When every application keeps its own user database and password hashes, accounts are duplicated, password changes do not propagate, MFA is implemented again and again, passwords are reused, and offboarding forgets some systems. Instead, applications **delegate authentication to a trusted identity provider (IdP)**: they never check passwords themselves, they verify a **signed authentication result** from the IdP and then decide on their own what the user may do.

In browser protocols (OIDC, SAML) the user's browser carries redirects between application and IdP (the **front channel**), and the application may also call the IdP directly over TLS (the **back channel**).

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

Where OAuth, OIDC, SAML, Keycloak, FreeIPA, SSSD and the rest each fit is mapped in [[identity-and-pki-overview_en|VI.A.01 the overview]]; how the same protocols divide the work around an LDAP directory, together with Kerberos, RADIUS and SCIM, is in [[ldap-identity-ecosystem_en#2. Which protocol does what|VI.G.22 LDAP in the Identity Ecosystem, section 2]].

## 2. OAuth 2.0: delegated authorisation

OAuth 2.0 (RFC 6749, bearer token usage in RFC 6750) lets a **client** obtain limited access to an HTTP service, on behalf of a resource owner or on its own behalf, without ever receiving the resource owner's password. Current security guidance is RFC 9700 (OAuth 2.0 Security Best Current Practice, 2025); OAuth 2.1, still an IETF draft, folds it into the core.

Example: a photo editor reads files from your cloud storage. You log in and consent at the authorisation server; the editor receives an **access token** and calls the storage API with it. It never sees your storage password.

### 2.1 Four roles and the authorisation code grant

| Role | Responsibility |
|---|---|
| Resource owner | Can grant access to a protected resource; a person: the end user |
| Client | The application requesting access |
| Authorisation server | Authenticates the resource owner, obtains consent, issues access tokens (and optionally refresh tokens) |
| Resource server | Hosts the resources, validates access tokens, enforces access decisions |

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
| Confidential | Server-side web apps, backend services | Client secret (`client_secret_basic` / `client_secret_post`), signed JWT (`private_key_jwt`) or mutual TLS |
| Public | Single-page apps, native and mobile apps, CLI tools | Nothing: it cannot keep a secret, so PKCE is mandatory and tokens should be short-lived or sender-constrained |

### 2.3 Grant types

| Grant | Use | Status |
|---|---|---|
| Authorisation code + PKCE | Any client acting for a user in a browser or native app | Recommended for every user-facing client (RFC 9700) |
| Client credentials | Service-to-service, no user | The token represents the client (a Keycloak "service account") |
| Device authorisation (RFC 8628) | CLIs and devices without a usable browser, e.g. HPC login shells | The user approves on a second device by entering a code |
| Refresh token | New access tokens without user interaction | Rotation or sender-constraining recommended, especially for public clients |
| Token exchange (RFC 8693) | A service swaps one token for another (delegation, new audience) | Keycloak supports it; enable and restrict it per client |
| Implicit | Tokens in the URL fragment | **Deprecated, do not use** |
| Resource owner password credentials | The client collects the password | **Deprecated**: exposes the password, bypasses MFA and SSO |

### 2.4 Access tokens and scopes

```http
GET /api/files HTTP/1.1
Host: storage.example.org
Authorization: Bearer <access_token>
```

- **Scope:** a space-separated list the client asks for (`files.read`). The server may grant fewer; the resource server enforces them.
- **Format:** a JWT (profile in RFC 9068) or an opaque string the resource server checks by introspection (RFC 7662). OAuth does not prescribe one; Keycloak issues JWTs.
- **Bearer semantics:** whoever holds the token can use it. Send it only over TLS, never in a URL, and keep it short-lived. Sender-constrained tokens, DPoP (RFC 9449) and mutual-TLS-bound tokens (RFC 8705), bind it to a key held by the client; recent Keycloak supports both.

**An access token is not proof of login.** Its audience is the API, not the client, and a token issued to another client could be substituted. Using one as a login result is a known anti-pattern; this is the gap OIDC fills.

## 3. OpenID Connect: authentication on top of OAuth

OpenID Connect Core 1.0 (OpenID Foundation 2014, errata 2023; also ISO/IEC 26131:2024) adds an identity layer: the client learns *that* the user authenticated, *when* and *how*, and gets standard identity claims.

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
| Delegated access to resources | Yes | Yes |
| Standard authentication result | Not defined | **ID token** (always a JWT) |
| Standard identity attributes | Not defined | Standard claims, UserInfo endpoint |
| Discovery metadata | RFC 8414 | `/.well-known/openid-configuration` |
| Logout | Only token revocation (RFC 7009) | RP-initiated, front-channel and back-channel logout |
| Web single sign-on | Not enough on its own | The usual basis |

The `openid` scope turns an authorisation request into an authentication request:

| Scope | Requests |
|---|---|
| `openid` | Required: an ID token and the `sub` claim |
| `profile` | Name, preferred username, locale and similar |
| `email` | `email`, `email_verified` |
| `address`, `phone` | Postal address, phone number |
| `offline_access` | A refresh token that outlives the SSO session (a Keycloak "offline token") |

What is actually returned depends on the server. In Keycloak, scopes are **client scopes**: default ones (`profile`, `email`, `roles`, `web-origins`, `acr`, `basic`) are always added, optional ones only on request. OIDC defines three flows (authorisation code, implicit, hybrid); for new deployments use only the **authorisation code flow with PKCE**.

### 3.1 Three tokens, not interchangeable

| Token | Meant for | Format | Purpose |
|---|---|---|---|
| ID token | The client (`aud` = its `client_id`) | Always a signed JWT, optionally encrypted | Tells the application who logged in and how |
| Access token | The resource server / API | Opaque or JWT (Keycloak: JWT) | Carries the granted access |
| Refresh token | Only the issuer's token endpoint | Opaque to the client (Keycloak: a JWT signed with a realm HMAC key) | Gets new tokens |

Do not use an ID token for API calls (Kubernetes OIDC authentication is a deliberate, documented exception with its own audience: [[identity-across-kubernetes-hpc-cephfs_en#6. Kubernetes API access with Keycloak|VI.I.03 Kubernetes API]]). Send a refresh token only to the server that issued it, and store it like a password.

## 4. The authorisation code flow with PKCE, step by step

`portal` is a **confidential** client that authenticates with a client secret. The step numbers A1–A15 refer to band A of the image.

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

With no local session, the application creates three single-use secrets and keeps them server-side (or in a short-lived encrypted cookie):

```text
state          = unpredictable random value     (ties the callback to this browser and request)
nonce          = unpredictable random value     (comes back inside the ID token)
code_verifier  = 43–128 random characters [A-Z a-z 0-9 - . _ ~]
code_challenge = BASE64URL( SHA-256( ASCII(code_verifier) ) )   (method S256)
```

It answers `302 Found` with a `Location` pointing at the authorisation endpoint (shown decoded and on several lines; on the wire it is one URL-encoded line):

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
| `redirect_uri` | Must match a registered redirect URI exactly (avoid wildcards in Keycloak's "Valid redirect URIs") |
| `state` | Ties the callback to the request and browser; defeats CSRF and login injection |
| `nonce` | Copied into the ID token; binds it to this request, prevents replay |
| `code_challenge` | Derived from the secret verifier; binds the later exchange to this client instance |
| `code_challenge_method=S256` | SHA-256; never `plain`. Keycloak can enforce PKCE per client ("PKCE method") |
| Optional `prompt`, `max_age`, `login_hint`, `acr_values` | Force or suppress interaction, demand a recent login, pre-fill the username, ask for a stronger method (step-up) |
| Optional `kc_idp_hint` | Keycloak: go straight to a brokered external IdP |

Read endpoint URLs from the discovery document rather than hard-coding them ([[sso-and-keycloak_en#6. Endpoints|VI.H.02 Keycloak endpoints]]).

### 4.2 Keycloak authenticates the user (A5–A8)

The realm's *browser* flow decides: a valid SSO cookie means the session is reused; otherwise the user enters a password and, depending on the flow, an OTP or passkey. Keycloak checks the password against its own database, against FreeIPA through LDAP federation (an LDAP bind), accepts a Kerberos ticket (SPNEGO), or delegates to another IdP (brokering). It then creates or reuses its SSO session, referenced by cookies that only `auth.example.org` can see. **The application never receives the password.**

### 4.3 The code comes back (A9–A10)

```text
https://portal.example.org/callback?state=<random_state>
    &session_state=<sso_session_id>
    &iss=https%3A%2F%2Fauth.example.org%2Frealms%2Fhpc
    &code=<authorization_code>
```

- The code is short-lived (Keycloak "Client login timeout", 1 minute) and **single use**; presented twice, it is refused and tokens already issued from it are revoked.
- `iss` (RFC 9207) lets a client that trusts several issuers detect mix-up attacks.
- On failure or cancellation the callback carries `error` (`access_denied`, `login_required`) and `state` instead of `code`.

### 4.4 Exchange the code for tokens (A11–A13)

The backend checks `state` and `iss`, then calls the token endpoint directly over TLS, authenticating as a confidential client:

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

Keycloak checks that the client is genuine; that the code is unused, unexpired and issued to this client; that `redirect_uri` is the same as before; and that `BASE64URL(SHA-256(code_verifier))` equals the stored challenge. PKCE means an intercepted or injected code is useless without the verifier. A public client sends only `client_id` and relies on PKCE.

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

`expires_in` 300 s is Keycloak's default access token lifespan; `refresh_expires_in` follows the SSO session idle timeout (30 minutes). All lifetimes: [[sso-and-keycloak_en#3. Session and token lifetimes|VI.H.02 lifetimes]].

### 4.5 Validate the ID token and open a local session (A14–A15)

Before trusting the ID token (OIDC Core §3.1.3.7):

1. If encrypted, decrypt it.
2. `iss` equals the issuer from discovery exactly (`https://auth.example.org/realms/hpc`).
3. `aud` contains the `client_id`; with several audiences, `azp` is present and equals the `client_id`.
4. The signature verifies with the JWKS key named by `kid`, using an algorithm from an allow-list (section 6).
5. `exp` is in the future, `iat` recent (allow a little clock skew).
6. `nonce` equals the stored value.
7. If `max_age` or `acr_values` were requested, check `auth_time` and `acr`.

The application then identifies the user by **`(iss, sub)`** ([[sso-and-keycloak_en#7. Application user records|VI.H.02 why]]), creates a **new** session ID (against session fixation), keeps the tokens server-side and gives the browser only a random ID:

```http
Set-Cookie: __Host-portal_session=<random_id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`SameSite=Lax` rather than `Strict` is needed for cookies that must survive the top-level redirect back from the IdP (such as the pre-login state cookie); the `__Host-` prefix stops subdomains from overwriting the cookie.

### 4.6 Calling APIs and UserInfo (A16–A18)

The backend sends `Authorization: Bearer <access_token>`; the API validates the token itself (section 6) and authorises by scopes, roles and its own rules: `401` for an invalid or expired token, `403` for missing scope or role. In Keycloak an API appears in `aud` only through an *Audience* mapper or a dedicated client scope; by default `aud` often holds only `account`. `GET …/protocol/openid-connect/userinfo` with the access token returns current claims; its `sub` must equal the ID token's.

### 4.7 Refreshing (A25)

```http
POST /realms/hpc/protocol/openid-connect/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=refresh_token&refresh_token=<refresh_token>
```

A normal Keycloak refresh token works only while the SSO session lives, and each refresh extends the idle timer. Rotation with reuse detection ("Revoke Refresh Token") is off by default. `offline_access` tokens survive the SSO session. Tokens can be revoked at the revocation endpoint (RFC 7009).

### 4.8 Logout (A26–A27)

| Mechanism | Effect |
|---|---|
| Local logout | The application ends its own session; the SSO session and other applications are untouched |
| RP-initiated logout | Redirect to `…/logout?id_token_hint=<id_token>&post_logout_redirect_uri=<uri>`; Keycloak ends the SSO session (without a hint it asks the user to confirm) |
| Back-channel logout | Keycloak POSTs a signed `logout_token` (`sid`, `sub`) to each client's registered URL; **recommended** for server-side applications |
| Front-channel logout | Hidden iframes load each client's logout URL; unreliable when browsers block third-party cookies |

Self-contained access tokens already issued stay valid until `exp`, unless APIs use introspection.

### 4.9 Other kinds of client

- **Single-page apps** are public clients; the recommended pattern is a Backend-for-Frontend: a small server part runs the flow as a confidential client and keeps tokens out of JavaScript.
- **Native and CLI apps** use the code flow with PKCE and a loopback or claimed-HTTPS redirect (RFC 8252), or the **device grant**. On an HPC login node a CLI POSTs to `…/protocol/openid-connect/auth/device`, shows the user a `verification_uri` and `user_code`, and polls the token endpoint with `grant_type=urn:ietf:params:oauth:grant-type:device_code` until the user approves in a browser.
- **Services** without a user use client credentials; the token represents the client's service account.

## 5. JWT: the token format

A JWT (RFC 7519) is a compact set of claims. It is either a **JWS** (signed or MAC-protected; three parts) or a **JWE** (encrypted; five parts). Signed:

```text
BASE64URL(Header) . BASE64URL(Payload) . BASE64URL(Signature)
Signature = Sign( private_key, ASCII( BASE64URL(Header) + "." + BASE64URL(Payload) ) )
```

```json
{ "alg": "RS256", "typ": "JWT", "kid": "<key id>" }
```

Header and payload are only **encoded, not encrypted**: anyone holding the token can read them. Never put passwords, secrets or needless personal data in claims, and do not log tokens. The signature lets anyone with the public key check that header and payload came from the key owner unchanged ([[cryptography-fundamentals_en|VI.A.02 digital signatures]]).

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

| Claim | Meaning |
|---|---|
| `iss` | Issuer; must match the expected URL exactly |
| `sub` | Subject; unique within the issuer, never reassigned |
| `aud` | Intended recipient(s): the `client_id` (ID token) or the API (access token); string or array |
| `exp` / `iat` / `nbf` | Expiry / issued at / not before |
| `jti` | Unique token ID (replay detection, revocation lists) |
| `auth_time` | When the user really authenticated (earlier than `iat` with SSO) |
| `nonce` | Echo of the request's nonce (ID token) |
| `azp` | Authorised party: the client the token was issued to |
| `sid` | SSO session ID; used by back-channel logout |
| `acr` / `amr` | Authentication strength / methods used |
| `at_hash` | Hash of the access token, binding it to the ID token (required only in some flows) |
| `scope` | Granted scopes (access token) |
| `typ` (claim) | Keycloak token kind: `ID`, `Bearer`, `Refresh`, `Offline`; APIs reject anything but `Bearer` |
| `preferred_username` | May change and is not guaranteed unique: **never a primary key** |
| `email`, `email_verified` | Address and whether the IdP verified it |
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

Keycloak signs with the realm's active asymmetric key (RS256 by default; ES256, PS256 and others can be configured). Validators find the JWKS through `jwks_uri` in discovery and pick the key by `kid`. During key rotation old and new keys are published together, so a validator refetches the JWKS (rate-limited) on an unknown `kid`. This JWKS is **not** TLS trust: the CA bundle that lets the client reach `auth.example.org` over HTTPS ([[tls-handshake-and-verification_en|VI.B.01 TLS]]) and the signing keys in the JWKS are separate trust anchors.

A resource server validates every token in this order (RFC 8725, JWT best practices):

1. Accept only algorithms on an explicit allow-list. Never `alg: none`; never HMAC (HS256) for keys meant to be asymmetric (algorithm confusion).
2. Pick the key by `kid` from the trusted JWKS and verify the signature.
3. Check `iss`, `aud` (the API's own identifier), `exp`/`nbf` with small skew, and the token type.
4. Only then authorise: scopes, roles, groups, resource rules.

**Decoding a JWT is not authentication.** Change `student` to `admin` in the payload and the signature no longer matches, but only a receiver that verifies will notice.

Local validation with cached keys avoids a call to Keycloak per request, at a price: **revocation is not immediate**. A logged-out or disabled user's access token stays valid until `exp`. Short lifetimes, introspection (`active: false` for revoked tokens) or opaque tokens close the gap; the whole picture of revocation latency is in [[identity-across-kubernetes-hpc-cephfs_en#9. Deprovisioning and revocation latency|VI.I.03 deprovisioning]].

## 7. References

- OAuth 2.0: [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749), [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) (bearer), [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700) (security BCP), [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636) (PKCE), [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) (revocation), [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) (introspection), [RFC 8414](https://www.rfc-editor.org/rfc/rfc8414) (metadata), [RFC 8252](https://www.rfc-editor.org/rfc/rfc8252) (native apps), [RFC 8628](https://www.rfc-editor.org/rfc/rfc8628) (device grant), [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693) (token exchange), [RFC 9126](https://www.rfc-editor.org/rfc/rfc9126) (PAR), [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207) (issuer identification), [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449) (DPoP).
- JWT: [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725) (best practices), [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068) (JWT access tokens).
- OpenID Connect: [Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), [Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html), [RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html), [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html).
- Keycloak: [Securing applications with OIDC](https://www.keycloak.org/securing-apps/oidc-layers).
