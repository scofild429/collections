# Unified Identity Management and Authentication: OAuth 2.0, OIDC, SSO, Keycloak and SSSD

This document introduces the fundamentals of identity authentication, explains how web applications and Linux systems integrate with centralized identity management, and describes the relationships between OAuth 2.0, OIDC, SAML, SSO, Keycloak, FreeIPA, LDAP, Kerberos, SSSD, PAM and NSS. Finally, Kubernetes, Slurm-based HPC and CephFS illustrate how these different identity systems interact, and where each one's authority ends.

> This document is a reference for concepts and architecture, not an installation or deployment guide. Example domains, users, UIDs, tokens and lifetimes are illustrative. Keycloak paths assume Keycloak 17 or later (the Quarkus distribution, without the legacy `/auth` prefix). "Default" values refer to upstream Keycloak 26.x, FreeIPA 4.x and SSSD 2.x; always check the documentation for the versions you run.
>
> Revision (2026-11-26): claims reviewed and corrected, incomplete statements completed and missing topics added. The change log is in `Review_Report_and_Workflow_Explanation.md`; the end-to-end workflow is drawn in `Identity_Workflow_A3.svg`.

## 1. Fundamentals of Identity and Access Management

Identity and Access Management (IAM) addresses identity management, authentication, access authorization and the auditing of what identities do.

| Concept | Abbreviation | Fundamental question | Example |
| --- | --- | --- | --- |
| Identification | — | Who do you claim to be? | Providing the username Alice |
| Authentication | AuthN | How do you prove that you are Alice? | Password, passkey, Kerberos ticket, multi-factor authentication (MFA) |
| Authorization | AuthZ | What operations is Alice allowed to perform? | Access projects, use GPUs, submit jobs |
| Identity Management | IdM | How are identities and their lifecycles managed? | Create, disable or delete users, assign groups |
| Accounting / Auditing | — | What did Alice do, when, and from where? | Login events, token issuance logs, sudo logs, Slurm job accounting |

**Successful authentication does not grant access to every resource.** Authentication establishes the trustworthiness of an identity; authorization determines resource access permissions, and it is enforced by the system that owns the resource, following the principle of least privilege.

### 1.1 Limitations of traditional authentication

Traditional applications maintain separate user databases, password hashes and login mechanisms. As the number of applications grows, problems arise: duplicate account management, difficulty synchronizing password changes, repeated MFA implementation, password reuse across systems, inconsistent offboarding (accounts forgotten in some systems) and fragmented security administration and auditing.

### 1.2 The principle of centralized authentication

Applications delegate user authentication to a trusted Identity Provider (IdP). Instead of validating user passwords themselves, applications verify signed authentication results issued by the identity provider and independently decide what users are allowed to do.

In browser-based protocols (OIDC, SAML) the application and the IdP do not talk only to each other: the user's browser carries redirects between them (the **front channel**), and the application may also call the IdP directly over TLS (the **back channel**).

```mermaid
flowchart TD
    U[User browser] -->|Visit| A[Application A]
    U -->|Visit| B[Application B]
    A -.->|Redirect browser for login| I[Central Identity Provider]
    B -.->|Redirect browser for login| I
    U -->|Authenticate once| I
    I -->|Validate credentials| D[(User directory or identity database)]
    I -->|Signed authentication result| A
    I -->|Signed authentication result, existing SSO session reused| B
```

## 2. Responsibilities and Relationships Between Technologies

| Technology            | Type                                         | Primary responsibility                                                                                                                                          |
| --------------------- | -------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| OAuth 2.0             | Authorization framework                      | Standardizes how a client obtains limited, scoped access to protected resources, on behalf of a user or on its own behalf                                       |
| OpenID Connect (OIDC) | Identity (authentication) layer              | Standardizes authentication results (the ID token), user claims, discovery and logout on top of OAuth 2.0                                                       |
| SAML 2.0              | XML-based federation protocol                | Exchanges signed authentication assertions, mostly for browser SSO in enterprise and academic federations                                                       |
| SSO                   | Single sign-on capability                    | Allows multiple applications to reuse one authentication event                                                                                                  |
| JWT                   | Token data format                            | Compact representation of claims; integrity and origin protected by a digital signature or MAC (JWS), optionally encrypted (JWE)                                |
| Keycloak              | IAM server software                          | Implements OIDC, OAuth 2.0 and SAML 2.0 endpoints, authentication flows, token issuance, SSO sessions, user federation and identity brokering                   |
| FreeIPA               | Centralized identity management system       | Manages Linux/Unix users, groups, hosts, services, UID/GID, Kerberos principals, HBAC and sudo rules, SSH keys, certificates (integrated CA) and optionally DNS |
| LDAP                  | Directory access protocol                    | Queries and manages directory users, groups and attributes; an LDAP Bind can also validate a password                                                           |
| Kerberos              | Ticket-based network authentication protocol | Mutually authenticates users and services with time-limited tickets, without sending passwords over the network                                                 |
| SSSD                  | Linux client daemon                          | Connects Linux to remote identity, authentication and policy providers, with local caching                                                                      |
| NSS                   | Name service switch (glibc)                  | Resolves users, groups and UID/GID — and other databases such as hosts and netgroups — from configured sources                                                  |
| PAM                   | Linux pluggable authentication framework     | Organizes authentication, account checks, password changes and session setup                                                                                    |

These technologies operate at different levels and are not interchangeable products. For example, Keycloak implements OIDC and SAML, OIDC builds on OAuth 2.0, and SSO is a capability enabled by protocols and session mechanisms. OIDC and SAML solve the same web-SSO problem with different formats; Keycloak can offer both from the same realm.

## 3. OAuth 2.0: Authorization Framework

OAuth 2.0 was standardized in October 2012 as RFC 6749, with the use of bearer tokens defined in RFC 6750. Its purpose is to let a client obtain limited access to an HTTP service — on behalf of a resource owner or on its own behalf — without the resource owner's password being given to the client. Current security guidance is consolidated in RFC 9700 (OAuth 2.0 Security Best Current Practice, January 2025); OAuth 2.1, an IETF work in progress, folds that guidance into the core framework.

For example, a user permits a photo-editing application to read files from their cloud storage. The user authenticates and, when necessary, grants consent at the authorization server. The application obtains an access token and uses it to call the storage API. It never needs the user's storage account password.

### 3.1 Four roles

| Role | Responsibility |
| --- | --- |
| Resource Owner | Entity able to grant access to a protected resource; when it is a person, the end-user |
| Client | Application requesting access, on the resource owner's behalf or its own |
| Authorization Server | Authenticates the resource owner, obtains authorization, and issues access tokens (and optionally refresh tokens) |
| Resource Server | Hosts protected resources, validates access tokens and enforces access decisions |

The most common grant, the authorization code grant, runs like this:

```mermaid
sequenceDiagram
    participant U as User (resource owner) and browser
    participant C as Client application
    participant A as Authorization server
    participant R as Resource server
    U->>C: Initiate resource access
    C-->>U: Redirect browser to the authorization endpoint
    U->>A: Authenticate and grant consent if required
    A-->>U: Redirect back to the client with an authorization code
    U->>C: Browser delivers the authorization code
    C->>A: Back channel: exchange code for tokens
    A-->>C: Access token (and optional refresh token)
    C->>R: API request with access token
    R->>R: Validate token and permissions
    R-->>C: Return authorized resources
```

### 3.2 Client types

| Client type | Typical examples | How it authenticates to the token endpoint |
| --- | --- | --- |
| Confidential | Server-side web applications, backend services | Client secret (`client_secret_basic` / `client_secret_post`), signed JWT (`private_key_jwt`) or mutual TLS |
| Public | Single-page apps, native/mobile apps, command-line tools | Cannot keep a secret, so no client authentication; PKCE is mandatory and tokens should be short-lived or sender-constrained |

### 3.3 Grant types

| Grant | Use | Status |
| --- | --- | --- |
| Authorization Code + PKCE | Any client acting for a user in a browser or native app | Recommended for all user-facing clients (RFC 9700) |
| Client Credentials | Service-to-service calls without a user | Token represents the client itself (a Keycloak "service account") |
| Device Authorization Grant (RFC 8628) | CLI tools and devices without a usable browser, e.g. HPC login shells | User approves on a second device by entering a code |
| Refresh Token | Obtain new access tokens without user interaction | Rotation or sender-constraining recommended, especially for public clients |
| Token Exchange (RFC 8693) | A service swaps one token for another (delegation, audience change) | Supported by Keycloak; must be explicitly enabled and restricted per client |
| Implicit | Formerly for browser apps; tokens returned in the URL fragment | Deprecated — do not use |
| Resource Owner Password Credentials | Client collects the user's password and sends it to the server | Deprecated — exposes the password to the client and bypasses MFA and SSO |

### 3.4 Access tokens and scopes

An access token is commonly transmitted in an HTTP request header:

```http
GET /api/files HTTP/1.1
Host: storage.example.org
Authorization: Bearer <access_token>
```

- **Scope** is a space-separated list of strings that the client requests (for example `files.read`). The authorization server may grant fewer scopes than requested; the resource server enforces them.
- **Format.** An access token may be a JWT (RFC 9068 defines a JWT profile) or an opaque string that the resource server checks through token introspection (RFC 7662). OAuth 2.0 does not require any particular format. Keycloak issues JWT access tokens.
- **Bearer semantics.** Whoever holds a bearer token can use it. Tokens must therefore travel only over TLS, never in URLs, and should be short-lived. Sender-constrained tokens — DPoP (RFC 9449) and mutual-TLS-bound tokens (RFC 8705) — bind a token to a key held by the client; recent Keycloak versions support both.

