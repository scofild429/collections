---
title: "III-E-11 CephFS Mounting"
permalink: ceph/cephfs_mounting_and_permissions_en
---

[[cephfs-mounting-and-permissions_zh|III-E-11 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

**CephFS** is Ceph's shared file system: many computers can use the same folders at once. **Mounting** attaches a CephFS folder to a folder on a Linux machine, so it works like any normal folder. Two separate layers then decide who gets in. The Ceph user (with its CephX permissions, called **caps**) decides *whether* a machine may mount a path at all. Ordinary Linux ownership then decides *who* may do what with each file.

This page covers what can be mounted, the two kinds of client (kernel and FUSE), a restricted mount step by step, mounting at startup, sharing over NFS and how ownership behaves once mounted. It follows panels ⑨, ⑩ and ⑮ (client side) on page 2 of *Ceph at a glance* (`ceph_structure.pdf`) and section 09 B of the *Ceph Overview* poster. Mounting through Kubernetes is in [[ceph-csi-on-kubernetes_en|III-E-14 Ceph CSI on Kubernetes]].

![III-E-08 Ceph Overview poster, section 09: Linux clients, CLI and CephFS mount](ceph_storage.svg)

## 1. CephFS or RBD

| | CephFS | RBD |
|---|---|---|
| Type | Shared file system (folders and files) | Block device (a virtual disk) |
| How to use | Mount it directly | `rbd map` it, format it, then mount it ([[ceph-rbd-block-devices_en#3. Mapping on a Linux client\|III-E-12 RBD mapping]]) |
| Machines using it | Many at the same time | Normally one at a time |

## 2. What can be mounted

A CephFS file system is a tree of folders starting at `/`, with subfolders such as `/a` and `/b`. You can mount `/`, `/a` or `/b` onto any empty folder on a Linux machine.

```bash
# Kernel client (usually needs sudo)
mount -t ceph bb@.cephfs=/filebb /home/aa/tmp
#             │   │      │       └── mount point (empty Linux directory)
#             │   │      └────────── CephFS path
#             │   └───────────────── file system
#             └───────────────────── Ceph user (client.bb)

# FUSE client (can run as a normal user)
ceph-fuse -n client.bb -r /filebb /home/aa/tmp
```

The short forms from the *Ceph administration* sheet (section 10): `sudo mount -t ceph USER@.FS=/ /mnt` (the helper reads the monitor addresses and the key from `/etc/ceph`), and with FUSE, `ceph-fuse --id USER /mnt`.

## 3. A restricted mount, step by step

*Ceph Overview* section 09 B: a user who may only use one folder.

1. The admin gives `client.student` read-write access to `/students` (`ceph fs authorize labfs client.student /students rw`; see [[ceph-access-control-and-cephx_en#8. Managing identities|III-E-07 managing identities]]).
2. `ceph.conf` and the keyring (the password file) go into `/etc/ceph` (owner root, mode 0600).
3. `mount.ceph` passes both to the kernel.
4. The kernel logs in with CephX and fetches the cluster maps.
5. The metadata server (MDS) checks that the folder being mounted is inside the allowed path.
6. Opening files and making folders (`open`, `mkdir`) goes to the MDS; reading and writing data (`read`, `write`) goes straight to the OSDs.

The source `student@.labfs=/students` reads as *user* `@` *cluster ID* (from `ceph.conf`; empty means "the one in ceph.conf") `.` *file system* `=` *CephFS path*. By default the kernel client uses the old protocol on port 6789; add the `ms_mode` option for the newer msgr v2 on port 3300.

## 4. Mount at boot, client requirements and NFS

- **Mount at startup:** add a line to `/etc/fstab` with the `_netdev` option (which tells Linux to wait for the network).
- **What the machine needs:** `ceph-common`, `ceph.conf` and the Ceph user's keyring.
- **NFS:** export CephFS over NFS-Ganesha with `ceph nfs export create cephfs --cluster-id NFS --fsname FS --pseudo-path /PSEUDO`. First: `ceph nfs cluster create NFS "H1,H2"`.

## 5. Permissions on a mounted CephFS

Panel ⑩: two separate layers, like a building pass and an office key.

| Layer | What it controls | Where it's set |
|---|---|---|
| **Ceph user** (CephX), for example `client.bb` | Whether a machine may mount a path, and read or write it | On the cluster: `ceph fs authorize cephfs client.bb /filebb rw` |
| **Linux owner** (user and group numbers, uid/gid, plus permissions) | Who may read or write each file once it's mounted | Stored in CephFS, changed with `chown` and `chmod` |

- CephFS as a whole has no single "owner". Access to a path comes from caps.
- **Good habit:** one restricted Ceph user per path. Don't use `client.admin` for ordinary machines.

**Ownership once mounted:**

- Files keep the user and group numbers stored in CephFS. Neither the Linux user who mounted them (`aa`) nor the Ceph user (`bb`) becomes the owner.
- The mount folder takes on the owner and permissions of the CephFS folder mounted there.
- `ls -l` turns the stored numbers into names using each machine's own `/etc/passwd`. **So give each person the same uid/gid on every machine.**
- New files belong to the Linux user who creates them.
- Owners can `chmod` their own files. Only root can `chown`; the change is stored in CephFS, so every machine sees it.
- Ownership and permissions stay in CephFS after unmounting.

**An optional link between the two layers.** Normally the layers are independent. If you want, Ceph caps can **limit a Ceph user to certain uids/gids** (`uid=`, `gids=`), or **take away root's special powers** (`root_squash`).

**In one line:** the Ceph user decides *whether* a machine can mount a path; normal Linux permissions decide *who* can do what with each file.

Keeping UID/GID the same across login machines, Slurm jobs and Pods (and why the MDS simply believes the UID a machine reports) is covered in [[identity-across-kubernetes-hpc-cephfs_en#7. CephFS and shared home directories|VI-I-03 Identity Across Kubernetes, HPC and CephFS]].
