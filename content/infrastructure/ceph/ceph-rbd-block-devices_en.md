---
title: "III-E-12 RBD Block Devices"
permalink: ceph/ceph_rbd_block_devices_en
---

[[ceph-rbd-block-devices_zh|III-E-12 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

**RBD** (RADOS Block Device) turns a Ceph pool into virtual disks, called **images**. To the machine using it, an image looks like an ordinary hard disk. Under the hood it's made of 4 MiB objects, and it only takes up space as data is written (**thin provisioning**). You can take instant **snapshots** (frozen copies of a moment) and **clones** that share data with their parent until they change it (**copy-on-write**). Only the monitors (MON) and the storage daemons (OSD) are involved, plus rbd-mirror for disaster recovery. Machines use images through the kernel driver krbd, librbd (used by QEMU virtual machines), rbd-nbd or the Ceph CSI driver for Kubernetes.

This page covers images, snapshots and clones, attaching an image to a Linux machine, backups and copying to a second cluster (mirroring). It follows sections 11 and 12 of the *Ceph administration* sheet.

![III-E-15 Ceph administration sheet, sections 11 and 12: RBD](ceph_commands.svg)

## 1. What RBD is

- An image is a virtual disk spread over many RADOS objects in one pool; an object only exists once something is written to it ([[ceph-data-placement_en#2. Objects|III-E-05 objects]]).
- Reads and writes go straight from the machine to the OSDs.
- The machine puts its own file system (ext4, XFS) on the image. That file system doesn't know other machines exist: **never mount one ext4 RBD image read-write on several machines at once**, or it will be corrupted. For shared folders, use CephFS.
- Through Kubernetes CSI, each PVC becomes one image `csi-vol-…`, usable by one machine at a time (RWO) ([[ceph-csi-on-kubernetes_en#6. CephFS and RBD through CSI|III-E-14 CephFS and RBD through CSI]]).

## 2. Images, snapshots and clones

Section 11: images that grow as needed, instant snapshots, copy-on-write clones.

| Command | Effect |
|---|---|
| `rbd pool init POOL` | Get a pool ready for RBD (labels it with the `rbd` application tag) |
| `rbd create POOL/IMG --size 10G` | A 10 GiB image that only uses space as it fills. `--data-pool` puts the data in an erasure-coded pool |
| `rbd ls -l POOL` | Images and snapshots with size, parent and lock |
| `rbd info POOL/IMG` | Size, features, parent (for clones), mirroring state |
| `rbd du POOL/IMG` | Size promised vs. space actually used (fast with `fast-diff`) |
| `rbd status POOL/IMG` | Watchers = machines that have the image open. Check before removing anything |
| `rbd resize POOL/IMG --size 20G` | Make the image bigger, then grow the partition and file system inside. Shrinking needs `--allow-shrink` |
| `rbd snap create POOL/IMG@SNAP` | Instant snapshot; run `fsfreeze` first so the file system is in a clean state |
| `rbd snap ls POOL/IMG` | Snapshots with ID, size and protection. Delete one with `rbd snap rm POOL/IMG@SNAP` |
| `rbd snap rollback POOL/IMG@SNAP` | **Destroys data:** overwrites the image with the snapshot. Stop the machines using it first; anything newer is lost |
| `rbd clone POOL/IMG@SNAP POOL/NEW` | A copy-on-write child of a snapshot. `rbd flatten POOL/NEW` makes it stand on its own |
| `rbd children POOL/IMG@SNAP` | Clones that still depend on this snapshot |
| `rbd trash mv POOL/IMG` | Delete later: `rbd trash restore` brings it back until the trash is emptied |
| `rbd rm POOL/IMG` | **Destroys data:** delete for good; refused while it has snapshots or watchers |

An erasure-coded data pool needs `allow_ec_overwrites true` first ([[ceph-osd-pool-and-pg-administration_en#2. Pools, erasure coding and quotas|III-E-18 pool commands]]).

## 3. Mapping on a Linux client

| Command | Effect |
|---|---|
| `sudo rbd device map POOL/IMG --id USER` | Attach the image as the disk `/dev/rbdN` using the kernel client. Needs the keyring of `client.USER` |
| `rbd device list` | Attached images and their disk names |
| `sudo rbd device unmap /dev/rbdN` | Detach the disk; unmount its file system first |
| `rbd lock ls POOL/IMG` | Who holds the lock. If it's left over from a crash: `rbd lock rm` |

After `map`, run `mkfs` once to format it, then `mount` it like any disk. An RBD user that can only use one pool is created with `ceph auth get-or-create … 'profile rbd pool=POOL'` ([[ceph-access-control-and-cephx_en#8. Managing identities|III-E-07 managing identities]]).

## 4. Backups with export and export-diff

| Command | Effect |
|---|---|
| `rbd export POOL/IMG@SNAP FILE` | Full copy of a snapshot to a file (`-` for the screen or a pipe). Restore with `rbd import FILE POOL/NEW` |
| `rbd export-diff --from-snap S1 POOL/IMG@S2 FILE` | Incremental backup: only what changed between two snapshots. Apply it with `rbd import-diff` |

A snapshot on its own isn't a backup: it lives in the same cluster, so it's lost if the cluster is.

## 5. Mirroring to a second cluster

Section 12: mirroring keeps a copy in a second cluster, updated a little behind the original (asynchronously).

| Command | Effect |
|---|---|
| `ceph orch apply rbd-mirror --placement=H` | Start the program that fetches changes from the other cluster |
| `rbd mirror pool enable POOL image` | Turn on mirroring. Mode `image` = choose image by image; `pool` = every image that keeps a journal |
| `rbd mirror pool peer bootstrap create --site-name SITE POOL > token` | A token that links the two clusters. On the other side: `… peer bootstrap import` |
| `rbd mirror image enable POOL/IMG snapshot` | Mirror one image by taking regular mirror snapshots. Set how often with `rbd mirror snapshot schedule add` |
| `rbd mirror pool status POOL --verbose` | Mirroring health and the state of every image (`up+replaying` is good) |
| `rbd mirror image promote POOL/IMG` | Switch over (failover): make this site the main one. Use `--force` only if the other site is gone |

## 6. Performance

`rbd perf image iostat POOL` shows live figures for each image: operations per second (IOPS), throughput and delay (latency). Speed tests through librbd (`rbd bench`) are in [[ceph-cluster-operations_en#6. Monitoring, troubleshooting and benchmarks|III-E-17 monitoring and benchmarks]].
