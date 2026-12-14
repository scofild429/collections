---
title: "VII.B.03 GRUB 修复与启动按键"
unlisted: true
permalink: notes/linux_handbook/linux_grub_repair_and_boot_keys_zh
---

[[linux-grub-repair-and-boot-keys_en|VII.B.03 English]] · [[systems/linux/boot-recovery/index|VII.B.00 启动与恢复]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

Linux 无法启动时怎么办：从 `grub>` 提示符临时进入一次、在运行中的系统里重装 GRUB，或从 Live U 盘修复。另附常见笔记本打开启动菜单和固件设置的按键。制作 Live U 盘见 [[linux-disks-and-bootable-usb_zh#2. 制作启动 U 盘|VII.B.01 磁盘 §2]]。

## 1. 需要哪种修复？

先确认机器的启动方式：

```bash
[ -d /sys/firmware/efi ] && echo UEFI || echo "Legacy BIOS"
```

```mermaid
flowchart TD
  S["机器无法启动"] --> G{"出现 grub> 提示符？"}
  G -->|是| A["第 2 节：从提示符临时启动一次"]
  A --> B["第 3 节：在运行中的系统里重装 GRUB"]
  G -->|"否，什么都启动不了"| C["第 4 节：用 Live U 盘启动并 chroot，<br/>然后执行第 3 节的命令"]
```

## 2. 从 grub 提示符临时启动一次

找到包含 `/boot/grub` 的分区，然后加载正常菜单。把 `N` 换成分区号：

```text
grub> ls                                  # 列出磁盘和分区
grub> ls (hd0,gptN)/boot/grub/            # 如果列出了文件，就是它
grub> set root=(hd0,gptN)
grub> set prefix=(hd0,gptN)/boot/grub
grub> insmod normal
grub> normal
```

如果 `/boot` 是单独的分区，其中的路径是 `/grub`，而不是 `/boot/grub`。

如果菜单文件已损坏，就直接启动内核。GRUB 的 `(hd0,gptN)` 和 Linux 的 `/dev/nvme0n1pN` 是同一个分区的两种叫法：

```text
grub> set root=(hd0,gptN)
grub> linux /boot/vmlinuz root=/dev/nvme0n1pN ro
grub> initrd /boot/initrd.img
grub> boot
```

这样只能进入一次。之后用第 3 节做永久修复。

## 3. 在运行中的系统里重装 GRUB

```bash
# Legacy BIOS：安装到整块磁盘（不是分区，也不是 EFI 分区）
sudo grub-install /dev/nvme0n1
sudo update-grub

# UEFI（x86-64）：FAT 格式的 EFI 系统分区必须挂载在 /boot/efi
sudo grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ubuntu
sudo update-grub
efibootmgr -v                             # 检查固件中的启动项
```

- 从 **GPT** 磁盘以 BIOS 方式启动时，GRUB 需要一个很小（1 MiB）的 *BIOS boot* 类型分区。
- **安全启动**：在以安全启动方式启动的系统上，Ubuntu 的 `grub-install` 默认安装已签名的 shim + GRUB（软件包 `shim-signed`、`grub-efi-amd64-signed`）。不要强制安装未签名版本（`--no-uefi-secure-boot`）：固件会拒绝启动它。
- **Boot-Repair** 是一个可选的第三方图形工具，可以自动完成这些步骤；但并不是必需的。参见 [GRUB 安装手册](https://www.gnu.org/software/grub/manual/grub/html_node/Installing-GRUB-using-grub_002dinstall.html)。

## 4. 从 Live U 盘修复（chroot）

已安装的系统完全无法启动时，用 Live U 盘启动，然后进入已安装的系统：

```bash
sudo mount /dev/ROOT_PARTITION /mnt
sudo mount /dev/EFI_PARTITION /mnt/boot/efi            # 仅 UEFI
for d in /dev /dev/pts /proc /sys /run; do sudo mount --bind "$d" "/mnt$d"; done
sudo mount --bind /sys/firmware/efi/efivars /mnt/sys/firmware/efi/efivars   # 仅 UEFI
sudo chroot /mnt
# 在 chroot 中：执行第 3 节的命令（不加 sudo），然后：
exit
```

## 5. 启动菜单与固件设置按键

**（个人）** 我的机器（ThinkPad）：开机时按 **F12** 显示启动菜单。

其他品牌的常用按键（因型号而异）：

| 品牌 | 启动菜单 | 固件设置 |
|---|---|---|
| Lenovo ThinkPad | F12（Enter 打开中断菜单） | F1 |
| Dell | F12 | F2 |
| HP | F9（Esc 打开启动菜单） | F10 |
| ASUS | F8 或 Esc | F2 或 Del |
| Acer | F12 | F2 |
| MSI | F11 | Del |

在运行中的 Linux 系统里，可以直接重启进入固件设置：`systemctl reboot --firmware-setup`。
