---
title: "VI-A-01 Identity and PKI"
aliases:
  - Identity and PKI
  - CA notes overview
permalink: infra/cryptography_and_certificates/identity_and_pki_overview_en
---

[[identity-and-pki-overview_zh|VI-A-01 中文版]] · [[security/pki/index|VI-A Cryptography and PKI]]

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

The reading guide spans the topics in [[security/index|VI Security]]. Start with [[security/pki/index|VI-A Cryptography and PKI]], [[security/tls/index|VI-B TLS]] and [[security/file-encryption/index|VI-C file encryption]] for the foundations. Apply them to [[security/ssh/index|VI-D SSH]], [[security/freeipa/index|VI-E FreeIPA]] and [[security/kubernetes-certificates/index|VI-F Kubernetes certificates]], then follow a user through [[security/web-sso/index|VI-H web single sign-on]] and [[security/unix-identity/index|VI-I Unix identity]]. The LDAP protocol itself, independent of FreeIPA and with Active Directory as the main example, is covered in the [[ldap-overview_en|VI-G-01 LDAP notes]].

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
| Foundations | [[cryptography-fundamentals_en\|VI-A-02 Cryptography Fundamentals]] | Symmetric/AEAD, MAC, public-key, key agreement, hashes, signatures, algorithm choices |
| | [[pki-and-x509-certificates_en\|VI-A-04 PKI and X.509 Certificates]] | Certificates, issuance, CSR, chains, trust stores vs CAs, revocation, file formats, OpenSSL |
| | [[tls-handshake-and-verification_en\|VI-B-01 TLS Handshake and Verification]] | TLS 1.3, what a client checks, mTLS, testing endpoints, reading failures by layer |
| | [[smime-email-encryption_en\|VI-A-06 S/MIME Email Encryption]] | Signed and encrypted mail with CMS |
| SSH | [[ssh-host-and-user-keys_en\|VI-D-01 SSH Host and User Keys]] | Host vs user identity, `known_hosts`, `authorized_keys`, SSH certificates, SSH in a FreeIPA domain |
| | [[ssh-key-mesh-for-ansible-and-hpc_en\|VI-D-03 SSH Key Mesh for Ansible and HPC]] | Key architecture for an Ansible controller and a cluster |
| FreeIPA | [[freeipa-overview-and-planning_en\|VI-E-01 Overview and Planning]] | Components, Rocky 10 versions, irreversible decisions, our deployment, parameter sheet |
| | [[freeipa-server-installation_en\|VI-E-03 Server Installation]] | VM preparation, firewall, first server, verification, day-1 settings |
| | [[freeipa-dns-records_en\|VI-E-02 DNS Records]] | A/PTR, SRV/TXT/`ipa-ca` on external DNS (PowerDNS), integrated DNS |
| | [[freeipa-replicas-and-topology_en\|VI-E-04 Replicas and Topology]] | Replication, adding and removing servers |
| | [[freeipa-client-enrollment_en\|VI-E-05 Client Enrollment]] | Rocky clients, Kubernetes nodes, Ubuntu workstation, automount |
| | [[freeipa-users-groups-and-policy_en\|VI-E-06 Users, Groups and Policy]] | Users, groups, HBAC, sudo, RBAC, OTP/passkeys/external IdP, ID ranges |
| | [[freeipa-ldap-and-kerberos_en\|VI-E-07 LDAP and Kerberos]] | Directory layout, bind accounts, Kerberos, how both work in each login flow |
| | [[freeipa-certificate-authority_en\|VI-E-08 Certificate Authority]] | Dogtag CA: bootstrap trust, issuing, profiles, sub-CAs, ACME, renewal, recovery |
| | [[freeipa-operations_en\|VI-E-10 Operations]] | Services, backup/restore, monitoring, updates, Ansible, troubleshooting |
| Kubernetes | [[kubernetes-trust-freeipa-ca_en\|VI-F-01 Trusting the FreeIPA CA]] | CA ConfigMap, test Pod, application trust settings, network path, rotation |
| | [[kubernetes-workload-certificates_en\|VI-F-02 Workload Certificates]] | IdM certificates for Ingress/Gateway, TLS Secrets, certmonger and ACME automation |
| Web and identity | [[oauth2-oidc-and-jwt_en\|VI-H-01 OAuth 2.0, OIDC and JWT]] | The code flow with PKCE, tokens, JWT validation |
| | [[sso-and-keycloak_en\|VI-H-02 SSO and Keycloak]] | Single sign-on, lifetimes, Keycloak concepts, LDAP federation to FreeIPA |
| | [[linux-identity-sssd-nss-pam_en\|VI-I-01 Linux Identity: SSSD, NSS and PAM]] | The client side of a FreeIPA domain, an SSH login through the local stack, caching |
| | [[identity-across-kubernetes-hpc-cephfs_en\|VI-I-03 Identity Across Kubernetes, HPC and CephFS]] | UID/GID mapping, Pods, Kubernetes API via OIDC, CephFS, authorisation boundaries, deprovisioning |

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

