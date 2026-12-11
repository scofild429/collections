---
title: "Identity and PKI: Overview and Reading Guide"
aliases:
  - Identity and PKI
  - CA notes overview
---

# Identity and PKI: Overview and Reading Guide

中文版：[[Identity_and_PKI_Overview_ZH]]

These notes explain how machines and people prove who they are in our infrastructure: the cryptography underneath, certificates and TLS, SSH keys, FreeIPA on **Rocky Linux 10** as the identity authority and certificate authority, Kubernetes workloads that trust it or get certificates from it, and web login through OIDC and Keycloak. Start here: this note gives the map, the reading order and the few ideas that hold everything together. Every other note covers one topic and links to the others instead of repeating them.

## 1. The mental model

Three operations that are easy to confuse:

```text
ISSUE:   requester key pair -> CSR -> CA checks identity & policy -> CA signs -> leaf certificate
TRUST:   CA certificate obtained over an authenticated channel -> client trust store
CONNECT: server sends leaf + proves key possession -> client verifies chain, name, time -> encrypted session
```

Almost every misconfiguration mixes them up: giving a Pod a server certificate when it only needs trust, copying a CA key to where only a CA certificate belongs, or expecting TLS to log the user in.

And five problems that are solved separately:

| Problem | Question | Solved by, for example |
|---|---|---|
| Confidentiality | Can anyone else read it? | AEAD ciphers inside TLS, SSH, S/MIME |
| Integrity | Was it changed? | MACs, signatures |
| Authentication | Who is on the other end? | Signatures with keys bound to names (certificates, `known_hosts`), Kerberos, OIDC |
| Trust | Why believe that binding? | Trust anchors obtained over an authenticated channel |
| Authorisation | What may they do? | Each resource system's own policy: HBAC, sudo, RBAC, Slurm, POSIX, CephX |

**Identity can be central; authorisation never is.**

## 2. Map of the notes

The notes live in three folders: [[Infra/Cryptography_and_Certificates/index|Cryptography and Certificates]] (the foundations and this overview), [[Infra/SSH_FreeIPA_and_Kubernetes/index|SSH, FreeIPA and Kubernetes]], and [[Infra/Web_and_Cross_System_Identity/index|Web and Cross-System Identity]]. The LDAP protocol itself, independent of FreeIPA and with Active Directory as the main example, is covered in the [[LDAP_Overview_EN|LDAP notes]].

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
| Foundations | [[Cryptography_Fundamentals_EN\|Cryptography Fundamentals]] | Symmetric/AEAD, MAC, public-key, key agreement, hashes, signatures, algorithm choices |
| | [[PKI_and_X509_Certificates_EN\|PKI and X.509 Certificates]] | Certificates, issuance, CSR, chains, trust stores vs CAs, revocation, file formats, OpenSSL |
| | [[TLS_Handshake_and_Verification_EN\|TLS Handshake and Verification]] | TLS 1.3, what a client checks, mTLS, testing endpoints, reading failures by layer |
| | [[SMIME_Email_Encryption_EN\|S/MIME Email Encryption]] | Signed and encrypted mail with CMS |
| SSH | [[SSH_Host_and_User_Keys_EN\|SSH Host and User Keys]] | Host vs user identity, `known_hosts`, `authorized_keys`, SSH certificates, SSH in a FreeIPA domain |
| | [[SSH_Key_Mesh_for_Ansible_and_HPC_EN\|SSH Key Mesh for Ansible and HPC]] | Key architecture for an Ansible controller and a cluster |
| FreeIPA | [[FreeIPA_Overview_and_Planning_EN\|Overview and Planning]] | Components, Rocky 10 versions, irreversible decisions, our deployment, parameter sheet |
| | [[FreeIPA_Server_Installation_EN\|Server Installation]] | VM preparation, firewall, first server, verification, day-1 settings |
| | [[FreeIPA_DNS_Records_EN\|DNS Records]] | A/PTR, SRV/TXT/`ipa-ca` on external DNS (PowerDNS), integrated DNS |
| | [[FreeIPA_Replicas_and_Topology_EN\|Replicas and Topology]] | Replication, adding and removing servers |
| | [[FreeIPA_Client_Enrollment_EN\|Client Enrollment]] | Rocky clients, Kubernetes nodes, Ubuntu workstation, automount |
| | [[FreeIPA_Users_Groups_and_Policy_EN\|Users, Groups and Policy]] | Users, groups, HBAC, sudo, RBAC, OTP/passkeys/external IdP, ID ranges |
| | [[FreeIPA_LDAP_and_Kerberos_EN\|LDAP and Kerberos]] | Directory layout, bind accounts, Kerberos, how both work in each login flow |
| | [[FreeIPA_Certificate_Authority_EN\|Certificate Authority]] | Dogtag CA: bootstrap trust, issuing, profiles, sub-CAs, ACME, renewal, recovery |
| | [[FreeIPA_Operations_EN\|Operations]] | Services, backup/restore, monitoring, updates, Ansible, troubleshooting |
| Kubernetes | [[Kubernetes_Trust_FreeIPA_CA_EN\|Trusting the FreeIPA CA]] | CA ConfigMap, test Pod, application trust settings, network path, rotation |
| | [[Kubernetes_Workload_Certificates_EN\|Workload Certificates]] | IdM certificates for Ingress/Gateway, TLS Secrets, certmonger and ACME automation |
| Web and identity | [[OAuth2_OIDC_and_JWT_EN\|OAuth 2.0, OIDC and JWT]] | The code flow with PKCE, tokens, JWT validation |
| | [[SSO_and_Keycloak_EN\|SSO and Keycloak]] | Single sign-on, lifetimes, Keycloak concepts, LDAP federation to FreeIPA |
| | [[Linux_Identity_SSSD_NSS_PAM_EN\|Linux Identity: SSSD, NSS and PAM]] | The client side of a FreeIPA domain, an SSH login through the local stack, caching |
| | [[Identity_Across_Kubernetes_HPC_CephFS_EN\|Identity Across Kubernetes, HPC and CephFS]] | UID/GID mapping, Pods, Kubernetes API via OIDC, CephFS, authorisation boundaries, deprovisioning |

