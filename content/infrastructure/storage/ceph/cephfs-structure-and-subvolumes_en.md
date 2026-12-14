---
title: "III.E.10 CephFS Structure and Subvolumes"
permalink: ceph/cephfs_structure_and_subvolumes_en
---

[[cephfs-structure-and-subvolumes_zh|III.E.10 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

CephFS is a POSIX file system whose metadata is served by MDS daemons and whose bytes are RADOS objects. The same thing can be described in three ways: as volumes and subvolumes (management), as a directory tree (file system), and as pools and objects (RADOS storage). This note lines up those three views, shows how a volume owns its pools and how a path becomes objects, follows one write step by step, and lists the commands for file systems, MDS daemons, subvolumes and snapshots. It follows panels ② and ⑤ of *Ceph at a glance* and sections 09 and 10 of the *Ceph administration* sheet. Mounting is in [[cephfs-mounting-and-permissions_en|III.E.11 CephFS Mounting and Permissions]].

![III.E.02 Ceph at a glance, panel ②: three views of CephFS, and one write step by step](ceph_structure.svg)

## 1. Three views of CephFS

Panel ② lines up items that are the same or map onto each other; every arrow says how many map to how many.

| View 1 · Management (MGR volumes module; admins, ceph-csi) | View 2 · File system (POSIX tree; metadata served by the MDS) | View 3 · RADOS storage (where the bytes live) |
|---|---|---|
| **Volume**: `ceph fs volume create FS` = 1 file system + its pools + its MDS daemons | = **CephFS file system**: one POSIX tree from root `/`; ≥ 1 active MDS + standbys | uses 1 → many **RADOS pools** (1 meta + ≥ 1 data; a pool serves 1 FS). The MGR names them `cephfs.FS.meta` / `cephfs.FS.data` |
| 1 → many **subvolume groups**: a folder for subvolumes, default `_nogroup` | = **directory** `/volumes/<group>/`: a subvolume group is just this | — |
| 1 → many **subvolumes**: quota, snapshots, access = 1 PV (ceph-csi) or 1 Manila share | = **directory** `/volumes/<group>/<subvol>/<uuid>/`: what clients mount; quota and layout are set here | the layout can pick 0 or 1 **pool namespace** (`--namespace-isolated` → `fsvolumens_<subvol>`), a section inside the data pool used in CephX caps |
| Below a subvolume, view 1 stops: apps just see ordinary directories and files | **Sub-directories and files**, METADATA: names, sizes, owners, permissions, layout (= inodes), owned and cached by the MDS | the MDS stores them in the **metadata pool**: replicated, ideally on SSD; 1 object per directory fragment `<dir ino>.<frag>`, entries stored as omap, plus each MDS's journal. 1 directory → 1+ objects |
| — | **File contents**, DATA: the bytes, cut into objects by the file layout (4 MB each by default); each file has one byte stream | the client stripes them into the **data pool(s)**: replicated by default, EC pools can be added; objects `<file ino>.<chunk>`, e.g. `10000000abc.00000000` = first 4 MB. 1 file → 0..n objects |

Below the pools, view 3 continues as in [[ceph-data-placement_en#1. The data path|III.E.05 the data path]]: a RADOS object (name + bytes + xattrs + omap; RADOS knows objects only, no files and no directories) → PG → OSDs → BlueStore → disk.

**Who runs each view:**

| Daemon | Role |
|---|---|
| MGR | Runs the volumes module (view 1) |
| MDS | Serves metadata (view 2); never carries file bytes |
| OSD | One per disk; stores every object (view 3) |
| MON | Keeps the maps: OSDMap, CRUSH map, FSMap |
| Client | Asks the MDS for names, talks to OSDs for bytes |

## 2. CephFS on the backend

Panel ⑤ (page 2 of `ceph_structure.pdf`): volumes own pools; directories and files become objects.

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
| `/volumes` | meta · dir object `<ino>.00000000` |
| └ `/grp1` (subvolume group) | meta · dir object |
| &nbsp;&nbsp;└ `/sub1` (subvolume) | meta · dir object |
| &nbsp;&nbsp;&nbsp;&nbsp;└ `/<uuid>/` | meta · dir object |
| &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;└ `report.pdf` | data · `10000000abc.0000000[0-2]` (three 4 MB objects) |

- **Group / subvolume** = directory + quota, snapshots, permissions.
- `--pool_layout`: data goes to another data pool: the only setting that changes where the data physically goes.
- `--namespace-isolated`: own RADOS namespace in the same pool, for access control (CephX); same PGs ([[ceph-data-placement_en#7. Namespaces vs placement groups|III.E.05 namespaces vs PGs]]).
- `ceph fs volume create` creates pools + MDS automatically; `ceph fs new` needs the pools to exist first.

## 3. One write, step by step

The numbers are also placed on the panel ② diagram:

1. The client (kernel mount or ceph-fuse) gets the cluster maps from the MONs: pools, CRUSH rules, OSDs and MDSs.
2. `open("…/<uuid>/report.pdf")` → the MDS returns the inode, its layout and capabilities (caps).
3. The client cuts the bytes into objects itself: `<inode hex>.<offset ÷ 4 MB>`. No MDS on the data path.
4. It computes object → PG → OSDs with CRUSH: no lookup table, no central server.
5. It sends each object to the primary OSD, which writes it with BlueStore, copies it to the replicas, then acks.
6. New size / mtime go back to the MDS: it journals them in the metadata pool, then updates the directory objects.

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

*Ceph administration* section 09. Each rank: one active MDS + a standby.

| Command | Effect |
|---|---|
| `ceph fs ls` | File systems with their metadata and data pools |
| `ceph fs status FS` | MDS ranks and states, standbys, client count, pool usage |
| `ceph fs volume create FS` | Create pools, file system and MDS service at once |
| `ceph orch apply mds FS --placement="2"` | Run two MDS daemons: one active, one standby |
| `ceph fs set FS max_mds 2` | Number of active MDS ranks, to spread metadata load. Keep at least one standby. |
| `ceph fs set FS allow_standby_replay true` | A standby tails the active journal, so failover is faster |
| `ceph mds fail FS:0` | Force rank 0 to fail over to a standby |
| `ceph tell mds.FS:0 client ls` | Connected clients: id, address, mount root, caps held |
| `ceph tell mds.FS:0 client evict id=ID` | Evict and blocklist a hung client; it must remount |
| `ceph tell mds.FS:0 scrub start / recursive` | Verify metadata of the whole tree. Findings: `ceph tell mds.FS:0 damage ls` |
| `ceph fs add_data_pool FS POOL` | Attach another data pool (EC, SSD …). Assign a directory: `setfattr -n ceph.dir.layout.pool` |
| `cephfs-top` | Live per-client metrics, like top. Needs the `stats` MGR module and `client.fstop` |
| `ceph fs set FS down true` | Graceful stop: flush journals, then stop the MDS ranks. Undo: `down false` |
| `ceph fs fail FS` | Take the file system offline at once; clients hang. Back: `ceph fs set FS joinable true` |
| `ceph fs volume rm FS --yes-i-really-mean-it` | **Destroys data:** deletes the file system AND its pools. Needs `mon_allow_pool_delete=true` |

## 5. Subvolumes, snapshots and quotas

*Ceph administration* section 10. Subvolume = directory + quota.

| Command | Effect |
|---|---|
| `ceph fs subvolumegroup create FS GROUP` | Subvolume group: per tenant, or `csi` for Kubernetes |
| `ceph fs subvolume create FS SUB --size 10737418240` | Managed directory with a 10 GiB quota. `--group_name GROUP` for a non-default group |
| `ceph fs subvolume info FS SUB` | Path, quota, usage. All: `ceph fs subvolume ls FS` |
| `ceph fs subvolume getpath FS SUB` | Absolute path for mounting or `fs authorize` |
| `ceph fs subvolume resize FS SUB 21474836480` | New quota in bytes (20 GiB). `--no_shrink` refuses to go below current usage |
| `ceph fs subvolume snapshot create FS SUB SNAP` | Point-in-time snapshot. It lives in the same cluster: **not a backup** |
| `ceph fs subvolume snapshot clone FS SUB SNAP NEW` | Copy a snapshot into a new subvolume. Progress: `ceph fs clone status FS NEW` |
| `ceph fs subvolume rm FS SUB` | Delete it; refused while snapshots exist |
| `ceph fs snap-schedule add / 1h` | Hourly snapshots of a path (`snap_schedule` module). Keep 24: `… retention add / h 24` |
| `mkdir /mnt/DIR/.snap/SNAP` | Snapshot any directory; needs the `rws` cap |
| `setfattr -n ceph.quota.max_bytes -v 10737418240 /mnt/DIR` | 10 GiB quota on any directory. Enforced by the clients themselves |
