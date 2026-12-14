---
title: "III.E.05 Ceph Data Placement"
permalink: ceph/ceph_data_placement_en
---

[[ceph-data-placement_zh|III.E.05 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

Every Ceph interface ends up as RADOS objects, and every object lands on disks through the same chain: **object → pool → placement group → CRUSH → OSDs → BlueStore → disk**. Pools set the policy, PGs are the unit of management, RADOS objects are the unit of data, and OSDs store it on disk. This note follows panels ①, ③ and ⑧ of the *Ceph at a glance* poster and the "Data path" strip of the *Ceph administration* sheet.

![III.E.02 Ceph at a glance, panel ① the data path and panel ③ replicated vs erasure coding](ceph_structure.svg)

## 1. The data path

```mermaid
flowchart TD
    I["Interfaces: CephFS · RBD · RGW (what users see)"] -->|"cut into RADOS objects, 4 MB each by default"| O["RADOS object (unit of data)"]
    O -->|"stored in one pool, chosen by the interface / layout"| P["Pool (policy)"]
    P -->|"hash(object name) mod pg_num → exactly one PG"| G["Placement group (unit of management)"]
    G -->|"CRUSH(PG id, pool's rule) → ordered set of OSDs"| C["CRUSH (placement algorithm)"]
    C -->|"each OSD stores a full copy (replicated) or one shard (EC)"| D["OSD → BlueStore → disk (hardware)"]
```

Trace any object with `ceph osd map POOL OBJ`: it prints the object's PG and its OSDs.

## 2. Objects

- The interfaces see different things: **CephFS** volume → group → subvolume → files; **RBD** images (VM disks, Kubernetes volumes); **RGW** S3 / Swift buckets and their objects.
- All of them are cut into **RADOS objects**, 4 MiB each by default. An object is the smallest unit Ceph places, replicates, scrubs and repairs. It has a name and lives in exactly one pool.
- Names: CephFS `10000000abc.00000001` = `<file inode>.<piece>`; RBD `rbd_data.<image-id>.<piece>`, which exists once written (images are thin).
- Objects are named by inode or image ID, not by path, so **a rename moves no data**.
- A RADOS object is a logical unit, not a disk sector.

## 3. Pools

A pool is a logical container plus a protection policy, one per use case:

- **replicated** (`size` / `min_size`) or **erasure coded** (k+m), see section 6;
- a **CRUSH rule**: the failure domain (host, rack) and the device class;
- **`pg_num`**: the number of PGs, tuned by the PG autoscaler;
- one **application** tag: `rbd`, `cephfs` or `rgw`.

Pools share all OSDs; they do not partition the hardware. The *Ceph Overview* poster (section 04) shows four example pools side by side on the same six OSDs: `rgw.buckets.data` (RGW data pool), `rbd` (RBD pool), `cephfs_metadata` (replicated only) and `cephfs_data`, each with its own PGs (PG 1.0, 1.1 … in pool 1, PG 2.0 … in pool 2, and so on), its own PG count, policy and CRUSH rule. Creating and tuning pools: [[ceph-osd-pool-and-pg-administration_en#2. Pools, erasure coding and quotas|III.E.18 pool commands]].

## 4. Placement groups

- A PG is a hash bucket inside one pool: `hash(object name) mod pg_num` picks exactly one PG. Its ID is `<pool>.<pg>`, e.g. `4.1f` or `2.1f`.
- A PG holds objects of many files or images, from the same pool only.
- **Peering, recovery, backfill and scrub all run per PG**, driven by the PG's **primary OSD**.
- Target ≈ 100 PGs per OSD.

Cardinalities that the posters do not draw as arrows:

| Link | Cardinality |
|---|---|
| OSD → PGs | 1 → many: ≈ 100 PGs, from many pools |
| Pool ↔ OSDs | many ↔ many: pools share all OSDs |
| File / directory ↔ PGs | many ↔ many, within one pool |

## 5. CRUSH

- CRUSH computes PG → OSDs from the pool's rule and the cluster topology (OSDMap); there is **no lookup table** and no central server. Clients compute the placement themselves.
- Each copy lands in a different failure domain (e.g. host). Example: `PG 4.1f → [osd.1 (primary), osd.9, osd.14]`.
- The result is the PG's **up set**, such as `[3, 7, 12]`. Normally it is also the **acting set**, the OSDs that actually serve the PG: the primary serves client I/O and replicates to the rest. While data moves, the two can differ, and the PG shows as `remapped` ([[ceph-failure-and-recovery_en#5. Cluster, OSD and PG states|III.E.06 PG states]]); `ceph pg map PGID` prints both.
- CRUSH is a calculation, not an I/O proxy.
- Each OSD is one daemon on one disk, using BlueStore: the OSD daemon (RADOS) does replication, EC, peering, recovery and scrub; BlueStore (this disk only) stores objects, checksums and compression; the disk is HDD, SSD or NVMe, allocated in 4 KiB units. 1 OSD = 1 disk + 1 daemon; a host runs many OSDs.
- **Bit rot:** BlueStore detects it, RADOS repairs it from another copy.

Editing rules, buckets and device classes: [[ceph-osd-pool-and-pg-administration_en#4. CRUSH, balancer and capacity|III.E.18 CRUSH commands]].

## 6. Replicated vs erasure coding

Both are pool settings, and both work per PG. Panel ③ draws PG 4.1f replicated on osd.1, osd.9 and osd.14 (each holds A B C), and PG 7.2a erasure coded as D1–D4 on osd.2, 5, 8, 11 plus parity P1, P2 on osd.13 and osd.16.

| | Replicated (size 3) | Erasure coded (k=4, m=2) |
|---|---|---|
| Each OSD stores | a full copy of the PG | one shard of the PG |
| Raw space used | 3× | 1.5× = (k+m) / k |
| Survives losing | 2 copies | m = 2 shards |
| I/O keeps going if | ≥ min_size = 2 copies | ≥ min_size = k+1 = 5 |
| Trade-off | simple, fast recovery | more CPU, slower writes |
| Typical use | RBD, metadata, small files | bulk data, archives, RGW |

## 7. Namespaces vs placement groups

Panel ⑧ on page 2 of *Ceph at a glance* (`ceph_structure.pdf`). Both divide a pool, but for different reasons:

| | Namespace | PG |
|---|---|---|
| What it is | A logical section of a pool | An internal group of objects inside a pool |
| Purpose | Separating data and controlling access | Spreading data across OSDs (disks) |
| Chosen by | You | Ceph, automatically |
| Used in permissions | Yes, e.g. `allow rw pool=x namespace=team1` | No |

**A namespace says *who* may use the data. A PG says *where* the data is stored.** The two are independent: the objects of one namespace are spread over many PGs, and one PG holds objects from many namespaces. In the panel's pool `labpool`, namespaces `team1`, `team2` and the default namespace each have objects in PGs 4.0–4.4. Kubernetes namespaces are not Ceph/RADOS namespaces. CephFS uses RADOS namespaces for isolated subvolumes ([[cephfs-structure-and-subvolumes_en#2. CephFS on the backend|III.E.10 CephFS on the backend]]).