## 3. Reading paths

| Goal | Read in this order |
|---|---|
| Understand certificates from scratch | Cryptography → PKI and X.509 → TLS |
| Build the FreeIPA domain | FreeIPA Overview → Server Installation → DNS Records → Replicas → Client Enrollment → Users, Groups and Policy → Operations |
| Let Pods talk to FreeIPA over TLS | PKI and X.509 → Certificate Authority §5 (bootstrap trust) → Kubernetes: Trusting the FreeIPA CA |
| Give an internal web app an IdM certificate | Certificate Authority §6 → Kubernetes: Workload Certificates |
| Understand web login | OAuth 2.0, OIDC and JWT → SSO and Keycloak |
| Understand a Linux login | Linux Identity → LDAP and Kerberos §11 → Users, Groups and Policy (HBAC) |
| SSH for a cluster | SSH Host and User Keys → SSH Key Mesh |
| Run JupyterHub, Slurm and CephFS on one identity | SSO and Keycloak → Linux Identity → Identity Across Kubernetes, HPC and CephFS |

## 4. Where each technology fits

| Technology | Type | Responsibility |
|---|---|---|
| X.509 / PKI | Certificate framework | Binds public keys to names; a CA vouches for the binding |
| TLS | Secure channel | Authenticates the server (optionally the client) and encrypts traffic |
| SSH | Secure remote shell | Host keys authenticate servers, user keys or Kerberos authenticate users |
| OAuth 2.0 | Authorisation framework | Limited, scoped access to APIs for a client |
| OpenID Connect | Authentication layer on OAuth | The ID token: a standard, signed login result |
| SAML 2.0 | XML federation protocol | Signed assertions, mostly enterprise and academic browser SSO |
| SSO | Capability | Several applications reuse one authentication |
| JWT | Token format | Signed (or encrypted) claims |
| Keycloak | IAM server | OIDC/SAML endpoints, login flows, tokens, SSO sessions, federation, brokering |
| FreeIPA | Identity management system | Users, groups, hosts, services, UID/GID, Kerberos, HBAC, sudo, SSH keys, integrated CA, optional DNS |
| LDAP | Directory protocol | Look up and manage entries; a bind can check a password |
| Kerberos | Ticket protocol | Mutual authentication with time-limited tickets, no passwords on the wire |
| SSSD | Linux client daemon | Connects Linux to FreeIPA, AD or LDAP, with caching |
| NSS | glibc name service | Users, groups, UID/GID (and hosts, netgroups) from configured sources |
| PAM | Linux authentication framework | Authentication, account checks, password changes, session setup |

These live at different levels and are not interchangeable products: Keycloak *implements* OIDC and SAML; OIDC *builds on* OAuth 2.0; SSO is a *capability* they provide.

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

