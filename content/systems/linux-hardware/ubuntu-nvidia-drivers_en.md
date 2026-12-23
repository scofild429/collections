---
title: "VII-C-02 NVIDIA Drivers"
permalink: notes/linux_handbook/ubuntu_nvidia_drivers_en
---

[[ubuntu-nvidia-drivers_zh|VII-C-02 中文版]] · [[systems/linux-hardware/index|VII-C Hardware drivers]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

A graphics card, or **GPU**, needs a **driver** before Linux can use it. A driver is a small program that lets the operating system talk to one kind of hardware. This page shows how to install the NVIDIA driver that Ubuntu recommends, get it past Secure Boot and check that the GPU works. To use the GPU inside Docker containers, see [[docker-engine-setup-and-usage_en#4. GPUs in containers|III-B-01 Docker §4]]. To see which driver the system picked for a device, see [[linux-hardware-devices-and-drivers_en#1. List PCIe devices and their drivers|VII-C-01 PCIe Devices and Drivers §1]].

## 1. Install the recommended driver

Ubuntu can detect your GPU and suggest the right driver for it and for your Ubuntu version. Use that one:

```bash
sudo apt update
ubuntu-drivers devices                   # detected GPU and recommended driver
sudo ubuntu-drivers install              # install the recommended one
# or a specific branch:   sudo ubuntu-drivers install nvidia:VERSION
# headless compute server: sudo ubuntu-drivers install --gpgpu
```

You don't need the extra graphics-drivers PPA, a third-party source of packages. For more detail, see [Ubuntu: install NVIDIA drivers](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/).

## 2. Secure Boot and MOK enrollment

Restart the computer after the install. If **Secure Boot** is on, there's one more step. Secure Boot is a startup setting that only lets signed, trusted software load. The driver is signed with a key your computer doesn't know yet, so you have to approve that key once. The key is called a **MOK** (Machine Owner Key).

1. During the install, the installer asks you to choose a password.
2. On the next restart, a blue *MOK management* screen appears.
3. Choose *Enroll MOK* and type the same password. If you skip this, the driver won't load.

## 3. Check the GPU

`nvidia-smi` lists each NVIDIA GPU with its memory use and the programs running on it. If it prints that table, the driver is working.

```bash
nvidia-smi
watch -n 1 nvidia-smi                    # live view, refresh every second
```
