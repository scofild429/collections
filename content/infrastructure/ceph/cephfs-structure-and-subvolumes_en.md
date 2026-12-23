---
title: "III-E-10 CephFS Subvolumes"
permalink: ceph/cephfs_structure_and_subvolumes_en
---

[[cephfs-structure-and-subvolumes_zh|III-E-10 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

**CephFS** is Ceph's shared file system. It behaves like an ordinary Linux file system (it follows the **POSIX** standard), but the facts about each file (its **metadata**: name, size, owner) are handled by metadata servers (**MDS**), and the file contents are stored as RADOS objects. You can describe the same thing in three ways: as volumes and subvolumes (how admins manage it), as a tree of folders (what users see) and as pools and objects (how Ceph stores it).

This page lines up those three views, shows how a volume owns its pools and how a path turns into objects, follows one write step by step, and lists the commands for file systems, MDS daemons, subvolumes and snapshots. It follows panels ② and ⑤ of *Ceph at a glance* and sections 09 and 10 of the *Ceph administration* sheet. Mounting is in [[cephfs-mounting-and-permissions_en|III-E-11 CephFS Mounting and Permissions]].

![III-E-02 Ceph at a glance, panel ②: three views of CephFS, and one write step by step](ceph_structure.svg)

## 1. Three views of CephFS

Panel ② lines up the things that are the same, or that correspond to each other, across the three views; each arrow says how many of one go with how many of the other.

| View 1 · Management (the MGR volumes module; used by admins and ceph-csi) | View 2 · File system (the folder tree; metadata served by the MDS) | View 3 · RADOS storage (where the bytes actually live) |
|---|---|---|
| **Volume**: `ceph fs volume create FS` = 1 file system + its pools + its MDS daemons | = **CephFS file system**: one folder tree starting at `/`; at least 1 active MDS plus spares | uses 1 → many **RADOS pools** (1 for metadata + at least 1 for data; a pool belongs to only one file system). The MGR names them `cephfs.FS.meta` / `cephfs.FS.data` |
| 1 → many **subvolume groups**: a folder that holds subvolumes, by default `_nogroup` | = **folder** `/volumes/<group>/`: that's all a subvolume group is | — |
| 1 → many **subvolumes**: a folder with a size limit (quota), snapshots and access rules = 1 Kubernetes volume (PV, through ceph-csi) or 1 OpenStack Manila share | = **folder** `/volumes/<group>/<subvol>/<uuid>/`: what machines mount; the quota and layout are set here | the layout can choose 0 or 1 **pool namespace** (`--namespace-isolated` → `fsvolumens_<subvol>`), a named section of the data pool that CephX permissions can refer to |
| Below a subvolume, view 1 stops: programs just see ordinary folders and files | **Subfolders and files**, METADATA: names, sizes, owners, permissions, layout (together, the **inode**), owned and cached by the MDS | the MDS stores them in the **metadata pool**: with copies, ideally on SSD; 1 object per piece of a folder `<dir ino>.<frag>`, with the entries stored as key-value pairs (omap), plus each MDS's journal. 1 folder → 1 or more objects |
| — | **File contents**, DATA: the bytes, cut into objects by the file's layout (4 MB each by default); each file is one stream of bytes | the machine writing the file spreads them over the **data pool(s)**: copies by default, erasure-coded pools can be added; objects `<file ino>.<chunk>`, for example `10000000abc.00000000` = the first 4 MB. 1 file → 0 to n objects |

Below the pools, view 3 carries on as in [[ceph-data-placement_en#1. The data path|III-E-05 the data path]]: a RADOS object (name + bytes + extra attributes (xattrs) + key-value data (omap); RADOS only knows objects, not files or folders) → PG → OSDs → BlueStore → disk.

**Who runs each view:**

| Daemon | Role |
|---|---|
| MGR | Runs the volumes module (view 1) |
| MDS | Serves metadata (view 2); file contents never pass through it |
| OSD | One per disk; stores every object (view 3) |
| MON | Keeps the maps: OSDMap, CRUSH map, FSMap |
| Client (the machine using CephFS) | Asks the MDS about names, talks to the OSDs for the bytes |

## 2. CephFS on the backend

Panel ⑤ (page 2 of `ceph_structure.pdf`): volumes own pools; folders and files turn into objects.

```mermaid
flowchart LR
    V["volume vol1<br/>= one file system"] --> M["metadata pool · exactly 1<br/>cephfs.vol1.meta · replicated, SSD"]
    V --> D["default data pool · 1<br/>cephfs.vol1.data · keep replicated"]
    V -.-> E["extra data pools · 0..n<br/>EC / SSD · ceph fs add_data_pool"]
    V -.-> S["MDS daemons (not a pool)<br/>serve directory tree, locks, journal"]
```

Example: `/volumes/grp1/sub1/<uuid>/report.pdf` (10 MB):

| User view (path) | Backend: pool · RADOS object |
|---|---|
| `/volumes` | meta · folder object `<ino>.00000000` |
| └ `/grp1` (subvolume group) | meta · folder object |
| &nbsp;&nbsp;└ `/sub1` (subvolume) | meta · folder object |
| &nbsp;&nbsp;&nbsp;&nbsp;└ `/<uuid>/` | meta · folder object |
| &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ `report.pdf` | data · `10000000abc.0000000[0-2]` (three 4 MB objects) |

- **Group / subvolume** = a folder plus a size limit, snapshots and permissions.
- `--pool_layout`: the data goes into a different data pool. This is the only setting that changes where the data physically goes.
- `--namespace-isolated`: its own RADOS namespace inside the same pool, for access control (CephX); the PGs stay the same ([[ceph-data-placement_en#7. Namespaces vs placement groups|III-E-05 namespaces vs PGs]]).
- `ceph fs volume create` creates the pools and the MDS for you; `ceph fs new` needs the pools to exist first.

## 3. One write, step by step

The same numbers appear on the panel ② diagram:

1. The machine (through a kernel mount or ceph-fuse) gets the cluster maps from the monitors: pools, CRUSH rules, OSDs and MDSs.
2. `open("…/<uuid>/report.pdf")` → the MDS sends back the file's inode, its layout and permission to cache (caps).
3. The machine cuts the bytes into objects itself: `<inode hex>.<offset ÷ 4 MB>`. The data never passes through the MDS.
4. It works out object → PG → OSDs with CRUSH: no lookup table, no central server.
5. It sends each object to the primary OSD, which writes it with BlueStore, copies it to the other OSDs, then confirms.
6. The new size and change time (mtime) go back to the MDS, which notes them in its journal in the metadata pool, then updates the folder objects.

```mermaid
sequenceDiagram
    participant C as Client
    participant MON as MON
    participant MDS as MDS
    participant P as Primary OSD
    participant R as Replica OSDs
    C->>MON: 1. get maps
    C->>MDS: 2. open(report.pdf)
    MDS-->>C: inode, layout, caps
    Note over C: 3. cut bytes into objects<br/>4. CRUSH: object → PG → OSDs
    C->>P: 5. write object
    P->>R: copy
    R-->>P: ack
    P-->>C: ack
    C->>MDS: 6. new size / mtime (journaled)
```

## 4. File systems and MDS daemons

*Ceph administration* section 09. Each **rank** (one slot of metadata work) has one active MDS plus a spare.

| Command | Effect |
|---|---|
| `ceph fs ls` | File systems with their metadata and data pools |
| `ceph fs status FS` | MDS ranks and their states, spares, number of connected machines, pool usage |
| `ceph fs volume create FS` | Create the pools, file system and MDS service in one go |
| `ceph orch apply mds FS --placement="2"` | Run two MDS daemons: one active, one spare |
| `ceph fs set FS max_mds 2` | How many active MDS ranks, to share out the metadata work. Always keep at least one spare. |
| `ceph fs set FS allow_standby_replay true` | A spare follows the active MDS's journal as it's written, so it can take over faster |
| `ceph mds fail FS:0` | Force rank 0 to hand over to a spare |
| `ceph tell mds.FS:0 client ls` | Connected machines: ID, address, which folder they mounted, caps they hold |
| `ceph tell mds.FS:0 client evict id=ID` | Throw out a machine that's stuck and block it; it has to mount again |
| `ceph tell mds.FS:0 scrub start / recursive` | Check the metadata of the whole tree. See what it found with `ceph tell mds.FS:0 damage ls` |
| `ceph fs add_data_pool FS POOL` | Add another data pool (erasure-coded, SSD …). Point a folder at it with `setfattr -n ceph.dir.layout.pool` |
| `cephfs-top` | Live figures for each machine, like the `top` command. Needs the `stats` MGR module and `client.fstop` |
| `ceph fs set FS down true` | Clean shutdown: write out the journals, then stop the MDS ranks. Undo with `down false` |
| `ceph fs fail FS` | Take the file system offline immediately; machines using it freeze. Bring it back with `ceph fs set FS joinable true` |
| `ceph fs volume rm FS --yes-i-really-mean-it` | **Destroys data:** deletes the file system AND its pools. Needs `mon_allow_pool_delete=true` |

## 5. Subvolumes, snapshots and quotas

*Ceph administration* section 10. A subvolume is a folder with a size limit (quota).

| Command | Effect |
|---|---|
| `ceph fs subvolumegroup create FS GROUP` | A subvolume group: one per customer or team, or `csi` for Kubernetes |
| `ceph fs subvolume create FS SUB --size 10737418240` | A managed folder with a 10 GiB limit. Add `--group_name GROUP` to put it in a group other than the default |
| `ceph fs subvolume info FS SUB` | Path, limit, space used. List them all with `ceph fs subvolume ls FS` |
| `ceph fs subvolume getpath FS SUB` | The full path, for mounting or for `fs authorize` |
| `ceph fs subvolume resize FS SUB 21474836480` | New limit in bytes (20 GiB). `--no_shrink` refuses to go below what's already used |
| `ceph fs subvolume snapshot create FS SUB SNAP` | A snapshot of this moment. It lives in the same cluster, so it's **not a backup** |
| `ceph fs subvolume snapshot clone FS SUB SNAP NEW` | Copy a snapshot into a new subvolume. Follow progress with `ceph fs clone status FS NEW` |
| `ceph fs subvolume rm FS SUB` | Delete it; refused while it has snapshots |
| `ceph fs snap-schedule add / 1h` | Take a snapshot of a path every hour (`snap_schedule` module). Keep the last 24 with `… retention add / h 24` |
| `mkdir /mnt/DIR/.snap/SNAP` | Snapshot any folder; needs the `rws` cap |
| `setfattr -n ceph.quota.max_bytes -v 10737418240 /mnt/DIR` | A 10 GiB limit on any folder. The machines using it enforce it themselves |
