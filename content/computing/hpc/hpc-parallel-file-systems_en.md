---
title: "II-A-08 Parallel Filesystems"
permalink: notes/hpc/hpc_parallel_file_systems_en
---

[[hpc-parallel-file-systems_zh|II-A-08 中文版]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_en|II-A-01 HPC Overview]]

On a computing cluster, thousands of programs may read and write the same files at the same moment. An ordinary file server can't keep up with that. This page explains how **parallel file systems** handle it, what kinds of storage space a computing center usually offers, and how the four common systems compare: Lustre, IBM Storage Scale (GPFS), BeeGFS and CephFS. The drives underneath are described in [[hpc-storage-devices-hdd-ssd-nvme_en|II-A-07 Storage Devices]].

## 1. Why parallel filesystems exist

NFS is the usual way to share files from one server over a network. When thousands of programs read and write at once, that one server becomes the bottleneck, like a single checkout in a busy supermarket. Parallel file systems fix this with two ideas:

1. **Keep the file details apart from the file contents.** Details such as names, folders, permissions and where each piece is stored are called **metadata**. Metadata servers look after them, while the file contents live on many separate storage servers.
2. **Spread each file over many servers (striping).** A big file is cut into chunks stored on many storage targets. Many computers, or one computer reading in many streams at once, can then use the combined speed of all of them.

```mermaid
flowchart LR
  CL["Client<br/>(compute node)"] -->|"1. open: name, permissions, layout"| MD["Metadata server(s)"]
  CL -->|"2. read/write stripe 1"| S1["Storage target 1"]
  CL -->|"2. read/write stripe 2"| S2["Storage target 2"]
  CL -->|"2. read/write stripe N"| SN["Storage target N"]
```

## 2. Typical storage tiers at an HPC site

A computing center usually offers several kinds of space, each with different rules:

| Tier | Purpose | Typical properties |
|---|---|---|
| Home | Source code, settings, small files | Small space limit, backed up, often NFS |
| Project / work | Data a group shares | More space, sometimes backed up |
| Scratch | Reading and writing by running jobs | The fastest parallel file system. Not backed up, and old files are deleted automatically |
| Archive | Keeping data for years | Tape or object storage, slow to get data back |

Each center decides which file system serves which kind of space.

## 3. Lustre

Lustre (not "Luster") is the most widely used free, open-source parallel file system on large supercomputers. To the computers using it, it looks like a normal file system (a POSIX file system). It has three kinds of servers, each with its own storage (its "target"):

| Service | Target (storage) | Role |
|---|---|---|
| MGS — management server | MGT | Cluster configuration |
| MDS — metadata server | MDT | Namespace: directories, names, permissions, file layouts |
| OSS — object storage server | OST | File contents, striped across OSTs |

- **More metadata capacity**: *DNE* (Distributed Namespace) spreads folders over several MDTs.
- **Small files**: *Data-on-MDT* (DoM) can keep the start of a file on the MDT, so data and metadata aren't always completely apart.
- The servers run inside the Linux kernel and store their data with ldiskfs (based on ext4) or ZFS. They're tied closely to particular kernel versions. Lustre is powerful, but hard work to run.

Useful commands on a computer that uses Lustre:

```bash
lfs df -h                          # capacity of every MDT and OST
lfs getstripe file                 # how a file is striped
lfs setstripe -c 8 -S 4M dir/      # new files in dir/: 8 OSTs, 4 MiB stripes
```

Spreading a file over more OSTs helps big files that many programs read at once. It hurts when you have lots of small files. See [Lustre architecture](https://wiki.lustre.org/Lustre_Architecture_for_Admins).

## 4. IBM Storage Scale (GPFS)

Storage Scale is a paid parallel file system, common both in HPC and in large companies. Unlike Lustre, it has **no separate metadata server**. Metadata is spread across the servers, and a computer currently using a file looks after that file's metadata. It stripes data across all disks and can move files between kinds of storage (for example to tape) by rules you set.

## 5. BeeGFS

BeeGFS splits the work the same way, into **management**, **metadata** and **storage** services plus a **client** on each computer that uses it. It also stripes files across storage targets. See [BeeGFS architecture](https://doc.beegfs.io/latest/architecture/overview.html).

People often call it "easier than Lustre". Its servers are ordinary programs running in the background (**user-space daemons**) on top of normal file systems (ext4, XFS, ZFS), and only the client is part of the kernel (a kernel module). That makes installing and upgrading simpler. How easy it really is still depends on its size and on how you keep it running when a server fails (high availability).

## 6. Ceph and CephFS

Ceph is a general storage system that spreads data across many servers. Its base is **RADOS**, a reliable store for **objects** (chunks of data with a name). On top of RADOS it offers three ways in: object storage (**RGW**, which works like Amazon S3), virtual disks (**RBD**, block storage) and a shared file system (**CephFS**). See [Ceph architecture](https://docs.ceph.com/en/latest/architecture/).

| Component | Role |
|---|---|
| OSD | Stores objects on one disk. Keeps the extra copies (replication) or repair data (erasure coding), and rebuilds data after a failure |
| MON | Keeps the master map of the cluster; several MONs must agree (a quorum) |
| MGR | Monitoring and management add-ons |
| MDS | CephFS only: keeps track of folders and file names, and caches metadata |

- In CephFS, both the metadata and the file contents are stored as objects in **RADOS pools** (named groups of objects). The MDS servers manage metadata, but they don't have disks of their own.
- **CRUSH** rules decide which OSDs hold each pool's data, and keep copies apart so one failure (a disk, a server, a rack) can't take out all of them. Ceph doesn't put metadata on SSDs by itself. You can give the metadata pool a rule that picks SSD or NVMe OSDs, and Ceph recommends fast storage for it. See [creating a CephFS filesystem](https://docs.ceph.com/en/latest/cephfs/createfs/) and [CRUSH maps](https://docs.ceph.com/en/latest/rados/operations/crush-map/).
- Strengths: it repairs itself, offers flexible ways to protect data and serves object, block and file storage from one cluster. People choose it more for flexibility and resilience than for top streaming speed. Some computing centers use CephFS for home or project space. Scratch space more often runs on Lustre, Storage Scale or BeeGFS.

The Ceph notes cover all of this in depth, starting from [[ceph-overview_en|III-E-01 Ceph Overview]]: the services, pools and placement groups, CephFS subvolumes and mounting, and using Ceph from Kubernetes (Ceph CSI).

## 7. Comparison

"Kernel space" means the server software runs inside the operating system's core; "user space" means it runs as an ordinary program.

| | Lustre | Storage Scale (GPFS) | BeeGFS | CephFS | NFS |
|---|---|---|---|---|---|
| Metadata | Dedicated MDS/MDT; DNE scales out | Distributed across nodes | Dedicated metadata service(s) | MDS daemons; stored in RADOS | Single server |
| Data | Striped across OSTs | Striped across all disks | Striped across storage targets | Objects placed by CRUSH | One server |
| Server software | Kernel space | Kernel space | User space | User space | Kernel or user space |
| Typical HPC role | Large-scale scratch | Scratch, project, enterprise | Scratch on small/medium clusters | Home/project, cloud storage | Home, software trees |
