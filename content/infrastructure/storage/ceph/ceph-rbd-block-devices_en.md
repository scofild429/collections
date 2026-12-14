---
title: "III.E.12 Ceph RBD Block Devices"
permalink: ceph/ceph_rbd_block_devices_en
---

[[ceph-rbd-block-devices_zh|III.E.12 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

RBD (RADOS Block Device) turns a pool into virtual disks: thin-provisioned images made of 4 MiB objects, with instant snapshots and copy-on-write clones. Only MONs and OSDs are involved (plus rbd-mirror for disaster recovery); clients are the kernel driver krbd, librbd (QEMU), rbd-nbd and the Ceph CSI driver. This note covers images, snapshots and clones, mapping an image on a Linux host, backups, and mirroring to a second cluster. It follows sections 11 and 12 of the *Ceph administration* sheet.

![III.E.15 Ceph administration sheet, sections 11 and 12: RBD](ceph_commands.svg)

## 1. What RBD is

- An image is a virtual disk striped over RADOS objects in one pool; objects exist only once written ([[ceph-data-placement_en#2. Objects|III.E.05 objects]]).
- Block I/O goes straight from the client to the OSDs.
- The client puts its own file system (ext4, XFS) on the image. That file system is not cluster-aware: **never mount one ext4 RBD image read-write on several hosts.** For shared directories use CephFS.
- Through Kubernetes CSI, one PVC becomes one image `csi-vol-…`, access mode RWO ([[ceph-csi-on-kubernetes_en#6. CephFS and RBD through CSI|III.E.14 CephFS and RBD through CSI]]).

## 2. Images, snapshots and clones

Section 11: thin images, instant snapshots, COW clones.

| Command | Effect |
|---|---|
| `rbd pool init POOL` | Prepare a pool for RBD (sets the `rbd` application tag) |
| `rbd create POOL/IMG --size 10G` | Thin 10 GiB image. `--data-pool` selects an EC data pool |
| `rbd ls -l POOL` | Images and snapshots with size, parent and lock |
| `rbd info POOL/IMG` | Size, features, parent (for clones), mirroring state |
| `rbd du POOL/IMG` | Provisioned vs. used space (fast with `fast-diff`) |
| `rbd status POOL/IMG` | Watchers = clients that have the image open. Check before any removal |
| `rbd resize POOL/IMG --size 20G` | Grow the image, then the partition and file system inside. Shrinking needs `--allow-shrink` |
| `rbd snap create POOL/IMG@SNAP` | Instant snapshot; `fsfreeze` first for consistency |
| `rbd snap ls POOL/IMG` | Snapshots with id, size and protection. Delete one: `rbd snap rm POOL/IMG@SNAP` |
| `rbd snap rollback POOL/IMG@SNAP` | **Destroys data:** overwrites the image with the snapshot. Stop clients first; newer data is lost |
| `rbd clone POOL/IMG@SNAP POOL/NEW` | Copy-on-write child of a snapshot. `rbd flatten POOL/NEW` makes it independent |
| `rbd children POOL/IMG@SNAP` | Clones that still depend on this snapshot |
| `rbd trash mv POOL/IMG` | Deferred delete: `rbd trash restore` brings it back until the trash is purged |
| `rbd rm POOL/IMG` | **Destroys data:** delete for good; refused with snapshots or watchers |

An EC data pool needs `allow_ec_overwrites true` first ([[ceph-osd-pool-and-pg-administration_en#2. Pools, erasure coding and quotas|III.E.18 pool commands]]).

## 3. Mapping on a Linux client

| Command | Effect |
|---|---|
| `sudo rbd device map POOL/IMG --id USER` | Attach the image as `/dev/rbdN` with the kernel client. Needs the keyring of `client.USER` |
| `rbd device list` | Mapped images and their device paths |
| `sudo rbd device unmap /dev/rbdN` | Detach the device; unmount its file system first |
| `rbd lock ls POOL/IMG` | Lock holder. Stale after a crash: `rbd lock rm` |

After `map`: `mkfs` once, then `mount` like any disk. An RBD user limited to one pool is created with `ceph auth get-or-create … 'profile rbd pool=POOL'` ([[ceph-access-control-and-cephx_en#8. Managing identities|III.E.07 managing identities]]).

## 4. Backups with export and export-diff

| Command | Effect |
|---|---|
| `rbd export POOL/IMG@SNAP FILE` | Full copy of a snapshot to a file (`-` for stdout). Restore: `rbd import FILE POOL/NEW` |
| `rbd export-diff --from-snap S1 POOL/IMG@S2 FILE` | Incremental backup: only the changes between two snapshots. Apply: `rbd import-diff` |

A snapshot alone is not a backup: it lives in the same cluster.

## 5. Mirroring to a second cluster

Section 12: mirroring = an asynchronous copy to a second cluster.

| Command | Effect |
|---|---|
| `ceph orch apply rbd-mirror --placement=H` | Deploy the daemon that pulls changes from the peer |
| `rbd mirror pool enable POOL image` | Turn on mirroring. Mode `image` = opt in per image; `pool` = every journaled image |
| `rbd mirror pool peer bootstrap create --site-name SITE POOL > token` | Token that links two clusters. Other side: `… peer bootstrap import` |
| `rbd mirror image enable POOL/IMG snapshot` | Mirror one image by periodic mirror-snapshots. Interval: `rbd mirror snapshot schedule add` |
| `rbd mirror pool status POOL --verbose` | Mirror health and the state of every image (`up+replaying` is good) |
| `rbd mirror image promote POOL/IMG` | Failover: make this site the primary. `--force` only if the other site is dead |

## 6. Performance

`rbd perf image iostat POOL` shows live IOPS, throughput and latency per image. Benchmarking through librbd (`rbd bench`) is in [[ceph-cluster-operations_en#6. Monitoring, troubleshooting and benchmarks|III.E.17 monitoring and benchmarks]].
