---
title: "III.E.07 Ceph Access Control and CephX"
permalink: ceph/ceph_access_control_and_cephx_en
---

[[ceph-access-control-and-cephx_zh|III.E.07 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

Every Ceph client logs in with **CephX**: an identity proves it holds a key, and the **caps** attached to that identity decide what it may do on each daemon. This note covers identities, caps, rules and auth profiles; who talks to which daemon; the six-step CephX login; typical identities; the commands that manage them; and the full stack of permission layers a request must pass. It follows panel ⑦ of *Ceph at a glance*, sections 06, 07, 08, 09 A and 14 of the *Ceph Overview* poster, and section 14 of the *Ceph administration* sheet.

![III.E.02 Ceph at a glance, panel ⑦: access control](ceph_structure.svg)

## 1. Identity, caps, rules and auth profiles

Identity → caps → rules or auth profiles; checked on every connection.

```mermaid
flowchart LR
    I["Identity · who<br/>client.alice, client.csi-cephfs, osd.0<br/>connects using a key"] -->|has| C["Caps · what it may do<br/>one set per service: mon · osd · mds · mgr"]
    C -->|contain| R["Rules · written by you<br/>allow rw pool=labpool namespace=team1"]
    C -->|contain| P["Auth profile · made by Ceph<br/>profile rbd = a ready-made set of rules"]
```

| Term | Meaning |
|---|---|
| **Identity** | Who connects to Ceph, using a key (e.g. `client.alice`, `osd.0`) |
| **Caps** | The permissions attached to that identity. Ceph checks them every time the identity connects. |
| **Rule** | One permission you write yourself. It can be limited by pool, namespace or tag. |
| **Auth profile** | A named set of permissions defined by Ceph, such as `profile rbd`, `profile rbd-read-only`, `profile osd` or `profile mds`. A shortcut for writing rules. |

**Identity, key and caps are three things:** the keyring or Kubernetes Secret holds the identity and a copy of the key; the caps live only in the MON database.

## 2. Tag rules

`allow rw tag cephfs data=labfs`

- Grants read and write access to **every pool labelled as a data pool** of the file system `labfs`.
- Ceph adds this label automatically when a pool joins the file system, so the rule also covers data pools **added later**. A `pool=POOL` rule only covers the one pool it names.
- `allow rw tag cephfs metadata=labfs` works the same way for the metadata pool.

Namespace rules (`namespace=team1`) restrict a client to one section of a pool ([[ceph-data-placement_en#7. Namespaces vs placement groups|III.E.05 namespaces]]).

## 3. The word "profile" has three meanings

| Name | Where | Meaning |
|---|---|---|
| Auth profile | Ceph, in an identity's caps | What the identity is allowed to do |
| Erasure-code profile | Ceph, on a pool | How an erasure-coded pool stores data (e.g. `k=4 m=2`; [[ceph-data-placement_en#6. Replicated vs erasure coding\|III.E.05 erasure coding]]) |
| CSI ClientProfile | Kubernetes (ceph-csi-operator) | Where and how to connect to Ceph ([[ceph-csi-on-kubernetes_en#2. How the objects link\|III.E.14 CSI objects]]) |

## 4. Who talks to which daemon

*Ceph Overview* section 06: five clients, one login protocol. Each daemon checks a different part of the caps: **MON** (auth database + cluster maps) authenticates and checks mon caps; **MGR** (volumes, orchestrator, metrics) checks mgr caps per command; **MDS** (CephFS metadata, paths, POSIX) checks mds caps: fsname, path; **OSD** (objects: file data, RBD images) checks osd caps: pool, tag, namespace.

| Client | Finds the MONs through | Identity + key come from | MON | MGR | MDS | OSD |
|---|---|---|---|---|---|---|
| `ceph` CLI (one login per command) | `ceph.conf` (`mon_host`) | keyring; `--id` / `--keyring` | login, maps, MON commands | subvolume + orchestrator commands | `ceph tell mds.*` (admin) | `ceph tell osd.*` (admin) |
| `rbd` / `rados` tools | `ceph.conf` | keyring | login, maps | — | — | images and objects, directly |
| CephFS mount (kernel / ceph-fuse) | `ceph.conf` or `mon_addr` option | keyring or secretfile | login, maps, ticket renewal | — | open, mkdir, rename, stat | file data, directly |
| CSI controller plugin | CephConnection / ConfigMap | Secret: userID + userKey | login, maps | create / resize / delete subvolume | — | CSI journal; create RBD image |
| CSI node plugin + node kernel | CephConnection / ConfigMap | node-stage Secret, via kubelet | login, maps, ticket renewal | — | mount of the CephFS subvolume | file data; RBD block I/O |

Every row starts the same way: CephX login at a MON → tickets + maps → then straight to MGR / MDS / OSD with a service ticket. **The MON is never in the data path.**

## 5. CephX login in six steps

*Ceph Overview* section 07, the same for every client:

1. **Choose identity:** `client.NAME` from `--id`, the mount device, or a Secret.
2. **Read the secret:** from the keyring or Secret. It is never sent over the network.
3. **Challenge and response:** the client proves it holds the key; the MON looks up its caps.
4. **Auth ticket:** a session key sealed with the client's secret. Lifetime 72 h.
5. **Service tickets:** one per daemon type; they carry identity + caps and are sealed with rotating keys. 1 h.
6. **Daemon session:** the daemon opens the ticket, proves itself back, and checks every request.

```mermaid
sequenceDiagram
    participant C as Client
    participant M as MON
    participant D as MGR / MDS / OSD
    C->>M: identity (key stays local)
    M-->>C: challenge
    C->>M: proof of key
    M-->>C: auth ticket (72 h) + maps
    C->>M: request service tickets
    M-->>C: service tickets with caps (1 h)
    C->>D: service ticket
    D-->>C: daemon proves itself, then checks every request
```

New sessions see cap changes at once; open sessions may keep old rights. **Deleting a key does not end live sessions:** evict and blocklist the client.

## 6. Identities and their caps

*Ceph Overview* section 08 (caps in the MON database, shortened):

| Identity | Caps | Used for |
|---|---|---|
| `client.admin` | `allow *` on mon, mgr, mds, osd | everything |
| `client.viewer` | `mon r` · `mgr r` | CLI status |
| `client.student` | `mon r` · `mds rw path=/students` · `osd rw data=labfs` | Linux mount |
| `client.k8s-cephfs` | `mgr rw` · `mon r` · `mds rws path=/volumes/csi` · `osd` metadata + data | CephFS CSI |
| `client.k8s-rbd` | `profile rbd` on mon; on osd + mgr limited to pool `k8s-rbd` | RBD CSI |

**Example: caps written by `ceph fs authorize`** (panel ⑦). `ceph fs authorize cephfs client.bb /filebb rw` creates one rule per service; see them with `ceph auth get client.bb`:

```ini
[client.bb]
    key = AQ...
    caps mds = "allow rw fsname=cephfs path=/filebb"
    caps mon = "allow r fsname=cephfs"
    caps osd = "allow rw tag cephfs data=cephfs"
```

## 7. Using the ceph CLI as an identity

*Ceph Overview* section 09 A, inspect or administer:

1. Load `ceph.conf` (FSID, MON addresses).
2. Choose the identity (default `client.admin`).
3. Find its key in the keyring.
4. CephX login at a MON.
5. Send the command to the MON, the MGR or a daemon.
6. That daemon checks the caps, or answers `EACCES`.

Test an identity with `ceph --id USER -s`: the caps decide, not the Linux user. Mounting CephFS as a restricted identity (section 09 B) is in [[cephfs-mounting-and-permissions_en#3. A restricted mount, step by step|III.E.11 CephFS mounting]].

## 8. Managing identities

*Ceph administration* section 14. Least privilege: one identity per client.

| Command | Effect |
|---|---|
| `ceph auth ls` | Every identity with caps and secret key |
| `ceph auth get client.USER` | Keyring format; `-o FILE` saves it (`chmod 600`) |
| `ceph auth get-key client.USER` | Just the secret, for secretfiles and CSI Secrets |
| `ceph auth get-or-create client.USER mon 'profile rbd' osd 'profile rbd pool=POOL' mgr 'profile rbd pool=POOL'` | Create or fetch an RBD user limited to one pool. A CSI driver needs more than this. |
| `ceph fs authorize FS client.USER /DIR rw` | Client limited to one tree; `rws` adds snapshots |
| `ceph auth caps client.USER mon 'allow r' osd 'allow rw pool=POOL'` | **Replaces** all caps of an identity. Repeat every cap you want to keep. |
| `ceph auth rm client.USER` | Delete an identity. New logins fail at once, but live sessions keep working: evict and blocklist the client too (section 5) |
| `ceph config generate-minimal-conf > ceph.conf` | Client `ceph.conf` with fsid and MON addresses; it contains no key |
| `ceph orch client-keyring set client.USER label:LABEL` | cephadm keeps that keyring and `ceph.conf` on the labelled hosts |
| `ceph --id USER -s` | Test an identity |
| `ceph osd blocklist ls` | Client addresses currently fenced off. Lift one: `ceph osd blocklist rm ADDR` |
| `ceph config set global ms_cluster_mode secure` | Encrypt traffic between daemons (msgr2). Clients: `ms_service_mode`, `ms_client_mode` |
| `ceph dashboard ac-user-create USER -i pw.txt administrator` | Dashboard login with a role; the password is read from a file |

## 9. Every layer must say yes

*Ceph Overview* section 14. A request succeeds only if all six layers allow it:

| # | Layer | Question |
|---:|---|---|
| 1 | Network | MON 3300 / 6789 and daemons 6800–7568 reachable? |
| 2 | CephX authentication | Identity + key valid? |
| 3 | CephX authorization | Caps allow this request? |
| 4 | POSIX | Owner, mode bits, ACL, quota, fsGroup ([[cephfs-mounting-and-permissions_en#5. Permissions on a mounted CephFS\|III.E.11 permissions]]) |
| 5 | Kubernetes RBAC | Who reads Secrets and creates PVCs? |
| 6 | PVC / Pod policy | Namespace, binding, securityContext |

Three clarifications from the poster's footer:

- **CephX authenticates clients and daemons, not people:** everyone on one host or one StorageClass shares an identity. How people map to UIDs on CephFS, and why CephX keys must stay in trusted components, is in [[identity-across-kubernetes-hpc-cephfs_en#7. CephFS and shared home directories|VI.I.03 Identity Across Kubernetes, HPC and CephFS]].
- **CephX is not encryption;** msgr2 secure mode encrypts.
- **RWX is a Kubernetes access mode, not a CephX cap.**
