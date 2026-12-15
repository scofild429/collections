---
title: "VII-B-02 Backup and Restore"
permalink: notes/linux_handbook/linux_system_backup_and_restore_en
---

[[linux-system-backup-and-restore_zh|VII-B-02 中文版]] · [[systems/linux-boot/index|VII-B Boot and recovery]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

There are two ways to back up a whole Linux system and put it back. `dd` makes an exact copy of a partition, block by block. `rsync` copies the files, which is more flexible. To work out which partitions you're dealing with, see [[linux-disks-and-bootable-usb_en#1. Disk tools and device names|VII-B-01 Disks §1]]. To make a restored system start again, finish with [[linux-grub-repair-and-boot-keys_en|VII-B-03 GRUB Repair]].

## 1. Choosing a method

| Method | Tool | Copies | Good for |
|---|---|---|---|
| Block-level clone | `dd`, Clonezilla | Every block on the partition, including the filesystem's UUID | An exact image of one partition |
| File-level copy | `rsync` | The files and their details (owner, permissions, dates) | A flexible backup, onto a disk of any size |

Do either one from a **live USB stick**, with the source partition **not mounted** (or mounted read-only). Otherwise files can change while you copy them, and the copy ends up inconsistent.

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

- The destination has to be **at least as big as the whole source partition**. It doesn't matter how full the source is, because `dd` copies every block, even empty ones. That's also why formatting either side first is pointless.
- To restore, swap the two: the backup goes after `if=` (input) and the target after `of=` (output).
- If the destination is bigger, the copied filesystem keeps its old size. Grow it afterwards: `sudo resize2fs /dev/DEST` (ext4) or `sudo xfs_growfs MOUNTPOINT` (XFS).
- The copy has the **same UUID** (unique ID) as the original, and the system can mix them up. Before using both in one computer, give the copy a new one: `sudo e2fsck -f /dev/DEST && sudo tune2fs -U random /dev/DEST` (ext4).
- Copying only the main (root) partition is **not** a complete backup that can start on its own. It leaves out the partition table, the EFI System Partition and any separate `/boot` or `/home`.
- Clonezilla does the same job but only copies blocks that hold data, so it's much faster.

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
| `-a` | Archive mode: copy folders and everything in them, and keep permissions, owners, dates, links and device files |
| `-A` / `-X` / `-H` | Also keep ACLs (extra permissions) / extended attributes / hard links |
| `-x` | Stay on one filesystem. Back up separate filesystems, such as `/home` or `/boot/efi`, separately |
| `--numeric-ids` | Keep the owner numbers (UID/GID) as they are, instead of matching them by name. This matters when you restore |
| `--delete` | Make an exact mirror: files that are missing from the source are deleted from the destination. Only use it when you mean to |

The `/` at the end of `/mnt/source/` means "what's inside" this folder, not the folder itself. See the [rsync manual](https://download.samba.org/pub/rsync/rsync.1).

## 4. Making a restored system bootable

1. In `/etc/fstab`, change the UUIDs to those of the new partitions (`sudo blkid` shows them).
2. Reinstall GRUB: [[linux-grub-repair-and-boot-keys_en#4. Repair from a live USB (chroot)|VII-B-03 GRUB Repair §4]].
