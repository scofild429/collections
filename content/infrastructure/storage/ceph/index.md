---
title: "III.E.00 Ceph"
permalink: ceph/index
cssclasses: [reading-index]
---

Ceph uses one object store, RADOS, behind three front ends. RBD provides block devices for VMs and Kubernetes volumes, CephFS provides a shared POSIX file system, and RGW exposes S3 object storage. The commands cover cephadm-managed clusters running Reef (18) or newer.

- **[[ceph-overview_en|III.E.01 Ceph Overview]]** — Identify the three front ends, the daemons and who talks to whom. Use the panel map to follow the three posters below. [[ceph-overview_zh|III.E.01 Ceph 总览]]
- **[III.E.02 Ceph at a glance (SVG)](ceph_structure.svg)** — Trace the data path through CephFS, failures, access control and CSI.
- **[[ceph_structure.pdf|III.E.03 Ceph at a glance (PDF)]]** — Keep the printable data-path diagram beside the storage and failure examples.
- **[[ceph-storage-foundations_en|III.E.04 Storage Foundations]]** — Compare Ceph with other storage stacks and local backends. Identify what clients need to see the same files. Compare [[hpc-parallel-file-systems_en|II.D.02 parallel file systems]] for HPC workloads.
- **[[ceph-data-placement_en|III.E.05 Data Placement]]** — Trace an object through a pool and placement group (PG) to the OSDs selected by CRUSH. Compare replication with erasure coding and namespaces with PGs.
- **[[ceph-failure-and-recovery_en|III.E.06 Failure and Recovery]]** — Follow a disk or host failure through the affected PGs and interpret the cluster, OSD and PG states.
- **[[ceph-access-control-and-cephx_en|III.E.07 Access Control and CephX]]** — Identify users and capabilities, follow the six-step CephX login and check each permission layer.
- **[III.E.08 Ceph Overview poster (SVG)](ceph_storage.svg)** — Connect storage foundations and architecture with CephX and Kubernetes.
- **[[ceph_storage.pdf|III.E.09 Ceph Overview poster (PDF)]]** — Print the architecture and authentication map for the client examples.
- **[[cephfs-structure-and-subvolumes_en|III.E.10 CephFS Structure and Subvolumes]]** — Compare three views of CephFS, trace a write and try the MDS, subvolume and snapshot commands.
- **[[cephfs-mounting-and-permissions_en|III.E.11 CephFS Mounting and Permissions]]** — Compare kernel, FUSE, restricted and NFS mounts. Check Linux file ownership after mounting. Trace [[identity-across-kubernetes-hpc-cephfs_en|VI.I.03 a user ID from a Pod to CephFS]].
- **[[ceph-rbd-block-devices_en|III.E.12 RBD Block Devices]]** — Map an image, create snapshots and clones, then compare backups and mirroring.
- **[[ceph-rgw-and-rados_en|III.E.13 RGW and RADOS]]** — Follow a request through an S3 gateway to a bucket and raw objects. Check users, keys and multisite configuration.
- **[[ceph-csi-on-kubernetes_en|III.E.14 Ceph CSI on Kubernetes]]** — Follow the ten steps from a PVC and StorageClass to a subvolume or image. Identify who holds each credential.
- **[III.E.15 Ceph administration (SVG)](ceph_commands.svg)** — Locate the commands and runbooks for day-to-day cluster administration.
- **[[ceph_commands.pdf|III.E.16 Ceph administration (PDF)]]** — Keep the printable command reference alongside the operations and repair procedures.
- **[[ceph-cluster-operations_en|III.E.17 Cluster Operations]]** — Check cluster health, manage hosts with cephadm and review MON, MGR and central configuration before maintenance, upgrades and monitoring.
- **[[ceph-osd-pool-and-pg-administration_en|III.E.18 OSD, Pool and PG Administration]]** — Manage disks and pools, repair PGs and check CRUSH placement, balancing and capacity.
