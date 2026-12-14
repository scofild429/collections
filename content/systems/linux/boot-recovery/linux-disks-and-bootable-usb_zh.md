---
title: "VII.B.01 磁盘、分区与启动 U 盘"
unlisted: true
permalink: notes/linux_handbook/linux_disks_and_bootable_usb_zh
---

[[linux-disks-and-bootable-usb_en|VII.B.01 English]] · [[systems/linux/boot-recovery/index|VII.B.00 启动与恢复]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍在 Linux 上识别磁盘、把安装镜像写入 U 盘、给数据盘分区并格式化，以及在 Windows 上做同样的重新初始化。把整个系统复制到另一块磁盘见 [[linux-system-backup-and-restore_zh|VII.B.02 系统备份与恢复]]。

## 1. 磁盘工具与设备名

| 命令 | 用途 |
|---|---|
| `lsblk -o NAME,SIZE,MODEL,TRAN,FSTYPE,MOUNTPOINTS` | 列出磁盘/分区；`TRAN` 显示 `usb`、`nvme`、`sata` |
| `sudo blkid` | 显示文件系统的 UUID 和卷标 |
| `sudo fdisk -l` | 显示分区表 |
| `sudo fdisk /dev/sdX` | 交互式编辑分区表 |
| `sudo mkfs.ext4 /dev/sdX1` | ⚠️ 创建文件系统（会清除该分区） |

| 磁盘类型 | 整块磁盘 | 分区 |
|---|---|---|
| SATA / USB | `/dev/sda`、`/dev/sdb`…… | `sda1`、`sda2` |
| NVMe | `/dev/nvme0n1` | `nvme0n1p1`、`nvme0n1p2` |

## 2. 制作启动 U 盘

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

- 不需要先格式化：Ubuntu ISO 是自带分区表的*混合镜像*。
- `conv=fsync` 让 `dd` 在退出前把数据全部写入，所以命令返回后即可安全拔出 U 盘。
- 其他方法：GNOME **磁盘 → 恢复磁盘镜像…**、Windows 上的 **Rufus**、任意系统上的 **balenaEtcher**，或者用 **Ventoy** 在一个 U 盘上放多个 ISO。

## 3. 给数据盘分区并格式化

⚠️ 只能用于数据不再需要的磁盘。

```bash
sudo fdisk /dev/sdX
```

| `fdisk` 中的按键 | 操作 |
|---|---|
| `g` | 新建一个空的 GPT 分区表 |
| `n` | 新建分区（回车接受默认值 = 整块磁盘） |
| `p` | 打印分区表以便检查 |
| `w` | 写入更改并退出 |
| `q` | **不保存**退出 |

然后创建文件系统并永久挂载：

```bash
sudo mkfs.ext4 -L data /dev/sdX1
sudo mkdir -p /mnt/data
sudo blkid /dev/sdX1                     # 复制 UUID
# 加入 /etc/fstab（nofail = 磁盘不在时仍能启动）：
# UUID=THE-UUID  /mnt/data  ext4  defaults,nofail  0  2
sudo mount -a                            # 立即测试 fstab 条目
```

## 4. 在 Windows 上重新初始化磁盘（diskpart）

⚠️ `clean` 会清除所选磁盘的分区表。它**不能**恢复数据，也不是安全擦除（`clean all` 会把每个扇区清零，很慢）。

以管理员身份运行 `diskpart`。替换 `N`，并**在 `detail disk` 之后停下来**确认是正确的磁盘：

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

`convert gpt` 是可选的（MBR 磁盘跳过）。只执行 `create partition` 既不会格式化，也不会分配盘符；`format` 和 `assign` 才会。
