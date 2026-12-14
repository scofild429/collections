---
title: "III.E.04 Ceph Storage Foundations"
permalink: ceph/ceph_storage_foundations_en
---

[[ceph-storage-foundations_zh|III.E.04 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

Before Ceph itself: where it sits among other storage stacks, what a local backend does on one server, what it takes to give many nodes one shared file view, and who coordinates writes in real applications. This note follows sections 01, 02, 03 and 05 of the *Ceph Overview* poster. The layers run: physical devices → local backends → distributed data management → file / block / object interfaces → applications. Arrows on the poster show access or dependencies, not performance rankings.

![III.E.08 Ceph Overview poster, sections 01–05](ceph_storage.svg)

## 1. Five storage stacks

Section 01 compares five stacks, each going **client interface → data management → local backend → physical disks**:

| Stack | Client interface | Data management | Local backend → disks | Remember |
|---|---|---|---|---|
| **Standalone Linux** | Application → Linux VFS (one file API: `ls`, `cp`, `mv`) | ext4 / XFS / ZFS / Btrfs manage local files and blocks | SSD / NVMe / HDD, local block devices | `cat /home/user/test.txt` goes through the VFS. One host, nothing is shared. |
| **Ceph**: file / block / object platform | CephFS (shared directories), RBD (virtual block device), RGW (S3 object interface) | RADOS / OSD: object placement, replication or erasure coding, recovery | BlueStore → raw block devices; RocksDB for metadata; not a POSIX file system | CephFS: the MDS handles metadata; clients reach the OSDs directly. MON: authentication and maps, not in every I/O path. MDS journals and metadata also live in RADOS. RBD can carry ext4 / XFS on the client. |
| **Lustre**: parallel file system | Client → shared namespace, parallel access from HPC nodes | MDS / MDT (metadata target) and OSS / OST (file-data target) | ldiskfs or ZFS → disks | ldiskfs = ext4 adapted for Lustre. File stripes can span several OSTs. Protection comes from RAID / ZFS underneath. |
| **BeeGFS**: parallel file system | Client → shared namespace, parallel data access for HPC / AI | Meta service (metadata) and storage service (file data) | ext4 → disks (metadata), XFS → disks (data) | A common pairing, not the only one; metadata and data may use different backends. Optional Buddy Mirroring provides replicas. |
| **GlusterFS** | Client → distributed volume, shared namespace | Brick: a directory on a server, backed by a local POSIX file system | typically XFS → disks | Backends are not freely interchangeable. Local file system ≠ distributed protocol. Shared namespace ≠ automatic replication. |

Lustre, BeeGFS and the role each system plays at an HPC site are compared in [[hpc-parallel-file-systems_en|II.D.02 Parallel and Distributed File Systems]]; the drives underneath are in [[hpc-storage-devices-hdd-ssd-nvme_en|II.D.01 Storage Devices]].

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

- **Journal:** log the transaction → update metadata → replay after a crash.
- **CoW (copy on write):** keep A → write new B → commit references → reclaim unused blocks.
- **Checksums** detect corruption; repair requires valid redundant data.
- **Journaling ≠ zero data loss. Snapshots ≠ independent backups.**

## 3. One shared file view

Section 03. Three nodes A, B and C open `/shared/project/data.bin`: one path = **one logical file, not three copies**. Behind the shared view sit *metadata control* (ID, size, permissions, layout) and *distributed targets* (objects, stripes, chunks).

Three jobs make the shared view work:

1. **Namespace:** shared paths, attributes, data mapping.
2. **Client view:** locks, caps / leases, cache invalidation.
3. **Replicas:** coordinate writes, recover authoritative data.

Coordination differs by system:

| System | How client caches are coordinated |
|---|---|
| CephFS | MDS capabilities coordinate client caches |
| Lustre | LDLM distributed locks for conflicting access |
| BeeGFS | Locks + cache timeouts; version and config matter |

These "caps" are per-inode caching rights handed out by the MDS. They are not the CephX access caps of [[ceph-access-control-and-cephx_en|III.E.07 Access Control and CephX]].

**A Ceph replicated write (size = 3):** the client sends the write to the **primary OSD**, which forwards it to replica OSDs 1 and 2. Replicas confirm as required, then the primary acknowledges the client. `size=3` is the target number of replicas; `min_size=2` is the threshold for I/O, not "any two ACKs"; the PG state also counts. On failure: PG peering → authoritative history → recovery / backfill ([[ceph-failure-and-recovery_en|III.E.06 Failure and Recovery]]).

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

- Strong consistency does not resolve application write races.
- Durability = commit semantics + flushes + failure protection.
- **Shared namespace ≠ automatic replication.**

## 4. Applications: who coordinates what

Section 05:

| Situation | Who coordinates |
|---|---|
| **HPC / Slurm** | Applications decide who writes where. MPI-IO / Parallel HDF5 on a distributed file system: for a 100 GB file, ranks 0–3 each write their own 25 GB region. Apps coordinate layout; the file system coordinates shared access ([[hpc-openmp-and-mpi_en\|II.C.01 OpenMP and MPI]]). |
| **Kubernetes / Ceph** | Choose the right interface. CephFS + CSI → directories shared across Pods (RWX). RBD + CSI → block volume → ext4 / XFS (RWO). **Never mount one ext4 RBD image read-write on several hosts.** ([[ceph-csi-on-kubernetes_en#6. CephFS and RBD through CSI\|III.E.14 CephFS and RBD through CSI]]) |
| **Choosing and inspecting storage** | Benchmark real file sizes, concurrency and network. With an existing Ceph cluster: integrate CephFS + RBD first, then reassess. `lsblk -f` lists block devices; `df -Th` lists mounted file systems. |
