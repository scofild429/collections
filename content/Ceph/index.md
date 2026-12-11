---
title: "Ceph"
---

# Ceph

Ceph is a distributed storage system: one object store, RADOS, behind three front ends. RBD provides block devices for VMs and Kubernetes volumes, CephFS a shared POSIX file system, and RGW S3 object storage. The notes follow three posters in this folder:

- *Ceph at a glance* (`Ceph_Structure`): the data path, CephFS, failures, access control and CSI.
- *Ceph Overview* (`Ceph_Storage`): storage foundations, architecture, CephX and Kubernetes.
- *Ceph administration* (`Ceph_Commands`): the commands and runbooks.

The commands are written for cephadm-managed clusters, Reef (18) and newer. Every note links to its Chinese version at the top.

中文：从 [[Ceph_Overview_ZH|Ceph 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[Ceph_Overview_EN|Ceph Overview]]: the three front ends, the daemons and who talks to whom, how to read the three posters, and which note explains each panel.

## How Ceph works

The concepts every front end builds on.

1. [[Ceph_Storage_Foundations_EN|Storage Foundations]]: Ceph among other storage stacks, local backends, and what a shared file view takes.
2. [[Ceph_Data_Placement_EN|Data Placement]]: object → pool → placement group → CRUSH → OSD, replication vs erasure coding, namespaces vs PGs.
3. [[Ceph_Failure_and_Recovery_EN|Failure and Recovery]]: what a failed disk or host does to each PG, and what every cluster, OSD and PG state means.
4. [[Ceph_Access_Control_and_CephX_EN|Access Control and CephX]]: identities, caps, the six-step CephX login, and the permission layers a request must pass.

## Front ends

How clients use the cluster.

1. [[CephFS_Structure_and_Subvolumes_EN|CephFS Structure and Subvolumes]]: three views of CephFS, one write step by step, and MDS, subvolume and snapshot commands.
2. [[CephFS_Mounting_and_Permissions_EN|CephFS Mounting and Permissions]]: kernel and FUSE mounts, a restricted mount, NFS, and Linux ownership after mounting.
3. [[Ceph_RBD_Block_Devices_EN|RBD Block Devices]]: images, snapshots, clones, mapping, backups and mirroring.
4. [[Ceph_RGW_and_RADOS_EN|RGW and RADOS]]: S3 gateways, users and keys, buckets, multisite, and raw objects.
5. [[Ceph_CSI_on_Kubernetes_EN|Ceph CSI on Kubernetes]]: PVC → StorageClass → subvolume or image, who holds which credential, and the ten-step lifecycle.

## Running the cluster

Day-to-day administration, with runbooks.

1. [[Ceph_Cluster_Operations_EN|Cluster Operations]]: health, cephadm, MON/MGR and central configuration, hosts, maintenance, upgrades and monitoring.
2. [[Ceph_OSD_Pool_and_PG_Administration_EN|OSD, Pool and PG Administration]]: disks, pools, PG repair, CRUSH, balancer and capacity.

## Related

- [[HPC_Parallel_File_Systems_EN|Parallel and Distributed File Systems]]: CephFS next to Lustre, GPFS and BeeGFS at an HPC site.
- [[Identity_Across_Kubernetes_HPC_CephFS_EN#7. CephFS and shared home directories|Identity Across Kubernetes, HPC and CephFS]]: keeping UID/GID consistent on CephFS home directories.
- [[K8s_Volumes_and_Persistent_Storage_EN|Volumes and Persistent Storage]]: PVs, PVCs and StorageClasses in general.
