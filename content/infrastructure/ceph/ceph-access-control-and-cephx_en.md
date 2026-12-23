---
title: "III-E-07 CephX Permissions"
permalink: ceph/ceph_access_control_and_cephx_en
---

[[ceph-access-control-and-cephx_zh|III-E-07 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

Anything that uses Ceph (a command, a mounted folder, a Kubernetes driver) has to log in first. Ceph's login system is called **CephX**. Each user, or **identity**, proves it holds a secret key, much like a door code. The permissions attached to that identity, called **caps** (short for capabilities), then decide what it may do on each Ceph service.

This page covers identities, caps, rules and ready-made permission sets (auth profiles); who talks to which service; the six-step CephX login; typical identities; the commands that manage them; and all the layers of permission a request has to pass. It follows panel ⑦ of *Ceph at a glance*, sections 06, 07, 08, 09 A and 14 of the *Ceph Overview* poster, and section 14 of the *Ceph administration* sheet.

![III-E-02 Ceph at a glance, panel ⑦: access control](ceph_structure.svg)

## 1. Identity, caps, rules and auth profiles

Identity → caps → rules or auth profiles; Ceph checks them on every connection.

```mermaid
flowchart LR
    I["Identity · who<br/>client.alice, client.csi-cephfs, osd.0<br/>connects using a key"] -->|has| C["Caps · what it may do<br/>one set per service: mon · osd · mds · mgr"]
    C -->|contain| R["Rules · written by you<br/>allow rw pool=labpool namespace=team1"]
    C -->|contain| P["Auth profile · made by Ceph<br/>profile rbd = a ready-made set of rules"]
```

| Term | Meaning |
|---|---|
| **Identity** | Who connects to Ceph, using a key (for example `client.alice`, `osd.0`) |
| **Caps** | The permissions attached to that identity. Ceph checks them every time the identity connects. |
| **Rule** | One permission you write yourself. It can be limited to a pool, a namespace or a tag. |
| **Auth profile** | A ready-made set of permissions defined by Ceph, such as `profile rbd`, `profile rbd-read-only`, `profile osd` or `profile mds`. A shortcut so you don't have to write the rules yourself. |

**Identity, key and caps are three separate things:** the keyring file (or a Kubernetes Secret) holds the identity's name and a copy of its key; the caps are stored only in the monitors' database.

## 2. Tag rules

`allow rw tag cephfs data=labfs`

- Gives read and write access to **every pool labelled as a data pool** of the file system `labfs`.
- Ceph adds this label by itself when a pool joins the file system, so the rule also covers data pools **added later**. A `pool=POOL` rule only covers the one pool it names.
- `allow rw tag cephfs metadata=labfs` works the same way for the metadata pool.

Namespace rules (`namespace=team1`) keep a user inside one section of a pool ([[ceph-data-placement_en#7. Namespaces vs placement groups|III-E-05 namespaces]]).

## 3. The word "profile" has three meanings

| Name | Where | Meaning |
|---|---|---|
| Auth profile | Ceph, in an identity's caps | What the identity is allowed to do |
| Erasure-code profile | Ceph, on a pool | How an erasure-coded pool stores data (for example `k=4 m=2`; [[ceph-data-placement_en#6. Replicated vs erasure coding\|III-E-05 erasure coding]]) |
| CSI ClientProfile | Kubernetes (ceph-csi-operator) | Where and how to connect to Ceph ([[ceph-csi-on-kubernetes_en#2. How the objects link\|III-E-14 CSI objects]]) |

## 4. Who talks to which daemon

*Ceph Overview* section 06: five kinds of user, one way of logging in. Each Ceph service checks its own part of the caps. The **MON** (monitor: login database and cluster maps) checks your login and the mon caps. The **MGR** (manager: volumes, orchestrator, metrics) checks the mgr caps for each command. The **MDS** (CephFS metadata: paths, file permissions) checks the mds caps: which file system and which path. The **OSD** (objects: file data, RBD images) checks the osd caps: pool, tag, namespace.

| Who | Finds the monitors through | Identity + key come from | MON | MGR | MDS | OSD |
|---|---|---|---|---|---|---|
| `ceph` CLI (one login per command) | `ceph.conf` (`mon_host`) | keyring; `--id` / `--keyring` | login, maps, MON commands | subvolume + orchestrator commands | `ceph tell mds.*` (admin) | `ceph tell osd.*` (admin) |
| `rbd` / `rados` tools | `ceph.conf` | keyring | login, maps | — | — | images and objects, directly |
| CephFS mount (kernel / ceph-fuse) | `ceph.conf` or `mon_addr` option | keyring or secretfile | login, maps, renewing tickets | — | open, mkdir, rename, stat | file data, directly |
| CSI controller plugin | CephConnection / ConfigMap | Secret: userID + userKey | login, maps | create / resize / delete subvolume | — | CSI journal; create RBD image |
| CSI node plugin + the node's kernel | CephConnection / ConfigMap | node-stage Secret, through kubelet | login, maps, renewing tickets | — | mounting the CephFS subvolume | file data; RBD disk reads and writes |

Every row starts the same way: log in with CephX at a monitor → get tickets and maps → then go straight to the MGR, MDS or OSD with a ticket for that service. **Data never passes through the monitor.**

## 5. CephX login in six steps

*Ceph Overview* section 07. It works the same for everyone, a bit like getting a day pass at a front desk and then showing it at each door:

1. **Pick the identity:** `client.NAME` from `--id`, the mount source or a Secret.
2. **Read the secret key:** from the keyring or Secret. The key itself is never sent over the network.
3. **Challenge and response:** the monitor sends a puzzle that only the key holder can answer; once it's answered, the monitor looks up the caps.
4. **Auth ticket:** a session key locked with the user's own key. Valid for 72 h.
5. **Service tickets:** one for each kind of service; they carry the identity and its caps and are locked with keys that change regularly. Valid for 1 h.
6. **Session with the service:** the service opens the ticket, proves who it is in return, and checks every request.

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

New sessions see changed caps straight away; sessions already open may keep the old rights. **Deleting a key doesn't end sessions that are already running:** throw the user out (evict) and block its address (blocklist) as well.

## 6. Identities and their caps

*Ceph Overview* section 08 (caps as stored in the monitor database, shortened):

| Identity | Caps | Used for |
|---|---|---|
| `client.admin` | `allow *` on mon, mgr, mds, osd | everything |
| `client.viewer` | `mon r` · `mgr r` | checking status from the command line |
| `client.student` | `mon r` · `mds rw path=/students` · `osd rw data=labfs` | mounting on a Linux machine |
| `client.k8s-cephfs` | `mgr rw` · `mon r` · `mds rws path=/volumes/csi` · `osd` metadata + data | CephFS CSI |
| `client.k8s-rbd` | `profile rbd` on mon; on osd + mgr limited to pool `k8s-rbd` | RBD CSI |

**Example: the caps that `ceph fs authorize` writes** (panel ⑦). `ceph fs authorize cephfs client.bb /filebb rw` creates one rule for each service; see them with `ceph auth get client.bb`:

```ini
[client.bb]
    key = AQ...
    caps mds = "allow rw fsname=cephfs path=/filebb"
    caps mon = "allow r fsname=cephfs"
    caps osd = "allow rw tag cephfs data=cephfs"
```

## 7. Using the ceph CLI as an identity

*Ceph Overview* section 09 A, for looking around or making changes:

1. Load `ceph.conf` (cluster ID and monitor addresses).
2. Pick the identity (by default `client.admin`).
3. Find its key in the keyring.
4. Log in with CephX at a monitor.
5. Send the command to the monitor, the manager or another service.
6. That service checks the caps, or answers `EACCES` (access denied).

Test an identity with `ceph --id USER -s`: the caps decide what's allowed, not which Linux user you are. Mounting CephFS as a restricted identity (section 09 B) is in [[cephfs-mounting-and-permissions_en#3. A restricted mount, step by step|III-E-11 CephFS mounting]].

## 8. Managing identities

*Ceph administration* section 14. Give each user only what it needs (**least privilege**), with one identity per machine or program.

| Command | Effect |
|---|---|
| `ceph auth ls` | Every identity with its caps and secret key |
| `ceph auth get client.USER` | In keyring format; `-o FILE` saves it to a file (then `chmod 600`) |
| `ceph auth get-key client.USER` | Just the secret key, for secretfiles and CSI Secrets |
| `ceph auth get-or-create client.USER mon 'profile rbd' osd 'profile rbd pool=POOL' mgr 'profile rbd pool=POOL'` | Create (or fetch, if it exists) an RBD user limited to one pool. A CSI driver needs more than this. |
| `ceph fs authorize FS client.USER /DIR rw` | A user limited to one folder tree; `rws` also allows snapshots |
| `ceph auth caps client.USER mon 'allow r' osd 'allow rw pool=POOL'` | **Replaces** all of an identity's caps. Repeat every cap you want to keep. |
| `ceph auth rm client.USER` | Delete an identity. New logins fail straight away, but running sessions keep working: evict and blocklist the user too (section 5) |
| `ceph config generate-minimal-conf > ceph.conf` | A `ceph.conf` for machines, with the cluster ID and monitor addresses; it contains no key |
| `ceph orch client-keyring set client.USER label:LABEL` | cephadm keeps that keyring and `ceph.conf` up to date on the machines with that label |
| `ceph --id USER -s` | Test an identity |
| `ceph osd blocklist ls` | Addresses that are currently blocked. Unblock one with `ceph osd blocklist rm ADDR` |
| `ceph config set global ms_cluster_mode secure` | Encrypt traffic between Ceph services (msgr2). For the machines using Ceph: `ms_service_mode`, `ms_client_mode` |
| `ceph dashboard ac-user-create USER -i pw.txt administrator` | A dashboard login with a role; the password is read from a file |

## 9. Every layer must say yes

*Ceph Overview* section 14. A request only works if all six layers allow it, like passing six checkpoints in a row:

| # | Layer | Question |
|---:|---|---|
| 1 | Network | Can the machine reach the monitors on 3300 / 6789 and the other services on 6800–7568? |
| 2 | CephX login (authentication) | Are the identity and key valid? |
| 3 | CephX permission (authorization) | Do the caps allow this request? |
| 4 | Linux file permissions (POSIX) | Owner, permission bits, ACL, size limit, fsGroup ([[cephfs-mounting-and-permissions_en#5. Permissions on a mounted CephFS\|III-E-11 permissions]]) |
| 5 | Kubernetes RBAC | Who may read Secrets and create PVCs? |
| 6 | PVC / Pod rules | Namespace, binding, securityContext |

Three points from the bottom of the poster:

- **CephX identifies machines and programs, not people:** everyone on one machine, or using one StorageClass, shares one identity. How people map to UIDs on CephFS, and why CephX keys must stay in trusted components, is in [[identity-across-kubernetes-hpc-cephfs_en#7. CephFS and shared home directories|VI-I-03 Identity Across Kubernetes, HPC and CephFS]].
- **CephX doesn't encrypt your data;** msgr2 secure mode does that.
- **RWX is a Kubernetes access mode, not a CephX cap.**
