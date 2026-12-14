---
title: "VI.G.22 LDAP in the Identity Ecosystem"
permalink: ldap/ldap_identity_ecosystem_en
---

[[ldap-identity-ecosystem_zh|VI.G.22 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

The protocols of an identity system divide the work between them. LDAP handles the data and password checks, Kerberos single sign-on inside the network, RADIUS network access, SAML and OIDC federated login for the web and SaaS, and SCIM account provisioning. Almost all of them treat the directory as the final source of truth. This note maps the four paths that lead into the directory, lists what each protocol is for, and compares the ways of connecting a system.

## 1. Four paths into the directory

Four kinds of clients reach the directory in four different ways, but every path ends at the same directory:

```mermaid
flowchart TB
  W["① Browsers and SaaS<br/>Salesforce, Slack, cloud consoles, Kubernetes"] -- "SAML, OIDC" --> IDP["Identity provider<br/>Keycloak, Entra ID, Okta<br/>plus SCIM to create SaaS accounts"]
  A["② Internal applications<br/>GitLab, Jenkins, Grafana, databases, your application"]
  O["③ Operating systems<br/>Windows domain login, SSH and sudo on Linux"] -- "Kerberos, SSSD" --> DC["Domain controller or SSSD<br/>the KDC issues tickets, SSSD caches accounts"]
  N["④ Network devices<br/>VPN gateways, wireless controllers, switches"] -- "RADIUS" --> RAD["RADIUS server<br/>FreeRADIUS, Microsoft NPS"]
  IDP -- "LDAP" --> DIR[("Directory: AD, OpenLDAP, 389 DS, FreeIPA<br/>people, groups, password hashes, account status")]
  A -- "LDAP, directly, nothing in between" --> DIR
  DC -- "LDAP" --> DIR
  RAD -- "LDAP" --> DIR
```

| Path | Covered in |
|---|---|
| ① Browsers and SaaS, through an identity provider | [[ldap-identity-providers_en\|VI.G.23 Identity Providers]], [[ldap-provisioning-and-scim_en\|VI.G.27 Provisioning and SCIM]] |
| ② Internal applications, straight to the directory | [[ldap-app-integration_en\|VI.G.17 App Integration]], [[ldap-software-integration_en\|VI.G.26 Software Integration]] |
| ③ Operating systems, through Kerberos and SSSD | [[ldap-kerberos_en\|VI.G.24 Kerberos]], [[ldap-linux-integration_en\|VI.G.25 Linux and LDAP]] |
| ④ Network devices, through a RADIUS server | [[ldap-use-cases_en#4. Network access through RADIUS\|VI.G.21 Use Cases §4]] |

## 2. Which protocol does what

| Protocol | Problem it solves | Who talks to whom | Typical implementations | Relation to LDAP |
|---|---|---|---|---|
| LDAP | Storing and reading directory data, checking passwords | Applications and systems with the directory server | AD, OpenLDAP, 389 DS | LDAP itself |
| Kerberos | Single sign-on inside the network: log in once, get a ticket, and reach every service without typing the password again | Client, KDC and service | AD domain controllers, MIT Kerberos, FreeIPA | The account data lives in the directory; an AD domain controller provides both |
| RADIUS | Authentication for network access: VPN, Wi-Fi, logins to switches | Network device with the RADIUS server | FreeRADIUS, Microsoft NPS | The RADIUS server in turn queries the directory |
| SAML 2.0 | Web single sign-on, passing identity in XML assertions | Browser, IdP and application | AD FS, Keycloak, Okta, Entra ID | The IdP uses the directory as its user source |
| OIDC | Web and mobile login with an ID token in JSON | Browser or app, IdP and application | Keycloak, Entra ID, Okta, Dex | The IdP uses the directory as its user source |
| OAuth 2.0 | Authorization: lets an application call APIs on a user's behalf; it does not itself answer "who are you" | Client, authorization server and API | Keycloak, Entra ID, Okta | Only indirectly related |
| SCIM 2.0 | Account provisioning: creating, changing and disabling accounts in other systems automatically | IdP or HR system with a SaaS REST API | Entra ID, Okta | Pushes the people and groups in the directory to SaaS |

In one sentence: LDAP looks people up in the roster, Kerberos, SAML and OIDC hand out passes, RADIUS guards the network's door, and SCIM opens accounts elsewhere on your behalf. How OAuth 2.0 and OIDC work step by step, with the tokens they issue and how a JWT is verified, is in [[oauth2-oidc-and-jwt_en|VI.H.01 OAuth 2.0, OIDC and JWT]].

## 3. Choosing an integration path

For a new web application, prefer an identity provider.

| Approach | Suits | Benefits | Costs |
|---|---|---|---|
| The application connects to LDAP directly | Internal tools, places without SSO, applications that need directory attributes | Simple; no component in between | The application handles user passwords; every application is configured separately; no multi-factor authentication |
| Through an identity provider (SAML, OIDC) | Web applications, SaaS, anything that needs single sign-on and multi-factor authentication | The application never touches passwords; one login page, multi-factor authentication and audit for all | One more component to deploy and run |
| At the operating system (SSSD, Kerberos) | Logins to servers and desktops | Offline cache, consistent UIDs and GIDs | Many settings; troubleshooting needs knowledge of PAM and NSS |
| At the network (RADIUS) | VPN, Wi-Fi, network devices | Supported by almost every network device | An old protocol; which authentication methods work depends on how passwords are stored ([[ldap-use-cases_en#4. Network access through RADIUS\|VI.G.21 Use Cases §4]]) |

For a single application, the concrete choice between company SSO, search-then-bind and password comparison is in [[ldap-app-integration_en#1. Choose the approach first|VI.G.17 App Integration §1]].
