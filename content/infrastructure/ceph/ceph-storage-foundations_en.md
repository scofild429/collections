---
title: "III-E-04 Storage Foundations"
permalink: ceph/ceph_storage_foundations_en
---

[[ceph-storage-foundations_zh|III-E-04 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

This page sets the scene before Ceph itself. It shows where Ceph sits among other ways of storing data, what the storage layer on a single server does, what it takes for many machines to see the same files and who keeps writes from clashing in real applications. It follows sections 01, 02, 03 and 05 of the *Ceph Overview* poster. Think of storage as a stack of layers, from the bottom up: physical disks → the storage layer on each server (local backend) → software that manages data across servers → the way programs use it (files, block devices or objects) → the applications. Arrows on the poster show what uses what, not which is faster.

![III-E-08 Ceph Overview poster, sections 01–05](ceph_storage.svg)

## 1. Five storage stacks

Section 01 compares five storage stacks. Each one goes **what the program sees → who manages the data → the storage layer on each server → the physical disks**:

| Stack | Client interface | Data management | Local backend → disks | Remember |
|---|---|---|---|---|
| **Standalone Linux** | Application → Linux VFS (one file API: `ls`, `cp`, `mv`) | ext4 / XFS / ZFS / Btrfs manage local files and blocks | SSD / NVMe / HDD, local block devices | `cat /home/user/test.txt` goes through the VFS. One host, nothing is shared. |
| **Ceph**: file / block / object platform | CephFS (shared directories), RBD (virtual block device), RGW (S3 object interface) | RADOS / OSD: object placement, replication or erasure coding, recovery | BlueStore → raw block devices; RocksDB for metadata; not a POSIX file system | CephFS: the MDS handles metadata; clients reach the OSDs directly. MON: authentication and maps, not in every I/O path. MDS journals and metadata also live in RADOS. RBD can carry ext4 / XFS on the client. |
| **Lustre**: parallel file system | Client → shared namespace, parallel access from HPC nodes | MDS / MDT (metadata target) and OSS / OST (file-data target) | ldiskfs or ZFS → disks | ldiskfs = ext4 adapted for Lustre. File stripes can span several OSTs. Protection comes from RAID / ZFS underneath. |
| **BeeGFS**: parallel file system | Client → shared namespace, parallel data access for HPC / AI | Meta service (metadata) and storage service (file data) | ext4 → disks (metadata), XFS → disks (data) | A common pairing, not the only one; metadata and data may use different backends. Optional Buddy Mirroring provides replicas. |
| **GlusterFS** | Client → distributed volume, shared namespace | Brick: a directory on a server, backed by a local POSIX file system | typically XFS → disks | Backends are not freely interchangeable. Local file system ≠ distributed protocol. Shared namespace ≠ automatic replication. |

Lustre, BeeGFS and the job each system does at a supercomputing (HPC) site are compared in [[hpc-parallel-file-systems_en|II-A-08 Parallel and Distributed File Systems]]; the drives underneath are in [[hpc-storage-devices-hdd-ssd-nvme_en|II-A-07 Storage Devices]].

## 2. Local backends: data on one server

Section 02:

| Backend | Technique | Remember |
|---|---|---|
| ext4 | Journaling; mature, general purpose | Inode count is planned at format time |
| XFS | Journaling; large capacity, parallel I/O | Dynamic inodes; no in-place shrinking |
| ZFS | CoW + checksums + storage pools | Snapshots, redundancy; plan memory |
| Btrfs | CoW + checksums + subvolumes | Snapshots, compression; RAID limits |
| ldiskfs | Derived from ext4, for Lustre | Managed by Lustre; not plain ext4 |
| **BlueStore** | Ceph's own object storage engine | Raw device + RocksDB; not POSIX |

- **Journal:** first write down what you're about to change, then make the change; after a crash, replay the notes. Like a cashier's receipt roll.
- **CoW (copy on write):** never overwrite. Keep the old version A, write the new version B elsewhere, switch the pointers to B, then free A's space.
- **Checksums** spot damaged data; fixing it needs a good copy somewhere else.
- **A journal doesn't mean you never lose data. Snapshots aren't a separate backup.**

## 3. One shared file view

Section 03. Three machines A, B and C open `/shared/project/data.bin`. One path means **one file, not three copies**. Behind that shared view sit two things: a manager for the facts about each file (**metadata**: its ID, size, permissions and where its pieces are), and the many servers that hold the pieces themselves (objects, stripes, chunks).

Three jobs make the shared view work:

1. **Names:** one shared set of paths, file details, and where each file's data is.
2. **What each machine sees:** locks, permissions to cache (caps or leases), and telling machines when their cached copy is out of date.
3. **Copies:** coordinating writes, and working out which copy is right after a failure.

Coordination differs by system:

| System | How client caches are coordinated |
|---|---|
| CephFS | The metadata server (MDS) hands out capabilities that say what each machine may cache |
| Lustre | LDLM, a shared lock system, settles conflicting access |
| BeeGFS | Locks plus cache timeouts; the version and settings matter |

These "caps" are permissions to cache one particular file, handed out by the MDS. They're not the same thing as the CephX access caps of [[ceph-access-control-and-cephx_en|III-E-07 Access Control and CephX]].

**How Ceph writes with three copies (size = 3):** the machine sends the write to the **primary OSD**, which passes it on to the two other OSDs holding copies. Once they confirm, the primary tells the machine the write is done. `size=3` is how many copies Ceph aims for; `min_size=2` is the fewest copies that must be available for reading and writing to continue. It doesn't mean "any two confirmations"; the state of the placement group counts too. After a failure, the remaining copies compare notes, agree on the latest version and rebuild ([[ceph-failure-and-recovery_en|III-E-06 Failure and Recovery]]).

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary OSD
    participant R1 as Replica OSD 1
    participant R2 as Replica OSD 2
    C->>P: write
    P->>R1: replicate
    P->>R2: replicate
    R1-->>P: confirm
    R2-->>P: confirm
    P-->>C: acknowledge
```

- Even when storage is strictly consistent, two programs writing the same place at once can still overwrite each other; that's the programs' problem to solve.
- Data is only safe once it's been committed, flushed to disk and protected against failures.
- **Seeing the same files everywhere doesn't automatically mean there are copies.**

## 4. Applications: who coordinates what

Section 05:

| Situation | Who coordinates |
|---|---|
| **HPC / Slurm** | The programs decide who writes where. With MPI-IO or Parallel HDF5 on a shared file system, four processes (ranks 0–3) writing one 100 GB file each write their own 25 GB section. The programs plan the layout; the file system handles the shared access ([[hpc-openmp-and-mpi_en\|II-A-06 OpenMP and MPI]]). |
| **Kubernetes / Ceph** | Pick the right kind of storage. CephFS + CSI → folders that many Pods share (RWX). RBD + CSI → a virtual disk with ext4 / XFS on it, for one machine at a time (RWO). **Never mount one ext4 RBD image read-write on several machines.** ([[ceph-csi-on-kubernetes_en#6. CephFS and RBD through CSI\|III-E-14 CephFS and RBD through CSI]]) |
| **Choosing and checking storage** | Test with your real file sizes, number of users and network. If you already have a Ceph cluster, try CephFS and RBD first, then think again. `lsblk -f` lists disks; `df -Th` lists mounted file systems. |
