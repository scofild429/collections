---
title: "VII.C.02 Ubuntu 上的 NVIDIA 驱动"
unlisted: true
permalink: notes/linux_handbook/ubuntu_nvidia_drivers_zh
---

[[ubuntu-nvidia-drivers_en|VII.C.02 English]] · [[systems/linux/hardware/index|VII.C.00 硬件驱动]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍安装 Ubuntu 推荐的 NVIDIA 驱动、让它通过安全启动，以及检查 GPU 是否正常工作。在 Docker 容器中使用 GPU 见 [[docker-engine-setup-and-usage_zh#4. 容器中的 GPU|III.B.02 Docker §4]]。查看内核为某个设备绑定了哪个驱动，见 [[linux-hardware-devices-and-drivers_zh#1. 列出 PCIe 设备及其驱动|VII.C.01 PCIe 设备与驱动 §1]]。

## 1. 安装推荐的驱动

使用 Ubuntu 针对你的 GPU 和系统版本推荐的驱动：

```bash
sudo apt update
ubuntu-drivers devices                   # 检测到的 GPU 和推荐的驱动
sudo ubuntu-drivers install              # 安装推荐的驱动
# 或指定分支：        sudo ubuntu-drivers install nvidia:VERSION
# 无显示器的计算服务器：sudo ubuntu-drivers install --gpgpu
```

graphics-drivers PPA 是可选的。参见 [Ubuntu：安装 NVIDIA 驱动](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/)。

## 2. 安全启动与 MOK 注册

安装后重启。如果开启了**安全启动**：

1. 安装程序会要求设置一个密码。
2. 下次启动时会出现蓝色的 *MOK management* 界面。
3. 选择 *Enroll MOK* 并输入该密码，否则驱动无法加载。

## 3. 检查 GPU

```bash
nvidia-smi
watch -n 1 nvidia-smi                    # 实时查看，每秒刷新
```
