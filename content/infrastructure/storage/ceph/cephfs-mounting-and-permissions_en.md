---
title: "III.E.11 CephFS Mounting and Permissions"
permalink: ceph/cephfs_mounting_and_permissions_en
---

[[cephfs-mounting-and-permissions_zh|III.E.11 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

Mounting attaches a CephFS directory to a Linux directory so it works like a normal folder. Two separate layers then decide access: the Ceph user (CephX caps) decides *whether* a machine may mount a path, and ordinary Linux ownership decides *who* may do what with each file. This note covers what can be mounted, the kernel and FUSE clients, a restricted mount step by step, mounting at boot, NFS export, and how ownership behaves after mounting. It follows panels ⑨, ⑩ and ⑮ (client side) on page 2 of *Ceph at a glance* (`ceph_structure.pdf`) and section 09 B of the *Ceph Overview* poster. Mounting through Kubernetes is in [[ceph-csi-on-kubernetes_en|III.E.14 Ceph CSI on Kubernetes]].

![III.E.08 Ceph Overview poster, section 09: Linux clients, CLI and CephFS mount](ceph_storage.svg)

## 1. CephFS or RBD

| | CephFS | RBD |
|---|---|---|
| Type | Shared file system | Block device (a virtual disk) |
| How to use | Mount directly | `rbd map` it, format it, then mount it ([[ceph-rbd-block-devices_en#3. Mapping on a Linux client\|III.E.12 RBD mapping]]) |
| Clients | Many at the same time | Normally one at a time |

## 2. What can be mounted

A CephFS file system is a directory tree starting at `/`, with subdirectories such as `/a` and `/b`. You can mount `/`, `/a` or `/b` onto any empty Linux directory.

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

The short forms from the *Ceph administration* sheet (section 10): `sudo mount -t ceph USER@.FS=/ /mnt` (the helper reads the MONs and key from `/etc/ceph`), and FUSE `ceph-fuse --id USER /mnt`.

## 3. A restricted mount, step by step

*Ceph Overview* section 09 B: one restricted subtree.

1. The admin authorizes `client.student`: `/students` rw (`ceph fs authorize labfs client.student /students rw`; see [[ceph-access-control-and-cephx_en#8. Managing identities|III.E.07 managing identities]]).
2. `ceph.conf` + keyring go into `/etc/ceph` (owner root, mode 0600).
3. `mount.ceph` hands both to the kernel.
4. The kernel does the CephX login and fetches the maps.
5. The MDS checks that the mount root lies inside the allowed path.
6. `open` / `mkdir` → MDS; `read` / `write` → OSDs.

The device string `student@.labfs=/students` reads as *identity* `@` *FSID* (from `ceph.conf`; empty means "the one in ceph.conf") `.` *file system* `=` *CephFS path*. The kernel client's default is the legacy protocol on port 6789; add the `ms_mode` option for msgr v2 on port 3300.

## 4. Mount at boot, client requirements and NFS

- **Mount at boot:** add an entry to `/etc/fstab` with the `_netdev` option.
- **Client requirements:** `ceph-common`, `ceph.conf`, and the Ceph user's keyring.
- **NFS:** export CephFS over NFS-Ganesha with `ceph nfs export create cephfs --cluster-id NFS --fsname FS --pseudo-path /PSEUDO`. First: `ceph nfs cluster create NFS "H1,H2"`.

## 5. Permissions on a mounted CephFS

Panel ⑩: two separate layers.

| Layer | What it controls | Where it's set |
|---|---|---|
| **Ceph user** (CephX), e.g. `client.bb` | Whether a machine may mount a path, and read or write it | On the cluster: `ceph fs authorize cephfs client.bb /filebb rw` |
| **Linux owner** (uid/gid + mode) | Who may read or write each file after mounting | Stored in CephFS, managed with `chown` and `chmod` |

- CephFS has no single "owner". Access to a path comes from caps.
- **Good practice:** one restricted Ceph user per path. Avoid `client.admin` for normal clients.

**Ownership after mounting:**

- Files keep the uid/gid stored in CephFS. Neither the Linux user who mounted them (`aa`) nor the Ceph user (`bb`) becomes the owner.
- The mount point takes on the owner and permissions of the mounted CephFS directory.
- `ls -l` translates stored uid numbers to names using the client's own `/etc/passwd`. **Keep the same uid/gid for each user on all clients.**
- New files are owned by the Linux user who creates them.
- Owners can `chmod` their own files. Only root can `chown`; the change is stored in CephFS, so every client sees it.
- Ownership and permissions stay in CephFS after unmounting.

**Optional link between the two layers.** By default the layers are independent. Ceph caps can optionally **restrict a Ceph user to certain uids/gids** (`uid=`, `gids=`), or **block root access** (`root_squash`).

**In one line:** the Ceph user decides *whether* a machine can mount a path; normal Linux permissions decide *who* can do what with each file.

Keeping UID/GID consistent across login nodes, Slurm jobs and Pods (and why the MDS trusts the UID the client reports) is covered in [[identity-across-kubernetes-hpc-cephfs_en#7. CephFS and shared home directories|VI.I.03 Identity Across Kubernetes, HPC and CephFS]].
