---
title: "III-E-11 CephFS 挂载"
unlisted: true
permalink: ceph/cephfs_mounting_and_permissions_zh
---

[[cephfs-mounting-and-permissions_en|III-E-11 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

**CephFS** 是 Ceph 的共享文件系统：很多台电脑可以同时使用同样的文件夹。**挂载**（mount）把一个 CephFS 文件夹接到 Linux 机器上的一个文件夹上，让它用起来和普通文件夹一样。之后由两个独立的层决定谁能进来。Ceph 用户（带着它的 CephX 权限，叫 **caps**）决定一台机器 *到底能不能* 挂载某个路径。然后普通的 Linux 属主决定 *谁* 能对每个文件做什么。

这一篇讲能挂载什么、两种客户端（内核和 FUSE）、一步步做一次受限挂载、开机自动挂载、通过 NFS 共享，以及挂载之后文件属主的表现。这一篇对应 *Ceph at a glance* 第 2 页（`ceph_structure.pdf`）的面板 ⑨、⑩ 和 ⑮（客户端部分），以及 *Ceph Overview* 海报的第 09 B 节。通过 Kubernetes 挂载见 [[ceph-csi-on-kubernetes_zh|III-E-14 Kubernetes 上的 Ceph CSI]]。

![III-E-08 Ceph Overview 海报第 09 节（英文）：Linux 客户端、命令行与 CephFS 挂载](ceph_storage.svg)

## 1. CephFS 还是 RBD

| | CephFS | RBD |
|---|---|---|
| 类型 | 共享文件系统（文件夹和文件） | 块设备（一块虚拟磁盘） |
| 怎么用 | 直接挂载 | 先 `rbd map`，再格式化，然后挂载（[[ceph-rbd-block-devices_zh#3. 在 Linux 客户端上映射\|III-E-12 RBD 映射]]） |
| 使用它的机器 | 可以同时很多台 | 通常一次一台 |

## 2. 可以挂载什么

一个 CephFS 文件系统是一棵从 `/` 开始的文件夹树，下面有 `/a`、`/b` 这样的子文件夹。你可以把 `/`、`/a` 或 `/b` 挂载到 Linux 机器上任何一个空文件夹上。

```bash
# 内核客户端（通常需要 sudo）
mount -t ceph bb@.cephfs=/filebb /home/aa/tmp
#             │   │      │       └── 挂载点（空的 Linux 目录）
#             │   │      └────────── CephFS 路径
#             │   └───────────────── 文件系统
#             └───────────────────── Ceph 用户（client.bb）

# FUSE 客户端（普通用户即可运行）
ceph-fuse -n client.bb -r /filebb /home/aa/tmp
```

*Ceph administration* 速查表（第 10 节）中的简写：`sudo mount -t ceph USER@.FS=/ /mnt`（辅助程序从 `/etc/ceph` 读取监视器地址和密钥），用 FUSE 则是 `ceph-fuse --id USER /mnt`。

## 3. 受限挂载的步骤

*Ceph Overview* 第 09 B 节的例子：一个只能使用一个文件夹的用户。

1. 管理员给 `client.student` 授予 `/students` 的读写权限（`ceph fs authorize labfs client.student /students rw`；见[[ceph-access-control-and-cephx_zh#8. 管理身份|III-E-07 管理身份]]）。
2. `ceph.conf` 和密钥环（存密钥的文件）放进 `/etc/ceph`（属主 root，权限 0600）。
3. `mount.ceph` 把两者交给内核。
4. 内核用 CephX 登录，并拿到集群映射。
5. 元数据服务器（MDS）检查要挂载的文件夹是否在允许的路径之内。
6. 打开文件和建文件夹（`open`、`mkdir`）要找 MDS；读写数据（`read`、`write`）则直接找 OSD。

来源 `student@.labfs=/students` 的读法是：*用户* `@` *集群 ID*（来自 `ceph.conf`；空着表示“ceph.conf 里的那个”）`.` *文件系统* `=` *CephFS 路径*。内核客户端默认用 6789 端口上的旧协议；加上 `ms_mode` 选项可以用 3300 端口上较新的 msgr v2。

## 4. 开机挂载、客户端要求与 NFS

- **开机挂载：**在 `/etc/fstab` 里加一行，带上 `_netdev` 选项（它告诉 Linux 要等网络就绪）。
- **机器需要什么：**`ceph-common`、`ceph.conf`，以及这个 Ceph 用户的密钥环。
- **NFS：**用 `ceph nfs export create cephfs --cluster-id NFS --fsname FS --pseudo-path /PSEUDO` 通过 NFS-Ganesha 导出 CephFS。在此之前，先执行 `ceph nfs cluster create NFS "H1,H2"`。

## 5. 已挂载 CephFS 上的权限

面板 ⑩：两个独立的层，就像大楼门禁卡和办公室钥匙。

| 层 | 控制什么 | 在哪里设置 |
|---|---|---|
| **Ceph 用户**（CephX），例如 `client.bb` | 一台机器能不能挂载某个路径，以及能不能读写 | 在集群上：`ceph fs authorize cephfs client.bb /filebb rw` |
| **Linux 属主**（用户号和组号 uid/gid，加上权限位） | 挂载之后谁能读写每个文件 | 保存在 CephFS 里，用 `chown` 和 `chmod` 修改 |

- CephFS 整体并没有一个单一的“属主”。对一个路径的访问权来自 caps。
- **好习惯：**每个路径一个受限的 Ceph 用户。普通机器不要用 `client.admin`。

**挂载之后的属主：**

- 文件保留 CephFS 里存着的用户号和组号。执行挂载的 Linux 用户（`aa`）和 Ceph 用户（`bb`）都不会变成属主。
- 挂载用的文件夹会显示挂上来的那个 CephFS 文件夹的属主和权限。
- `ls -l` 用每台机器自己的 `/etc/passwd` 把存着的数字翻译成名字。**所以每个人在每台机器上的 uid/gid 都要一样。**
- 新文件属于创建它的 Linux 用户。
- 属主可以 `chmod` 自己的文件。只有 root 能 `chown`；改动保存在 CephFS 里，所以每台机器都能看到。
- 卸载之后，属主和权限仍然留在 CephFS 里。

**两层之间可选的一条联系。**平常这两层互不相干。如果你愿意，Ceph caps 可以 **把一个 Ceph 用户限制在某些 uid/gid 上**（`uid=`、`gids=`），或者 **拿走 root 的特权**（`root_squash`）。

**一句话：**Ceph 用户决定一台机器 *能不能* 挂载某个路径；普通的 Linux 权限决定 *谁* 能对每个文件做什么。

怎样在登录机、Slurm 作业和 Pod 之间保持 UID/GID 一致（以及为什么 MDS 直接相信机器报上来的 UID），见 [[identity-across-kubernetes-hpc-cephfs_zh#7. CephFS 与共享家目录|VI-I-03 跨 Kubernetes、HPC 与 CephFS 的身份]]。
