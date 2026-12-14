---
title: "Identity management"
permalink: infra/web_and_cross_system_identity/index
---

Follow a person’s directory entry into a web session or a Linux login. Then trace the user and group IDs that workloads present to shared storage.

The examples use [[security/access/freeipa/index|FreeIPA]] as the source of identities. The underlying signatures and TLS are covered in [[security/cryptography/index|Cryptography and Certificates]].

Start with [[identity-and-pki-overview_en|Identity and PKI]] ([[identity-and-pki-overview_zh|身份与 PKI：总览与阅读指南]]).

## Topics

1. **[[security/identity/ldap/index|LDAP]]** — Explore a directory and integrate an application using the same sample entries throughout.
2. **[[security/identity/web-sso/index|Web single sign-on]]** — Follow OAuth, OIDC and JWT through a Keycloak login backed by FreeIPA.
3. **[[security/identity/unix-identity/index|Unix identity across systems]]** — Follow SSSD, NSS and PAM into a Linux session, then join the web and Linux paths through UID and GID mapping.
