---
title: "VII-B-03 GRUB and Boot Keys"
permalink: notes/linux_handbook/linux_grub_repair_and_boot_keys_en
---

[[linux-grub-repair-and-boot-keys_zh|VII-B-03 中文版]] · [[systems/linux-boot/index|VII-B Boot and recovery]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

When you switch on a Linux computer, a small program called **GRUB** (the boot loader) runs first and starts Linux. If GRUB breaks, Linux won't start.

This page shows three ways back in: start Linux once by hand from the `grub>` prompt, reinstall GRUB from the running system, or repair it from a live USB stick. It also lists the keys that open the boot menu and the firmware settings on common laptops. How to make the live USB stick is in [[linux-disks-and-bootable-usb_en#2. Create a bootable USB stick|VII-B-01 Disks §2]].

## 1. Which repair do you need?

Computers start up in one of two ways: the modern **UEFI** or the older **legacy BIOS**. The repair commands differ, so check which one yours uses:

```bash
[ -d /sys/firmware/efi ] && echo UEFI || echo "Legacy BIOS"
```

Then follow the chart:

```mermaid
flowchart TD
  S["Machine doesn't boot"] --> G{"grub> prompt appears?"}
  G -->|yes| A["§2: boot once from the prompt"]
  A --> B["§3: reinstall GRUB from the running system"]
  G -->|"no, nothing boots"| C["§4: boot a live USB, chroot,<br/>then run the commands from §3"]
```

## 2. Boot once from the grub prompt

If you see a bare `grub>` prompt, GRUB started but couldn't find its menu. Find the partition that holds `/boot/grub`, then load the normal menu. Replace `N` with the partition number:

```text
grub> ls                                  # list disks and partitions
grub> ls (hd0,gptN)/boot/grub/            # found it if this lists files
grub> set root=(hd0,gptN)
grub> set prefix=(hd0,gptN)/boot/grub
grub> insmod normal
grub> normal
```

If `/boot` is its own partition, the path inside it is `/grub`, not `/boot/grub`.

If the menu files themselves are broken, start Linux directly. GRUB calls the partition `(hd0,gptN)` and Linux calls the same partition `/dev/nvme0n1pN`:

```text
grub> set root=(hd0,gptN)
grub> linux /boot/vmlinuz root=/dev/nvme0n1pN ro
grub> initrd /boot/initrd.img
grub> boot
```

This only gets you in once. To fix it for good, continue with §3.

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

- Starting with legacy BIOS from a **GPT** disk needs a tiny (1 MiB) partition of the type *BIOS boot* for GRUB.
- **Secure Boot** only starts software with a trusted signature. On a computer that started with Secure Boot, Ubuntu's `grub-install` installs the signed versions (packages `shim-signed`, `grub-efi-amd64-signed`) by default. Don't force an unsigned install with `--no-uefi-secure-boot`, because the computer would refuse to start it.
- **Boot-Repair** is an optional graphical tool from a third party that does all this for you. You don't need it. See the [GRUB installation manual](https://www.gnu.org/software/grub/manual/grub/html_node/Installing-GRUB-using-grub_002dinstall.html).

## 4. Repair from a live USB (chroot)

If the installed system doesn't start at all, start the computer from a live USB stick instead. Then use `chroot` to step inside the installed system, as if you had started it, and repair it from there:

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

The **boot menu** lets you choose what to start from, such as a USB stick. The **firmware setup** (often still called the BIOS) holds the computer's low-level settings.

**(personal)** My machine (ThinkPad): press **F12** while it's switching on to get the boot menu.

Common keys on other brands (they vary by model):

| Brand | Boot menu | Firmware setup |
|---|---|---|
| Lenovo ThinkPad | F12 (Enter for the interrupt menu) | F1 |
| Dell | F12 | F2 |
| HP | F9 (Esc for the startup menu) | F10 |
| ASUS | F8 or Esc | F2 or Del |
| Acer | F12 | F2 |
| MSI | F11 | Del |

From a running Linux system, you can restart straight into the firmware setup: `systemctl reboot --firmware-setup`.
