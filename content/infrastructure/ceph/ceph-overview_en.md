---
title: "III-E-01 Ceph Overview"
permalink: ceph/ceph_overview_en
---

[[ceph-overview_zh|III-E-01 中文版]] · [[infrastructure/ceph/index|III-E Ceph]]

**Ceph** turns the disks of many ordinary servers into one big, self-repairing pool of storage. If a disk or a whole server dies, your data is still there, because Ceph keeps copies on other machines. On top of one underlying object store, called **RADOS**, it offers three ways to use the space: virtual disks (**RBD**), a shared file system that many machines can use at once (**CephFS**) and S3-style object storage over the web (**RGW**).

This page gives the big picture: the three ways in, the background programs (**daemons**) and who talks to whom, the three posters in this folder and how to read them, and the order in which to read the other Ceph notes.

![III-E-08 Ceph Overview poster, sections 01–14: storage foundations, architecture, access and Kubernetes CSI](ceph_storage.svg)

## 1. One cluster, three front ends

Section 04 of the *Ceph Overview* poster draws the design as four layers: **the machines using storage → the three ways in → RADOS pools and placement groups → OSDs (one per disk)**.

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
| **RBD**, virtual disks | Images made of 4 MiB objects that only use space as they fill; used through librbd or the kernel's krbd; reads and writes go straight to the OSDs | Only MON + OSD; rbd-mirror for disaster recovery | krbd, librbd (QEMU), rbd-nbd, CSI |
| **CephFS**, shared file system | Files, folders, subvolumes; one pool for the file details (metadata) plus one or more for the data; file details go through the MDS, file contents straight to the OSDs | One active MDS and at least one spare | Kernel mount, ceph-fuse, NFS, CSI |
| **RGW**, S3 object storage | Web gateways that keep nothing themselves, in front of RADOS pools, using librados; buckets and users are stored in the pools of a zone; across sites: realm, then zonegroup, then zone | RGW | S3 / Swift over HTTP; outside S3 users never talk to the MON |

The three ways in also have **three separate systems of users**: CephX `client.NAME` with its permissions (caps) for the command line, RBD and CephFS; RGW users with S3 keys, only for object storage; and dashboard users with roles for the web interface and its API. CephX is explained in [[ceph-access-control-and-cephx_en|III-E-07 Access Control and CephX]], RGW users in [[ceph-rgw-and-rados_en|III-E-13 RGW and RADOS]].

## 2. The daemons

The top of the *Ceph administration* sheet ("Control plane") shows who you talk to and what each daemon looks after. The admin uses the `ceph` command or the web dashboard, which needs `ceph.conf` (where the monitors are) and a keyring (the `client.admin` password file). `ceph …` asks a monitor first, `ceph orch …` goes to the manager (MGR), and `sudo cephadm …` acts on one machine only.

| Daemon | Role | Commands |
|---|---|---|
| **MON** (monitor), the cluster's record keeper | Keeps the official maps of the cluster, the central settings and all CephX keys and tickets. Ports 3300 / 6789 | `ceph mon`, `ceph auth`, `ceph config` |
| **MGR** (manager), add-on modules | Orchestrator, balancer, PG autoscaler, dashboard, metrics, and the volumes module that manages CephFS subvolumes | `ceph mgr`, `ceph orch`, `ceph balancer` |
| **cephadm**, installs the daemons | An MGR module that logs in to each machine over SSH and runs every daemon in a container; it installs, restarts and upgrades them | `cephadm shell`, `ls`, `logs`, `enter` |
| **OSD**, one per disk | Stores objects with BlueStore; keeps copies, repairs, checks | `ceph osd` |
| **MDS** (metadata server), CephFS only | Keeps the facts about files (inode numbers, paths, permissions, who may cache what). RBD and RGW don't use it | `ceph fs`, `ceph mds` |
| **RGW**, S3 and Swift | Web gateways that keep nothing themselves; add more behind a load balancer to handle more traffic | `radosgw-admin` |
| Helpers | NFS, rbd-mirror, crash reports, ingress, Prometheus, Grafana, alerts | `ceph orch apply …` |