- **Private keys never travel**: not through Git, e-mail, chat, ConfigMaps or user Pods. A `.p12` with a key is just as secret. A key someone else generated for you was exposed to them. ([[PKI_and_X509_Certificates_EN|PKI]])
- **Authenticate public keys and CA certificates before trusting them.** "Public" does not mean trustworthy; `ssh-keyscan`, "accept new" and an unverified download are discovery, not verification. ([[FreeIPA_Certificate_Authority_EN#5. Bootstrap trust in the IdM CA|bootstrap trust]], [[SSH_Host_and_User_Keys_EN|SSH]])
- **Never switch verification off** to make something work: no `curl -k`, `StrictHostKeyChecking=no`, `ANSIBLE_HOST_KEY_CHECKING=False` or `tls_strategy = "insecure"`. Fix the trust instead.
- **One key per identity and role**; rotate on schedule; revoke at once on compromise.
- **Signatures authenticate keys, not people.** Certificates, policies and key custody connect the two.
- **Forward secrecy** comes from ephemeral key exchange (TLS 1.3, SSH); stored-message encryption such as S/MIME has none. ([[SMIME_Email_Encryption_EN|S/MIME]])
- **Keep trust domains apart**: the IdM CA, the Kubernetes cluster CA, OIDC signing keys, Kerberos keys and CephX keys each answer a different question. ([[Kubernetes_Trust_FreeIPA_CA_EN#7. Keep the trust domains separate|trust domains]])
- **Everything expires, nothing is revoked instantly**: plan renewals with alarms, and design deprovisioning explicitly. ([[FreeIPA_Certificate_Authority_EN#14. Monitoring expiry|expiry monitoring]], [[Identity_Across_Kubernetes_HPC_CephFS_EN#9. Deprovisioning and revocation latency|revocation latency]])
- **Bearer artifacts** (tokens, Kerberos caches, CephX keys) grant access to whoever holds them; keep them out of URLs, logs and user-controlled containers.
- **Endpoints are the limit**: a compromised client or server sees plaintext and can use loaded keys. Algorithm choices and the post-quantum transition: [[Cryptography_Fundamentals_EN#11. Algorithm choices and the post-quantum transition|algorithms]].

## 7. The posters

The folders hold four drawings; the notes embed them and refer to their panel and step numbers.

| Poster | Explained in |
|---|---|
| [PKI in one picture](pki_keys_signatures_certificates.svg): keys → signatures → CSR → certificates → TLS | [[PKI_and_X509_Certificates_EN\|PKI and X.509]] |
| [Cryptography, certificates, S/MIME and SSH](cryptography_ssh_workflow_A3.svg), panels ①–⑨ | Cryptography (①②), PKI (③), TLS (④), S/MIME (⑤), SSH keys (⑥⑨), SSH key mesh (⑦⑧) |
| [FreeIPA CA → Kubernetes workflow](FreeIPA_CA_Kubernetes_Workflow_A3.svg) | FreeIPA Server Installation and Certificate Authority (phases 0–4), Kubernetes trust (5–7, C1–C4), workload certificates (8–9) |
| [Unified identity workflow](Identity_Workflow_A3.svg), bands A, B, F, P | OAuth/OIDC (A), SSO and Keycloak (A19–A24, P4–P5), Linux identity (B), identity across systems (F, P) |

## 8. Conventions

- **Rocky Linux 10 only.** Versions as shipped by Rocky 10.3: FreeIPA 4.13, 389 Directory Server 3.x (LMDB), SSSD 2.13 ([[FreeIPA_Overview_and_Planning_EN#2. What Rocky Linux 10 ships|full list]]). The cryptography, TLS and SSH notes describe OpenSSL 3.5 and OpenSSH 10 behaviour; check `openssl version` and `ssh -V` on your hosts. Keycloak examples assume Keycloak 26.
- **Two example worlds.** The FreeIPA and Kubernetes notes use our deployment: domain `idm.example.com`, realm `IDM.EXAMPLE.COM`, servers `ipa01/02/03` at `192.168.1.50–52` ([[FreeIPA_Overview_and_Planning_EN#4. Our deployment at a glance|deployment]]). The web-identity notes keep the names drawn in the identity poster: Keycloak `auth.example.org`, realm `hpc`, IdM `ipa.example.org`, Kerberos realm `EXAMPLE.ORG`, user alice with UID 10001.
- **Placeholders only.** No real names, addresses or secrets; record where a secret is stored, never the secret.
- **Every note has an English and a Chinese version**, linked at the top. Links between notes point at the section that holds the detail; a topic lives in exactly one note.
