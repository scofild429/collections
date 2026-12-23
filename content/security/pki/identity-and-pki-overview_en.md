---
title: "VI-A-01 Identity and PKI"
aliases:
  - Identity and PKI
  - CA notes overview
permalink: infra/cryptography_and_certificates/identity_and_pki_overview_en
---

[[identity-and-pki-overview_zh|VI-A-01 中文版]] · [[security/pki/index|VI-A Cryptography and PKI]]

These notes explain how computers and people prove who they are in our systems. They start with the cryptography underneath, certificates and TLS (the padlock in the browser), and SSH keys. FreeIPA on **Rocky Linux 10** is the central account system and the issuer of certificates. Kubernetes apps trust it or get certificates from it, and web login goes through OIDC and Keycloak.

Start here: this page gives the map, the order to read things in, and the few ideas that hold everything together. Every other note covers one topic and links to the others instead of repeating them.

## 1. The mental model

Three jobs that are easy to mix up:

```text
ISSUE:   requester key pair -> CSR -> CA checks identity & policy -> CA signs -> leaf certificate
TRUST:   CA certificate obtained over an authenticated channel -> client trust store
CONNECT: server sends leaf + proves key possession -> client verifies chain, name, time -> encrypted session
```

Almost every setup mistake mixes them up: giving a Pod a server certificate when it only needs to trust the CA, copying a CA key to where only a CA certificate belongs, or expecting TLS to log the user in.

And five problems that are solved separately:

| Problem | Question | Solved by, for example |
|---|---|---|
| Secrecy (confidentiality) | Can anyone else read it? | AEAD ciphers inside TLS, SSH, S/MIME |
| No tampering (integrity) | Was it changed? | MACs, signatures |
| Who (authentication) | Who's on the other end? | Signatures with keys tied to names (certificates, `known_hosts`), Kerberos, OIDC |
| Trust | Why believe that tie between key and name? | Trusted roots that you got through a channel you could check |
| Permission (authorisation) | What may they do? | Each system's own rules: HBAC, sudo, RBAC, Slurm, POSIX, CephX |

**Who you are can be stored in one place; what you may do never is.** One passport works everywhere, but each building still decides who gets in.

## 2. Map of the notes

The reading guide covers the topics in [[security/index|VI Security]]:

- **Basics first:** [[security/pki/index|VI-A Cryptography and PKI]], [[security/tls/index|VI-B TLS]] and [[security/file-encryption/index|VI-C file encryption]].
- **Then see them used** in [[security/ssh/index|VI-D SSH]], [[security/freeipa/index|VI-E FreeIPA]] and [[security/kubernetes-certificates/index|VI-F Kubernetes certificates]].
- **Then follow a user** through [[security/web-sso/index|VI-H web single sign-on]] and [[security/unix-identity/index|VI-I Unix identity]].

The LDAP protocol itself, apart from FreeIPA and with Active Directory as the main example, is covered in the [[ldap-overview_en|VI-G-01 LDAP notes]].

```mermaid
flowchart LR
    subgraph F[Foundations]
        C[Cryptography] --> P[PKI and X.509] --> T[TLS]
        P --> S[S/MIME]
        C --> H[SSH keys] --> M[SSH key mesh]
    end
    subgraph I[FreeIPA on Rocky 10]
        O[Overview and Planning] --> SI[Server Installation] --> D[DNS Records]
        SI --> R[Replicas]
        SI --> CE[Client Enrollment]
        SI --> U[Users, Groups, Policy]
        SI --> L[LDAP and Kerberos]
        SI --> CA[Certificate Authority]
        SI --> OP[Operations]
    end
    subgraph K[Kubernetes]
        KT[Trusting the FreeIPA CA]
        KW[Workload certificates]
    end
    subgraph W[Web and cross-system identity]
        OI[OAuth 2.0, OIDC, JWT] --> SK[SSO and Keycloak]
        LX[Linux identity: SSSD, NSS, PAM]
        X[Identity across Kubernetes, HPC, CephFS]
    end
    T --> CA
    CA --> KT
    CA --> KW
    L --> LX
    SK --> X
    LX --> X
```

