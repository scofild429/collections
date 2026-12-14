---
title: "II.D.02 Parallel and Distributed File Systems"
permalink: notes/hpc/hpc_parallel_file_systems_en
---

[[hpc-parallel-file-systems_zh|II.D.02 中文版]] · [[computing/hpc/storage-io/index|II.D.00 Storage I/O]] · [[hpc-overview_en|II.A.01 HPC Overview]]

How HPC sites let thousands of processes read and write the same files at once, the storage tiers a site typically offers, and the four common systems: Lustre, IBM Storage Scale (GPFS), BeeGFS and CephFS. The drives underneath are described in [[hpc-storage-devices-hdd-ssd-nvme_en|II.D.01 Storage Devices]].

## 1. Why parallel filesystems exist

A single NFS server becomes a bottleneck when thousands of processes read and write at once. Parallel filesystems solve this with two ideas:

1. **Separate metadata from data.** Metadata (names, directories, permissions, file layout) is handled by metadata servers; file contents live on many storage servers.
2. **Stripe files across servers.** One large file is split into chunks on many storage targets, so many clients, or one client with many streams, use the aggregate bandwidth of all of them.

```mermaid
flowchart LR
  CL["Client<br/>(compute node)"] -->|"1. open: name, permissions, layout"| MD["Metadata server(s)"]
  CL -->|"2. read/write stripe 1"| S1["Storage target 1"]
  CL -->|"2. read/write stripe 2"| S2["Storage target 2"]
  CL -->|"2. read/write stripe N"| SN["Storage target N"]
```

## 2. Typical storage tiers at an HPC site

| Tier | Purpose | Typical properties |
|---|---|---|
| Home | Source code, configs, small files | Small quota, backed up, often NFS |
| Project / work | Shared group data | Larger quota, maybe backed up |
| Scratch | Running jobs' I/O | Fastest parallel filesystem, not backed up, old files purged |
| Archive | Long-term retention | Tape or object storage, slow to recall |

Which filesystem serves which tier is a site decision.

## 3. Lustre

Lustre (not "Luster") is the most widely used open-source parallel filesystem on large supercomputers. It gives clients a normal POSIX filesystem view. Its components:

| Service | Target (storage) | Role |
|---|---|---|
| MGS — management server | MGT | Cluster configuration |
| MDS — metadata server | MDT | Namespace: directories, names, permissions, file layouts |
| OSS — object storage server | OST | File contents, striped across OSTs |

- **Scaling metadata**: *DNE* (Distributed Namespace) spreads directories over several MDTs.
- **Small files**: *Data-on-MDT* (DoM) can keep the first part of a file on the MDT, so the separation of data and metadata is not absolute.
- Servers run in the kernel on ldiskfs (ext4-based) or ZFS backends, tightly tied to specific kernel versions. Powerful, but operationally demanding.

Useful client commands:

```bash
lfs df -h                          # capacity of every MDT and OST
lfs getstripe file                 # how a file is striped
lfs setstripe -c 8 -S 4M dir/      # new files in dir/: 8 OSTs, 4 MiB stripes
```

Wider striping helps large files accessed in parallel; it hurts many small files. See [Lustre architecture](https://wiki.lustre.org/Lustre_Architecture_for_Admins).

## 4. IBM Storage Scale (GPFS)

A commercial parallel filesystem widely used in HPC and enterprise. Unlike Lustre it has **no dedicated metadata server**: metadata is distributed across the nodes, and each file's metadata is coordinated by a node currently using it. It stripes data across all disks and offers policy-driven tiering (e.g. to tape).

## 5. BeeGFS

BeeGFS uses the same split into **management**, **metadata**, and **storage** services plus a **client**, and stripes files across storage targets. See [BeeGFS architecture](https://doc.beegfs.io/latest/architecture/overview.html).

It is often called "easier than Lustre" because its servers are ordinary **user-space daemons** running on top of standard local filesystems (ext4, XFS, ZFS); only the client is a kernel module. That makes installation and upgrades simpler. "Easy" still depends on scale and on how high availability is handled.

## 6. Ceph and CephFS

Ceph is a general-purpose distributed storage system built on **RADOS** (a reliable object store). It provides three interfaces on top of RADOS: object (**RGW**, S3-compatible), block (**RBD**), and filesystem (**CephFS**). See [Ceph architecture](https://docs.ceph.com/en/latest/architecture/).

| Component | Role |
|---|---|
| OSD | Stores objects on one disk; handles replication/erasure coding and recovery |
| MON | Keeps the cluster map (quorum) |
| MGR | Monitoring and management modules |
| MDS | CephFS only: coordinates the namespace and caches metadata |

- Both CephFS metadata and file data are stored as objects in **RADOS pools**; the MDS daemons manage metadata but don't own separate disks.
- **CRUSH** rules map each pool's data to OSDs and failure domains. Nothing puts metadata on SSD automatically, but you can give the metadata pool a rule that selects SSD/NVMe OSDs; Ceph recommends fast storage for it. See [creating a CephFS filesystem](https://docs.ceph.com/en/latest/cephfs/createfs/) and [CRUSH maps](https://docs.ceph.com/en/latest/rados/operations/crush-map/).
- Strengths: self-healing, flexible replication/erasure coding, one cluster serving object, block, and file. It is chosen more for flexibility and resilience than for maximum streaming bandwidth. Some HPC sites use CephFS for home or project space; scratch is more often Lustre, Storage Scale, or BeeGFS.

The Ceph notes cover all of this in depth, starting from [[ceph-overview_en|III.E.01 Ceph Overview]]: the daemons, pools and placement groups, CephFS subvolumes and mounting, and Ceph CSI on Kubernetes.

## 7. Comparison

| | Lustre | Storage Scale (GPFS) | BeeGFS | CephFS | NFS |
|---|---|---|---|---|---|
| Metadata | Dedicated MDS/MDT; DNE scales out | Distributed across nodes | Dedicated metadata service(s) | MDS daemons; stored in RADOS | Single server |
| Data | Striped across OSTs | Striped across all disks | Striped across storage targets | Objects placed by CRUSH | One server |
| Server software | Kernel space | Kernel space | User space | User space | Kernel or user space |
| Typical HPC role | Large-scale scratch | Scratch, project, enterprise | Scratch on small/medium clusters | Home/project, cloud storage | Home, software trees |
