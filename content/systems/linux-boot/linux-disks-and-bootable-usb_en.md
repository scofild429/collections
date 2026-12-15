---
title: "VII-B-01 Disks and Boot USB"
permalink: notes/linux_handbook/linux_disks_and_bootable_usb_en
---

[[linux-disks-and-bootable-usb_zh|VII-B-01 中文版]] · [[systems/linux-boot/index|VII-B Boot and recovery]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

This page shows how to tell disks apart on Linux, how to put an installer onto a USB stick so you can start a computer from it, and how to prepare a new data disk. It also shows how to wipe and set up a disk on Windows. To copy a whole system to another disk, see [[linux-system-backup-and-restore_en|VII-B-02 System Backup and Restore]].

## 1. Disk tools and device names

Linux shows each disk as a file under `/dev`. A disk is split into **partitions**, separate sections that each hold their own **filesystem**, the structure that keeps files organized.

| Command | Purpose |
|---|---|
| `lsblk -o NAME,SIZE,MODEL,TRAN,FSTYPE,MOUNTPOINTS` | List disks and partitions. `TRAN` shows how each is connected: `usb`, `nvme`, `sata` |
| `sudo blkid` | Show each filesystem's UUID (unique ID) and label |
| `sudo fdisk -l` | Show partition tables |
| `sudo fdisk /dev/sdX` | Edit a partition table step by step |
| `sudo mkfs.ext4 /dev/sdX1` | ⚠️ Create a filesystem (erases the partition) |

| Disk type | Whole disk | Partitions |
|---|---|---|
| SATA / USB | `/dev/sda`, `/dev/sdb`, … | `sda1`, `sda2` |
| NVMe | `/dev/nvme0n1` | `nvme0n1p1`, `nvme0n1p2` |

## 2. Create a bootable USB stick

The installer comes as an **ISO**, a single file holding the whole installer. These steps check it and copy it to the stick:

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

- ⚠️ `dd` overwrites whatever disk you name without asking. Double-check the name in step 2.
- You don't need to format the stick first. An Ubuntu ISO is a *hybrid image*: it brings its own partition table.
- `conv=fsync` makes `dd` finish writing everything before it ends, so you can pull the stick out as soon as it's done.
- Other ways to do it: GNOME **Disks → Restore Disk Image…**, **Rufus** on Windows, **balenaEtcher** on any system, or **Ventoy** to keep several ISOs on one stick.

## 3. Partition and format a data disk

⚠️ Only do this on a disk whose data you don't need.

```bash
sudo fdisk /dev/sdX
```

| Key in `fdisk` | Action |
|---|---|
| `g` | Create a new, empty GPT partition table |
| `n` | New partition (press Enter to accept the defaults, which use the whole disk) |
| `p` | Print the table to check it |
| `w` | Save the changes and exit |
| `q` | Quit **without** saving |

Next, create a filesystem and **mount** it, which means attaching it to a folder so you can use it. The `/etc/fstab` line makes it mount by itself at every startup:

```bash
sudo mkfs.ext4 -L data /dev/sdX1
sudo mkdir -p /mnt/data
sudo blkid /dev/sdX1                     # copy the UUID
# Add to /etc/fstab (nofail = still boot if the disk is missing):
# UUID=THE-UUID  /mnt/data  ext4  defaults,nofail  0  2
sudo mount -a                            # test the fstab entry now
```

## 4. Reinitialize a disk on Windows (diskpart)

⚠️ `clean` wipes the partition table of the disk you selected. It does **not** recover data, and it doesn't erase it securely either. (`clean all` writes zeros over the whole disk, which takes a long time.)

Run `diskpart` as administrator. Replace `N` with the disk number, and **stop after `detail disk`** to make sure you picked the right disk:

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

`convert gpt` is optional; leave it out for an older MBR disk. `create partition` on its own doesn't format the disk or give it a drive letter. `format` and `assign` do that.