| Group | Note | What it covers |
|---|---|---|
| Foundations | [[cryptography-fundamentals_en\|VI-A-02 Cryptography Fundamentals]] | Shared-key encryption (AEAD), MAC, public keys, key agreement, hashes, signatures, choosing algorithms |
| | [[pki-and-x509-certificates_en\|VI-A-04 PKI and X.509 Certificates]] | Certificates, how they're issued, CSR, chains, trusted lists vs CAs, cancelling, file formats, OpenSSL |
| | [[tls-handshake-and-verification_en\|VI-B-01 TLS Handshake and Verification]] | TLS 1.3, what a client checks, mTLS, testing servers, reading failures layer by layer |
| | [[smime-email-encryption_en\|VI-A-06 S/MIME Email Encryption]] | Signed and encrypted mail with CMS |
| SSH | [[ssh-host-and-user-keys_en\|VI-D-01 SSH Host and User Keys]] | Server vs user identity, `known_hosts`, `authorized_keys`, SSH certificates, SSH in a FreeIPA domain, SSH compared with TLS |
| | [[ssh-key-mesh-for-ansible-and-hpc_en\|VI-D-03 SSH Key Mesh for Ansible and HPC]] | Planning keys for an Ansible controller and a cluster |
| FreeIPA | [[freeipa-overview-and-planning_en\|VI-E-01 Overview and Planning]] | Parts, Rocky 10 versions, decisions you can't undo, our setup, settings sheet |
| | [[freeipa-dns-records_en\|VI-E-02 DNS Records]] | A/PTR, SRV/TXT/`ipa-ca` on external DNS (PowerDNS), integrated DNS |
| | [[freeipa-server-installation_en\|VI-E-03 Server Installation]] | Preparing the VM, firewall, first server, checks, first-day settings |
| | [[freeipa-replicas-and-topology_en\|VI-E-04 Replicas and Topology]] | Copying data between servers, adding and removing servers |
| | [[freeipa-client-enrollment_en\|VI-E-05 Client Enrollment]] | Rocky clients, Kubernetes nodes, Ubuntu workstation, automatic mounts |
| | [[freeipa-users-groups-and-policy_en\|VI-E-06 Users, Groups and Policy]] | Users, groups, HBAC, sudo, RBAC, OTP/passkeys/external IdP, ID ranges |
| | [[freeipa-ldap-and-kerberos_en\|VI-E-07 LDAP and Kerberos]] | How the directory is laid out, login accounts for apps, Kerberos, how both work in each kind of login |
| | [[freeipa-certificate-authority_en\|VI-E-08 Certificate Authority]] | Dogtag CA: setting up first trust, issuing, profiles, sub-CAs, ACME, renewal, recovery |
| | [[freeipa-operations_en\|VI-E-10 Operations]] | Services, backup/restore, monitoring, updates, Ansible, troubleshooting |
| Kubernetes | [[kubernetes-trust-freeipa-ca_en\|VI-F-01 Trusting the FreeIPA CA]] | CA ConfigMap, test Pod, app trust settings, network path, replacing the CA |
| | [[kubernetes-workload-certificates_en\|VI-F-02 Workload Certificates]] | IdM certificates for Ingress/Gateway, TLS Secrets, automating with certmonger and ACME |
| Web and identity | [[oauth2-oidc-and-jwt_en\|VI-H-01 OAuth 2.0, OIDC and JWT]] | The code flow with PKCE, tokens, checking a JWT |
| | [[sso-and-keycloak_en\|VI-H-02 SSO and Keycloak]] | Single sign-on, how long logins last, Keycloak basics, connecting Keycloak to FreeIPA's LDAP |
| | [[linux-identity-sssd-nss-pam_en\|VI-I-01 Linux Identity: SSSD, NSS and PAM]] | The client side of a FreeIPA domain, an SSH login through the local pieces, caching |
| | [[identity-across-kubernetes-hpc-cephfs_en\|VI-I-03 Identity Across Kubernetes, HPC and CephFS]] | Matching user and group numbers (UID/GID), Pods, the Kubernetes API through OIDC, CephFS, where permissions stop, removing people |

## 3. Reading paths

