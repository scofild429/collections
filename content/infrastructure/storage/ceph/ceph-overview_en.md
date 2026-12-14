---
title: "III.E.01 Ceph Overview"
permalink: ceph/ceph_overview_en
---

[[ceph-overview_zh|III.E.01 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]]

Ceph is a distributed storage system that offers block devices (RBD), a shared file system (CephFS) and S3 object storage (RGW) on top of one object store, RADOS. This note gives the big picture: the three front ends, the daemons and who talks to whom, the three posters in this folder and how to read them, and the order in which to read the other Ceph notes.

![III.E.08 Ceph Overview poster, sections 01–14: storage foundations, architecture, access and Kubernetes CSI](ceph_storage.svg)

## 1. One cluster, three front ends

Section 04 of the *Ceph Overview* poster draws the architecture as four layers: **clients → access interfaces → RADOS pools and placement groups → OSDs**.

```mermaid
flowchart TD
    C1["S3 / Swift applications"] -->|HTTPS| RGW["RGW · RADOS Gateway"]
    C2["VMs / databases"] --> RBD["RBD · RADOS Block Device"]
    C3["Kubernetes CSI"] --> RBD
    C3 --> FS["CephFS · POSIX file system"]
    C4["POSIX / HPC clients"] --> FS
    FS <-->|metadata| MDS["MDS (CephFS only)"]
    RGW --> P["RADOS pools → placement groups"]
    RBD --> P
    FS -->|file data| P
    MDS -->|journal + metadata| P
    P -->|CRUSH| O["OSDs: BlueStore on SSD / HDD / NVMe"]
    MON["MON quorum: maps + CephX"] -.-> C1
    MON -.-> FS
```

| Front end | What it is | Daemons | Clients |
|---|---|---|---|
| **RBD**, block devices | Thin-provisioned images made of 4 MiB objects; images and virtual disks through librbd or kernel krbd; block I/O goes straight to the OSDs | MON + OSD only; rbd-mirror for DR | krbd, librbd (QEMU), rbd-nbd, CSI |
| **CephFS**, shared file system | Files, directories, subvolumes; one metadata pool plus one or more data pools; metadata ↔ MDS, file data straight to the OSDs | An active MDS and at least one standby | Kernel mount, ceph-fuse, NFS, CSI |
| **RGW**, S3 object storage | Stateless HTTP gateways in front of RADOS pools, using librados; buckets and users live in the pools of a zone; multisite: realm, then zonegroup, then zone | RGW | S3 / Swift over HTTP; external S3 clients never contact the MON |

The three front ends also have **three separate identity systems**: CephX `client.NAME` + caps (CLI, RBD, CephFS); RGW users + S3 keys (object storage only); Dashboard users + roles (web UI and REST API). CephX is explained in [[ceph-access-control-and-cephx_en|III.E.07 Access Control and CephX]], RGW users in [[ceph-rgw-and-rados_en|III.E.13 RGW and RADOS]].

## 2. The daemons

The top of the *Ceph administration* sheet ("Control plane") shows who you talk to and what each daemon manages. The administrator uses the `ceph` CLI or the dashboard, which needs `ceph.conf` (MON addresses) and a keyring (`client.admin`): `ceph …` asks a MON first, `ceph orch …` goes to the MGR, and `sudo cephadm …` acts on one host.