OAuth 2.0 may involve authenticating the user during authorization, but it does not define a general-purpose authentication result for clients. Treating a plain access token as proof of login is a known anti-pattern: the token's audience is the API, not the client, and a token issued to a different client could be substituted. This is the problem OIDC addresses.

## 4. OIDC: Authentication Protocol Built on OAuth 2.0

OpenID Connect Core 1.0 was finalized by the OpenID Foundation in February 2014 (errata set 2 followed in December 2023) and was also published as the international standard ISO/IEC 26131:2024. It adds an identity layer to OAuth 2.0, enabling clients to verify that a user has authenticated and to obtain standardized identity claims.

```text
+--------------------------------------------------------------+
| OpenID Connect (OIDC)                                        |
| Authentication: ID token, UserInfo, standard claims,         |
| discovery, session management and logout specifications      |
+--------------------------------------------------------------+
| OAuth 2.0                                                    |
| Authorization: access token, refresh token, scope,           |
| authorization code, PKCE, grant types                        |
+--------------------------------------------------------------+
| HTTPS (TLS)                                                  |
+--------------------------------------------------------------+
```

### 4.1 Differences between OAuth 2.0 and OIDC

| Function | OAuth 2.0 | OIDC |
| --- | --- | --- |
| Delegated access to protected resources | Supported | Supported |
| Standardized user authentication result | Not defined | Supported (ID token) |
| Access token | Supported | Supported |
| ID token | Not defined | Supported; always a JWT |
| Refresh token | Optional | Optional |
| Standardized user identity attributes | Not defined | Standard claims and UserInfo endpoint |
| Discovery metadata | RFC 8414 (authorization server metadata) | OIDC Discovery (`/.well-known/openid-configuration`) |
| Logout | Not defined (only token revocation, RFC 7009) | RP-Initiated, Front-Channel and Back-Channel Logout specifications |
| Web single sign-on | Not sufficient alone, because it defines no authentication result | Commonly used to implement SSO |

An OIDC request must include the `openid` scope; it is what makes an authorization request an authentication request:

```text
scope=openid profile email
```

| Scope | Requests |
| --- | --- |
| `openid` | Required: an ID token and the `sub` claim |
| `profile` | Name, preferred username, locale and similar claims |
| `email` | `email` and `email_verified` |
| `address`, `phone` | Postal address, phone number |
| `offline_access` | A refresh token that remains usable after the user's SSO session ends (a Keycloak "offline token") |

Which claims are actually returned depends on server configuration and authorization policies. In Keycloak, scopes are implemented as **client scopes**: default client scopes (for example `profile`, `email`, `roles`, `web-origins`, `acr` and, in recent versions, `basic`) are added automatically; optional client scopes are added only when the client requests them.

OIDC defines three flows — Authorization Code, Implicit and Hybrid. For new deployments only the Authorization Code flow with PKCE is recommended.

### 4.2 Three types of tokens

| Token | Recipient or intended use | Format | Purpose |
| --- | --- | --- | --- |
| ID token | OIDC client application (`aud` = its `client_id`) | Always a signed JWT, optionally encrypted | Communicates the authenticated user's identity and authentication event to the application |
| Access token | Resource server/API | Opaque or JWT (Keycloak: JWT) | Represents granted access to protected resources |
| Refresh token | Authorization server's token endpoint only | Opaque to the client (Keycloak: a JWT signed with a realm HMAC key, meaningful only to Keycloak) | Obtains new access tokens and potentially new ID and refresh tokens |

These tokens are not interchangeable. An ID token should not replace an access token for ordinary API access (Kubernetes OIDC authentication, §14.3, is a deliberate, documented exception with a dedicated audience). A refresh token must only be sent to the authorization server that issued it and must be stored as carefully as a password.

## 5. Complete OIDC Authentication Flow

This example assumes a server-side web application (a **confidential** client named `portal`, authenticating with a client secret) using the Authorization Code Flow with PKCE. The application is at `https://portal.example.org`, Keycloak at `https://auth.example.org`, and the realm is `hpc`.

```mermaid
sequenceDiagram
    participant B as User browser
    participant P as Web application backend (portal)
    participant K as Keycloak (realm hpc)
    participant F as FreeIPA LDAP (optional)
    B->>P: Visit application (no local session)
    P->>P: Generate state, nonce and PKCE code_verifier, store them in a pre-login session
    P-->>B: HTTP 302 to authorization endpoint (code_challenge, state, nonce)
    B->>K: Authorization request
    alt No valid SSO session, or re-authentication required (prompt=login, max_age, step-up)
        K-->>B: Display login page
        B->>K: Submit credentials, then MFA (OTP or passkey)
        opt LDAP user federation
            K->>F: LDAP search for the user, then LDAP bind with the user's password (LDAPS)
            F-->>K: Bind result, attributes and group memberships
        end
        K->>K: Create SSO session and set Keycloak session cookies
    else Valid SSO session
        K->>K: Reuse SSO session without a password prompt
    end
    opt Consent required for this client
        K-->>B: Consent screen
        B->>K: Grant consent
    end
    K-->>B: HTTP 302 to redirect_uri with code, state and iss
    B->>P: Callback with code, state and iss
    P->>P: Verify state and iss against the pre-login session
    P->>K: Back channel: POST token endpoint (code, code_verifier, client authentication)
    K->>K: Verify client, code (single-use, unexpired, bound to client and redirect_uri) and PKCE
    K-->>P: ID token, access token, optional refresh token
    P->>P: Validate ID token (JWKS signature, iss, aud, exp, nonce), map (iss, sub) to local user
    P-->>B: Set a new application session cookie (Secure, HttpOnly, SameSite)
```

### 5.1 Initiate authentication

When the user visits the application, the application checks for a valid local login session. If none exists, it prepares three single-use secrets and stores them server-side (or in a short-lived, encrypted cookie):

```text
state          = unpredictable random value            (links callback to this browser and request)
nonce          = unpredictable random value            (will be echoed inside the ID token)
code_verifier  = 43–128 random characters [A-Z a-z 0-9 - . _ ~]
code_challenge = BASE64URL( SHA-256( ASCII(code_verifier) ) )      (method S256)
```

It then answers with `HTTP/1.1 302 Found` and a `Location` header pointing to Keycloak's authorization endpoint. Shown decoded and split across lines for readability — on the wire it is a single URL in which values are URL-encoded (for example `scope=openid%20profile%20email`):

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
| --- | --- |
| `client_id` | Identifies the application registered in the Keycloak realm |
| `response_type=code` | Requests an authorization code (Authorization Code flow) |
| `scope` | Requested access and identity information; must contain `openid` for OIDC |
| `redirect_uri` | Return address after authentication; must exactly match a registered redirect URI (avoid wildcards in Keycloak's "Valid redirect URIs") |
| `state` | Associates the callback with the original request and browser; protects against CSRF and login injection |
| `nonce` | Copied by Keycloak into the ID token; binds the ID token to this authentication request and helps prevent replay |
| `code_challenge` | PKCE challenge derived from the secret `code_verifier`; binds the later code exchange to this client instance |
| `code_challenge_method=S256` | States that the challenge is a SHA-256 hash; `plain` should not be used. Keycloak can enforce PKCE per client (advanced setting "PKCE method") |
| Optional: `prompt`, `max_age`, `login_hint`, `acr_values` | Force or suppress interaction, demand a recent login, pre-fill the username, request an authentication strength (step-up) |
| Optional: `kc_idp_hint` | Keycloak-specific: send the user straight to a brokered external IdP |

Older Keycloak versions (WildFly-based, before 17) served the same endpoints under `/auth/realms/...`. Clients should read endpoint URLs from the discovery document (§8.3) instead of hard-coding them.

### 5.2 Keycloak authenticates the user

The realm's *browser* authentication flow decides what happens: if a valid SSO cookie exists, the session is reused; otherwise the user enters a password and, depending on the flow's conditions, completes an OTP or passkey (WebAuthn) step. Keycloak may validate the password against its own database, against LDAP/FreeIPA through user federation (an LDAP bind, §9.2), accept a Kerberos ticket through SPNEGO, or delegate authentication entirely to another identity provider (identity brokering).

After successful authentication Keycloak establishes or reuses its central SSO session, stored server-side and referenced by cookies scoped to `auth.example.org`. The web application never receives the user's password.

### 5.3 Return the authorization code

Keycloak redirects the browser back to the application:

```text
https://portal.example.org/callback?state=<random_state>
    &session_state=<sso_session_id>
    &iss=https%3A%2F%2Fauth.example.org%2Frealms%2Fhpc
    &code=<authorization_code>
```

The authorization code is short-lived (Keycloak "Client login timeout", default 1 minute) and single-use; if a code is presented twice, the authorization server should refuse it and revoke tokens already issued from it. The `iss` parameter (RFC 9207) lets a client that trusts several issuers detect mix-up attacks. The callback contains the authorization code, not the user's password or any of the three tokens.

If authentication fails or is cancelled, the callback carries `error` (for example `access_denied` or `login_required`) and `state` instead of `code`.

### 5.4 Exchange the authorization code for tokens

The application backend first checks that `state` (and `iss`) match the values stored in step 5.1, then submits the authorization code to Keycloak's token endpoint over a direct TLS connection (the back channel). Because `portal` is a confidential client, it authenticates itself — here with HTTP Basic authentication using its client ID and secret:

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

The body is one line on the wire; line breaks are added for readability. Alternatives for client authentication are `client_secret_post` (`client_id` and `client_secret` in the body), `private_key_jwt` (a signed `client_assertion`) and mutual TLS. A public client sends only `client_id` in the body and has no secret; PKCE is then its main protection.

Keycloak checks that the client is authentic, that the code is unused, unexpired and was issued to this client, that `redirect_uri` equals the one in the authorization request, and that `BASE64URL(SHA-256(code_verifier))` equals the stored `code_challenge`. PKCE ensures that an attacker who intercepts or injects an authorization code cannot redeem it without the verifier.

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "access_token": "<access_token>",
  "expires_in": 300,
  "refresh_expires_in": 1800,
  "refresh_token": "<refresh_token>",
  "token_type": "Bearer",
  "id_token": "<id_token>",
  "not-before-policy": 0,
  "session_state": "<sso_session_id>",
  "scope": "openid profile email"
}
```

`expires_in` (300 s) is Keycloak's default access token lifespan; `refresh_expires_in` (1800 s) follows the default SSO Session Idle timeout; `scope` lists the scopes actually granted.

### 5.5 Validate the ID token and establish a local login session

Before trusting the ID token, the application validates it (OIDC Core §3.1.3.7):

1. If it is encrypted, decrypt it with the client's key.
2. `iss` exactly equals the issuer from the discovery document (`https://auth.example.org/realms/hpc`).
3. `aud` contains the application's `client_id`; if there are several audiences, `azp` is present and equals the `client_id`.
4. The signature verifies with the JWKS key selected by `kid`, using an algorithm from an explicit allow-list (for example RS256). Because this ID token arrived directly from the token endpoint over TLS, OIDC permits relying on TLS server validation instead, but verifying the signature anyway is good practice.
5. `exp` is in the future and `iat` is recent (allow a small clock skew).
6. `nonce` equals the value stored for this login attempt.
7. If `max_age` or `acr_values` were requested, check `auth_time` and `acr`.