| Goal | Read in this order |
|---|---|
| Understand certificates from scratch | Cryptography → PKI and X.509 → TLS |
| Build the FreeIPA domain | FreeIPA Overview → Server Installation → DNS Records → Replicas → Client Enrollment → Users, Groups and Policy → Operations |
| Let Pods talk to FreeIPA over TLS | PKI and X.509 → Certificate Authority §5 (first trust) → Kubernetes: Trusting the FreeIPA CA |
| Give an internal web app an IdM certificate | Certificate Authority §6 → Kubernetes: Workload Certificates |
| Understand web login | OAuth 2.0, OIDC and JWT → SSO and Keycloak |
| Understand a Linux login | Linux Identity → LDAP and Kerberos §11 → Users, Groups and Policy (HBAC) |
| SSH for a cluster | SSH Host and User Keys → SSH Key Mesh |
| Run JupyterHub, Slurm and CephFS on one identity | SSO and Keycloak → Linux Identity → Identity Across Kubernetes, HPC and CephFS |

## 4. Where each technology fits

| Technology | Type | Responsibility |
|---|---|---|
| X.509 / PKI | Certificate system | Ties public keys to names; a CA vouches for the tie, like a passport office |
| TLS | Secure connection | Proves the server (and optionally the client) is genuine and encrypts the traffic |
| SSH | Secure remote login | Host keys prove servers are genuine; user keys or Kerberos prove who users are |
| OAuth 2.0 | Permission framework | Lets a program use an API with limited, specific rights |
| OpenID Connect | Login layer on top of OAuth | The ID token: a standard, signed "this person logged in" note |
| SAML 2.0 | XML protocol for shared logins | Signed statements, mostly for company and university browser single sign-on |
| SSO | Something a system can do | Several applications reuse one login |
| JWT | Token format | Signed (or encrypted) statements (claims) |
| Keycloak | Login and access server (IAM) | OIDC/SAML endpoints, login steps, tokens, SSO sessions, connecting to other directories and login providers |
| FreeIPA | Central account system | Users, groups, machines, services, UID/GID, Kerberos, HBAC, sudo, SSH keys, built-in CA, optional DNS |
| LDAP | Directory protocol | Look up and manage entries; a bind can check a password |
| Kerberos | Ticket protocol | Both sides prove who they are with tickets that run out, and no passwords cross the network |
| SSSD | Linux background service | Connects Linux to FreeIPA, AD or LDAP, and keeps a local copy |
| NSS | glibc name lookup | Users, groups, UID/GID (and hosts, netgroups) from the configured sources |
| PAM | Linux login framework | Checking passwords, account checks, password changes, setting up the session |

These work at different levels and can't replace each other: Keycloak *implements* OIDC and SAML; OIDC *builds on* OAuth 2.0; SSO is *something they make possible*.

## 5. Which path each access takes

```text
Web login:            Browser → application → OIDC code flow + PKCE → Keycloak → FreeIPA (LDAP federation)
Web API access:       Client → access token → API (checks signature, iss, aud, exp, then authorises)
Service to service:   Service → client credentials grant → access token → API
CLI on a login node:  CLI → device authorisation grant → Keycloak → tokens
Web SSO:              Browser → Keycloak SSO session → each application's own tokens and session
TLS to FreeIPA:       Client with the IdM CA in its trust store → HTTPS / LDAPS → verified server
Linux identity:       Linux → NSS → SSSD → FreeIPA (LDAP)
Linux password login: SSH → PAM → SSSD → FreeIPA (Kerberos) → TGT in KCM → HBAC check
Kerberos SSO:         TGT → service ticket → GSSAPI SSH / Kerberised services
Kubernetes API:       kubectl + OIDC plugin → kube-apiserver (JWT validation) → RBAC
Workload identity:    (iss, sub) → trusted mapping → UID/GID → Pod securityContext / Slurm job
Shared file system:   UID/GID → POSIX permissions / ACL → CephFS;  Ceph client → CephX caps → access scope
```

## 6. Principles that apply everywhere

