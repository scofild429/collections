---
title: "VII.C.02 NVIDIA Drivers on Ubuntu"
permalink: notes/linux_handbook/ubuntu_nvidia_drivers_en
---

[[ubuntu-nvidia-drivers_zh|VII.C.02 中文版]] · [[systems/linux/hardware/index|VII.C.00 Hardware drivers]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Installing the NVIDIA driver Ubuntu recommends, getting it past Secure Boot, and checking that the GPU works. Using the GPU inside Docker containers is in [[docker-engine-setup-and-usage_en#4. GPUs in containers|III.B.02 Docker §4]]. Which driver the kernel bound to a device is shown in [[linux-hardware-devices-and-drivers_en#1. List PCIe devices and their drivers|VII.C.01 PCIe Devices and Drivers §1]].

## 1. Install the recommended driver

Use the driver Ubuntu recommends for your GPU and release:

```bash
sudo apt update
ubuntu-drivers devices                   # detected GPU and recommended driver
sudo ubuntu-drivers install              # install the recommended one
# or a specific branch:   sudo ubuntu-drivers install nvidia:VERSION
# headless compute server: sudo ubuntu-drivers install --gpgpu
```

A graphics-drivers PPA is optional. See [Ubuntu: install NVIDIA drivers](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/).

## 2. Secure Boot and MOK enrollment

Reboot after installing. With **Secure Boot** on:

1. The installer asks for a password.
2. The next boot shows the blue *MOK management* screen.
3. Choose *Enroll MOK* and enter that password, or the driver won't load.

## 3. Check the GPU

```bash
nvidia-smi
watch -n 1 nvidia-smi                    # live view, refresh every second
```
