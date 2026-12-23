---
title: "III-E-05 Ceph Data Placement"
permalink: ceph/ceph_data_placement_en
---

[[ceph-data-placement_zh|III-E-05 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

Whether you store files, virtual disks or S3 objects in Ceph, it's all cut into small pieces called **RADOS objects**. Every object reaches a disk through the same chain: **object → pool → placement group → CRUSH → OSDs → BlueStore → disk**.

A **pool** sets the rules (how many copies, and so on). A **placement group** (PG) is the bundle of objects Ceph manages as one unit. **CRUSH** is the formula that decides which disks a PG goes on. An **OSD** is the program that looks after one disk.

This page explains each step. This note follows panels ①, ③ and ⑧ of the *Ceph at a glance* poster and the "Data path" strip of the *Ceph administration* sheet.

![III-E-02 Ceph at a glance, panel ① the data path and panel ③ replicated vs erasure coding](ceph_structure.svg)

## 1. The data path

```mermaid
flowchart TD
    I["Interfaces: CephFS · RBD · RGW (what users see)"] -->|"cut into RADOS objects, 4 MB each by default"| O["RADOS object (unit of data)"]
    O -->|"stored in one pool, chosen by the interface / layout"| P["Pool (policy)"]
    P -->|"hash(object name) mod pg_num → exactly one PG"| G["Placement group (unit of management)"]
    G -->|"CRUSH(PG id, pool's rule) → ordered set of OSDs"| C["CRUSH (placement algorithm)"]
    C -->|"each OSD stores a full copy (replicated) or one shard (EC)"| D["OSD → BlueStore → disk (hardware)"]
```

Follow any object with `ceph osd map POOL OBJ`: it prints the object's PG and its OSDs.

## 2. Objects

- Each way of using Ceph sees different things: **CephFS** sees volume → group → subvolume → files; **RBD** sees images (virtual machine disks, Kubernetes volumes); **RGW** sees S3 / Swift buckets and their objects.
- All of them are cut into **RADOS objects**, 4 MiB each by default. An object is the smallest piece Ceph places, copies, checks and repairs. It has a name and belongs to exactly one pool.
- Names: in CephFS, `10000000abc.00000001` = `<file inode>.<piece>` (the inode is the file's number); in RBD, `rbd_data.<image-id>.<piece>`, which only exists once something is written there (images grow as needed).
- Objects are named after the file number or image ID, not the path, so **renaming a file moves no data**.
- A RADOS object is a logical piece, not a physical spot on the disk.

## 3. Pools

A pool is a named container with its own protection rules, usually one per use:

- **copies** (`size` / `min_size`) or **erasure coding** (k+m), see section 6;
- a **CRUSH rule**: what must never hold two copies (the **failure domain**: a machine, a rack) and which kind of disk to use;
- **`pg_num`**: the number of PGs, adjusted by the PG autoscaler;
- one **application** label: `rbd`, `cephfs` or `rgw`.

Pools share all the OSDs; they don't split the hardware up. The *Ceph Overview* poster (section 04) shows four example pools side by side on the same six OSDs: `rgw.buckets.data` (RGW data pool), `rbd` (RBD pool), `cephfs_metadata` (replicated only) and `cephfs_data`. Each pool has its own PGs (PG 1.0, 1.1 … in pool 1, PG 2.0 … in pool 2, and so on), its own PG count, policy and CRUSH rule. Creating and tuning pools: [[ceph-osd-pool-and-pg-administration_en#2. Pools, erasure coding and quotas|III-E-18 pool commands]].

## 4. Placement groups

- A PG is a bucket inside one pool. Ceph turns the object's name into a number (a **hash**) and takes the remainder after dividing by the number of PGs: `hash(object name) mod pg_num`. That picks exactly one PG. Its ID is `<pool>.<pg>`, for example `4.1f` or `2.1f`.
- A PG holds objects from many files or images, but only from its own pool.
- **Agreeing on contents (peering), repairing, copying and checking all happen one PG at a time**, led by the PG's **primary OSD**.
- Aim for about 100 PGs per OSD.

How many of each connect to how many (the posters don't draw these as arrows):

| Link | Cardinality |
|---|---|
| OSD → PGs | 1 → many: about 100 PGs, from many pools |
| Pool ↔ OSDs | many ↔ many: pools share all OSDs |
| File / folder ↔ PGs | many ↔ many, within one pool |

## 5. CRUSH

- CRUSH calculates which OSDs a PG goes on, from the pool's rule and a map of the cluster (the OSDMap). There's **no lookup table** and no central server to ask: every machine can do the calculation itself. That's a big reason Ceph can grow so large.
- Each copy goes into a different failure domain (for example, a different machine). Example: `PG 4.1f → [osd.1 (primary), osd.9, osd.14]`.
- The result is the PG's **up set**, such as `[3, 7, 12]`. Normally it's also the **acting set**, the OSDs actually serving the PG: the primary handles reads and writes and copies to the others. While data is moving, the two can differ, and the PG shows as `remapped` ([[ceph-failure-and-recovery_en#5. Cluster, OSD and PG states|III-E-06 PG states]]); `ceph pg map PGID` prints both.
- CRUSH is a calculation; data never passes through it.
- Each OSD is one program looking after one disk, using BlueStore. The OSD program does the copying, erasure coding, peering, repairing and checking. BlueStore (on that one disk) stores the objects, their checksums and compression. The disk is a hard disk, SSD or NVMe, used in 4 KiB units. So 1 OSD = 1 disk + 1 program, and one machine runs many OSDs.
- **Bit rot** (data slowly going bad on disk): BlueStore spots it, and RADOS fixes it from another copy.

Editing rules, buckets and device classes: [[ceph-osd-pool-and-pg-administration_en#4. CRUSH, balancer and capacity|III-E-18 CRUSH commands]].

## 6. Replicated vs erasure coding

There are two ways to protect data. **Replication** keeps full copies. **Erasure coding** cuts data into k pieces and adds m extra "parity" pieces calculated from them; any k of the k+m pieces are enough to rebuild everything, a bit like being able to work out a missing number from a sum. Both are pool settings, and both work one PG at a time. Panel ③ draws PG 4.1f replicated on osd.1, osd.9 and osd.14 (each holds A B C), and PG 7.2a erasure coded as D1–D4 on osd.2, 5, 8, 11 plus parity P1, P2 on osd.13 and osd.16.

| | Replicated (size 3) | Erasure coded (k=4, m=2) |
|---|---|---|
| Each OSD stores | a full copy of the PG | one piece (shard) of the PG |
| Disk space used | 3× | 1.5× = (k+m) / k |
| Can lose | 2 copies | m = 2 pieces |
| Reading and writing continue with | at least min_size = 2 copies | at least min_size = k+1 = 5 pieces |
| Trade-off | simple, quick to repair | more CPU work, slower writes |
| Typical use | RBD, metadata, small files | large data, archives, RGW |

## 7. Namespaces vs placement groups

Panel ⑧ on page 2 of *Ceph at a glance* (`ceph_structure.pdf`). Both split up a pool, but for different reasons:

| | Namespace | PG |
|---|---|---|
| What it is | A named section of a pool | Ceph's own internal grouping of objects in a pool |
| What it's for | Keeping data apart and controlling who gets in | Spreading data across OSDs (disks) |
| Chosen by | You | Ceph, automatically |
| Used in permissions | Yes, for example `allow rw pool=x namespace=team1` | No |

**A namespace says *who* may use the data. A PG says *where* the data is stored.** The two have nothing to do with each other: one namespace's objects are spread over many PGs, and one PG holds objects from many namespaces. In the panel's pool `labpool`, namespaces `team1`, `team2` and the default namespace each have objects in PGs 4.0–4.4. Kubernetes namespaces are something else again, not Ceph/RADOS namespaces. CephFS uses RADOS namespaces to keep subvolumes apart ([[cephfs-structure-and-subvolumes_en#2. CephFS on the backend|III-E-10 CephFS on the backend]]).