- **Private keys never travel**: not through Git, email, chat, ConfigMaps or user Pods. A `.p12` with a key inside is just as secret. A key someone else made for you has been seen by them. ([[pki-and-x509-certificates_en|VI-A-04 PKI]])
- **Check public keys and CA certificates before trusting them.** "Public" doesn't mean trustworthy; `ssh-keyscan`, "accept new" and an unchecked download only find a key, they don't prove it's the right one. ([[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI-E-08 bootstrap trust]], [[ssh-host-and-user-keys_en|VI-D-01 SSH]])
- **Never switch checking off** to make something work: no `curl -k`, `StrictHostKeyChecking=no`, `ANSIBLE_HOST_KEY_CHECKING=False` or `tls_strategy = "insecure"`. Fix the trust instead.
- **One key per person or job**; replace keys on a schedule; cancel one straight away if it leaks.
- **Signatures prove which key signed, not which person.** Certificates, rules and how the key is kept are what link the two.
- **Forward secrecy** comes from one-time key exchange (TLS 1.3, SSH); encryption of stored messages, such as S/MIME, has none. ([[smime-email-encryption_en|VI-A-06 S/MIME]])
- **Keep separate trust worlds apart**: the IdM CA, the Kubernetes cluster CA, OIDC signing keys, Kerberos keys and CephX keys each answer a different question. ([[kubernetes-trust-freeipa-ca_en#7. Keep the trust domains separate|VI-F-01 trust domains]])
- **Everything expires, and nothing is cancelled instantly**: plan renewals with alarms, and plan on purpose how people get removed. ([[freeipa-certificate-authority_en#14. Monitoring expiry|VI-E-08 expiry monitoring]], [[identity-across-kubernetes-hpc-cephfs_en#9. Deprovisioning and revocation latency|VI-I-03 revocation latency]])
- **Bearer items** (tokens, Kerberos caches, CephX keys) work for whoever holds them, like cash or a concert ticket; keep them out of web addresses, logs and containers that users control.
- **The computers at each end are the limit**: a hacked client or server sees the readable data and can use any keys it has loaded. Choosing algorithms and the move to quantum-resistant ones: [[cryptography-fundamentals_en#11. Algorithm choices and the post-quantum transition|VI-A-02 algorithms]].

## 7. The posters

The folders hold four drawings; the notes show them and point to their panel and step numbers.

| Poster | Explained in |
|---|---|
| [VI-A-05 PKI, TLS and SSH in one picture](pki_keys_signatures_certificates.svg), parts A–C | [[pki-and-x509-certificates_en\|VI-A-04 PKI and X.509]] (A), [[tls-handshake-and-verification_en\|VI-B-01 TLS Handshake]] (B), [[ssh-host-and-user-keys_en\|VI-D-01 Host and User Keys]] (C) |
| [VI-A-03 Cryptography, S/MIME and SSH keys](cryptography_ssh_workflow_a3.svg), panels ①–⑥ | [[cryptography-fundamentals_en\|VI-A-02 Cryptography Basics]] (①②), [[smime-email-encryption_en\|VI-A-06 S/MIME for E-mail]] (③), [[ssh-key-mesh-for-ansible-and-hpc_en\|VI-D-03 SSH Key Mesh]] (④⑤), [[ssh-host-and-user-keys_en\|VI-D-01 Host and User Keys]] (⑥) |
| [VI-E-09 FreeIPA CA → Kubernetes workflow](freeipa_ca_kubernetes_workflow_a3.svg) | FreeIPA Server Installation and Certificate Authority (phases 0–4), Kubernetes trust (5–7, C1–C4), app certificates (8–9) |
| [VI-I-02 Unified identity workflow](identity_workflow_a3.svg), bands A, B, F, P | OAuth/OIDC (A), SSO and Keycloak (A19–A24, P4–P5), Linux identity (B), identity across systems (F, P) |

## 8. Conventions

- **Rocky Linux 10 only.** Versions that come with Rocky 10.3: FreeIPA 4.13, 389 Directory Server 3.x (LMDB), SSSD 2.13 ([[freeipa-overview-and-planning_en#2. What Rocky Linux 10 ships|VI-E-01 full list]]). The cryptography, TLS and SSH notes describe how OpenSSL 3.5 and OpenSSH 10 behave; check `openssl version` and `ssh -V` on your machines. Keycloak examples assume Keycloak 26.
- **Two sets of example names.** The FreeIPA and Kubernetes notes use our setup: domain `idm.example.com`, realm `IDM.EXAMPLE.COM`, servers `ipa01/02/03` at `192.168.1.50–52` ([[freeipa-overview-and-planning_en#4. Our deployment at a glance|VI-E-01 deployment]]). The web-identity notes keep the names drawn in the identity poster: Keycloak `auth.example.org`, realm `hpc`, IdM `ipa.example.org`, Kerberos realm `EXAMPLE.ORG`, user alice with UID 10001.
- **Stand-in values only.** No real names, addresses or secrets; write down where a secret is kept, never the secret itself.
- **Every note has an English and a Chinese version**, linked at the top. Links between notes point to the section with the detail; each topic lives in exactly one note.