- **Private keys never travel**: not through Git, e-mail, chat, ConfigMaps or user Pods. A `.p12` with a key is just as secret. A key someone else generated for you was exposed to them. ([[pki-and-x509-certificates_en|VI-A-04 PKI]])
- **Authenticate public keys and CA certificates before trusting them.** "Public" does not mean trustworthy; `ssh-keyscan`, "accept new" and an unverified download are discovery, not verification. ([[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI-E-08 bootstrap trust]], [[ssh-host-and-user-keys_en|VI-D-01 SSH]])
- **Never switch verification off** to make something work: no `curl -k`, `StrictHostKeyChecking=no`, `ANSIBLE_HOST_KEY_CHECKING=False` or `tls_strategy = "insecure"`. Fix the trust instead.
- **One key per identity and role**; rotate on schedule; revoke at once on compromise.
- **Signatures authenticate keys, not people.** Certificates, policies and key custody connect the two.
- **Forward secrecy** comes from ephemeral key exchange (TLS 1.3, SSH); stored-message encryption such as S/MIME has none. ([[smime-email-encryption_en|VI-A-06 S/MIME]])
- **Keep trust domains apart**: the IdM CA, the Kubernetes cluster CA, OIDC signing keys, Kerberos keys and CephX keys each answer a different question. ([[kubernetes-trust-freeipa-ca_en#7. Keep the trust domains separate|VI-F-01 trust domains]])
- **Everything expires, nothing is revoked instantly**: plan renewals with alarms, and design deprovisioning explicitly. ([[freeipa-certificate-authority_en#14. Monitoring expiry|VI-E-08 expiry monitoring]], [[identity-across-kubernetes-hpc-cephfs_en#9. Deprovisioning and revocation latency|VI-I-03 revocation latency]])
- **Bearer artifacts** (tokens, Kerberos caches, CephX keys) grant access to whoever holds them; keep them out of URLs, logs and user-controlled containers.
- **Endpoints are the limit**: a compromised client or server sees plaintext and can use loaded keys. Algorithm choices and the post-quantum transition: [[cryptography-fundamentals_en#11. Algorithm choices and the post-quantum transition|VI-A-02 algorithms]].

## 7. The posters

The folders hold four drawings; the notes embed them and refer to their panel and step numbers.

| Poster | Explained in |
|---|---|
| [VI-A-05 PKI in one picture](pki_keys_signatures_certificates.svg): keys → signatures → CSR → certificates → TLS | [[pki-and-x509-certificates_en\|VI-A-04 PKI and X.509]] |
| [VI-A-03 Cryptography, certificates, S/MIME and SSH](cryptography_ssh_workflow_a3.svg), panels ①–⑨ | Cryptography (①②), PKI (③), TLS (④), S/MIME (⑤), SSH keys (⑥⑨), SSH key mesh (⑦⑧) |
| [VI-E-09 FreeIPA CA → Kubernetes workflow](freeipa_ca_kubernetes_workflow_a3.svg) | FreeIPA Server Installation and Certificate Authority (phases 0–4), Kubernetes trust (5–7, C1–C4), workload certificates (8–9) |
| [VI-I-02 Unified identity workflow](identity_workflow_a3.svg), bands A, B, F, P | OAuth/OIDC (A), SSO and Keycloak (A19–A24, P4–P5), Linux identity (B), identity across systems (F, P) |

## 8. Conventions

- **Rocky Linux 10 only.** Versions as shipped by Rocky 10.3: FreeIPA 4.13, 389 Directory Server 3.x (LMDB), SSSD 2.13 ([[freeipa-overview-and-planning_en#2. What Rocky Linux 10 ships|VI-E-01 full list]]). The cryptography, TLS and SSH notes describe OpenSSL 3.5 and OpenSSH 10 behaviour; check `openssl version` and `ssh -V` on your hosts. Keycloak examples assume Keycloak 26.
- **Two example worlds.** The FreeIPA and Kubernetes notes use our deployment: domain `idm.example.com`, realm `IDM.EXAMPLE.COM`, servers `ipa01/02/03` at `192.168.1.50–52` ([[freeipa-overview-and-planning_en#4. Our deployment at a glance|VI-E-01 deployment]]). The web-identity notes keep the names drawn in the identity poster: Keycloak `auth.example.org`, realm `hpc`, IdM `ipa.example.org`, Kerberos realm `EXAMPLE.ORG`, user alice with UID 10001.
- **Placeholders only.** No real names, addresses or secrets; record where a secret is stored, never the secret.
- **Every note has an English and a Chinese version**, linked at the top. Links between notes point at the section that holds the detail; a topic lives in exactly one note.
