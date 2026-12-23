---
title: "III-E-14 Ceph CSI on K8s"
permalink: ceph/ceph_csi_on_kubernetes_en
---

[[ceph-csi-on-kubernetes_zh|III-E-14 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

Kubernetes runs programs in containers (grouped into **Pods**), and those programs often need storage that outlives them. The **Ceph CSI** drivers are the plug-in that lets Kubernetes create Ceph storage by itself, whenever it's asked.

An app asks for storage with a **PVC** (a request: "I need 10 GiB"). The PVC names a **StorageClass** (a menu entry that says which kind of storage). The driver then creates a CephFS subvolume or an RBD image and attaches it to the Pod. The chain is **PVC → StorageClass → ClientProfile + Secret → a CephFS subvolume**, and the rule is one PVC = one subvolume (or one image).

This page compares CSI with mounting by hand, shows how the Kubernetes and Ceph pieces link up, who holds which password, the ten steps from request to running Pod, the StorageClass settings and the two ways to configure it. It follows panels ⑪–⑮ on page 2 of *Ceph at a glance* and sections 10–13 of the *Ceph Overview* poster. PVs, PVCs and StorageClasses in general are explained in [[k8s-volumes-and-persistent-storage_en#2. PersistentVolumes, claims and StorageClasses|III-C-13 Kubernetes Volumes]].

![III-E-08 Ceph Overview poster, sections 10–13: Kubernetes CSI](ceph_storage.svg)

Panels ⑪–⑮ are on page 2 of the *Ceph at a glance* PDF:

![[ceph_structure.pdf|III-E-03 ceph_structure.pdf]]

## 1. Manual mount vs Ceph CSI

Panel ⑪ answers the same questions for both ways:

| | Manual mount ([[cephfs-mounting-and-permissions_en\|III-E-11 panel ⑨]]) | Ceph CSI (panel ⑫) |
|---|---|---|
| Which cluster? | `ceph.conf` on the machine | CephConnection (monitor addresses) |
| Which Ceph user? | `client.bb` + its keyring | Secret (`userID` + `userKey`) |
| What is allowed? | Caps, for example from `ceph fs authorize` | The caps of the CSI user; they must cover the subvolume group |
| What is mounted? | A CephFS path, for example `/filebb` | A subvolume `csi-vol-<UUID>` (panel ⑬) |
| Who mounts it? | You: `mount`, `ceph-fuse`, `/etc/fstab` | The CSI driver, on the worker machine (node), when a Pod starts |

## 2. How the objects link

Panel ⑫: `clusterID` says **where** (which cluster), the Secret says **who** (which Ceph user) and the caps say **what is allowed**.

```mermaid
flowchart LR
    PVC["PVC<br/>a request for storage"] -->|storageClassName| SC["StorageClass<br/>recipe for creating volumes<br/>fsName: labfs"]
    SC -->|"clusterID (where)"| CP["ClientProfile<br/>which connection and which<br/>subvolume group"]
    CP --> CC["CephConnection<br/>which Ceph cluster (MON addresses)"]
    SC -->|"secrets (who)"| S["Secret<br/>userID + userKey"]
    S --> ID["Ceph identity + caps<br/>what the driver may do (lives in Ceph)"]
```

Key points:

- **`clusterID` is simply the ClientProfile's name.** It isn't a generated ID, and it isn't the Ceph user. Find it with `kubectl get clientprofiles -n NAMESPACE`.
- **The Ceph user is in the Secret** (`userID` and `userKey`).
- **`…-secret-namespace` is a Kubernetes namespace,** not a Ceph/RADOS namespace; the word means different things in the two systems ([[ceph-data-placement_en#7. Namespaces vs placement groups|III-E-05 panel ⑧]]).
- **The ClientProfile and the caps must agree:** the Ceph user needs access to the subvolume group named in the ClientProfile.

## 3. Who holds what

*Ceph Overview* section 10. The step numbers refer to the ten steps in section 4:

| Where | Component | Holds or does |
|---|---|---|
| Kubernetes API | StorageClass | `clusterID`, pool / `fsName`, which Secrets to use (steps 3–5) |
| Kubernetes API | Secret | `userID` + `userKey` = the CephX login |
| Kubernetes API | CephConnection + ClientProfile | the list of monitors, the subvolume group (or a ConfigMap) |
| Kubernetes API | PVC → PV | the request → the volume actually created (steps 6–7) |
| Kubernetes API | Pod | uses the PVC, **never sees the key** |
| CSI controller (a Deployment) | Helper containers (sidecars): provisioner, resizer, attacher, snapshotter | read the Secret, call the plugin |
| CSI controller (a Deployment) | Ceph-CSI plugin | logs in to Ceph with CephX: creates, resizes, snapshots, deletes; logs in at the MON (4), creates through the MGR (5) |
| Worker node (its kernel logs in with CephX) | kubelet | reads the node-stage Secret |
| Worker node | CSI node plugin | mounts or maps the volume (8) |
| Worker node | App Pod | no key, no CephX; just reads and writes (10) |
| Ceph cluster | MON · MGR · MDS · OSD | login, tickets, maps · creates the subvolume · checks the path in the caps · data, images, journal |

So one PVC becomes: for CephFS, a subvolume `/volumes/csi/csi-vol-…` with a limit equal to the PVC size; for RBD, an image `csi-vol-…` in the pool, as big as the PVC.

## 4. The CSI lifecycle in ten steps

*Ceph Overview* section 11:

| # | Phase | Step | Detail |
|---:|---|---|---|
| 1 | Create (controller) | Ceph admin | creates the Ceph user and its caps in the monitor database |
| 2 | Create | Kubernetes admin | puts the key in a Secret and the monitor list in the CSI configuration |
| 3 | Create | User creates a PVC | it only names a StorageClass |
| 4 | Create | Provisioner logs in | the helper container reads the Secret (allowed by RBAC); the plugin logs in with CephX |
| 5 | Create | Ceph creates the volume | a subvolume or an image; the PV is linked (bound) to the PVC |
| 6 | Mount (node) | User creates a Pod | the scheduler picks a node that runs the node plugin |
| 7 | Mount | kubelet calls the plugin | hands over the node-stage Secret with the call |
| 8 | Mount | Node logs in and mounts | CephX; the MDS checks the path, the OSDs check the pool |
| 9 | Mount | Into the container | mounted on the node first, then made visible inside the Pod (bind mount) |
| 10 | Mount | Pod reads and writes | the kernel talks to the MDS and OSDs directly; CSI and the monitors aren't involved |

## 5. How a CephFS volume is created

Panel ⑬, from PVC to CephFS subvolume:

1. You create a PVC that asks the StorageClass for, say, 10 GiB.
2. The CSI driver reads `clusterID` and finds the ClientProfile, which says which cluster and which subvolume group.
3. Logging in as the user in the Secret, the driver creates a subvolume `csi-vol-<UUID>` in that group.
4. The driver sets a size limit equal to the size requested.
5. Kubernetes creates a PV (`pvc-<UID>`) and links it to the PVC.
6. When a Pod uses the PVC, the driver mounts the subvolume into the Pod.

```text
labfs                       the CephFS file system
└── /volumes/csi/           subvolume group (from the ClientProfile)
    ├── csi-vol-1a2b…/      subvolume ← PVC "app-data"
    └── csi-vol-4d5e…/      subvolume ← PVC "logs"
```

- **One PVC = one subvolume.**
- One Pod can use several PVCs.
- Several Pods can share one PVC (CephFS `ReadWriteMany`), and then they share the same subvolume.
- Deleting a PVC with `reclaimPolicy: Delete` deletes its subvolume, and the data with it.

Subvolumes themselves are described in [[cephfs-structure-and-subvolumes_en#5. Subvolumes, snapshots and quotas|III-E-10 CephFS subvolumes]].

## 6. CephFS and RBD through CSI

*Ceph Overview* section 12:

| | CephFS driver | RBD driver |
|---|---|---|
| PVC becomes | A subvolume in group `csi`, with a size limit | An image `csi-vol-…` in the pool |
| Created by | The MGR volumes module | The CSI controller (librbd) |
| Access mode | RWX: shared by many nodes | RWO: one node at a time |
| On the node | `mount -t ceph`, or ceph-fuse | `rbd map` → `mkfs` → `mount` |
| Caps the Ceph user needs | `mgr rw` · `mds rws` on the group · `osd` | `profile rbd` on one pool |

The two CSI users are `client.k8s-cephfs` and `client.k8s-rbd` in [[ceph-access-control-and-cephx_en#6. Identities and their caps|III-E-07 identities and their caps]].

## 7. StorageClass attributes

Panel ⑭, what goes into the StorageClass for `cephfs.csi.ceph.com`:

| Attribute | Needed? | Meaning |
|---|---|---|
| *top-level fields* | | |
| `provisioner` | Yes | The CSI driver, for example `cephfs.csi.ceph.com` |
| `reclaimPolicy` | Optional (default `Delete`) | `Delete` removes the data when the PVC is deleted; `Retain` keeps it |
| `allowVolumeExpansion` | Optional (default `false`) | Lets PVCs be made bigger later |
| `volumeBindingMode` | Optional (default `Immediate`) | When the volume gets created |
| `mountOptions` | Optional | Extra mount options |
| *under `parameters:`* | | |
| `clusterID` | Yes | Name of the ClientProfile |
| `fsName` | Yes | The CephFS file system, for example `labfs` |
| `pool` | Optional | A particular data pool |
| `provisioner-secret-name`, `provisioner-secret-namespace` | Yes | The user that creates and deletes volumes |
| `node-stage-secret-name`, `node-stage-secret-namespace` | Yes | The user the node uses to mount volumes |
| `controller-expand-secret-name`, `controller-expand-secret-namespace` | If resizing is on | The user that resizes volumes |

The Secret settings are written with the prefix `csi.storage.k8s.io/`, for example `csi.storage.k8s.io/provisioner-secret-name`. The `-namespace` settings name a Kubernetes namespace.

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
| **Operator** (what the Ceph-CSI project recommends) | `clusterID` = ClientProfile name → CephConnection → monitor list |
| **Helm charts or plain manifests** (being phased out by the project) | `clusterID` = an entry in the `ceph-csi-config` ConfigMap, usually the cluster's FSID |

**Never mix the two.** What's the same in both: the Secret with `userID` + `userKey`, and the caps in the monitor database.

## 9. Commands

Panel ⑮, commands on the Ceph side and the Kubernetes side (mounting by hand is in [[cephfs-mounting-and-permissions_en#2. What can be mounted|III-E-11 CephFS mounting]]):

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
