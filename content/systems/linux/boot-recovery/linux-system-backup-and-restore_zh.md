---
title: "VII.B.02 系统备份与恢复"
unlisted: true
permalink: notes/linux_handbook/linux_system_backup_and_restore_zh
---

[[linux-system-backup-and-restore_en|VII.B.02 English]] · [[systems/linux/boot-recovery/index|VII.B.00 启动与恢复]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍备份和恢复 Linux 系统的两种方法：用 `dd` 做精确的块级克隆，用 `rsync` 做灵活的文件级复制。识别相关分区见 [[linux-disks-and-bootable-usb_zh#1. 磁盘工具与设备名|VII.B.01 磁盘 §1]]；让恢复后的系统重新启动，最后一步见 [[linux-grub-repair-and-boot-keys_zh|VII.B.03 GRUB 修复]]。

## 1. 选择方法

| 方法 | 工具 | 复制的内容 | 适用于 |
|---|---|---|---|
| 块级克隆 | `dd`、Clonezilla | 每一个块，包括文件系统 UUID | 某个分区的精确镜像 |
| 文件级复制 | `rsync` | 文件及其元数据 | 灵活备份，目标大小可以不同 |

两种方法都应在 **Live U 盘**中进行，并且源分区**未挂载**（或只读挂载），这样复制的内容才一致。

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

- 目标必须**至少和整个源分区一样大**：已用空间多少无关紧要，`dd` 会复制每一个块。事先格式化任何一方都没有意义。
- 恢复时把角色对调：备份作为 `if=`，目标作为 `of=`。
- 目标更大时，文件系统仍保持原来的大小。之后再扩展：`sudo resize2fs /dev/DEST`（ext4）或 `sudo xfs_growfs MOUNTPOINT`（XFS）。
- 克隆与原分区的 **UUID 相同**。在同一个系统中同时使用两者之前，给副本一个新的 UUID：`sudo e2fsck -f /dev/DEST && sudo tune2fs -U random /dev/DEST`（ext4）。
- 只克隆根分区**不是**完整的可启动备份：它缺少分区表、EFI 系统分区，以及任何单独的 `/boot` 或 `/home`。
- Clonezilla 做同样的事，但只复制已用的块，快得多。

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
| `-a` | 归档：递归；保留权限、属主、时间、符号链接、设备文件 |
| `-A` / `-X` / `-H` | 另外保留 ACL / 扩展属性 / 硬链接 |
| `-x` | 不跨越文件系统：单独的文件系统（`/home`、`/boot/efi`）要分别备份 |
| `--numeric-ids` | 保留数字 UID/GID，而不是按名字映射（恢复时很重要） |
| `--delete` | 做成精确镜像：删除源中已不存在的目标文件。只在确实需要时使用。 |

`/mnt/source/` 末尾的 `/` 表示“该目录的内容”。参见 [rsync 手册](https://download.samba.org/pub/rsync/rsync.1)。

## 4. 让恢复后的系统能够启动

1. 把 `/etc/fstab` 中的 UUID 更新为新分区的 UUID（见 `sudo blkid`）。
2. 重装 GRUB：[[linux-grub-repair-and-boot-keys_zh#4. 从 Live U 盘修复（chroot）|VII.B.03 GRUB 修复 §4]]。
