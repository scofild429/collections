---
title: "Ceph Overview"
---

# Ceph Overview

中文版：[[Ceph_Overview_ZH]]

Ceph is a distributed storage system that offers block devices (RBD), a shared file system (CephFS) and S3 object storage (RGW) on top of one object store, RADOS. This note gives the big picture: the three front ends, the daemons and who talks to whom, the three posters in this folder and how to read them, and the order in which to read the other Ceph notes.

![Ceph Overview poster, sections 01–14: storage foundations, architecture, access and Kubernetes CSI](Ceph_Storage.svg)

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

The three front ends also have **three separate identity systems**: CephX `client.NAME` + caps (CLI, RBD, CephFS); RGW users + S3 keys (object storage only); Dashboard users + roles (web UI and REST API). CephX is explained in [[Ceph_Access_Control_and_CephX_EN|Access Control and CephX]], RGW users in [[Ceph_RGW_and_RADOS_EN|RGW and RADOS]].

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

Every client first logs in at a MON and fetches the maps, then talks **directly** to the MGR, MDS or OSDs; the MON is never in the data path ([[Ceph_Access_Control_and_CephX_EN#4. Who talks to which daemon|who talks to which daemon]]). How an object finds its OSDs is in [[Ceph_Data_Placement_EN|Data Placement]].

## 3. The three posters

| Poster | Files | Contents |
|---|---|---|
| **Ceph at a glance** | `Ceph_Structure.svg` (page 1), [[Ceph_Structure.pdf]] (pages 1 and 2) | Page 1: panels ① data path, ② three views of CephFS, ③ replicated vs erasure coding, ④ one host down, ⑦ access control. Page 2: ⑤ CephFS on the backend, ⑥ failure and recovery, ⑧ namespace vs PG, ⑨ mounting, ⑩ permissions, ⑪–⑭ Ceph CSI, ⑮ command reference |
| **Ceph Overview** | `Ceph_Storage.svg`, [[Ceph_Storage.pdf]] | Page 1: sections 01–05, storage foundations and architecture. Page 2: sections 06–14, access, CephX and Kubernetes CSI |
| **Ceph administration** | `Ceph_Commands.svg`, [[Ceph_Commands.pdf]] | Page 1: sections 01–08, cluster core and data placement, with state tables. Page 2: sections 09–16, storage services, security and operations, plus four runbooks |

![Ceph at a glance, page 1: panels ①–④ and ⑦](Ceph_Structure.svg)

The SVG of *Ceph at a glance* shows only page 1 (page 2 sits outside its visible area); page 2 is visible in the PDF:

![[Ceph_Structure.pdf]]

**How to read the administration sheet.** Each row is *command · what it does · tip or caution*. `UPPERCASE` = put your value. An orange bar marks a command that changes cluster state, a red one a command that destroys data. Placeholders: `H` host · `N` OSD id · `FS` file system · `POOL` pool · `IMG` image · `SUB` subvolume · `PGID` placement group such as `2.1f` · `USER` identity name without the `client.` prefix · `FSID` cluster UUID. The sheet is written for cephadm-managed clusters, Reef (18) and newer. Syntax drifts between releases, so confirm with `COMMAND --help`. Sources: docs.ceph.com (cephadm, RADOS, CephFS, RBD, RGW).

![Ceph administration sheet, sections 01–16 and runbooks](Ceph_Commands.svg)

**Defaults and example names used on the posters.** Object size 4 MB · replicated size 3 / min_size 2 · EC min_size k+1 · OSD down → out after 600 s (`mon_osd_down_out_interval`) · target ≈ 100 PGs per OSD. File systems `labfs` / `cephfs` · pool `labpool` · namespace `team1` · Ceph users `client.bb`, `client.csi-cephfs` · Linux user `aa`.

## 4. Where each panel is explained

| Panel or section | Note |
|---|---|
| *Overview* 01, 02, 03, 05 | [[Ceph_Storage_Foundations_EN\|Storage Foundations]] |
| *Overview* 04; *administration* control plane | this note |
| *At a glance* ①, ③, ⑧; *administration* data path | [[Ceph_Data_Placement_EN\|Data Placement]] |
| *At a glance* ④, ⑥; *administration* state tables | [[Ceph_Failure_and_Recovery_EN\|Failure and Recovery]] |
| *At a glance* ⑦; *Overview* 06, 07, 08, 09 A, 14; *administration* 14 | [[Ceph_Access_Control_and_CephX_EN\|Access Control and CephX]] |
| *At a glance* ②, ⑤; *administration* 09, 10 | [[CephFS_Structure_and_Subvolumes_EN\|CephFS Structure and Subvolumes]] |
| *At a glance* ⑨, ⑩, ⑮ (mounting); *Overview* 09 B | [[CephFS_Mounting_and_Permissions_EN\|CephFS Mounting and Permissions]] |
| *Administration* 11, 12 | [[Ceph_RBD_Block_Devices_EN\|RBD Block Devices]] |
| *Administration* 13 | [[Ceph_RGW_and_RADOS_EN\|RGW and RADOS]] |
| *At a glance* ⑪–⑮; *Overview* 10–13 | [[Ceph_CSI_on_Kubernetes_EN\|Ceph CSI on Kubernetes]] |
| *Administration* 01–04, 15, 16; two runbooks | [[Ceph_Cluster_Operations_EN\|Cluster Operations]] |
| *Administration* 05–08; two runbooks | [[Ceph_OSD_Pool_and_PG_Administration_EN\|OSD, Pool and PG Administration]] |

## 5. Reading order

1. [[Ceph_Storage_Foundations_EN|Storage Foundations]]: where Ceph sits among storage stacks, local backends and shared file systems.
2. [[Ceph_Data_Placement_EN|Data Placement]]: objects, pools, placement groups, CRUSH and OSDs.
3. [[Ceph_Failure_and_Recovery_EN|Failure and Recovery]]: what happens when disks or hosts fail.
4. [[Ceph_Access_Control_and_CephX_EN|Access Control and CephX]]: identities, caps and the login protocol.
5. [[CephFS_Structure_and_Subvolumes_EN|CephFS Structure and Subvolumes]] and [[CephFS_Mounting_and_Permissions_EN|CephFS Mounting and Permissions]]: the shared file system.
6. [[Ceph_RBD_Block_Devices_EN|RBD Block Devices]] and [[Ceph_RGW_and_RADOS_EN|RGW and RADOS]]: the other two front ends.
7. [[Ceph_CSI_on_Kubernetes_EN|Ceph CSI on Kubernetes]]: CephFS and RBD volumes for Pods.
8. [[Ceph_Cluster_Operations_EN|Cluster Operations]] and [[Ceph_OSD_Pool_and_PG_Administration_EN|OSD, Pool and PG Administration]]: running the cluster day to day.

PVs, PVCs and StorageClasses in general, the Kubernetes side that Ceph CSI plugs into, are explained in [[K8s_Volumes_and_Persistent_Storage_EN|Volumes and Persistent Storage]]. How one person's identity becomes a UID/GID on CephFS across Linux, Slurm and Kubernetes is covered in [[Identity_Across_Kubernetes_HPC_CephFS_EN#7. CephFS and shared home directories|Identity Across Kubernetes, HPC and CephFS]]. How CephFS compares with the parallel file systems usually used for HPC scratch (Lustre, IBM Storage Scale, BeeGFS) is in [[HPC_Parallel_File_Systems_EN#7. Comparison|Parallel and Distributed File Systems, section 7]].