The application then identifies the user by `(iss, sub)` (§8.4), creates a **new** session identifier (to prevent session fixation), and stores the tokens on the server side. The browser receives only a random session identifier in a cookie:

```http
Set-Cookie: __Host-portal_session=<random_id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Subsequent browser requests to the application use the application session cookie; the browser never sees the tokens. When the application calls a protected API, it attaches the access token. Cookies should be `Secure` and `HttpOnly` with a suitable `SameSite` value. `SameSite=Lax` (rather than `Strict`) is needed for any cookie that must be sent on the top-level redirect back from an IdP on a different site, such as a pre-login state cookie. The `__Host-` prefix prevents subdomains from overwriting the cookie.

### 5.6 Calling APIs and the UserInfo endpoint

The backend sends `Authorization: Bearer <access_token>` to the resource server, which validates the token itself (§6.2) and authorizes the request using scopes, roles and its own rules. In Keycloak, an access token's `aud` contains only clients that the token is meant for; an API is added as an audience through an *Audience* protocol mapper or a dedicated client scope. By default, `aud` often contains only `account`.

The application may also call `GET /realms/hpc/protocol/openid-connect/userinfo` with the access token to fetch current claims; the `sub` it returns must equal the ID token's `sub`.

### 5.7 Refreshing tokens

When the access token expires, the backend uses the refresh token at the token endpoint:

```http
POST /realms/hpc/protocol/openid-connect/token HTTP/1.1
Host: auth.example.org
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client_id:client_secret)>

grant_type=refresh_token
&refresh_token=<refresh_token>
```

In Keycloak a normal refresh token remains usable only while the user's SSO session is valid (bounded by SSO Session Idle and SSO Session Max, or the stricter client-session limits), and each refresh extends the idle timer. Refresh-token rotation with reuse detection ("Revoke Refresh Token") is off by default. Tokens obtained with `offline_access` are *offline tokens* that survive the end of the SSO session (governed by Offline Session Idle, default 30 days). Tokens can be revoked explicitly at the revocation endpoint (RFC 7009).

### 5.8 Logout

| Mechanism | What happens |
| --- | --- |
| Local logout | The application destroys its own session. The Keycloak SSO session and other applications are unaffected |
| RP-Initiated Logout | The application redirects the browser to `/protocol/openid-connect/logout?id_token_hint=<id_token>&post_logout_redirect_uri=<uri>`; Keycloak ends the SSO session. Without `id_token_hint` (or `client_id`), Keycloak asks the user to confirm |
| Back-Channel Logout | Keycloak sends a signed `logout_token` (containing `sid` and/or `sub`) directly to each client's registered back-channel logout URL so that every server-side application ends its session — recommended for server-side applications |
| Front-Channel Logout | Keycloak loads each client's logout URL in hidden iframes; this is unreliable when browsers block third-party cookies |

Already issued self-contained access tokens remain valid until `exp` unless resource servers use introspection or another revocation mechanism.

### 5.9 Other client types

- **Single-page applications** are public clients. The current recommendation is a Backend-for-Frontend (BFF): a small server component performs the flow as a confidential client and keeps tokens out of browser JavaScript.
- **Native and CLI applications** use the Authorization Code flow with PKCE and a loopback or claimed-HTTPS redirect URI (RFC 8252), or the **Device Authorization Grant**. On an HPC login node, a CLI posts to `/protocol/openid-connect/auth/device`, shows the user a `verification_uri` and `user_code`, and polls the token endpoint with `grant_type=urn:ietf:params:oauth:grant-type:device_code` until the user has approved in a browser.
- **Services** without a user use the Client Credentials grant; the token represents the client's service account.

## 6. JWT and Token Trust Verification

JWT (JSON Web Token, RFC 7519) is a compact claims format. A JWT is either a **JWS** (signed or MAC-protected; three parts) or a **JWE** (encrypted; five parts). A signed JWT looks like this:

```text
BASE64URL(Header) . BASE64URL(Payload) . BASE64URL(Signature)

Signature = Sign( private_key, ASCII( BASE64URL(Header) + "." + BASE64URL(Payload) ) )
```

```json
{ "alg": "RS256", "typ": "JWT", "kid": "<key id>" }
```

- Header: signing algorithm (`alg`), key identifier (`kid`), token type (`typ`; RFC 9068 access tokens use `at+jwt`).
- Payload: claims such as identity, audience, expiration time and permissions.
- Signature: lets a holder of the public key verify that header and payload were produced by the key owner and not modified.

The header and payload of an ordinary signed JWT are only base64url-encoded, not encrypted: anyone who holds the token can read them. Passwords, secrets and unnecessary personal data must therefore never be placed in them, and tokens should not be written to logs.

### 6.1 Common claims

Example ID token payload issued to `portal` (times are seconds since 1970-01-01 UTC; `iat` = 2026-11-25 14:00:00 UTC):

```json
{
  "exp": 1795615500,
  "iat": 1795615200,
  "auth_time": 1795615190,
  "jti": "<unique token id>",
  "iss": "https://auth.example.org/realms/hpc",
  "aud": "portal",
  "sub": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "typ": "ID",
  "azp": "portal",
  "nonce": "<random_nonce>",
  "sid": "<sso_session_id>",
  "acr": "1",
  "email_verified": true,
  "name": "Alice Example",
  "preferred_username": "alice",
  "email": "alice@example.org"
}
```

Example access token payload from the same login, as Keycloak structures roles and groups:

```json
{
  "exp": 1795615500,
  "iat": 1795615200,
  "jti": "<unique token id>",
  "iss": "https://auth.example.org/realms/hpc",
  "aud": ["hpc-api", "account"],
  "sub": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "typ": "Bearer",
  "azp": "portal",
  "sid": "<sso_session_id>",
  "scope": "openid profile email",
  "realm_access": { "roles": ["student", "default-roles-hpc"] },
  "resource_access": { "hpc-api": { "roles": ["submit-jobs"] } },
  "groups": ["researchers"],
  "preferred_username": "alice"
}
```

| Claim | Purpose |
| --- | --- |
| `iss` | Issuer; must exactly match the expected issuer URL |
| `sub` | Subject identifier, unique within the issuer and never reassigned |
| `aud` | Intended recipient(s): the `client_id` for ID tokens, the API for access tokens; a string or an array |
| `exp` / `iat` / `nbf` | Expiration time / issuance time / not-before time |
| `jti` | Unique token identifier (useful for replay detection and revocation lists) |
| `auth_time` | When the user actually authenticated (may be earlier than `iat` because of SSO) |
| `nonce` | Value from the authentication request, echoed in the ID token |
| `azp` | Authorized party: the client the token was issued to |
| `sid` | SSO session identifier; used by back-channel logout |
| `acr` / `amr` | Authentication context class (strength) / methods used (for example password, OTP) |
| `at_hash` | Hash of the access token, binding it to the ID token (mandatory only in some flows) |
| `scope` | Scopes granted (access tokens) |
| `typ` (claim) | Keycloak-specific token kind: `ID`, `Bearer`, `Refresh`, `Offline`; resource servers should reject non-`Bearer` tokens |
| `preferred_username` | Username (optional); may change and is not guaranteed unique — never use it as the primary key |
| `email`, `email_verified` | Email address and whether the provider verified it |
| `realm_access.roles` / `resource_access.<client>.roles` | Keycloak realm roles and client roles |
| `groups` | Group names, only when a *Group Membership* mapper is configured (full paths such as `/researchers` if "Full group path" is on) |

### 6.2 Asymmetric keys and digital signatures

```mermaid
flowchart LR
    K[Keycloak realm] --> P[Private key: sign token]
    P --> T[Signed JWT with kid in header]
    K --> J[Public keys: JWKS at jwks_uri]
    T --> V[Application or API: validate signature and claims]
    J -->|Cached, refetched when kid is unknown| V
    V --> D{Validation successful?}
    D -->|Yes| A[Accept token, then authorize]
    D -->|No| R[Reject token]