| Daemon | Role | Commands |
|---|---|---|
| **MON**, cluster authority | A quorum keeps the authoritative cluster maps (OSDMap: pools, `pg_num`, replica size, OSD up/in; CRUSH map: hosts, racks, rules; MONMap, FSMap, MGRMap), the central config database and all CephX keys and tickets. Ports 3300 / 6789. **Not in the I/O data path.** | `ceph mon`, `ceph auth`, `ceph config` |
| **MGR**, management modules | Orchestrator, balancer, PG autoscaler, dashboard, metrics, and the volumes module that manages CephFS subvolumes | `ceph mgr`, `ceph orch`, `ceph balancer` |
| **cephadm**, deploys daemons | An MGR module that reaches hosts by SSH and runs every daemon in a container; deploys, restarts and upgrades | `cephadm shell`, `ls`, `logs`, `enter` |
| **OSD**, one per disk | Stores objects in BlueStore; replicates, recovers, scrubs | `ceph osd` |
| **MDS**, CephFS only | File-system metadata (inodes, paths, permissions, inode capabilities); its journal and metadata are stored in the CephFS metadata pool; one active + standby per file system; enforces mds caps and POSIX permissions. RBD and RGW do not use it. | `ceph fs`, `ceph mds` |
| **RGW**, S3 and Swift | Stateless HTTP gateways; scale out behind a load balancer | `radosgw-admin` |
| Helpers | NFS, rbd-mirror, crash, ingress, Prometheus, Grafana, alerts | `ceph orch apply …` |

