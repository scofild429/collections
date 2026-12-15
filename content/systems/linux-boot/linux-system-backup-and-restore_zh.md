---
title: "VII-B-02 备份与恢复"
unlisted: true
permalink: notes/linux_handbook/linux_system_backup_and_restore_zh
---

[[linux-system-backup-and-restore_en|VII-B-02 English]] · [[systems/linux-boot/index|VII-B 启动与恢复]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

备份整个 Linux 系统再把它恢复回去，有两种办法。`dd` 逐块地把分区原样复制下来；`rsync` 复制的是文件，更灵活。要弄清你要处理的是哪些分区，见 [[linux-disks-and-bootable-usb_zh#1. 磁盘工具与设备名|VII-B-01 磁盘 §1]]。要让恢复后的系统重新启动起来，最后一步见 [[linux-grub-repair-and-boot-keys_zh|VII-B-03 GRUB 修复]]。

## 1. 选择方法

| 方法 | 工具 | 复制的内容 | 适用于 |
|---|---|---|---|
| 块级克隆 | `dd`、Clonezilla | 分区上的每一个块，包括文件系统的 UUID | 某一个分区一模一样的镜像 |
| 文件级复制 | `rsync` | 文件和它们的元数据（属主、权限、日期） | 灵活的备份，对目标盘大小没有要求 |

两种方法都要从 **Live U 盘** 启动后再做，而且源分区要**没有挂载**（或者只读挂载）。否则复制过程中文件可能还在变化，复制出来的数据就会前后不一致。

```mermaid
flowchart TD
  Q{"需要某个分区的精确镜像，<br/>且目标同样大或更大？"} -->|是| DD["dd 或 Clonezilla（第 2 节）"]
  Q -->|否| RS["rsync（第 3 节）"]
  DD --> B["恢复后的系统能启动吗？（第 4 节）"]
  RS --> B
```

## 2. 用 dd 做块级克隆

```bash
# ⚠️ 会覆盖 DESTINATION。先用 lsblk 核对两个名字。
sudo dd if=/dev/SOURCE_PARTITION of=/dev/DESTINATION_PARTITION bs=4M status=progress conv=fsync
```

- 目标必须**至少和整个源分区一样大**。源分区存了多少数据无关紧要，因为 `dd` 连空的块也会复制。也正因为如此，事先格式化任何一边都没有意义。
- 恢复时把两边对调：备份放在 `if=`（输入）后面，目标放在 `of=`（输出）后面。
- 如果目标更大，复制过去的文件系统还是原来的大小。之后再把它扩大：`sudo resize2fs /dev/DEST`（ext4）或 `sudo xfs_growfs MOUNTPOINT`（XFS）。
- 副本和原分区的 **UUID**（唯一编号）**相同**，系统可能会把它们混淆。要在同一台电脑里同时使用这两个分区，先给副本换一个新的 UUID：`sudo e2fsck -f /dev/DEST && sudo tune2fs -U random /dev/DEST`（ext4）。
- 只复制主分区（根分区）**不算**一个能单独启动的完整备份。它遗漏了分区表、EFI 系统分区，以及单独的 `/boot` 或 `/home`。
- Clonezilla 做的是同样的事，但只复制存有数据的块，所以快得多。

## 3. 用 rsync 做文件级备份

```bash
sudo mkdir -p /mnt/source /mnt/backup
sudo mount -o ro /dev/SOURCE_ROOT_PARTITION /mnt/source
sudo mount /dev/BACKUP_PARTITION /mnt/backup

# 先预览；输出看起来正确后再去掉 --dry-run。
sudo rsync -aAXHx --numeric-ids --dry-run /mnt/source/ /mnt/backup/LinuxBackup/
```

| 选项 | 含义 |
|---|---|
| `-a` | 归档模式：复制文件夹及其全部内容，并保留权限、属主、日期、链接和设备文件 |
| `-A` / `-X` / `-H` | 另外再保留 ACL（额外的权限）/ 扩展属性 / 硬链接 |
| `-x` | 只在一个文件系统里复制。单独的文件系统（比如 `/home` 或 `/boot/efi`）要分别备份 |
| `--numeric-ids` | 属主编号（UID/GID）原样保留，而不是按名字重新对应。恢复时这一点很重要 |
| `--delete` | 做成一模一样的镜像：源里没有的文件，会从目标里删掉。只在你确实想这样时才用 |

`/mnt/source/` 末尾的 `/` 表示这个文件夹“里面的内容”，而不是文件夹本身。参见 [rsync 手册](https://download.samba.org/pub/rsync/rsync.1)。

## 4. 让恢复后的系统能够启动

1. 把 `/etc/fstab` 里的 UUID 改成新分区的 UUID（`sudo blkid` 会显示它们）。
2. 重装 GRUB：[[linux-grub-repair-and-boot-keys_zh#4. 从 Live U 盘修复（chroot）|VII-B-03 GRUB 修复 §4]]。
