---
title: "VI.I.03 Identity Across Kubernetes, HPC and CephFS"
aliases:
  - Identity across systems
  - UID/GID mapping
permalink: infra/web_and_cross_system_identity/identity_across_kubernetes_hpc_cephfs_en
---

[[identity-across-kubernetes-hpc-cephfs_zh|VI.I.03 中文版]] · [[security/identity/unix-identity/index|VI.I.00 Unix identity across systems]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

One person, alice, appears as an OIDC subject in the web, a Kerberos principal and UID on Linux, a Kubernetes username, a Slurm job owner and a file owner on CephFS. This note shows how those identities line up, who is allowed to translate one into another, and where each system's authority ends. It builds on [[oauth2-oidc-and-jwt_en|VI.H.01 OAuth 2.0 and OIDC]], [[sso-and-keycloak_en|VI.H.02 SSO and Keycloak]] and [[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity]].

![VI.I.02 Unified identity workflow (A3). Band F, workloads and shared storage (F1–F7), and band P, provisioning (P1–P7), are the subject of this note; the "Tokens, tickets and caches" table is the basis of section 9](identity_workflow_a3.svg)

Example: alice, `alice@EXAMPLE.ORG`, UID/GID 10001 (user private group), member of `researchers` (GID 10020); Keycloak realm `hpc` at `auth.example.org`.

## 1. Two paths, one identity source

```mermaid
flowchart TD
    subgraph F[FreeIPA: the identity authority]
        D[LDAP: users and groups]
        T[Kerberos KDC: authentication]
        P[UID/GID, HBAC, sudo, SSH keys]
    end
    U[User]
    U --> W[Web: Portal / JupyterHub / Grafana]
    U --> L[Linux: SSH / login node / login Pod]
    W -->|OIDC| K[Keycloak]
    L -->|NSS / PAM| S[SSSD]
    K -->|LDAP federation: search and bind| D
    S -->|LDAP: identities and policies| D
    S -->|Kerberos: authentication| T
    S --> P
```

| Aspect | Keycloak | SSSD |
|---|---|---|
| For | Web applications and APIs | Linux hosts and login services |
| Deployment | One central service | A daemon on every Linux client that needs it |
| Interfaces offered | OIDC, OAuth 2.0, SAML | NSS, PAM, SSH key lookup, sudo, autofs, D-Bus InfoPipe |
| Connection to FreeIPA | LDAP federation (search and bind), optionally Kerberos/SPNEGO | IPA provider: LDAP for identities and policies, Kerberos for authentication, host keytab |
| Credentials accepted | Password (+OTP or passkey), Kerberos via SPNEGO, external IdP | Password (+OTP), SSH key (with sshd), Kerberos ticket (with sshd GSSAPI), smart card |
| Result | Signed tokens and web sessions | Name resolution, authentication, access check and a Kerberos TGT |
| Caching | Infinispan; sessions persisted in the database (Keycloak 26+) | Attributes, groups, policies, optional credential cache |

Both paths share one source but **nothing else**: a Keycloak login does not give a Kerberos ticket, an SSH credential or a Linux session, and a Linux login does not create a Keycloak session.

## 2. Bridging the web and Linux paths

Passwordless access from the web to Linux needs an explicit, trusted mechanism:

| Mechanism | How it works | Note |
|---|---|---|
| FreeIPA external IdP | The KDC delegates the login to Keycloak through the device grant and issues a TGT ([[sso-and-keycloak_en#8.5 The reverse: FreeIPA delegating to Keycloak\|VI.H.02 reverse delegation]]) | Real Kerberos credentials; supported by FreeIPA 4.13 on Rocky 10 |
| SSSD `idp` provider (SSSD 2.11+) | Linux reads users and groups from Keycloak's REST API and authenticates with the device grant | No FreeIPA needed; new, check its maturity on your release |
| OIDC-backed SSH CA | After an OIDC login, a CA service issues a short-lived SSH user certificate; sshd trusts the CA through `TrustedUserCAKeys` ([[ssh-host-and-user-keys_en#9. SSH certificates\|VI.D.01 SSH certificates]]) | Certificate principals must map to Linux user names by a protected rule |
| Trusted launcher (Open OnDemand, JupyterHub spawners, web terminals) | The web app authenticates via OIDC, maps `(iss, sub)` to a Linux account and starts processes or Pods as that UID | The launcher is highly privileged; protect it accordingly |
| Kerberos SPNEGO (other direction) | A user with a TGT signs in to Keycloak without a password | Linux → web |

## 3. Where SSSD belongs

Deploy SSSD where Linux really needs central identity resolution or authentication, not everywhere by reflex.

| Component | SSSD needed? |
|---|---|
| FreeIPA server | Already configured by the server installation |
| Keycloak server | Not for LDAP federation; only for Keycloak's SSSD federation provider |
| Kubernetes control plane | Not for API authentication (the API server validates OIDC tokens itself); only for central SSH logins to the hosts ([[freeipa-client-enrollment_en#3. Kubernetes nodes\|VI.E.05 enrolling nodes]]) |
| Kubernetes worker | Depends on host logins and on whether workloads rely on the host's name resolution |
| Slurm login node | Yes, if FreeIPA manages Linux logins |
| Slurm compute node | Consistent UID/GID and group resolution is required on every node because `slurmd` starts job steps as the user. SSSD is the usual answer; alternatives are Slurm's `nss_slurm` module or synchronised files. At scale avoid per-job lookup storms (Slurm can send the user's group list with the job) |
| Individual login Pod | Depends on SSH, PAM and dynamic lookups (section 4) |
| JupyterHub | Not for OIDC login itself; yes (or another NSS source) if it spawns local processes as Linux users (LocalProcessSpawner, SystemdSpawner, batchspawner). KubeSpawner sets UID/GID in the Pod spec instead |
| Ceph servers | No: CephX authenticates clients, and the MDS works with numeric UID/GID only |

## 4. Identity inside a Pod

**SSSD on the host does not give Pods the host's identity resolution.** NSS, PAM, user files and SSSD sockets inside the container are separate. The options:

1. **Static injection:** a trusted controller writes the user's `passwd`/`group` entries into the container (init container or generated files). Enough for most tools that only need `whoami`, `$HOME` and `ls -l`.
2. **Shared host SSSD:** mount the host's `/var/lib/sss/pipes` and install `libnss_sss` in the image. Couples the Pod to the host's configuration and SSSD version.
3. **SSSD inside the Pod:** only for SSH password logins, PAM access checks or dynamic group resolution inside the Pod; needs its own configuration, and Kerberos needs a keytab (never the host's).

For a single-user Pod without SSH password logins, a trusted Pod manager looks up alice's UID/GID in FreeIPA and sets them:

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

- `runAsUser` is a security boundary **only if users cannot choose it**. Enforce the mapping with admission control: Pod Security Admission `restricted` plus a policy engine (ValidatingAdmissionPolicy, Kyverno or Gatekeeper) that ties each namespace or user to its UID/GID. Forbid privileged containers, `hostPath` volumes and host namespaces.
- Avoid `fsGroup` on shared home volumes: for volume types that support it, the kubelet may recursively change group ownership and permissions.
- `supplementalGroupsPolicy: Strict` (newer Kubernetes) stops groups from the image's `/etc/group` being added silently.
- User namespaces (`hostUsers: false`) change the UID the host and shared file systems see; evaluate them carefully with CephFS.

## 5. From (iss, sub) to UID and GID

The web identifies alice by `(iss, sub)`; Linux identifies processes and file owners by numbers. They are not the same thing, and something must translate:

| Attribute | alice | bob |
|---|---|---|
| OIDC user | `(https://auth.example.org/realms/hpc, 8f92d317-…-3c5e7d2b1f04)` | bob's `(iss, sub)` |
| FreeIPA user name | alice | bob |
| Kerberos principal | `alice@EXAMPLE.ORG` | `bob@EXAMPLE.ORG` |
| UID | 10001 | 10002 |
| Primary GID (user private group) | 10001 | 10002 |
| Supplementary groups | 10020 (researchers) | 10020 (researchers) |
| Home | `/home/alice` | `/home/bob` |

- The web application or resource manager must keep an **explicit, protected mapping**. Never trust a UID/GID the user submits, or an arbitrary token claim.
- Preferred: look the UID/GID up in FreeIPA, keyed on a stable identifier ([[sso-and-keycloak_en#7. Application user records|VI.H.02 why `sub` alone is not stable]]).
- If UID/GID travel as token claims (a Keycloak LDAP attribute mapper for `uidNumber`), the attribute must be read-only end to end: read-only LDAP mapper, admin-only in the Keycloak user profile, unmanaged attributes disabled. Otherwise users could edit their own UID in the account console.

## 6. Kubernetes API access with Keycloak

The API server can validate Keycloak tokens itself, with the `--oidc-*` flags or with the structured `AuthenticationConfiguration` (beta since Kubernetes 1.30, stable since 1.34), which supports several issuers and CEL claim mapping:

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

- `kubectl` gets the token through a credential plugin (kubelogin, for example) that runs the browser or device flow.
- Kubernetes conventionally uses the **ID token** as the bearer token, with an audience dedicated to the cluster: the documented exception to "ID tokens are not for APIs" ([[oauth2-oidc-and-jwt_en#3.1 Three tokens, not interchangeable|VI.H.01 three tokens]]).
- Authentication only yields a user name and groups; **RBAC** bindings to `oidc:alice` or `oidc:researchers` decide what they may do.
- `preferred_username` can change; mapping `sub` (with a prefix) is more robust, at the cost of less readable RBAC bindings.
- The API server must trust the CA of Keycloak's HTTPS certificate, which is a different trust anchor from Keycloak's JWKS signing keys and from the cluster's own CA ([[kubernetes-trust-freeipa-ca_en#7. Keep the trust domains separate|VI.F.01 trust domains]]).

## 7. CephFS and shared home directories

CephFS stores ownership as numeric UID/GID. Two independent layers decide whether an operation is allowed:

1. **CephX** authenticates the Ceph client (a node, or the ceph-csi plugin) and its **caps** say what that client may reach: which file system, which path, read or write, `root_squash`.
2. **POSIX** permission bits and ACLs, evaluated by the MDS and the client for the UID/GID of the calling process.

```bash
# A client key that can only reach /home/alice in file system "cephfs"
ceph fs authorize cephfs client.home-alice /home/alice rw
# A 100 GiB quota on the directory
setfattr -n ceph.quota.max_bytes -v 107374182400 /mnt/cephfs/home/alice
```

```mermaid
flowchart TD
    F[FreeIPA: alice 10001/10001, researchers 10020]
    F --> M[Trusted mapping and admission policy]
    M --> A[Login Pod: runs as 10001:10001]
    M --> B[Jupyter Pod: runs as 10001:10001]
    F --> C[Slurm job on a compute node: 10001:10001 via NSS/SSSD]
    A --> X[Node kernel client or ceph-csi, CephX key with path caps]
    B --> X
    C --> X
    X --> H[CephFS /home/alice, owner 10001:10001, mode 0700]
```

- With consistent UID/GID, alice uses the same home directory from a login node, a Jupyter Pod and a Slurm job.
- **The MDS trusts the UID/GID the client host reports.** Whoever has root on a host holding a CephX key, or the key itself, can act as any UID within that key's path caps. So CephX keys stay in trusted components (the node or ceph-csi, never user containers), caps are as narrow as possible, and privileged containers and `hostPath` are forbidden.
- SSSD does not mount CephFS, create home directories, issue CephX keys or isolate containers. Provisioning creates the home directory with the right owner and mode (section 10).

Mounting CephFS with a restricted CephX key, and how POSIX permissions behave on the mounted file system, are explained in [[cephfs-mounting-and-permissions_en|III.E.11 CephFS Mounting and Permissions]].

## 8. Who authorises what

| Operation | Decided by |
|---|---|
| User identity life cycle | FreeIPA |
| Web login | Keycloak / OIDC |
| Web API access | Access-token validation and the API's own policy |
| Linux login | SSH / PAM / SSSD / FreeIPA HBAC |
| UID/GID and group resolution | NSS / SSSD / FreeIPA |
| sudo | FreeIPA sudo rules through SSSD, authenticated by PAM |
| Kerberised services | Service tickets checked with the service's keytab |
| Kubernetes API | Kubernetes authentication (OIDC, service-account tokens, client certificates) and RBAC |
| Pod runtime identity and isolation | `securityContext`, Pod Security Admission, admission policies |
| Slurm daemon-to-daemon trust | MUNGE (or Slurm's `auth/slurm` plugin) |
| Slurm jobs and resources | Associations, accounts, partitions, QoS, limits |
| SSH to compute nodes | `pam_slurm_adopt` (only users with a job on that node) plus HBAC |
| Ceph client access scope | CephX and caps |
| CephFS file access | POSIX UID/GID, permissions and ACLs |

**Identity can be central; authorisation never is.** Logging in to the portal grants nothing in Kubernetes, Slurm, SSH or CephFS by itself.

## 9. Deprovisioning and revocation latency

Disabling alice in FreeIPA stops new password logins at once. Everything already issued expires on its own schedule:

| Artifact | Valid until | For immediate effect |
|---|---|---|
| Keycloak SSO session | SSO Session Idle / Max | Sign out the user's sessions in Keycloak |
| Access token (JWT) | `exp` (5 minutes by default) | Short lifetime, or introspection at the API |
| Refresh / offline token | End of the SSO session / Offline Session Idle | Sign out sessions; revoke offline tokens |
| Application sessions | Application-defined | Back-channel logout or the application's admin action |
| Kerberos TGT | Ticket lifetime (1 day by default) | Cannot be recalled; services may re-check the account |
| SSSD cache / cached credentials | `entry_cache_timeout` / offline policy | `sss_cache -E` on clients |
| Running SSH sessions, Pods, Slurm jobs | Until they end | Kill sessions, delete Pods, `scancel` jobs |
| CephX key held by a user-facing service | Until removed | `ceph auth rm` or rotate the key |

Bearer artifacts (tokens, Kerberos caches, CephX keys) grant access to whoever holds them: keep them out of URLs, logs and user-controlled containers.

## 10. Provisioning a user, end to end

Band P of the image, in order, with where each step is described:

| Step | What | Where |
|---|---|---|
| P1 | `ipa user-add alice`: UID/GID from the ID range, user private group, add to `researchers`, initial password or OTP token, SSH public key | [[freeipa-users-groups-and-policy_en#2. Users\|VI.E.06 Users]] |
| P2 | HBAC rule researchers → login-nodes → sshd; sudo rules; ticket and password policy | [[freeipa-users-groups-and-policy_en#6. Host-based access control (HBAC)\|VI.E.06 HBAC]], [[freeipa-users-groups-and-policy_en#7. Sudo rules\|VI.E.06 sudo]] |
| P3 | Enrol the hosts: keytab, `sssd.conf`, authselect, sshd | [[freeipa-client-enrollment_en\|VI.E.05 Client Enrollment]] |
| P4 | Keycloak realm `hpc`: LDAP federation to FreeIPA, browser flow with OTP or passkey | [[sso-and-keycloak_en#8.1 LDAP user federation (the usual way)\|VI.H.02 LDAP federation]] |
| P5 | OIDC clients: `portal`, `jupyterhub`, `kubernetes`; audience mapper for `hpc-api` | [[oauth2-oidc-and-jwt_en#4. The authorisation code flow with PKCE, step by step\|VI.H.01 code flow]], section 6 |
| P6 | `/home/alice` on CephFS owned 10001:10001, mode 0700, with a quota; CephX keys only for nodes and ceph-csi | Section 7 |
| P7 | Collect Keycloak events, KDC and LDAP logs, SSSD, sshd and sudo logs, Kubernetes audit and Slurm accounting in one place | [[sso-and-keycloak_en#4. Keycloak in one picture\|VI.H.02 Keycloak events]], [[freeipa-operations_en\|VI.E.10 Operations]] |

Offboarding runs the other way: disable in FreeIPA, then work through the table in section 9.

## 11. References

- Kubernetes: [Authentication (OIDC and structured configuration)](https://kubernetes.io/docs/reference/access-authn-authz/authentication/), [Security context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).
- [CephFS client authorization](https://docs.ceph.com/en/latest/cephfs/client-auth/).
- [Slurm documentation](https://slurm.schedmd.com/documentation.html).
- [SSSD 2.11.0 release notes](https://sssd.io/release-notes/sssd-2.11.0.html) (`idp` provider); FreeIPA [external IdP design](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html).
