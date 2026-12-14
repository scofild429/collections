---
title: "VII.B.03 GRUB Repair and Boot Keys"
permalink: notes/linux_handbook/linux_grub_repair_and_boot_keys_en
---

[[linux-grub-repair-and-boot-keys_zh|VII.B.03 中文版]] · [[systems/linux/boot-recovery/index|VII.B.00 Boot and recovery]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

What to do when Linux no longer boots: get in once from the `grub>` prompt, reinstall GRUB from the running system, or repair it from a live USB. Also the keys that open the boot menu and firmware setup on common laptops. Writing the live USB is in [[linux-disks-and-bootable-usb_en#2. Create a bootable USB stick|VII.B.01 Disks §2]].

## 1. Which repair do you need?

First find out how the machine boots:

```bash
[ -d /sys/firmware/efi ] && echo UEFI || echo "Legacy BIOS"
```

```mermaid
flowchart TD
  S["Machine doesn't boot"] --> G{"grub> prompt appears?"}
  G -->|yes| A["§2: boot once from the prompt"]
  A --> B["§3: reinstall GRUB from the running system"]
  G -->|"no, nothing boots"| C["§4: boot a live USB, chroot,<br/>then run the commands from §3"]
```

## 2. Boot once from the grub prompt

Find the partition that contains `/boot/grub`, then load the normal menu. Replace `N` with the partition number:

```text
grub> ls                                  # list disks and partitions
grub> ls (hd0,gptN)/boot/grub/            # found it if this lists files
grub> set root=(hd0,gptN)
grub> set prefix=(hd0,gptN)/boot/grub
grub> insmod normal
grub> normal
```

If `/boot` is a separate partition, the path inside it is `/grub`, not `/boot/grub`.

If the menu files are broken, boot the kernel directly. GRUB's `(hd0,gptN)` and Linux's `/dev/nvme0n1pN` are two names for the same partition:

```text
grub> set root=(hd0,gptN)
grub> linux /boot/vmlinuz root=/dev/nvme0n1pN ro
grub> initrd /boot/initrd.img
grub> boot
```

This only gets you in once. Then make the repair permanent with §3.

## 3. Reinstall GRUB from the running system

```bash
# Legacy BIOS: install to the WHOLE DISK (not a partition, not the EFI partition)
sudo grub-install /dev/nvme0n1
sudo update-grub

# UEFI (x86-64): the FAT EFI System Partition must be mounted at /boot/efi
sudo grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ubuntu
sudo update-grub
efibootmgr -v                             # check the firmware's boot entries
```

- BIOS boot from a **GPT** disk needs a tiny (1 MiB) partition of type *BIOS boot* for GRUB.
- **Secure Boot**: on a system booted with Secure Boot, Ubuntu's `grub-install` installs the signed shim + GRUB by default (packages `shim-signed`, `grub-efi-amd64-signed`). Don't force an unsigned installation (`--no-uefi-secure-boot`): the firmware would refuse to boot it.
- **Boot-Repair** is an optional third-party GUI that automates this; it isn't required. See the [GRUB installation manual](https://www.gnu.org/software/grub/manual/grub/html_node/Installing-GRUB-using-grub_002dinstall.html).

## 4. Repair from a live USB (chroot)

When the installed system doesn't boot at all, boot a live USB, then enter the installed system:

```bash
sudo mount /dev/ROOT_PARTITION /mnt
sudo mount /dev/EFI_PARTITION /mnt/boot/efi            # UEFI only
for d in /dev /dev/pts /proc /sys /run; do sudo mount --bind "$d" "/mnt$d"; done
sudo mount --bind /sys/firmware/efi/efivars /mnt/sys/firmware/efi/efivars   # UEFI only
sudo chroot /mnt
# Inside the chroot: run the commands from §3 (without sudo), then:
exit
```

## 5. Boot menu and firmware setup keys

**(personal)** My machine (ThinkPad): **F12** during power-on shows the boot menu.

Common keys on other brands (they vary by model):

| Brand | Boot menu | Firmware setup |
|---|---|---|
| Lenovo ThinkPad | F12 (Enter for the interrupt menu) | F1 |
| Dell | F12 | F2 |
| HP | F9 (Esc for the startup menu) | F10 |
| ASUS | F8 or Esc | F2 or Del |
| Acer | F12 | F2 |
| MSI | F11 | Del |

From a running Linux system you can reboot straight into firmware setup: `systemctl reboot --firmware-setup`.