Every client first logs in at a MON and fetches the maps, then talks **directly** to the MGR, MDS or OSDs; the MON is never in the data path ([[ceph-access-control-and-cephx_en#4. Who talks to which daemon|III.E.07 who talks to which daemon]]). How an object finds its OSDs is in [[ceph-data-placement_en|III.E.05 Data Placement]].

## 3. The three posters

| Poster | Files | Contents |
|---|---|---|
| **Ceph at a glance** | `ceph_structure.svg` (page 1), [[ceph_structure.pdf\|III.E.03 ceph_structure.pdf]] (pages 1 and 2) | Page 1: panels ① data path, ② three views of CephFS, ③ replicated vs erasure coding, ④ one host down, ⑦ access control. Page 2: ⑤ CephFS on the backend, ⑥ failure and recovery, ⑧ namespace vs PG, ⑨ mounting, ⑩ permissions, ⑪–⑭ Ceph CSI, ⑮ command reference |
| **Ceph Overview** | `ceph_storage.svg`, [[ceph_storage.pdf\|III.E.09 ceph_storage.pdf]] | Page 1: sections 01–05, storage foundations and architecture. Page 2: sections 06–14, access, CephX and Kubernetes CSI |
| **Ceph administration** | `ceph_commands.svg`, [[ceph_commands.pdf\|III.E.16 ceph_commands.pdf]] | Page 1: sections 01–08, cluster core and data placement, with state tables. Page 2: sections 09–16, storage services, security and operations, plus four runbooks |

![III.E.02 Ceph at a glance, page 1: panels ①–④ and ⑦](ceph_structure.svg)

The SVG of *Ceph at a glance* shows only page 1 (page 2 sits outside its visible area); page 2 is visible in the PDF:

![[ceph_structure.pdf|III.E.03 ceph_structure.pdf]]

**How to read the administration sheet.** Each row is *command · what it does · tip or caution*. `UPPERCASE` = put your value. An orange bar marks a command that changes cluster state, a red one a command that destroys data. Placeholders: `H` host · `N` OSD id · `FS` file system · `POOL` pool · `IMG` image · `SUB` subvolume · `PGID` placement group such as `2.1f` · `USER` identity name without the `client.` prefix · `FSID` cluster UUID. The sheet is written for cephadm-managed clusters, Reef (18) and newer. Syntax drifts between releases, so confirm with `COMMAND --help`. Sources: docs.ceph.com (cephadm, RADOS, CephFS, RBD, RGW).

![III.E.15 Ceph administration sheet, sections 01–16 and runbooks](ceph_commands.svg)

**Defaults and example names used on the posters.** Object size 4 MB · replicated size 3 / min_size 2 · EC min_size k+1 · OSD down → out after 600 s (`mon_osd_down_out_interval`) · target ≈ 100 PGs per OSD. File systems `labfs` / `cephfs` · pool `labpool` · namespace `team1` · Ceph users `client.bb`, `client.csi-cephfs` · Linux user `aa`.

## 4. Where each panel is explained

| Panel or section | Note |
|---|---|
| *Overview* 01, 02, 03, 05 | [[ceph-storage-foundations_en\|III.E.04 Storage Foundations]] |
| *Overview* 04; *administration* control plane | this note |
| *At a glance* ①, ③, ⑧; *administration* data path | [[ceph-data-placement_en\|III.E.05 Data Placement]] |
| *At a glance* ④, ⑥; *administration* state tables | [[ceph-failure-and-recovery_en\|III.E.06 Failure and Recovery]] |
| *At a glance* ⑦; *Overview* 06, 07, 08, 09 A, 14; *administration* 14 | [[ceph-access-control-and-cephx_en\|III.E.07 Access Control and CephX]] |
| *At a glance* ②, ⑤; *administration* 09, 10 | [[cephfs-structure-and-subvolumes_en\|III.E.10 CephFS Structure and Subvolumes]] |
| *At a glance* ⑨, ⑩, ⑮ (mounting); *Overview* 09 B | [[cephfs-mounting-and-permissions_en\|III.E.11 CephFS Mounting and Permissions]] |
| *Administration* 11, 12 | [[ceph-rbd-block-devices_en\|III.E.12 RBD Block Devices]] |
| *Administration* 13 | [[ceph-rgw-and-rados_en\|III.E.13 RGW and RADOS]] |
| *At a glance* ⑪–⑮; *Overview* 10–13 | [[ceph-csi-on-kubernetes_en\|III.E.14 Ceph CSI on Kubernetes]] |
| *Administration* 01–04, 15, 16; two runbooks | [[ceph-cluster-operations_en\|III.E.17 Cluster Operations]] |
| *Administration* 05–08; two runbooks | [[ceph-osd-pool-and-pg-administration_en\|III.E.18 OSD, Pool and PG Administration]] |

## 5. Reading order

1. [[ceph-storage-foundations_en|III.E.04 Storage Foundations]]: where Ceph sits among storage stacks, local backends and shared file systems.
2. [[ceph-data-placement_en|III.E.05 Data Placement]]: objects, pools, placement groups, CRUSH and OSDs.
3. [[ceph-failure-and-recovery_en|III.E.06 Failure and Recovery]]: what happens when disks or hosts fail.
4. [[ceph-access-control-and-cephx_en|III.E.07 Access Control and CephX]]: identities, caps and the login protocol.
5. [[cephfs-structure-and-subvolumes_en|III.E.10 CephFS Structure and Subvolumes]] and [[cephfs-mounting-and-permissions_en|III.E.11 CephFS Mounting and Permissions]]: the shared file system.
6. [[ceph-rbd-block-devices_en|III.E.12 RBD Block Devices]] and [[ceph-rgw-and-rados_en|III.E.13 RGW and RADOS]]: the other two front ends.
7. [[ceph-csi-on-kubernetes_en|III.E.14 Ceph CSI on Kubernetes]]: CephFS and RBD volumes for Pods.
8. [[ceph-cluster-operations_en|III.E.17 Cluster Operations]] and [[ceph-osd-pool-and-pg-administration_en|III.E.18 OSD, Pool and PG Administration]]: running the cluster day to day.

PVs, PVCs and StorageClasses in general, the Kubernetes side that Ceph CSI plugs into, are explained in [[k8s-volumes-and-persistent-storage_en|III.C.13 Volumes and Persistent Storage]]. How one person's identity becomes a UID/GID on CephFS across Linux, Slurm and Kubernetes is covered in [[identity-across-kubernetes-hpc-cephfs_en#7. CephFS and shared home directories|VI.I.03 Identity Across Kubernetes, HPC and CephFS]]. How CephFS compares with the parallel file systems usually used for HPC scratch (Lustre, IBM Storage Scale, BeeGFS) is in [[hpc-parallel-file-systems_en#7. Comparison|II.D.02 Parallel and Distributed File Systems, section 7]].
