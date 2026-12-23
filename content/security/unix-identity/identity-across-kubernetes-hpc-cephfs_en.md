---
title: "VI-I-03 Unified Identity"
aliases:
  - Identity across systems
  - UID/GID mapping
permalink: infra/web_and_cross_system_identity/identity_across_kubernetes_hpc_cephfs_en
---

[[identity-across-kubernetes-hpc-cephfs_zh|VI-I-03 中文版]] · [[security/unix-identity/index|VI-I Unix identity]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

One person, alice, shows up under many names: an OIDC subject on the web, a Kerberos principal and a UID number on Linux, a Kubernetes user name, the owner of Slurm jobs and the owner of files on CephFS. It's like one person having a passport, a staff badge and a library card.

This page shows how those identities line up, who's allowed to translate one into another, and where each system's say ends. It builds on [[oauth2-oidc-and-jwt_en|VI-H-01 OAuth 2.0 and OIDC]], [[sso-and-keycloak_en|VI-H-02 SSO and Keycloak]] and [[linux-identity-sssd-nss-pam_en|VI-I-01 Linux Identity]].

![VI-I-02 Unified identity workflow (A3). Band F, workloads and shared storage (F1–F7), and band P, provisioning (P1–P7), are the subject of this note; the "Tokens, tickets and caches" table is the basis of section 9](identity_workflow_a3.svg)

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
| For | Web applications and APIs | Linux machines and login services |
| Setup | One central service | A background service on every Linux machine that needs it |
| What it offers | OIDC, OAuth 2.0, SAML | NSS, PAM, SSH key lookup, sudo, autofs, D-Bus InfoPipe |
| Connection to FreeIPA | Reading users from LDAP (search and bind), optionally Kerberos/SPNEGO | IPA provider: LDAP for accounts and rules, Kerberos for logins, machine keytab |
| Ways to log in | Password (+ one-time code or passkey), Kerberos through SPNEGO, outside login provider | Password (+ one-time code), SSH key (with sshd), Kerberos ticket (with sshd GSSAPI), smart card |
| Result | Signed tokens and web sessions | User lookup, login check, access check and a Kerberos TGT |
| Caching | Infinispan; sessions saved in the database (Keycloak 26+) | Attributes, groups, rules, optional saved login details |

Both paths share one source but **nothing else**: a Keycloak login doesn't give you a Kerberos ticket, an SSH login or a Linux session, and a Linux login doesn't create a Keycloak session.

## 2. Bridging the web and Linux paths

Getting from the web to Linux without typing a password again needs a deliberate, trusted bridge:

| Mechanism | How it works | Note |
|---|---|---|
| FreeIPA external IdP | The KDC delegates the login to Keycloak through the device grant and issues a TGT ([[sso-and-keycloak_en#8.5 The reverse: FreeIPA delegating to Keycloak\|VI-H-02 reverse delegation]]) | Real Kerberos tickets; supported by FreeIPA 4.13 on Rocky 10 |
| SSSD `idp` provider (SSSD 2.11+) | Linux reads users and groups from Keycloak's REST API and logs in with the device grant | No FreeIPA needed; new, so check how mature it is on your release |
| OIDC-backed SSH CA | After an OIDC login, a CA service issues a short-lived SSH user certificate; sshd trusts the CA through `TrustedUserCAKeys` ([[ssh-host-and-user-keys_en#9. SSH certificates\|VI-D-01 SSH certificates]]) | Certificate principals must be matched to Linux user names by a protected rule |
| Trusted launcher (Open OnDemand, JupyterHub spawners, web terminals) | The web app logs the user in through OIDC, matches `(iss, sub)` to a Linux account and starts programs or Pods as that UID | The launcher has a lot of power; protect it to match |
| Kerberos SPNEGO (the other way) | A user with a TGT signs in to Keycloak without a password | Linux → web |

## 3. Where SSSD belongs

Put SSSD where Linux really needs to look up central accounts or check logins, not everywhere out of habit.

| Component | SSSD needed? |
|---|---|
| FreeIPA server | Already configured by the server installation |
| Keycloak server | Not for reading users from LDAP; only for Keycloak's SSSD provider |
| Kubernetes control plane | Not for API logins (the API server checks OIDC tokens itself); only for central SSH logins to the machines ([[freeipa-client-enrollment_en#3. Kubernetes nodes\|VI-E-05 enrolling nodes]]) |
| Kubernetes worker | Depends on machine logins and on whether apps rely on the machine's user lookups |
| Slurm login node | Yes, if FreeIPA manages Linux logins |
| Slurm compute node | Usually yes; see below |
| Login Pod for one person | Depends on SSH, PAM and live lookups (section 4) |
| JupyterHub | Not for the OIDC login itself; it depends on the spawner, see below |
| Ceph servers | No: CephX checks clients, and the MDS only works with UID/GID numbers |

**Slurm compute nodes** need the same UID/GID and group lookups on every node, because `slurmd` starts job steps as the user. SSSD is the usual answer; the other options are Slurm's `nss_slurm` module or files kept in sync. On big clusters avoid floods of lookups for every job (Slurm can send the user's group list with the job).

**JupyterHub** needs SSSD, or another NSS source, only if it starts local programs as Linux users (LocalProcessSpawner, SystemdSpawner, batchspawner). KubeSpawner sets UID/GID in the Pod spec instead.

## 4. Identity inside a Pod

**SSSD on the machine doesn't let Pods look up users the way the machine does.** NSS, PAM, user files and SSSD sockets inside the container are separate. The options:

1. **Write the entries in:** a trusted controller writes the user's `passwd`/`group` lines into the container (init container or generated files). Enough for most tools that only need `whoami`, `$HOME` and `ls -l`.
2. **Share the machine's SSSD:** mount the machine's `/var/lib/sss/pipes` and install `libnss_sss` in the image. Ties the Pod to the machine's settings and SSSD version.
3. **SSSD inside the Pod:** only for SSH password logins, PAM access checks or live group lookups inside the Pod; needs its own settings, and Kerberos needs a keytab (never the machine's).

For a one-person Pod without SSH password logins, a trusted Pod manager looks up alice's UID/GID in FreeIPA and sets them:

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

- `runAsUser` only protects anything **if users can't pick it themselves**. Enforce the matching with admission control: Pod Security Admission `restricted` plus a rules engine (ValidatingAdmissionPolicy, Kyverno or Gatekeeper) that ties each namespace or user to its UID/GID. Forbid privileged containers, `hostPath` volumes and the machine's namespaces.
- Avoid `fsGroup` on shared home volumes: for volume types that support it, the kubelet may change group ownership and permissions on every file inside.
- `supplementalGroupsPolicy: Strict` (newer Kubernetes) stops groups from the image's `/etc/group` being quietly added.
- User namespaces (`hostUsers: false`) change the UID the machine and shared file systems see; think them through carefully with CephFS.

## 5. From (iss, sub) to UID and GID

The web knows alice by `(iss, sub)`; Linux knows programs and file owners by numbers. They're not the same thing, and something has to translate:

| Attribute | alice | bob |
|---|---|---|
| OIDC user | `(https://auth.example.org/realms/hpc, 8f92d317-…-3c5e7d2b1f04)` | bob's `(iss, sub)` |
| FreeIPA user name | alice | bob |
| Kerberos principal | `alice@EXAMPLE.ORG` | `bob@EXAMPLE.ORG` |
| UID | 10001 | 10002 |
| Primary GID (user private group) | 10001 | 10002 |
| Supplementary groups | 10020 (researchers) | 10020 (researchers) |
| Home | `/home/alice` | `/home/bob` |

- The web application or resource manager must keep a **clear, protected list** that matches one to the other. Never trust a UID/GID the user sends in, or just any claim in a token.
- Best: look the UID/GID up in FreeIPA, using an ID that never changes (`sub` alone isn't stable; see [[sso-and-keycloak_en#7. Application user records|VI-H-02 SSO and Keycloak §7]]).
- If UID/GID travel as claims in a token (a Keycloak LDAP attribute mapper for `uidNumber`), the attribute must be read-only all the way: read-only LDAP mapper, admin-only in the Keycloak user profile, unmanaged attributes switched off. Otherwise users could change their own UID in the account page.

## 6. Kubernetes API access with Keycloak

The API server can check Keycloak tokens itself, with the `--oidc-*` flags or with the structured `AuthenticationConfiguration` (beta since Kubernetes 1.30, stable since 1.34), which supports several issuers and CEL rules for mapping claims:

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

- `kubectl` gets the token through a login plugin (kubelogin, for example) that runs the browser or device flow.
- Kubernetes by convention uses the **ID token** as the bearer token, with an audience just for the cluster: the documented exception to "ID tokens aren't for APIs" ([[oauth2-oidc-and-jwt_en#3.1 Three tokens, not interchangeable|VI-H-01 three tokens]]).
- Logging in only gives a user name and groups; **RBAC** bindings to `oidc:alice` or `oidc:researchers` decide what they may do.
- `preferred_username` can change; using `sub` (with a prefix) holds up better, at the cost of RBAC bindings that are harder to read.
- The API server must trust the CA of Keycloak's HTTPS certificate, which is a different thing to trust from Keycloak's JWKS signing keys and from the cluster's own CA ([[kubernetes-trust-freeipa-ca_en#7. Keep the trust domains separate|VI-F-01 trust domains]]).

## 7. CephFS and shared home directories

CephFS stores who owns a file as UID/GID numbers. Two separate layers decide whether something is allowed:

1. **CephX** checks the Ceph client (a node, or the ceph-csi plugin), and its **caps** say what that client may reach: which file system, which path, read or write, `root_squash`.
2. **POSIX** permission bits and ACLs, checked by the MDS and the client for the UID/GID of the program asking.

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

- With the same UID/GID everywhere, alice uses the same home folder from a login node, a Jupyter Pod and a Slurm job.
- **The MDS believes whatever UID/GID the client machine reports.** Whoever has root on a machine holding a CephX key, or has the key itself, can act as any UID within that key's path caps. So CephX keys stay in trusted parts (the node or ceph-csi, never user containers), caps are as narrow as possible, and privileged containers and `hostPath` are forbidden.
- SSSD doesn't mount CephFS, create home folders, issue CephX keys or keep containers apart. Setting up the account creates the home folder with the right owner and permissions (section 10).

Mounting CephFS with a limited CephX key, and how POSIX permissions behave on the mounted file system, are explained in [[cephfs-mounting-and-permissions_en|III-E-11 CephFS Mounting and Permissions]].

## 8. Who authorises what

| Operation | Decided by |
|---|---|
| A user account from start to finish | FreeIPA |
| Web login | Keycloak / OIDC |
| Web API access | Checking the access token, and the API's own rules |
| Linux login | SSH / PAM / SSSD / FreeIPA HBAC |
| UID/GID and group lookups | NSS / SSSD / FreeIPA |
| sudo | FreeIPA sudo rules through SSSD, password checked by PAM |
| Kerberos services | Service tickets checked with the service's keytab |
| Kubernetes API | Kubernetes login (OIDC, service-account tokens, client certificates) and RBAC |
| Who a Pod runs as, and keeping Pods apart | `securityContext`, Pod Security Admission, admission policies |
| Trust between Slurm's own services | MUNGE (or Slurm's `auth/slurm` plugin) |
| Slurm jobs and resources | Associations, accounts, partitions, QoS, limits |
| SSH to compute nodes | `pam_slurm_adopt` (only users with a job on that node) plus HBAC |
| What a Ceph client may reach | CephX and caps |
| CephFS file access | POSIX UID/GID, permissions and ACLs |

**Who you are can be stored in one place; what you may do never is.** Logging in to the portal gives you nothing in Kubernetes, Slurm, SSH or CephFS by itself.

## 9. Deprovisioning and revocation latency

Switching off alice in FreeIPA stops new password logins straight away. Everything already handed out runs out on its own schedule, like a key card that still works until its expiry date:

| Item | Valid until | To stop it straight away |
|---|---|---|
| Keycloak SSO session | SSO Session Idle / Max | Sign out the user's sessions in Keycloak |
| Access token (JWT) | `exp` (5 minutes by default) | Short lifetime, or have the API ask Keycloak each time (introspection) |
| Refresh / offline token | End of the SSO session / Offline Session Idle | Sign out sessions; cancel offline tokens |
| Application sessions | Up to the application | Back-channel logout or the application's admin action |
| Kerberos TGT | Ticket lifetime (1 day by default) | Can't be called back; services may check the account again |
| SSSD cache / saved login details | `entry_cache_timeout` / offline rules | `sss_cache -E` on clients |
| Running SSH sessions, Pods, Slurm jobs | Until they end | End sessions, delete Pods, `scancel` jobs |
| CephX key held by a service users reach | Until removed | `ceph auth rm` or replace the key |

Bearer items (tokens, Kerberos caches, CephX keys) work for whoever holds them, like cash: keep them out of web addresses, logs and containers that users control.

## 10. Provisioning a user, end to end

Band P of the image, in order, with where each step is described:

| Step | What | Where |
|---|---|---|
| P1 | `ipa user-add alice`: UID/GID from the ID range, user private group, add to `researchers`, first password or one-time-code token, SSH public key | [[freeipa-users-groups-and-policy_en#2. Users\|VI-E-06 Users]] |
| P2 | HBAC rule researchers → login-nodes → sshd; sudo rules; ticket and password rules | [[freeipa-users-groups-and-policy_en#6. Host-based access control (HBAC)\|VI-E-06 HBAC]], [[freeipa-users-groups-and-policy_en#7. Sudo rules\|VI-E-06 sudo]] |
| P3 | Join the machines: keytab, `sssd.conf`, authselect, sshd | [[freeipa-client-enrollment_en\|VI-E-05 Client Enrollment]] |
| P4 | Keycloak realm `hpc`: reading users from FreeIPA's LDAP, browser login with one-time code or passkey | [[sso-and-keycloak_en#8.1 LDAP user federation (the usual way)\|VI-H-02 LDAP federation]] |
| P5 | OIDC clients: `portal`, `jupyterhub`, `kubernetes`; audience mapper for `hpc-api` | [[oauth2-oidc-and-jwt_en#4. The authorisation code flow with PKCE, step by step\|VI-H-01 code flow]], section 6 |
| P6 | `/home/alice` on CephFS owned by 10001:10001, mode 0700, with a space limit (quota); CephX keys only for nodes and ceph-csi | Section 7 |
| P7 | Gather Keycloak events, KDC and LDAP logs, SSSD, sshd and sudo logs, Kubernetes audit and Slurm accounting in one place | [[sso-and-keycloak_en#4. Keycloak in one picture\|VI-H-02 Keycloak events]], [[freeipa-operations_en\|VI-E-10 Operations]] |

When someone leaves, it runs the other way: switch them off in FreeIPA, then work through the table in section 9.

## 11. References

- Kubernetes: [Authentication (OIDC and structured configuration)](https://kubernetes.io/docs/reference/access-authn-authz/authentication/), [Security context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).
- [CephFS client authorization](https://docs.ceph.com/en/latest/cephfs/client-auth/).
- [Slurm documentation](https://slurm.schedmd.com/documentation.html).
- [SSSD 2.11.0 release notes](https://sssd.io/release-notes/sssd-2.11.0.html) (`idp` provider); FreeIPA [external IdP design](https://freeipa.readthedocs.io/en/latest/designs/external-idp/external-idp.html).