```

Keycloak signs ID tokens and access tokens with the realm's active asymmetric key (RS256 by default; algorithms such as ES256 or PS256 can be configured). Applications locate the JWKS (JSON Web Key Set) through the `jwks_uri` in the discovery document and select the key by `kid`. The public key verifies signatures but cannot create them. During key rotation, Keycloak publishes old and new keys side by side, so validators should refetch the JWKS (rate-limited) when they see an unknown `kid`.

A resource server should validate every token in this order (see also RFC 8725, JWT Best Current Practices):

1. Accept only algorithms on an explicit allow-list. Never accept `alg: none`, and never accept HMAC algorithms (HS256) for keys that are meant to be asymmetric (algorithm-confusion attack).
2. Select the key by `kid` from the trusted JWKS and verify the signature.
3. Validate `iss`, `aud` (the API's own identifier), `exp`/`nbf` with a small clock skew, and the token type.
4. Only then authorize: scopes, roles, groups and resource-specific rules.

**Simply decoding a JWT does not establish authentication.** If an attacker changes a role in a token from `student` to `admin`, the original signature no longer matches the modified content, so verification fails — but only if the receiver actually verifies it.

When using locally verifiable signed access tokens, resource servers can validate requests using cached public keys, without contacting Keycloak for every request. The price is that revocation is not immediate: a logged-out or disabled user's access token stays valid until `exp`. Key rotation, immediate revocation and opaque tokens may require JWKS refresh, token introspection (`active: false` for revoked tokens) or short token lifetimes.

## 7. SSO: Single Sign-On

Single Sign-On (SSO) allows a user to authenticate once and reuse that authentication state across multiple eligible applications. SSO is not a specific protocol: OIDC, SAML 2.0, CAS and Kerberos (SPNEGO in browsers, GSSAPI for SSH) can all enable SSO in different scenarios.

### 7.1 How applications reuse authentication

Assume Portal, JupyterHub and Grafana are connected to the same Keycloak realm:

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Portal
    participant K as Keycloak
    participant J as JupyterHub
    B->>P: First visit to Portal
    P-->>B: Redirect to Keycloak
    B->>K: Initial authentication (password + MFA)
    K-->>B: Set SSO cookies for auth.example.org and redirect with code
    B->>P: Authorization code callback
    P->>K: Exchange code for tokens
    K-->>P: Portal tokens
    P-->>B: Portal session cookie
    B->>J: First visit to JupyterHub
    J-->>B: Redirect to Keycloak
    B->>K: Authorization request, browser automatically sends the Keycloak SSO cookie
    K-->>B: Reuse valid SSO session (no prompt) and redirect with a new code
    B->>J: Authorization code callback
    J->>K: Exchange code for tokens
    K-->>J: JupyterHub tokens
    J-->>B: JupyterHub session cookie
```

Each application has its own client configuration, tokens and local session. Applications do not need to share passwords or ID tokens with each other; instead, they trust the same Keycloak realm. As long as the SSO session remains valid and satisfies the application's authentication requirements, the user normally does not need to enter a password again.

