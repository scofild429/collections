---
title: "VII-B-03 GRUB 与启动按键"
unlisted: true
permalink: notes/linux_handbook/linux_grub_repair_and_boot_keys_zh
---

[[linux-grub-repair-and-boot-keys_en|VII-B-03 English]] · [[systems/linux-boot/index|VII-B 启动与恢复]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

打开一台 Linux 电脑时，最先运行的是一个叫 **GRUB** 的小程序（启动引导程序），由它来启动 Linux。GRUB 一旦损坏，Linux 就无法启动。

这一篇讲三种重新进入系统的办法：从 `grub>` 提示符手动启动一次 Linux、在运行中的系统里重装 GRUB，或者用 Live U 盘修复。另外还列出了常见笔记本打开启动菜单和固件设置的按键。Live U 盘的制作方法见 [[linux-disks-and-bootable-usb_zh#2. 制作启动 U 盘|VII-B-01 磁盘 §2]]。

## 1. 需要哪种修复？

电脑开机有两种方式：较新的 **UEFI** 和较老的 **传统 BIOS**（legacy BIOS）。两种方式的修复命令不一样，所以先查看你的电脑用的是哪一种：

```bash
[ -d /sys/firmware/efi ] && echo UEFI || echo "Legacy BIOS"
```

然后按照流程图操作：

```mermaid
flowchart TD
  S["机器无法启动"] --> G{"出现 grub> 提示符？"}
  G -->|是| A["第 2 节：从提示符临时启动一次"]
  A --> B["第 3 节：在运行中的系统里重装 GRUB"]
  G -->|"否，什么都启动不了"| C["第 4 节：用 Live U 盘启动并 chroot，<br/>然后执行第 3 节的命令"]
```

## 2. 从 grub 提示符临时启动一次

如果你只看到一个空白的 `grub>` 提示符，说明 GRUB 启动了，但找不到它的菜单。找到包含 `/boot/grub` 的分区，然后加载正常的菜单。把 `N` 换成分区号：

```text
grub> ls                                  # 列出磁盘和分区
grub> ls (hd0,gptN)/boot/grub/            # 如果列出了文件，就是它
grub> set root=(hd0,gptN)
grub> set prefix=(hd0,gptN)/boot/grub
grub> insmod normal
grub> normal
```

如果 `/boot` 是单独的一个分区，它里面的路径就是 `/grub`，而不是 `/boot/grub`。

如果连菜单文件本身都坏了，就直接启动 Linux。GRUB 把这个分区叫 `(hd0,gptN)`，Linux 把同一个分区叫 `/dev/nvme0n1pN`：

```text
grub> set root=(hd0,gptN)
grub> linux /boot/vmlinuz root=/dev/nvme0n1pN ro
grub> initrd /boot/initrd.img
grub> boot
```

这样只能启动一次。要彻底修复，接着看第 3 节。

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

- 在 **GPT** 磁盘上用传统 BIOS 方式启动，需要给 GRUB 准备一个很小（1 MiB）的 *BIOS boot* 类型分区。
- **安全启动**（Secure Boot）只启动带可信签名的软件。在用安全启动开机的电脑上，Ubuntu 的 `grub-install` 默认就会安装签过名的版本（软件包 `shim-signed`、`grub-efi-amd64-signed`）。不要用 `--no-uefi-secure-boot` 强行安装未签名的版本，否则电脑会拒绝启动它。
- **Boot-Repair** 是一个第三方的图形工具，可以替你做完这些步骤，但你并不需要它。参见 [GRUB 安装手册](https://www.gnu.org/software/grub/manual/grub/html_node/Installing-GRUB-using-grub_002dinstall.html)。

## 4. 从 Live U 盘修复（chroot）

如果已安装的系统完全无法启动，就改用 Live U 盘启动电脑。然后用 `chroot` “走进”已安装的系统，就像是从它启动的一样，再在里面修复：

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

**启动菜单**（boot menu）让你选择从哪里启动，比如从 U 盘启动。**固件设置**（firmware setup，常常还被叫作 BIOS）里是电脑最底层的设置。

**（个人）** 我的机器（ThinkPad）：开机过程中按 **F12**，就会出现启动菜单。

其他品牌常用的按键（不同型号会有差别）：

| 品牌 | 启动菜单 | 固件设置 |
|---|---|---|
| Lenovo ThinkPad | F12（Enter 打开中断菜单） | F1 |
| Dell | F12 | F2 |
| HP | F9（Esc 打开启动菜单） | F10 |
| ASUS | F8 或 Esc | F2 或 Del |
| Acer | F12 | F2 |
| MSI | F11 | Del |

在运行中的 Linux 系统里，可以直接重启进入固件设置：`systemctl reboot --firmware-setup`。