**More about the monitors.** Several monitors work as a group and must agree (a **quorum**). The maps they keep are the OSDMap (pools, `pg_num`, number of copies, which OSDs are up/in), the CRUSH map (machines, racks, rules), the MONMap, the FSMap and the MGRMap. **Your data never passes through a monitor.**

**More about the MDS.** Each file system has one active MDS plus spares. Its journal and records are kept in the CephFS metadata pool. It enforces mds caps and normal file permissions.

Every machine first logs in at a monitor and fetches the maps, then talks **directly** to the MGR, MDS or OSDs; data never goes through the monitor ([[ceph-access-control-and-cephx_en#4. Who talks to which daemon|III-E-07 who talks to which daemon]]). How an object finds its OSDs is in [[ceph-data-placement_en|III-E-05 Data Placement]].

## 3. The three posters

| Poster | Files | Contents |
|---|---|---|
| **Ceph at a glance** | `ceph_structure.svg` (page 1), [[ceph_structure.pdf\|III-E-03 ceph_structure.pdf]] (pages 1 and 2) | Page 1: panels ① data path, ② three views of CephFS, ③ replicated vs erasure coding, ④ one host down, ⑦ access control. Page 2: ⑤ CephFS on the backend, ⑥ failure and recovery, ⑧ namespace vs PG, ⑨ mounting, ⑩ permissions, ⑪–⑭ Ceph CSI, ⑮ command reference |
| **Ceph Overview** | `ceph_storage.svg`, [[ceph_storage.pdf\|III-E-09 ceph_storage.pdf]] | Page 1: sections 01–05, storage foundations and architecture. Page 2: sections 06–14, access, CephX and Kubernetes CSI |
| **Ceph administration** | `ceph_commands.svg`, [[ceph_commands.pdf\|III-E-16 ceph_commands.pdf]] | Page 1: sections 01–08, cluster core and data placement, with state tables. Page 2: sections 09–16, storage services, security and operations, plus four runbooks |

![III-E-02 Ceph at a glance, page 1: panels ①–④ and ⑦](ceph_structure.svg)

The SVG of *Ceph at a glance* shows only page 1 (page 2 sits outside its visible area); page 2 is visible in the PDF:

![[ceph_structure.pdf|III-E-03 ceph_structure.pdf]]

**How to read the administration sheet.** Each row is *command · what it does · tip or warning*. An orange bar marks a command that changes the cluster, a red one a command that destroys data. `UPPERCASE` = put your own value here:

| Placeholder | Stands for |
|---|---|
| `H` | machine (host) |
| `N` | OSD number |
| `FS`, `POOL`, `IMG`, `SUB` | file system, pool, image, subvolume |
| `PGID` | placement group, such as `2.1f` |
| `USER` | user name without the `client.` prefix |
| `FSID` | the cluster's unique ID |

The sheet is written for clusters managed by cephadm, Reef (18) and newer. Command details change between versions, so check with `COMMAND --help`. Sources: docs.ceph.com (cephadm, RADOS, CephFS, RBD, RGW).

![III-E-15 Ceph administration sheet, sections 01–16 and runbooks](ceph_commands.svg)

**Defaults on the posters:**

- The object size is 4 MB.
- There are 3 copies (size 3), and at least 2 are needed to keep working (min_size 2). For erasure coding, min_size is k+1.
- A stopped OSD is taken out after 600 s (`mon_osd_down_out_interval`).
- Aim for about 100 PGs per OSD.

**Example names on the posters:** file systems `labfs` / `cephfs`, pool `labpool`, namespace `team1`, Ceph users `client.bb` and `client.csi-cephfs`, Linux user `aa`.

## 4. Where each panel is explained

| Panel or section | Note |
|---|---|
| *Overview* 01, 02, 03, 05 | [[ceph-storage-foundations_en\|III-E-04 Storage Foundations]] |
| *Overview* 04; *administration* control plane | this note |
| *At a glance* ①, ③, ⑧; *administration* data path | [[ceph-data-placement_en\|III-E-05 Data Placement]] |
| *At a glance* ④, ⑥; *administration* state tables | [[ceph-failure-and-recovery_en\|III-E-06 Failure and Recovery]] |
| *At a glance* ⑦; *Overview* 06, 07, 08, 09 A, 14; *administration* 14 | [[ceph-access-control-and-cephx_en\|III-E-07 Access Control and CephX]] |
| *At a glance* ②, ⑤; *administration* 09, 10 | [[cephfs-structure-and-subvolumes_en\|III-E-10 CephFS Structure and Subvolumes]] |
| *At a glance* ⑨, ⑩, ⑮ (mounting); *Overview* 09 B | [[cephfs-mounting-and-permissions_en\|III-E-11 CephFS Mounting and Permissions]] |
| *Administration* 11, 12 | [[ceph-rbd-block-devices_en\|III-E-12 RBD Block Devices]] |
| *Administration* 13 | [[ceph-rgw-and-rados_en\|III-E-13 RGW and RADOS]] |
| *At a glance* ⑪–⑮; *Overview* 10–13 | [[ceph-csi-on-kubernetes_en\|III-E-14 Ceph CSI on Kubernetes]] |
| *Administration* 01–04, 15, 16; two runbooks | [[ceph-cluster-operations_en\|III-E-17 Cluster Operations]] |
| *Administration* 05–08; two runbooks | [[ceph-osd-pool-and-pg-administration_en\|III-E-18 OSD, Pool and PG Administration]] |

## 5. Reading order

1. [[ceph-storage-foundations_en|III-E-04 Storage Foundations]]: where Ceph sits among other kinds of storage, single-server storage and shared file systems.
2. [[ceph-data-placement_en|III-E-05 Data Placement]]: objects, pools, placement groups, CRUSH and OSDs: how data finds its disks.
3. [[ceph-failure-and-recovery_en|III-E-06 Failure and Recovery]]: what happens when disks or machines fail.
4. [[ceph-access-control-and-cephx_en|III-E-07 Access Control and CephX]]: users, their permissions and how they log in.
5. [[cephfs-structure-and-subvolumes_en|III-E-10 CephFS Structure and Subvolumes]] and [[cephfs-mounting-and-permissions_en|III-E-11 CephFS Mounting and Permissions]]: the shared file system.
6. [[ceph-rbd-block-devices_en|III-E-12 RBD Block Devices]] and [[ceph-rgw-and-rados_en|III-E-13 RGW and RADOS]]: the other two front ends.
7. [[ceph-csi-on-kubernetes_en|III-E-14 Ceph CSI on Kubernetes]]: CephFS and RBD volumes for Pods.
8. [[ceph-cluster-operations_en|III-E-17 Cluster Operations]] and [[ceph-osd-pool-and-pg-administration_en|III-E-18 OSD, Pool and PG Administration]]: looking after the cluster day to day.

PVs, PVCs and StorageClasses in general (the Kubernetes side that Ceph CSI plugs into) are explained in [[k8s-volumes-and-persistent-storage_en|III-C-13 Volumes and Persistent Storage]]. How one person's identity becomes a UID/GID on CephFS across Linux, Slurm and Kubernetes is covered in [[identity-across-kubernetes-hpc-cephfs_en#7. CephFS and shared home directories|VI-I-03 Identity Across Kubernetes, HPC and CephFS]]. How CephFS compares with the parallel file systems usually used for fast temporary (scratch) space on supercomputers (Lustre, IBM Storage Scale, BeeGFS) is in [[hpc-parallel-file-systems_en#7. Comparison|II-A-08 Parallel and Distributed File Systems, section 7]].