- The SSO cookies belong to Keycloak's host; no application can read them. They are sent because the redirect is a top-level navigation to Keycloak.
- An application can demand more than the existing session offers — `prompt=login`, `max_age` or `acr_values` (step-up to MFA) — in which case Keycloak prompts again despite SSO.
- "Silent" session checks in hidden iframes (`prompt=none`, Keycloak's session-status iframe) depend on third-party cookies and break in browsers that block them; top-level redirects and refresh tokens are more robust.
- SSO also works across protocols: SAML and OIDC clients in the same realm share the same SSO session.

### 7.2 Session and token lifetimes

| Object | Keycloak setting | Upstream default | Example in this document | Purpose |
| --- | --- | --- | --- | --- |
| Authorization code | Client login timeout | 1 minute | 60 seconds | One-time token exchange |
| Access token | Access Token Lifespan | 5 minutes | 5 minutes | API access |
| Refresh token | Bounded by SSO Session Idle / Max (or Client Session Idle / Max) | Follows the session | — | Obtain new tokens |
| SSO session idle | SSO Session Idle | 30 minutes | 30 minutes | Limits central session inactivity |
| SSO session maximum | SSO Session Max | 10 hours | 8 hours | Limits maximum central session duration |
| Offline token | Offline Session Idle (optional Offline Session Max) | 30 days idle | — | Long-lived refresh without an SSO session |
| Login page | Login timeout | 30 minutes | — | Time allowed to complete the login form |
| Application session | Set by the application, not by Keycloak | — | 4 hours | Application's own login session |

Access token expiration does not necessarily mean that the user is immediately logged out. The application may obtain a new token using its refresh token. Conversely, an application session that is longer than the SSO session keeps the user signed in to that application after the central session has ended, unless the application refreshes tokens or receives back-channel logout.

Logging out of one application does not necessarily log the user out of other applications. Global logout requires the OIDC logout mechanisms described in §5.8. Previously issued tokens may remain valid until expiration. Immediate enforcement of account deactivation, permission changes and session revocation requires additional design (§14.6).

## 8. Keycloak: A Server for Unified Web Authentication

Keycloak is open-source (Apache License 2.0) IAM software supporting OIDC, OAuth 2.0 and SAML 2.0. It is a CNCF incubating project; the Red Hat build of Keycloak is a commercially supported distribution. Since version 17 it runs on Quarkus. It is not a protocol but an implementation of these protocols and associated identity management capabilities.

### 8.1 Internal responsibilities

```mermaid
flowchart TD
    A[Web applications / APIs] --> P[OIDC / OAuth 2.0 / SAML endpoints]
    AD[Administrators] --> AC[Admin console and Admin REST API]
    subgraph K[Keycloak]
        P --> F[Authentication flows: password, OTP, passkey, Kerberos, brokering]
        P --> T[Token issuance, refresh, introspection and revocation]
        P --> S[SSO sessions and logout]
        P --> R[Groups, roles, client scopes and protocol mappers]
        AC --> R
        F --> U[User storage / user federation / identity brokering]
        R --> U
        S --> C[(Caches: Infinispan)]
        T --> EV[Events and admin audit log]
    end
    U --> D[(Keycloak database, e.g. PostgreSQL)]
    S --> D
    U --> E[External LDAP / FreeIPA]
    U --> I[External OIDC / SAML IdP]
```

Since Keycloak 26, user sessions are persisted to the database by default ("persistent user sessions"), so they survive restarts; Infinispan remains as a cache.

### 8.2 Core concepts

| Concept | Meaning |
| --- | --- |
| Realm | Isolated identity and security administration domain (users, clients, keys, flows). Use the `master` realm only to administer Keycloak |
| Client | Application or service registered in a realm. "Client authentication" on = confidential client; off = public client |
| User | Individual user identity, with credentials, attributes and required actions |
| Group | Collection of users (hierarchical); members inherit the group's roles and attributes |
| Role | Permission label: realm roles (realm-wide) or client roles (per application); composite roles bundle others; `default-roles-<realm>` is granted to every user |
| Client Scope | Reusable set of protocol mappers and role scope; default scopes always apply, optional scopes only when requested |
| Authentication Flow | Defines the steps users complete to authenticate (browser, direct grant, first broker login, and others) |
| Required Action | Step a user must complete at next login: update password, configure OTP, verify email, register a passkey |
| Protocol Mapper | Maps user attributes, groups, roles and audiences into token claims |
| User Profile | Declares which user attributes exist and who may view or edit them (for example admin-only for `uidNumber`) |
| User Federation | Integrates an external user directory: LDAP (including FreeIPA and Active Directory), Kerberos, or custom providers |
| Identity Brokering | Delegates authentication to an external OIDC/SAML IdP; mappers import attributes |
| Session | User (SSO) sessions, client sessions and offline sessions |
| Events | Login events and admin events for auditing |

One Keycloak instance can manage multiple realms, and each realm can integrate multiple applications.

### 8.3 Main OIDC endpoints

The following paths are relative to the issuer `https://auth.example.org/realms/hpc`:

| Path | Function |
| --- | --- |
| `/.well-known/openid-configuration` | OIDC discovery; publishes the issuer, endpoint URLs, `jwks_uri` and supported capabilities |
| `/protocol/openid-connect/auth` | Authorization endpoint: starts authentication and authorization requests |
| `/protocol/openid-connect/token` | Token endpoint: exchanges authorization codes, refreshes tokens, client credentials, device codes |
| `/protocol/openid-connect/userinfo` | Returns user claims for a valid access token |
| `/protocol/openid-connect/certs` | Publishes the JWKS public signing keys |
| `/protocol/openid-connect/logout` | RP-initiated logout |
| `/protocol/openid-connect/token/introspect` | Token introspection, RFC 7662 (requires an authenticated client) |
| `/protocol/openid-connect/revoke` | Token revocation, RFC 7009 |
| `/protocol/openid-connect/auth/device` | Device authorization endpoint, RFC 8628 |
| `/protocol/openid-connect/ext/par/request` | Pushed Authorization Requests, RFC 9126 |

### 8.4 Does the application still need a user database?

OIDC removes the need for applications to manage user passwords, but does not mean applications cannot or should not store user information. Applications may still store project memberships, quotas, preferences and application-specific permissions.

```json
{
  "local_user_id": 42,
  "oidc_issuer": "https://auth.example.org/realms/hpc",
  "oidc_subject": "8f92d317-4c1a-4b9e-a190-3c5e7d2b1f04",
  "project": "research-01"
}
```

External identities should be identified using the combination `(iss, sub)` — the only pair OIDC guarantees to be stable and unique — rather than potentially mutable usernames or email addresses. Pairwise subject identifiers may differ between clients, so correlating identities across applications requires an explicit mapping strategy.

In Keycloak, `sub` is Keycloak's internal user ID, not the FreeIPA username or UID number. For LDAP-federated users it is assigned when Keycloak first imports or links the user. Removing and re-creating the federation provider, or re-importing users, can therefore change `sub`. Plan for this, for example by also mapping a stable, read-only directory attribute (the FreeIPA `uid` or `ipaUniqueID`) into a claim.

## 9. FreeIPA, LDAP and Kerberos

FreeIPA is a centralized identity management system for Linux/Unix environments. It combines a 389 Directory Server (LDAP), an MIT Kerberos KDC, a Dogtag certificate authority, optional integrated BIND DNS, and a web UI, `ipa` CLI and JSON-RPC API; SSSD is its client. Red Hat Identity Management (IdM) is the supported downstream product.

| Function | Primary component or mechanism |
| --- | --- |
| User, group, host and service entries and attributes | LDAP directory (389 Directory Server) |
| User and service authentication | Kerberos KDC (principals such as `alice@EXAMPLE.ORG`, `host/node01.example.org@EXAMPLE.ORG`) |
| POSIX identity management | UID/GID allocated from ID ranges (a randomly chosen range of 200,000 IDs by default), user private groups (GID = UID), home directory and login shell (`/bin/sh` unless the default is changed) |
| Host access policies | HBAC (Host-Based Access Control) rules: which users or groups may use which services on which hosts |
| Administrative privileges | Centralized sudo rules |
| SSH key management | User public keys (`ipaSshPubKey`) and host public keys |
| Certificates | Integrated CA for host, service and user certificates (TLS, smart-card login) |
| Two-factor authentication | TOTP/HOTP tokens, RADIUS proxy, passkeys (recent versions) and delegation to an external IdP (§9.3) |
| Name services | Optional integrated DNS with SRV records used by clients to locate servers |
| Trusts | Cross-forest trust with Active Directory |

### 9.1 Differences between LDAP and Kerberos

- **LDAP** primarily handles directory information retrieval and management, such as Alice's UID, GID and group memberships (entry `uid=alice,cn=users,cn=accounts,dc=example,dc=org`). An LDAP Bind can also validate a password, which is how Keycloak's LDAP federation checks passwords. Connections must be protected by TLS (LDAPS on port 636 or StartTLS on port 389), because a simple bind transmits the password to the server.
- **Kerberos** primarily handles authentication. In the AS exchange the user proves knowledge of the password-derived key (pre-authentication) to the Key Distribution Center (KDC) and receives a Ticket Granting Ticket (TGT). In the TGS exchange the TGT is used to obtain a service ticket for one particular service. The service decrypts that ticket with the long-term key in its keytab and validates it without contacting the KDC and without ever seeing the user's password. The password itself never crosses the network.
- Kerberos tickets are time-limited (FreeIPA defaults: 1-day maximum ticket life, 7-day maximum renewable life), and Kerberos requires synchronized clocks (default tolerance 5 minutes). The KDC also enforces password policy and lockout after failed attempts.

```mermaid
sequenceDiagram
    participant C as Client (alice)
    participant KA as KDC Authentication Service
    participant KT as KDC Ticket Granting Service
    participant S as Service (host/node02)
    C->>KA: AS-REQ for krbtgt, with pre-authentication from the password-derived key
    KA-->>C: AS-REP: TGT plus session key, readable only with alice's key
    C->>KT: TGS-REQ: TGT and authenticator, requesting host/node02
    KT-->>C: TGS-REP: service ticket encrypted with node02's key
    C->>S: AP-REQ: service ticket and authenticator
    S->>S: Decrypt with keytab, verify, optionally reply for mutual authentication
```

LDAP and Kerberos are different protocols that work together in FreeIPA: the KDC stores its principals in the same LDAP directory.

### 9.2 Relationship between Keycloak and FreeIPA

Keycloak can integrate with the FreeIPA user directory through **LDAP User Federation**, using centralized user identities and groups while delegating password validation to the LDAP server (an LDAP bind as the user). In this mode FreeIPA passwords are never copied into Keycloak's database, and FreeIPA stays authoritative. Typical settings:

| Setting | Typical value for FreeIPA |
| --- | --- |
| Vendor | Red Hat Directory Server |
| Connection URL | `ldaps://ipa.example.org` |
| Bind DN | A dedicated read-only system account, e.g. `uid=keycloak,cn=sysaccounts,cn=etc,dc=example,dc=org` |
| Users DN | `cn=users,cn=accounts,dc=example,dc=org` |
| Username / RDN attribute | `uid` |
| UUID attribute | `ipaUniqueID` |
| User object classes | `inetOrgPerson, organizationalPerson` |
| Edit mode | `READ_ONLY` |
| Mappers | Group LDAP mapper for `cn=groups,cn=accounts,dc=example,dc=org`; read-only attribute mappers (for example `uidNumber`) only if applications need them |

Other integration options:

- **Kerberos / SPNEGO.** With an `HTTP/auth.example.org` service keytab, Keycloak can accept Kerberos tickets from browsers on enrolled desktops, giving passwordless web login to users who already hold a TGT.
- **SSSD federation provider.** Keycloak also ships a provider that uses SSSD (via D-Bus/InfoPipe and PAM) on the Keycloak host itself; it requires an enrolled Keycloak host and is less common than LDAP federation.
- **Identity brokering.** Keycloak can delegate authentication to an external identity provider through OIDC or SAML, such as a university's central login platform. This differs from LDAP federation: brokering trusts the external IdP's authentication result, whereas LDAP federation integrates directly with a user directory. The *first broker login* flow links external identities to existing users; automatic linking by email address is safe only if the external IdP verifies email addresses.

### 9.3 FreeIPA with an external identity provider

FreeIPA (since 4.9.10; RHEL 8.7 as a Technology Preview, supported in later releases) can delegate a user's authentication to an OAuth 2.0 identity provider such as Keycloak, Microsoft Entra ID, Google, GitHub or Okta, using the Device Authorization Grant. The user is shown a URL and code; after approving in the browser, the KDC issues a normal Kerberos TGT. This is one of the few mechanisms that turns a web (OIDC) login into a Linux/Kerberos credential:

```bash
ipa idp-add keycloak --provider keycloak --organization hpc \
    --base-url auth.example.org --client-id ipa-device-client
ipa user-mod alice --user-auth-type=idp --idp=keycloak --idp-user-id=alice
```

Command options differ slightly between versions; check `ipa help idp-add` and `ipa help user-mod`.

## 10. SSSD: Connecting Linux to Centralized Identity Services

SSSD (System Security Services Daemon) is a client-side daemon running on Linux systems. It provides Linux with a unified interface to FreeIPA, Active Directory and other LDAP/Kerberos identity services, and caches what it learns.

**Keycloak primarily enables web applications to use centralized identities, whereas SSSD enables Linux systems to use centralized identities.**

### 10.1 Why is SSSD needed?

Traditional Linux systems primarily manage local users through files:

| File | Purpose |
| --- | --- |
| `/etc/passwd` | Usernames, UID, GID, GECOS, home directory and shell |
| `/etc/shadow` | Local password hashes and password expiration information |
| `/etc/group` and `/etc/gshadow` | Groups and group memberships |
| `/etc/sudoers` | sudo permission rules |

In clusters with many servers and users, maintaining accounts independently on every server makes it difficult to guarantee consistent identities, UID/GID values and permissions.

With FreeIPA and SSSD, user identities only need to be managed centrally. Linux systems configured with SSSD can retrieve and use remote identities without manually modifying the local `/etc/passwd` file for each user. A host joins with `ipa-client-install`, which creates the host entry and host principal, writes the host keytab `/etc/krb5.keytab`, and configures `krb5.conf`, `sssd.conf`, NSS/PAM (through `authselect` on RHEL-family systems), SSH and time synchronization.

### 10.2 SSSD architecture

| Part | Role |
| --- | --- |
| Client libraries | `libnss_sss.so.2` (NSS) and `pam_sss.so` (PAM) inside applications; they talk to SSSD over UNIX sockets in `/var/lib/sss/pipes` |
| Responders | `nss`, `pam`, `sudo`, `ssh`, `autofs`, `pac`, `ifp` (D-Bus InfoPipe); `sssd-kcm` provides the Kerberos credential cache |
| Backends (`sssd_be`) | One per domain, with providers: `id_provider`, `auth_provider`, `access_provider`, `chpass_provider`, `sudo_provider`, `autofs_provider`, `selinux_provider`, `hostid_provider` |
| Provider types | `ipa`, `ad`, `ldap`, `krb5`, `proxy`, `simple` (access only), and — since SSSD 2.11 — `idp` (Keycloak or Entra ID over REST and OAuth 2.0 device grant) |
| Caches | Persistent cache (LDB) in `/var/lib/sss/db`; fast memory-mapped cache in `/var/lib/sss/mc` |

A configuration as written by `ipa-client-install` (simplified; the file must be owned by root and mode `0600`):

```ini
[domain/example.org]
id_provider = ipa
auth_provider = ipa
access_provider = ipa
chpass_provider = ipa
ipa_domain = example.org
ipa_server = _srv_, ipa.example.org
ipa_hostname = node01.example.org
cache_credentials = True
krb5_store_password_if_offline = True
ldap_tls_cacert = /etc/ipa/ca.crt

[sssd]
domains = example.org
services = nss, pam, ssh, sudo
```

### 10.3 Main capabilities of SSSD

| Function | Description |
| --- | --- |
| Identity Resolution | Retrieves usernames, UID/GID, groups, shells and home directories |
| Authentication | Performs authentication through the configured backend; with `ipa`/`krb5` this is a Kerberos AS exchange |
| Kerberos ticket management | Stores the user's TGT in a credential cache (KCM by default on current Fedora/RHEL) and can renew it |
| Access Control | Decides whether a user may access the host and service, based on centralized policies (FreeIPA HBAC, AD GPOs, simple allow lists) |
| SSH Key Lookup | Supplies centrally managed user public keys (`sss_ssh_authorizedkeys`) and host keys (`sss_ssh_knownhostsproxy`, or `sss_ssh_knownhosts` in newer versions) |
| Sudo Integration | Retrieves centrally managed sudo rules (requires `sudoers: sss` in `nsswitch.conf`) |
| Automount, SELinux, certificates | autofs maps, SELinux user maps, smart-card and certificate login |
| Identity Cache | Caches identity attributes and policies locally (`entry_cache_timeout`, default 5400 s) |
| Offline Authentication | Authenticates previously seen users when the server is unreachable, if `cache_credentials = True`; `offline_credentials_expiration` limits for how many days |

SSSD is neither the authoritative identity database nor an OIDC token issuance server. Keep a local break-glass administrator account that does not depend on SSSD.

## 11. Relationship Between NSS, PAM and SSSD

SSSD provides Linux interfaces including NSS and PAM, allowing Linux to handle users from centralized directories similarly to local users.

```mermaid
flowchart TD
    A[Linux commands: id, getent, ls] --> N[NSS via libnss_sss]
    B[Login services: sshd, login, sudo] --> P[PAM via pam_sss]
    B --> N
    N --> NS[SSSD NSS Responder]
    P --> PS[SSSD PAM Responder]
    subgraph S[SSSD]
        NS --> C[(Local cache)]
        PS --> C
        NS --> E[Domain backend: id / auth / access providers]
        PS --> E
    end
    E -->|LDAP: identity and policies| F[FreeIPA]
    E -->|Kerberos: authentication| F
```

### 11.1 NSS: Who is the user?

NSS (Name Service Switch) provides applications with mechanisms for resolving usernames, numeric UID/GID values and other identity information. `/etc/nsswitch.conf` defines the sources from which the system retrieves this information.

Simplified example:

```ini
passwd:     files sss
group:      files sss
shadow:     files
netgroup:   files sss
automount:  files sss
services:   files sss
sudoers:    files sss
```

`files` means querying local files, and `sss` means querying identities through SSSD. On RHEL-family systems this file is generated by `authselect` and should not be edited by hand; the exact order and additional sources (such as `systemd`) vary by distribution. `shadow` never uses `sss`, because SSSD does not expose password hashes. The `sudoers` line is read by sudo itself, not by glibc.

For example, running:

```bash
id alice
getent passwd alice
```

may return:

```text
uid=10001(alice) gid=10001(alice) groups=10001(alice),10020(researchers)
alice:*:10001:10001:Alice Example:/home/alice:/bin/bash
```

The `*` in the password field shows that no password hash is available locally. Even if Alice is absent from the local `/etc/passwd` file, Linux can recognize her identity. Because enumeration is disabled by default, `getent passwd` without a name lists only local users; that is expected. A successful NSS lookup does not mean Alice has authenticated or has permission to log in.

### 11.2 PAM: Can the user log in?

PAM (Pluggable Authentication Modules) is a Linux framework for modular authentication. Each service (`sshd`, `login`, `sudo`, ...) has a file in `/etc/pam.d/` with four module types, evaluated in order using control flags (`required`, `requisite`, `sufficient`, `optional`, `include`, or the bracket syntax):

| Type | Question |
| --- | --- |
| `auth` | Is the user who they claim to be? (verify credentials, obtain Kerberos tickets) |
| `account` | Is this account allowed in now? (expiry, lockout, HBAC) |
| `password` | How is the password changed? |
| `session` | What must be set up or torn down around the login? (home directory, limits, logind session) |

Simplified excerpt of what `authselect select sssd with-mkhomedir` produces on a RHEL-family system:

```text
auth     sufficient   pam_unix.so try_first_pass nullok
auth     sufficient   pam_sss.so forward_pass
auth     required     pam_deny.so

account  required     pam_unix.so
account  [default=bad success=ok user_unknown=ignore] pam_sss.so
account  required     pam_permit.so

password sufficient   pam_sss.so use_authtok

session  optional     pam_oddjob_mkhomedir.so
session  required     pam_limits.so
session  optional     pam_systemd.so
session  required     pam_unix.so
session  optional     pam_sss.so
```

SSSD provides the `pam_sss.so` module, which allows PAM to delegate authentication, account access checks and password changes to SSSD. SSSD then communicates with backends such as FreeIPA. Debian and Ubuntu use `/etc/pam.d/common-*` files managed by `pam-auth-update` instead.

PAM handles login sessions through other modules. For example, `pam_mkhomedir.so` — or `pam_oddjob_mkhomedir.so`, preferred on SELinux systems — can create home directories at first login. Creating home directories is not a responsibility of SSSD itself, and on clusters home directories usually live on shared storage and are created by the provisioning process (§14.4). sudo uses PAM to authenticate the caller and the SSSD sudo responder to read the rules.

### 11.3 Differences between the components

| Component | Fundamental question |
| --- | --- |
| NSS | What are this user's UID, GID and group memberships? |
| PAM | Has the user authenticated? Is the account allowed access? How should the session be established? |
| SSSD | How can centralized identity and authentication services be queried, cached and used? |
| FreeIPA | What is the authoritative source of user identities, credentials and access policies? |
| Kerberos KDC (in FreeIPA) | Can this principal prove its identity, and which tickets may it receive? |

## 12. How Linux SSH Authentication Works

Assume Alice uses her FreeIPA password to log in to a Linux server that has been integrated with FreeIPA and SSSD:

```bash
ssh alice@node01.example.org
```

```mermaid
sequenceDiagram
    participant U as SSH client
    participant L as Linux sshd / NSS / PAM
    participant S as SSSD
    participant F as FreeIPA (LDAP and KDC)
    U->>L: TCP connection and key exchange, client verifies the server's host key
    U->>L: Request login as alice
    L->>S: NSS lookup of alice (getpwnam)
    S->>F: LDAP search on cache miss or expired entry
    F-->>S: UID, GID, groups, home directory, shell
    S-->>L: Return identity information
    U->>L: Password over the encrypted SSH channel (keyboard-interactive)
    L->>S: PAM auth (pam_sss)
    S->>F: Kerberos AS-REQ with pre-authentication derived from the password
    F-->>S: AS-REP containing a TGT (only decryptable with the correct password)
    S->>F: Request a host/node01 service ticket
    S->>S: Validate it with /etc/krb5.keytab, store the TGT in alice's KCM cache, update cached credentials
    S-->>L: Authentication succeeded
    L->>S: PAM account check (pam_sss)
    S->>S: Evaluate HBAC rules (cached from LDAP), account lock and expiry
    S-->>L: Allow or deny access
    L->>L: PAM session (home directory, limits, logind session), initgroups, switch to UID/GID 10001
    L-->>U: Shell running as alice with a Kerberos TGT
```

This flow assumes PAM-based password authentication is enabled. The SSH-related settings `ipa-client-install` applies resemble:

```text
# /etc/ssh/sshd_config (simplified)
UsePAM yes
KbdInteractiveAuthentication yes            # ChallengeResponseAuthentication on older OpenSSH
GSSAPIAuthentication yes
AuthorizedKeysCommand /usr/bin/sss_ssh_authorizedkeys
AuthorizedKeysCommandUser nobody
```

Validating the TGT against the host keytab proves that the reply came from the genuine KDC and not from a spoofed one. Because the password login produced a TGT, Alice can then reach other Kerberized services — `ssh` with GSSAPI to other nodes, Kerberized NFS, the `ipa` CLI — without typing her password again. This is Kerberos SSO inside the cluster.

Other login methods use different paths:

- **SSH public key.** `sshd` verifies the key itself; `sss_ssh_authorizedkeys` supplies Alice's centrally stored keys. PAM's `auth` stack is skipped, but with `UsePAM yes` the `account` (HBAC) and `session` stacks still run. No password is entered, so **no Kerberos TGT is obtained**; Alice must run `kinit` if she needs Kerberized services.
- **Kerberos/GSSAPI.** A client that already holds a TGT obtains a `host/node01` service ticket, which `sshd` validates with its keytab. With `GSSAPIDelegateCredentials yes` the TGT is forwarded to the server. PAM `account` checks still apply.
- **Password + OTP.** For FreeIPA users with a token, Alice types password and OTP together; `pam_sss` passes them into an armored (FAST) Kerberos exchange.
- **Host authentication.** The client should verify the server's host key. FreeIPA publishes host keys through SSSD (`sss_ssh_knownhostsproxy` / `sss_ssh_knownhosts`) and optional SSHFP DNS records, avoiding trust-on-first-use.

When a login is refused, `ipa hbactest --user alice --host node01.example.org --service sshd` tests the HBAC decision and `sssctl user-checks alice -s sshd` tests the local NSS/PAM path.

### 12.1 SSSD caching and its implications

SSSD stores identities and certain policy information in a local cache, reducing repeated LDAP queries. Entries expire after `entry_cache_timeout` (default 5400 s); expired entries are refreshed from the backend on the next request or in the background. `sss_cache -E` (all) or `sss_cache -u alice` invalidates cached entries when a change must take effect immediately.

If credential caching is enabled and offline authentication policies permit it, previously authenticated users may continue to log in while FreeIPA is temporarily unavailable. This improves availability, but account deactivation, group changes and access revocation may not be immediately reflected on all offline clients. Independently of SSSD, a Kerberos TGT that has already been issued remains valid until it expires, and disabling an account does not terminate existing SSH sessions or running processes.

## 13. Unified Architecture with Keycloak and SSSD

```mermaid
flowchart TD
    subgraph F[FreeIPA: Central identity authority]
        D[LDAP: users and groups]
        T[Kerberos KDC: authentication]
        P[UID/GID, HBAC, sudo, SSH keys]
    end
    U[User]
    U --> W[Web applications: Portal / JupyterHub / Grafana]
    U --> L[Linux: SSH / Login Node / Login Pod]
    W -->|OIDC| K[Keycloak]
    L -->|NSS / PAM| S[SSSD]
    K -->|LDAP federation: search and bind| D
    S -->|LDAP: identity and policies| D
    S -->|Kerberos: authentication| T
    S --> P
```

Both paths use the same identity source, but their protocols, credentials and sessions differ.

| Aspect | Keycloak | SSSD |
| --- | --- | --- |
| Primary use case | Web applications and APIs | Linux operating systems and login services |
| Deployment model | Centralized IAM service | Daemon on every Linux client that needs identity integration |
| Application-facing interfaces | OIDC, OAuth 2.0, SAML | NSS, PAM, SSH key lookup, sudo, autofs, D-Bus InfoPipe |
| Connection to FreeIPA | LDAP user federation (search and bind), optionally Kerberos/SPNEGO | IPA provider: LDAP for identities and policies, Kerberos for authentication, host keytab |
| Credentials accepted | Password (+OTP or passkey), Kerberos ticket via SPNEGO, external IdP login | Password (+OTP), SSH key (with sshd), Kerberos ticket (with sshd GSSAPI), smart card |
| Primary result | Signed tokens and web sessions | Linux identity resolution, authentication, access checks and a Kerberos TGT |
| Local caching | Infinispan caches; user sessions persisted to the database by default since Keycloak 26 | User attributes, groups, policies and an optional credential cache |

A web user who authenticates through Keycloak does not automatically obtain a Kerberos ticket, SSH credential or Linux login session, and a Linux login does not create a Keycloak session.

### 13.1 Bridging the web and Linux paths

Passwordless access from web applications to Linux requires an explicit trusted mechanism, for example:

| Mechanism | How it works | Note |
| --- | --- | --- |
| FreeIPA external IdP (§9.3) | KDC delegates the user's authentication to Keycloak via the device grant and issues a TGT | Real Kerberos credentials; requires a FreeIPA version with external IdP support |
| SSSD `idp` provider (SSSD 2.11+) | Linux reads users/groups from Keycloak's REST API and authenticates with the device grant | No FreeIPA needed; new — check maturity in your distribution |
| OIDC-backed SSH certificate authority | After an OIDC login, a CA service issues a short-lived SSH user certificate; `sshd` trusts the CA via `TrustedUserCAKeys` | Certificate principals must map to Linux usernames by a protected rule |
| Trusted launcher (Open OnDemand, JupyterHub spawners, web terminals) | The web application authenticates via OIDC, maps `(iss, sub)` to a Linux account and starts processes or Pods as that UID | The launcher is highly privileged and must be protected accordingly |
| Kerberos SPNEGO (opposite direction) | A user who already holds a TGT signs in to Keycloak without a password | Linux → web, not web → Linux |

## 14. Applications in Kubernetes, HPC and CephFS Environments

### 14.1 Where should SSSD be deployed?

SSSD should be deployed in environments that genuinely require centralized Linux identity resolution or authentication, rather than indiscriminately on every node.

| Component | Is SSSD needed? |
| --- | --- |
| FreeIPA Server | Standard IPA server installations already include client-side identity integration |
| Keycloak Server | Not required for LDAP user federation; required only if Keycloak's SSSD federation provider is used |
| Kubernetes Control Plane | Not required for Kubernetes API authentication (the API server validates OIDC tokens itself); only for centralized Linux login to the hosts |
| Kubernetes Worker | Depends on host-level logins and on whether workloads rely on the host's identity resolution |
| Slurm Login Node | Normally needed if FreeIPA manages Linux logins |
| Slurm Compute Node | Consistent UID/GID and group resolution is required on every node, because `slurmd` starts job steps as the user; SSSD is the common approach, alternatives include Slurm's `nss_slurm` module or synchronized files. At large scale, avoid per-job directory lookup storms (Slurm can send the user's group list with the job) |
| Individual Login Pod | Depends on SSH, PAM and dynamic identity lookup requirements |
| JupyterHub | Not required for OIDC authentication itself; required (or another NSS source) if it spawns local processes as Linux users (LocalProcessSpawner, SystemdSpawner, batchspawner). KubeSpawner sets the UID/GID in the Pod spec instead |
| Ceph Server | Not required for CephX authentication itself; the MDS works with numeric UID/GID and never resolves names |

