---
title: "Ceph"
permalink: ceph/index
---

Ceph is a distributed storage system: one object store, RADOS, behind three front ends. RBD provides block devices for VMs and Kubernetes volumes, CephFS a shared POSIX file system, and RGW S3 object storage.

The notes follow three posters in this folder.

- *Ceph at a glance* ([SVG](ceph_structure.svg) · [[ceph_structure.pdf|PDF]]): the data path, CephFS, failures, access control and CSI.
- *Ceph Overview* ([SVG](ceph_storage.svg) · [[ceph_storage.pdf|PDF]]): storage foundations, architecture, CephX and Kubernetes.
- *Ceph administration* ([SVG](ceph_commands.svg) · [[ceph_commands.pdf|PDF]]): the commands and runbooks.

The commands are written for cephadm-managed clusters, Reef (18) and newer.

中文：从 [[ceph-overview_zh|Ceph 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[ceph-overview_en|Ceph Overview]]: the three front ends, the daemons and who talks to whom, how to read the three posters, and which note explains each panel.

## How Ceph works

The concepts every front end builds on.

1. [[ceph-storage-foundations_en|Storage Foundations]] — Ceph among other storage stacks, local backends, and what a shared file view takes.
2. [[ceph-data-placement_en|Data Placement]] — object → pool → placement group → CRUSH → OSD, replication vs erasure coding, namespaces vs PGs.
3. [[ceph-failure-and-recovery_en|Failure and Recovery]] — what a failed disk or host does to each PG, and what every cluster, OSD and PG state means.
4. [[ceph-access-control-and-cephx_en|Access Control and CephX]] — identities, caps, the six-step CephX login, and the permission layers a request must pass.

## Front ends

How clients use the cluster.

1. [[cephfs-structure-and-subvolumes_en|CephFS Structure and Subvolumes]] — three views of CephFS, one write step by step, and MDS, subvolume and snapshot commands.
2. [[cephfs-mounting-and-permissions_en|CephFS Mounting and Permissions]] — kernel and FUSE mounts, a restricted mount, NFS, and Linux ownership after mounting.
3. [[ceph-rbd-block-devices_en|RBD Block Devices]] — images, snapshots, clones, mapping, backups and mirroring.
4. [[ceph-rgw-and-rados_en|RGW and RADOS]] — S3 gateways, users and keys, buckets, multisite, and raw objects.
5. [[ceph-csi-on-kubernetes_en|Ceph CSI on Kubernetes]] — PVC → StorageClass → subvolume or image, who holds which credential, and the ten-step lifecycle.

## Running the cluster

Day-to-day administration, with runbooks.

1. [[ceph-cluster-operations_en|Cluster Operations]] — health, cephadm, MON/MGR and central configuration, hosts, maintenance, upgrades and monitoring.
2. [[ceph-osd-pool-and-pg-administration_en|OSD, Pool and PG Administration]] — disks, pools, PG repair, CRUSH, balancer and capacity.

## Related

Compare [[hpc-parallel-file-systems_en|parallel file systems]] or follow [[identity-across-kubernetes-hpc-cephfs_en|a user ID from a Pod to CephFS]].
