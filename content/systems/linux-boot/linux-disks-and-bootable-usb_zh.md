---
title: "VII-B-01 磁盘与启动 U 盘"
unlisted: true
permalink: notes/linux_handbook/linux_disks_and_bootable_usb_zh
---

[[linux-disks-and-bootable-usb_en|VII-B-01 English]] · [[systems/linux-boot/index|VII-B 启动与恢复]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

这一篇讲在 Linux 上怎样区分各块磁盘、怎样把安装程序写进 U 盘以便用它启动电脑，以及怎样准备一块新的数据盘。另外也讲在 Windows 上怎样清空并重新设置一块磁盘。要把整个系统复制到另一块磁盘，见 [[linux-system-backup-and-restore_zh|VII-B-02 系统备份与恢复]]。

## 1. 磁盘工具与设备名

Linux 把每块磁盘都显示成 `/dev` 下的一个文件。一块磁盘会被分成几个 **分区**（partition），每个分区是独立的一部分，各自装着自己的 **文件系统**（filesystem），也就是管理文件怎样存放的那套结构。

| 命令 | 用途 |
|---|---|
| `lsblk -o NAME,SIZE,MODEL,TRAN,FSTYPE,MOUNTPOINTS` | 列出磁盘和分区。`TRAN` 显示每块盘的连接方式：`usb`、`nvme`、`sata` |
| `sudo blkid` | 显示每个文件系统的 UUID（唯一编号）和卷标 |
| `sudo fdisk -l` | 显示分区表 |
| `sudo fdisk /dev/sdX` | 以交互方式编辑分区表 |
| `sudo mkfs.ext4 /dev/sdX1` | ⚠️ 创建文件系统（会清空这个分区） |

| 磁盘类型 | 整块磁盘 | 分区 |
|---|---|---|
| SATA / USB | `/dev/sda`、`/dev/sdb`…… | `sda1`、`sda2` |
| NVMe | `/dev/nvme0n1` | `nvme0n1p1`、`nvme0n1p2` |

## 2. 制作启动 U 盘

安装程序是一个 **ISO** 文件，整个安装程序都打包在这一个文件里。下面的步骤先检查它，再把它复制到 U 盘上：

```bash
# 1. 校验下载的文件（SHA256SUMS 来自同一个发布页面）
sha256sum -c SHA256SUMS --ignore-missing

# 2. 识别 U 盘：核对 SIZE、MODEL 和 TRAN=usb
lsblk -o NAME,SIZE,MODEL,TRAN,FSTYPE,MOUNTPOINTS

# 3. 卸载它已挂载的所有分区
sudo umount /dev/sdX?*

# 4. ⚠️ 把镜像写入整个设备（sdX，不是 sdX1）
sudo dd if=ubuntu.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

- ⚠️ `dd` 会直接覆盖你指定的那块磁盘，不会再次确认。第 2 步里一定要再核对一遍名字。
- 不需要先格式化 U 盘。Ubuntu ISO 是一种*混合镜像*（hybrid image），自带分区表。
- `conv=fsync` 让 `dd` 把所有数据都写完才结束，所以命令一结束，你就可以拔下 U 盘。
- 其他做法：GNOME **磁盘 → 恢复磁盘镜像…**、Windows 上的 **Rufus**、任何系统都能用的 **balenaEtcher**，或者用 **Ventoy** 在一个 U 盘里放好几个 ISO。

## 3. 给数据盘分区并格式化

⚠️ 只在里面的数据你已经不需要的磁盘上这样做。

```bash
sudo fdisk /dev/sdX
```

| `fdisk` 中的按键 | 操作 |
|---|---|
| `g` | 新建一个空的 GPT 分区表 |
| `n` | 新建分区（一路按回车接受默认值，就会使用整块磁盘） |
| `p` | 显示分区表，检查一下 |
| `w` | 保存更改并退出 |
| `q` | **不保存**退出 |

接下来创建文件系统并 **挂载**（mount）它，也就是把它关联到一个文件夹上，这样就能使用了。`/etc/fstab` 里那一行让它每次开机都自动挂载：

```bash
sudo mkfs.ext4 -L data /dev/sdX1
sudo mkdir -p /mnt/data
sudo blkid /dev/sdX1                     # 复制 UUID
# 加入 /etc/fstab（nofail = 磁盘不在时仍能启动）：
# UUID=THE-UUID  /mnt/data  ext4  defaults,nofail  0  2
sudo mount -a                            # 立即测试 fstab 条目
```

## 4. 在 Windows 上重新初始化磁盘（diskpart）

⚠️ `clean` 会清除你选中的那块磁盘的分区表。它**不能**恢复数据，也不是安全擦除。（`clean all` 会把整块盘全部写成零，要花很长时间。）

以管理员身份运行 `diskpart`。把 `N` 换成磁盘编号，并且**在 `detail disk` 之后先停下来**，确认选对了磁盘：

```text
list disk
select disk N
detail disk
clean
convert gpt
create partition primary
format fs=ntfs quick label=Data
assign
```

`convert gpt` 可以不做；如果是较老的 MBR 磁盘，就跳过它。只执行 `create partition` 既不会格式化，也不会分配盘符，`format` 和 `assign` 才会。
