---
title: "VI-G-21 Identity Ecosystem"
permalink: ldap/ldap_identity_ecosystem_en
---

[[ldap-identity-ecosystem_zh|VI-G-21 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

A company's login system uses several protocols, each with its own job. LDAP holds the data and checks passwords, Kerberos gives single sign-on inside the company network, RADIUS controls network access (VPN, Wi-Fi), SAML and OIDC handle logins to websites and online services, and SCIM creates accounts in other systems. Almost all of them treat the directory as the final word on who's who.

This page maps the four paths that lead into the directory, lists what each protocol is for, and compares the ways of connecting a system.

## 1. Four paths into the directory

Four kinds of users of the directory reach it in four different ways, but every path ends at the same directory:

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
| ① Browsers and SaaS, through an identity provider | [[ldap-identity-providers_en\|VI-G-22 Identity Providers]], [[ldap-provisioning-and-scim_en\|VI-G-26 Provisioning and SCIM]] |
| ② Internal applications, straight to the directory | [[ldap-app-integration_en\|VI-G-16 App Integration]], [[ldap-software-integration_en\|VI-G-25 Software Integration]] |
| ③ Operating systems, through Kerberos and SSSD | [[ldap-kerberos_en\|VI-G-23 Kerberos]], [[ldap-linux-integration_en\|VI-G-24 Linux and LDAP]] |
| ④ Network devices, through a RADIUS server | [[ldap-use-cases_en#4. Network access through RADIUS\|VI-G-20 Use Cases §4]] |

## 2. Which protocol does what

| Protocol | Problem it solves | Who talks to whom | Typical implementations | Relation to LDAP |
|---|---|---|---|---|
| LDAP | Storing and reading directory data, checking passwords | Applications and systems with the directory server | AD, OpenLDAP, 389 DS | LDAP itself |
| Kerberos | Single sign-on inside the network: log in once, get a ticket, and reach every service without typing the password again | Your computer, the ticket office (KDC) and the service | AD domain controllers, MIT Kerberos, FreeIPA | The account data lives in the directory; an AD domain controller does both |
| RADIUS | Checking who may use the network: VPN, Wi-Fi, logins to switches | Network device with the RADIUS server | FreeRADIUS, Microsoft NPS | The RADIUS server asks the directory in turn |
| SAML 2.0 | Single sign-on for websites, passing identity in signed XML notes (assertions) | Browser, IdP and application | AD FS, Keycloak, Okta, Entra ID | The IdP gets its users from the directory |
| OIDC | Logins for websites and phone apps, with an ID token in JSON | Browser or app, IdP and application | Keycloak, Entra ID, Okta, Dex | The IdP gets its users from the directory |
| OAuth 2.0 | Permission: lets an application use other services (APIs) on your behalf; it doesn't itself answer "who are you" | The application, the permission server and the API | Keycloak, Entra ID, Okta | Only indirectly related |
| SCIM 2.0 | Creating, changing and switching off accounts in other systems automatically | IdP or HR system with an online service's REST API | Entra ID, Okta | Pushes the people and groups in the directory out to online services |

In one sentence: LDAP looks people up in the staff list; Kerberos, SAML and OIDC hand out passes; RADIUS guards the network's door; and SCIM opens accounts elsewhere on your behalf. How OAuth 2.0 and OIDC work step by step, with the tokens they issue and how a JWT is checked, is in [[oauth2-oidc-and-jwt_en|VI-H-01 OAuth 2.0, OIDC and JWT]].

## 3. Choosing an integration path

For a new web application, go through an identity provider if you can.

| Approach | Suits | Benefits | Costs |
|---|---|---|---|
| The application connects to LDAP directly | Internal tools, places without single sign-on, applications that need directory fields | Simple; nothing in between | The application sees users' passwords; every application is set up separately; no second login step (multi-factor) |
| Through an identity provider (SAML, OIDC) | Web applications, online services, anything that needs single sign-on and multi-factor login | The application never sees passwords; one login page, multi-factor login and records for all | One more thing to install and run |
| At the operating system (SSSD, Kerberos) | Logins to servers and desktops | Works offline from a local copy, user and group ID numbers match everywhere | Lots of settings; fixing problems needs knowledge of PAM and NSS |
| At the network (RADIUS) | VPN, Wi-Fi, network devices | Supported by almost every network device | An old protocol; which login methods work depends on how passwords are stored ([[ldap-use-cases_en#4. Network access through RADIUS\|VI-G-20 Use Cases §4]]) |

For a single application, the actual choice between company single sign-on, search-then-bind and comparing passwords is in [[ldap-app-integration_en#1. Choose the approach first|VI-G-16 App Integration §1]].