**Installing SSSD on the host does not automatically give Pods the same identity resolution capabilities.** NSS, PAM, user files, SSSD sockets and service configuration within containers require separate consideration. Common options:

1. **Static injection**: a trusted controller writes the user's `passwd`/`group` entries into the container (init container or generated files). This is enough for most tools that only need `whoami`, `$HOME` and `ls -l` to work.
2. **Shared host SSSD**: mount the host's `/var/lib/sss/pipes` into the container and install `libnss_sss` in the image. This couples the Pod to the host configuration and to compatible SSSD versions.
3. **SSSD inside the Pod**: needed only for SSH password login, PAM access checks or dynamic group resolution inside the Pod; it requires its own configuration, and Kerberos needs a keytab.

For a single-user Pod that does not require SSH password authentication through FreeIPA, a trusted Pod management service can retrieve the user's UID/GID from the centralized identity source and set the Pod's runtime identity:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: jupyter-alice
  namespace: user-alice
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    runAsNonRoot: true
    supplementalGroups: [10020]          # researchers
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: notebook
      image: registry.example.org/hpc/jupyter:2026.11
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: home
          mountPath: /home/alice
  volumes:
    - name: home
      persistentVolumeClaim:
        claimName: home-alice
```

`runAsUser` is only a security boundary if users cannot choose it themselves. Enforce the mapping with admission control (Pod Security Admission `restricted` plus a policy engine such as ValidatingAdmissionPolicy, Kyverno or Gatekeeper that ties each namespace or user to its UID/GID), and forbid privileged containers, `hostPath` volumes and host namespaces. Avoid `fsGroup` on shared home volumes: for volume types that support it, the kubelet may recursively change group ownership and permissions. Newer Kubernetes versions offer `supplementalGroupsPolicy: Strict`, which stops group memberships defined in the image's `/etc/group` from being added silently. User namespaces (`hostUsers: false`) change the UID seen by the host and shared filesystems, so they need careful evaluation with CephFS.

### 14.2 Relationship between OIDC identity and Linux UID/GID

OIDC identifies web users using fields such as `(iss, sub)`. Linux identifies processes and file owners using numeric UID/GID values. These two types of identifiers are not inherently equivalent.

Example mapping:

| Identity attribute | Alice | Bob |
| --- | --- | --- |
| OIDC user | `(https://auth.example.org/realms/hpc, 8f92d317-…-3c5e7d2b1f04)` | Bob's `(iss, sub)` |
| FreeIPA username | alice | bob |
| Kerberos principal | `alice@EXAMPLE.ORG` | `bob@EXAMPLE.ORG` |
| UID | 10001 | 10002 |
| Primary GID (user private group) | 10001 | 10002 |
| Supplementary groups | 10020 (researchers) | 10020 (researchers) |
| Home | `/home/alice` | `/home/bob` |

The web application or trusted resource management service must establish an explicit, protected mapping. It must not blindly trust user-submitted UID/GID values or arbitrary token claims. The preferred approach is to look up the UID/GID in FreeIPA, keyed by a stable identifier. If UID/GID are delivered as token claims (for example a Keycloak LDAP attribute mapper for `uidNumber`), the attribute must be read-only end to end: read-only LDAP mapper, admin-only permission in the Keycloak user profile, and unmanaged attributes disabled. Otherwise a user could edit their own UID in the account console.

### 14.3 Kubernetes API access with Keycloak

The Kubernetes API server can authenticate users directly with Keycloak-issued tokens, either with the `--oidc-*` flags or with the structured `AuthenticationConfiguration` (beta since v1.30, stable since v1.34), which supports multiple issuers and CEL-based claim mapping:

```yaml
apiVersion: apiserver.config.k8s.io/v1beta1   # use the version your cluster supports
kind: AuthenticationConfiguration
jwt:
  - issuer:
      url: https://auth.example.org/realms/hpc
      audiences: ["kubernetes"]
    claimMappings:
      username:
        claim: preferred_username
        prefix: "oidc:"
      groups:
        claim: groups
        prefix: "oidc:"
```

`kubectl` obtains the token through a credential plugin (for example kubelogin), which runs the browser or device flow. Kubernetes conventionally uses the **ID token** as the bearer token, with an audience dedicated to the cluster — a defined exception to the rule in §4.2. Authentication only produces a username and groups; what the user may do is decided by Kubernetes RBAC bindings to `oidc:alice` or `oidc:researchers`. Because `preferred_username` can change, mapping `sub` (with a prefix) is more robust, at the cost of less readable RBAC bindings.

### 14.4 CephFS and shared home directories

CephFS represents file ownership using numeric UID/GID values. Under the normal POSIX permission model, processes access files using their UID, GID and supplementary groups, and two independent layers decide whether an operation is allowed:

1. **CephX** (Ceph client authentication) decides which Ceph client may talk to the cluster and what its capabilities (caps) allow: which file system, which path, read or write, and whether `root_squash` applies.
2. **POSIX** permission bits and ACLs, evaluated by the MDS and the client for the UID/GID of the calling process.

```bash
# A client key that can only reach /home/alice in file system "cephfs"
ceph fs authorize cephfs client.home-alice /home/alice rw
# Quota on the directory (100 GiB)
setfattr -n ceph.quota.max_bytes -v 107374182400 /mnt/cephfs/home/alice
```

```mermaid
flowchart TD
    F[FreeIPA: alice UID 10001 / GID 10001, group researchers 10020]
    F --> M[Trusted mapping and admission policy]
    M --> A[Login Pod: runs as 10001:10001]
    M --> B[Jupyter Pod: runs as 10001:10001]
    F --> C[Slurm job on compute node: runs as 10001:10001 via NSS/SSSD]
    A --> X[Node kernel client or ceph-csi mount, CephX key with path caps]
    B --> X
    C --> X
    X --> H[CephFS: /home/alice<br/>Owner 10001:10001, Mode 0700]
```

Consistent UID/GID values allow Alice to use the same persistent home directory across different working environments. SSSD helps resolve centralized identities, but it is not the only way to enable filesystem access.

The MDS evaluates POSIX permissions using the UID/GID that the **client host reports**. Whoever controls root on a host that holds a CephX key — or obtains the key itself — can therefore act as any UID within the path scope of that key's caps. This is why CephX keys must stay in trusted components (the node or the ceph-csi plugin, never inside user-controlled containers), why caps should be as narrow as possible, and why privileged containers and `hostPath` access must be forbidden.

SSSD does not mount CephFS, create home directories, issue CephX keys or enforce container isolation. A practical design must also create home directories with the correct owner and mode at provisioning time, restrict users from choosing arbitrary UID/GID values, accessing other users' mount paths or obtaining privileged containers that could circumvent shared-storage POSIX permissions.

### 14.5 Authorization boundaries between systems

| Operation | Responsible component |
| --- | --- |
| User identity lifecycle | FreeIPA or another authoritative identity system |
| Web login | Keycloak / OIDC |
| Web API access | Access token validation and API authorization policies |
| Linux login | SSH / PAM / SSSD / FreeIPA (HBAC) |
| Linux UID/GID and group resolution | NSS / SSSD / FreeIPA |
| sudo | FreeIPA sudo rules via SSSD, authenticated by PAM |
| Kerberized service access | Service tickets validated with the service's keytab |
| Kubernetes API access | Kubernetes authentication (OIDC, service-account tokens, client certificates) and RBAC |
| Pod runtime identity and isolation | Kubernetes securityContext, Pod Security Admission, admission policies |
| Slurm daemon-to-daemon trust | MUNGE (or Slurm's `auth/slurm` plugin) |
| Slurm job and resource authorization | Slurm associations, accounts, partitions, QoS and limits |
| SSH to compute nodes | `pam_slurm_adopt` (only users with a job on that node) plus HBAC |
| Ceph client authentication and access scope | CephX and capabilities (caps) |
| CephFS file access | POSIX UID/GID, permissions and ACLs |

Successful authentication to the web portal does not automatically grant access to Kubernetes, Slurm, SSH or CephFS. Identity can be centralized, but each resource system must still enforce its own authorization.

### 14.6 Deprovisioning and revocation latency

Disabling Alice in FreeIPA stops new password logins at once, but artifacts that were already issued expire on their own schedules:

| Artifact | Stays valid until | Action for immediate effect |
| --- | --- | --- |
| Keycloak SSO session | SSO Session Idle / Max | Sign out the user's sessions in Keycloak |
| Access token (JWT) | `exp` (5 minutes by default) | Short lifetime, or introspection at the API |
| Refresh / offline token | End of SSO session / Offline Session Idle | Sign out sessions; revoke offline tokens |
| Application sessions | Application-defined | Back-channel logout or application admin action |
| Kerberos TGT | Ticket lifetime (1 day by default) | Cannot be recalled; services may re-check the account |
| SSSD cache / cached credentials | `entry_cache_timeout` / offline policy | `sss_cache -E` on clients |
| Running SSH sessions, Pods, Slurm jobs | Until they end | Kill sessions, delete Pods, `scancel` jobs |
| CephX key held by a user-facing service | Until removed | `ceph auth rm` or rotate the key |

## 15. Summary: Core Responsibilities of Each Component

```text
Web authentication:
Browser → Application → OIDC (Authorization Code + PKCE) → Keycloak → FreeIPA (LDAP federation)

Web API access:
Client → OAuth 2.0 Access Token → Resource Server (validates signature, iss, aud, exp, then authorizes)

Service-to-service API access:
Service → Client Credentials grant → Access Token → Resource Server

CLI on a login node:
CLI → Device Authorization Grant → Keycloak → tokens

Web single sign-on:
Browser → Keycloak SSO session → Each application's own tokens and session

Linux identity lookup:
Linux → NSS → SSSD → FreeIPA (LDAP)

Linux password authentication:
SSH → PAM → SSSD → FreeIPA (Kerberos) → TGT in KCM cache → HBAC account check

Kerberos SSO inside the cluster:
TGT → service ticket → GSSAPI SSH / Kerberized services

Kubernetes API access:
kubectl + OIDC plugin → kube-apiserver (JWT validation) → RBAC

Workload identity:
(iss, sub) → trusted mapping → UID/GID → Pod securityContext / Slurm job

Shared filesystem:
Linux UID/GID → POSIX permissions / ACL → CephFS
Ceph Client → CephX / Caps → CephFS access scope
```

Key conclusions:

1. OAuth 2.0 addresses delegated authorization; OIDC builds on it to provide standardized user authentication through the ID token.
2. SSO is the capability to reuse authentication state, not a particular token format or an independent protocol.
3. Keycloak implements unified web authentication, token issuance and SSO; applications trust its signatures, not its users' passwords.
4. FreeIPA can serve as the centralized identity authority shared by web applications and Linux systems.
5. SSSD is the Linux client for centralized identity and authentication services. NSS provides identity resolution interfaces, while PAM provides authentication, account and session management interfaces.
6. Unified identity does not imply unified authorization. Each resource system must enforce its own permissions and isolation policies.
7. Every token, ticket, cookie and cache entry has a lifetime; revocation is never instantaneous everywhere, so deprovisioning must be designed explicitly.
8. Bearer artifacts (tokens, Kerberos caches, CephX keys) grant access to whoever holds them; keep them out of URLs, logs and user-controlled containers.

## 16. Official References

Standards:

- [OAuth 2.0 — RFC 6749](https://www.rfc-editor.org/rfc/rfc6749) and [Bearer Token Usage — RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)
- [PKCE — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636)
- [Token Revocation — RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) and [Token Introspection — RFC 7662](https://www.rfc-editor.org/rfc/rfc7662)
- [Authorization Server Metadata — RFC 8414](https://www.rfc-editor.org/rfc/rfc8414)
- [OAuth 2.0 for Native Apps — RFC 8252](https://www.rfc-editor.org/rfc/rfc8252)
- [Device Authorization Grant — RFC 8628](https://www.rfc-editor.org/rfc/rfc8628)
- [Token Exchange — RFC 8693](https://www.rfc-editor.org/rfc/rfc8693)
- [JWT — RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), [JWT Best Current Practices — RFC 8725](https://www.rfc-editor.org/rfc/rfc8725), [JWT Access Tokens — RFC 9068](https://www.rfc-editor.org/rfc/rfc9068)
- [Pushed Authorization Requests — RFC 9126](https://www.rfc-editor.org/rfc/rfc9126), [Issuer Identification — RFC 9207](https://www.rfc-editor.org/rfc/rfc9207), [DPoP — RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html), [Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html), [RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html), [Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [Kerberos V5 — RFC 4120](https://www.rfc-editor.org/rfc/rfc4120) and [LDAP — RFC 4511](https://www.rfc-editor.org/rfc/rfc4511)

Products:

- [Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/)
- [Keycloak OpenID Connect Documentation](https://www.keycloak.org/securing-apps/oidc-layers)
- [FreeIPA Documentation](https://www.freeipa.org/page/Documentation) and [FreeIPA external IdP design](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html)
- [SSSD Project](https://sssd.io/) and [SSSD 2.11.0 release notes (idp provider)](https://sssd.io/release-notes/sssd-2.11.0.html)
- [Kubernetes Authentication (OIDC and structured configuration)](https://kubernetes.io/docs/reference/access-authn-authz/authentication/)
- [Kubernetes Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/)
- [CephFS Client Authorization](https://docs.ceph.com/en/latest/cephfs/client-auth/)
- [Slurm documentation](https://slurm.schedmd.com/documentation.html)
