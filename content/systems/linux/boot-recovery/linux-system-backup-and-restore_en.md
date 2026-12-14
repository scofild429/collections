---
title: "VII.B.02 System Backup and Restore"
permalink: notes/linux_handbook/linux_system_backup_and_restore_en
---

[[linux-system-backup-and-restore_zh|VII.B.02 中文版]] · [[systems/linux/boot-recovery/index|VII.B.00 Boot and recovery]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Two ways to back up and restore a Linux system: an exact block-level clone with `dd`, and a flexible file-level copy with `rsync`. Identifying the partitions involved is in [[linux-disks-and-bootable-usb_en#1. Disk tools and device names|VII.B.01 Disks §1]]; making a restored system boot again ends in [[linux-grub-repair-and-boot-keys_en|VII.B.03 GRUB Repair]].

## 1. Choosing a method

| Method | Tool | Copies | Good for |
|---|---|---|---|
| Block-level clone | `dd`, Clonezilla | Every block, incl. filesystem UUID | Exact image of one partition |
| File-level copy | `rsync` | Files and their metadata | Flexible backup, different-size targets |

Do both from a **live USB**, with the source **unmounted** (or mounted read-only), so the copy is consistent.

```mermaid
flowchart TD
  Q{"Need an exact image of one partition,<br/>same size or larger target?"} -->|yes| DD["dd or Clonezilla (§2)"]
  Q -->|no| RS["rsync (§3)"]
  DD --> B["Restored system bootable? (§4)"]
  RS --> B
```

## 2. Block-level clone with dd

```bash
# ⚠️ Overwrites DESTINATION. Check both names with lsblk first.
sudo dd if=/dev/SOURCE_PARTITION of=/dev/DESTINATION_PARTITION bs=4M status=progress conv=fsync
```

- The destination must be **at least as large as the whole source partition**: used space doesn't matter, `dd` copies every block. Formatting either side first is pointless.
- To restore, swap the roles: the backup is `if=`, the target is `of=`.
- A larger destination keeps the old filesystem size. Grow it afterwards: `sudo resize2fs /dev/DEST` (ext4) or `sudo xfs_growfs MOUNTPOINT` (XFS).
- The clone has the **same UUID** as the original. Before using both in one system, give the copy a new one: `sudo e2fsck -f /dev/DEST && sudo tune2fs -U random /dev/DEST` (ext4).
- Cloning only the root partition is **not** a complete bootable backup: it misses the partition table, the EFI System Partition, and any separate `/boot` or `/home`.
- Clonezilla does the same job but copies only used blocks, which is much faster.

## 3. File-level backup with rsync

```bash
sudo mkdir -p /mnt/source /mnt/backup
sudo mount -o ro /dev/SOURCE_ROOT_PARTITION /mnt/source
sudo mount /dev/BACKUP_PARTITION /mnt/backup

# Preview first; remove --dry-run when the output looks right.
sudo rsync -aAXHx --numeric-ids --dry-run /mnt/source/ /mnt/backup/LinuxBackup/
```

| Option | Meaning |
|---|---|
| `-a` | Archive: recursive; keep permissions, owners, times, symlinks, devices |
| `-A` / `-X` / `-H` | Also keep ACLs / extended attributes / hard links |
| `-x` | Stay on one filesystem: back up separate filesystems (`/home`, `/boot/efi`) separately |
| `--numeric-ids` | Keep numeric UID/GID instead of mapping names (important when restoring) |
| `--delete` | Make an exact mirror: deletes destination files missing from the source. Only when intended. |

The trailing `/` in `/mnt/source/` means "the contents of" this directory. See the [rsync manual](https://download.samba.org/pub/rsync/rsync.1).

## 4. Making a restored system bootable

1. Update the UUIDs in `/etc/fstab` to the new partitions (see `sudo blkid`).
2. Reinstall GRUB: [[linux-grub-repair-and-boot-keys_en#4. Repair from a live USB (chroot)|VII.B.03 GRUB Repair §4]].
