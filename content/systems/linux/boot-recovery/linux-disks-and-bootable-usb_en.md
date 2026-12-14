---
title: "VII.B.01 Disks, Partitions and Bootable USB Sticks"
permalink: notes/linux_handbook/linux_disks_and_bootable_usb_en
---

[[linux-disks-and-bootable-usb_zh|VII.B.01 中文版]] · [[systems/linux/boot-recovery/index|VII.B.00 Boot and recovery]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Identifying disks, writing an installer image to a USB stick, and partitioning and formatting a data disk on Linux, plus the same reinitialization on Windows. Copying a whole system to another disk is in [[linux-system-backup-and-restore_en|VII.B.02 System Backup and Restore]].

## 1. Disk tools and device names

| Command | Purpose |
|---|---|
| `lsblk -o NAME,SIZE,MODEL,TRAN,FSTYPE,MOUNTPOINTS` | List disks/partitions; `TRAN` shows `usb`, `nvme`, `sata` |
| `sudo blkid` | Show filesystem UUIDs and labels |
| `sudo fdisk -l` | Show partition tables |
| `sudo fdisk /dev/sdX` | Edit a partition table interactively |
| `sudo mkfs.ext4 /dev/sdX1` | ⚠️ Create a filesystem (erases the partition) |

| Disk type | Whole disk | Partitions |
|---|---|---|
| SATA / USB | `/dev/sda`, `/dev/sdb`, … | `sda1`, `sda2` |
| NVMe | `/dev/nvme0n1` | `nvme0n1p1`, `nvme0n1p2` |

## 2. Create a bootable USB stick

```bash
# 1. Verify the download (SHA256SUMS comes from the same release page)
sha256sum -c SHA256SUMS --ignore-missing

# 2. Identify the stick: check SIZE, MODEL, and TRAN=usb
lsblk -o NAME,SIZE,MODEL,TRAN,FSTYPE,MOUNTPOINTS

# 3. Unmount any of its mounted partitions
sudo umount /dev/sdX?*

# 4. ⚠️ Write the image to the WHOLE device (sdX, not sdX1)
sudo dd if=ubuntu.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

- No need to format first: an Ubuntu ISO is a *hybrid image* that contains its own partition table.
- `conv=fsync` makes `dd` flush everything before exiting, so the stick is safe to remove when it returns.
- Alternatives: GNOME **Disks → Restore Disk Image…**, **Rufus** on Windows, **balenaEtcher** on any OS, or **Ventoy** for a stick holding several ISOs.

## 3. Partition and format a data disk

⚠️ Only on a disk whose data you don't need.

```bash
sudo fdisk /dev/sdX
```

| Key in `fdisk` | Action |
|---|---|
| `g` | Create a new, empty GPT partition table |
| `n` | New partition (Enter accepts the defaults = whole disk) |
| `p` | Print the table to review |
| `w` | Write changes and exit |
| `q` | Quit **without** saving |

Then create a filesystem and mount it permanently:

```bash
sudo mkfs.ext4 -L data /dev/sdX1
sudo mkdir -p /mnt/data
sudo blkid /dev/sdX1                     # copy the UUID
# Add to /etc/fstab (nofail = still boot if the disk is missing):
# UUID=THE-UUID  /mnt/data  ext4  defaults,nofail  0  2
sudo mount -a                            # test the fstab entry now
```

## 4. Reinitialize a disk on Windows (diskpart)

⚠️ `clean` wipes the partition table of the selected disk. It does **not** recover data, and it is not a secure erase (`clean all` zeroes every sector, slowly).

Run `diskpart` as administrator. Replace `N`, and **stop after `detail disk`** to make sure it is the right disk:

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

`convert gpt` is optional (skip it for an MBR disk). `create partition` alone doesn't format or assign a drive letter; `format` and `assign` do.
