---
title: "III.E.14 Ceph CSI on Kubernetes"
permalink: ceph/ceph_csi_on_kubernetes_en
---

[[ceph-csi-on-kubernetes_zh|III.E.14 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

The Ceph CSI drivers let Kubernetes create CephFS and RBD volumes on demand: a PVC names a StorageClass, and the driver turns it into a CephFS subvolume or an RBD image and mounts it into the Pod. The chain is **PVC → StorageClass → ClientProfile + Secret → a CephFS subvolume**, and the rule is one PVC = one subvolume (or image). This note compares CSI with a manual mount, shows how the Kubernetes and Ceph objects link, who holds which credential, the ten-step lifecycle, the StorageClass attributes and the two configuration styles. It follows panels ⑪–⑮ on page 2 of *Ceph at a glance* and sections 10–13 of the *Ceph Overview* poster. PVs, PVCs and StorageClasses in general are explained in [[k8s-volumes-and-persistent-storage_en#2. PersistentVolumes, claims and StorageClasses|III.C.13 Kubernetes Volumes]].

![III.E.08 Ceph Overview poster, sections 10–13: Kubernetes CSI](ceph_storage.svg)

Panels ⑪–⑮ are on page 2 of the *Ceph at a glance* PDF:

![[ceph_structure.pdf|III.E.03 ceph_structure.pdf]]

## 1. Manual mount vs Ceph CSI

Panel ⑪ answers the same questions in two places:

| | Manual mount ([[cephfs-mounting-and-permissions_en\|III.E.11 panel ⑨]]) | Ceph CSI (panel ⑫) |
|---|---|---|
| Which cluster? | `ceph.conf` on the client | CephConnection (monitor addresses) |
| Which Ceph user? | `client.bb` + its keyring | Secret (`userID` + `userKey`) |
| What is allowed? | Caps, e.g. from `ceph fs authorize` | Caps of the CSI identity; must cover the subvolume group |
| What is mounted? | A CephFS path, e.g. `/filebb` | A subvolume `csi-vol-<UUID>` (panel ⑬) |
| Who mounts it? | You: `mount`, `ceph-fuse`, `/etc/fstab` | The CSI driver, on the node, when a Pod starts |

## 2. How the objects link

Panel ⑫: `clusterID` says **where**, the Secret says **who**, and the caps say **what is allowed**.

```mermaid
flowchart LR
    PVC["PVC<br/>a request for storage"] -->|storageClassName| SC["StorageClass<br/>recipe for creating volumes<br/>fsName: labfs"]
    SC -->|"clusterID (where)"| CP["ClientProfile<br/>which connection and which<br/>subvolume group"]
    CP --> CC["CephConnection<br/>which Ceph cluster (MON addresses)"]
    SC -->|"secrets (who)"| S["Secret<br/>userID + userKey"]
    S --> ID["Ceph identity + caps<br/>what the driver may do (lives in Ceph)"]
```

Key points:

- **`clusterID` = the ClientProfile's name.** It is not a generated ID and not the Ceph user. Find it with `kubectl get clientprofiles -n NAMESPACE`.
- **The Ceph user is in the Secret** (`userID` and `userKey`).
- **`…-secret-namespace` is a Kubernetes namespace,** not a Ceph/RADOS namespace ([[ceph-data-placement_en#7. Namespaces vs placement groups|III.E.05 panel ⑧]]).
- **The ClientProfile and the caps must match:** the identity needs access to the subvolume group named in the ClientProfile.

## 3. Who holds what

*Ceph Overview* section 10 (the circled numbers are steps of the lifecycle in section 4):

| Where | Component | Holds or does |
|---|---|---|
| Kubernetes API | StorageClass | `clusterID`, pool / `fsName`, Secret references (steps 3–5) |
| Kubernetes API | Secret | `userID` + `userKey` = the CephX credential |
| Kubernetes API | CephConnection + ClientProfile | MON list, subvolume group (or a ConfigMap) |
| Kubernetes API | PVC → PV | request → provisioned volume (steps 6–7) |
| Kubernetes API | Pod | uses the PVC, **never sees the key** |
| CSI controller (Deployment) | Sidecars: provisioner, resizer, attacher, snapshotter | read the Secret, call the plugin |
| CSI controller (Deployment) | Ceph-CSI plugin | the CephX client: create, resize, snapshot, delete; logs in at the MON (4), creates via the MGR (5) |
| Worker node (its kernel is the CephX client) | kubelet | reads the node-stage Secret |
| Worker node | CSI node plugin | mounts / maps (8) |
| Worker node | App Pod | no key, no CephX; I/O (10) |
| Ceph cluster | MON · MGR · MDS · OSD | login, tickets, maps · creates the subvolume · checks the path caps · data, images, journal |

One PVC becomes: for CephFS, a subvolume `/volumes/csi/csi-vol-…` with quota = PVC size; for RBD, an image `csi-vol-…` in the pool with image size = PVC size.

## 4. The CSI lifecycle in ten steps

*Ceph Overview* section 11:

| # | Phase | Step | Detail |
|---:|---|---|---|
| 1 | Provision (controller) | Ceph admin | creates identity + caps in the MON database |
| 2 | Provision | Kubernetes admin | key → Secret; MON list → CSI configuration |
| 3 | Provision | User creates a PVC | it only names a StorageClass |
| 4 | Provision | Provisioner logs in | the sidecar reads the Secret (RBAC); the plugin does CephX |
| 5 | Provision | Ceph creates the volume | subvolume or image; the PV is bound to the PVC |
| 6 | Mount (node) | User creates a Pod | the scheduler picks a node with the node plugin |
| 7 | Mount | kubelet calls the plugin | passes the node-stage Secret with the call |
| 8 | Mount | Node logs in and mounts | CephX; the MDS checks the path, the OSDs the pool |
| 9 | Mount | Into the container | staged on the host, bind-mounted into the Pod |
| 10 | Mount | Pod I/O | kernel ↔ MDS + OSDs directly; no CSI, no MON |

## 5. How a CephFS volume is created

Panel ⑬, from PVC to CephFS subvolume:

1. You create a PVC that asks for, say, 10 GiB from the StorageClass.
2. The CSI driver reads `clusterID` and finds the ClientProfile, which gives the cluster and the subvolume group.
3. Using the identity from the Secret, the driver creates a subvolume `csi-vol-<UUID>` in that group.
4. The driver sets a quota equal to the requested size.
5. Kubernetes creates a PV (`pvc-<UID>`) and binds it to the PVC.
6. When a Pod uses the PVC, the driver mounts the subvolume into the Pod.

```text
labfs                       the CephFS file system
└── /volumes/csi/           subvolume group (from the ClientProfile)
    ├── csi-vol-1a2b…/      subvolume ← PVC "app-data"
    └── csi-vol-4d5e…/      subvolume ← PVC "logs"
```

- **One PVC = one subvolume.**
- One Pod can use several PVCs.
- Several Pods can share one PVC (CephFS `ReadWriteMany`) and then share the same subvolume.
- Deleting a PVC with `reclaimPolicy: Delete` deletes its subvolume.

Subvolumes themselves are described in [[cephfs-structure-and-subvolumes_en#5. Subvolumes, snapshots and quotas|III.E.10 CephFS subvolumes]].

## 6. CephFS and RBD through CSI

*Ceph Overview* section 12:

| | CephFS driver | RBD driver |
|---|---|---|
| PVC becomes | Subvolume in group `csi`, with a quota | Image `csi-vol-…` in the pool |
| Created by | MGR volumes module | CSI controller (librbd) |
| Access mode | RWX: shared by many nodes | RWO: one node at a time |
| On the node | `mount -t ceph`, or ceph-fuse | `rbd map` → `mkfs` → `mount` |
| Identity caps | `mgr rw` · `mds rws` on the group · `osd` | `profile rbd` on one pool |

The two CSI identities are `client.k8s-cephfs` and `client.k8s-rbd` in [[ceph-access-control-and-cephx_en#6. Identities and their caps|III.E.07 identities and their caps]].

## 7. StorageClass attributes

Panel ⑭, what goes into the StorageClass for `cephfs.csi.ceph.com`:

| Attribute | Needed? | Meaning |
|---|---|---|
| *top-level fields* | | |
| `provisioner` | Yes | The CSI driver, e.g. `cephfs.csi.ceph.com` |
| `reclaimPolicy` | Optional (default `Delete`) | `Delete` removes the data when the PVC is deleted; `Retain` keeps it |
| `allowVolumeExpansion` | Optional (default `false`) | Allows PVCs to be made bigger |
| `volumeBindingMode` | Optional (default `Immediate`) | When the volume is created |
| `mountOptions` | Optional | Extra mount options |
| *under `parameters:`* | | |
| `clusterID` | Yes | Name of the ClientProfile |
| `fsName` | Yes | The CephFS file system, e.g. `labfs` |
| `pool` | Optional | A specific data pool |
| `provisioner-secret-name`, `provisioner-secret-namespace` | Yes | Identity used to create and delete volumes |
| `node-stage-secret-name`, `node-stage-secret-namespace` | Yes | Identity used on the node to mount volumes |
| `controller-expand-secret-name`, `controller-expand-secret-namespace` | If expansion is on | Identity used to resize volumes |

The secret keys are written with the prefix `csi.storage.k8s.io/`, e.g. `csi.storage.k8s.io/provisioner-secret-name`. The `-namespace` keys name a Kubernetes namespace.

Example StorageClass (panel ⑫):

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: cephfs
provisioner: cephfs.csi.ceph.com
parameters:
  clusterID: <ClientProfile name>
  fsName: labfs
  csi.storage.k8s.io/provisioner-secret-name: <secret>
  csi.storage.k8s.io/provisioner-secret-namespace: <k8s ns>
  csi.storage.k8s.io/node-stage-secret-name: <secret>
  csi.storage.k8s.io/node-stage-secret-namespace: <k8s ns>
reclaimPolicy: Delete
allowVolumeExpansion: false
```

## 8. Two configuration styles

*Ceph Overview* section 13:

| Style | How `clusterID` is resolved |
|---|---|
| **Operator** (recommended upstream) | `clusterID` = ClientProfile name → CephConnection → MON list |
| **Helm charts or raw manifests** (deprecated upstream) | `clusterID` = an entry in the `ceph-csi-config` ConfigMap, by convention the FSID |

**Never mix them.** The same in both: Secret `userID` + `userKey`; caps in the MON database.

## 9. Commands

Panel ⑮, cluster side and Kubernetes side (client-side mounting is in [[cephfs-mounting-and-permissions_en#2. What can be mounted|III.E.11 CephFS mounting]]):

```bash
# Ceph: the CSI identity
ceph auth get client.csi-cephfs

# Ceph: subvolume groups and subvolumes
ceph fs subvolumegroup create labfs csi
ceph fs subvolume ls labfs --group_name csi
ceph fs subvolume info labfs SUBVOLUME --group_name csi

# Kubernetes
kubectl get clientprofiles -A
# PVC -> its PV name
kubectl get pvc PVC -o jsonpath='{.spec.volumeName}'
# PV -> CSI attributes (subvolume name, ...)
kubectl get pv PV -o jsonpath='{.spec.csi.volumeAttributes}'
```
