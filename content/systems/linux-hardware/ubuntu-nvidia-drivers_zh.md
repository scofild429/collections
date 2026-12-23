---
title: "VII-C-02 NVIDIA 驱动"
unlisted: true
permalink: notes/linux_handbook/ubuntu_nvidia_drivers_zh
---

[[ubuntu-nvidia-drivers_en|VII-C-02 English]] · [[systems/linux-hardware/index|VII-C 硬件驱动]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

显卡（**GPU**）要先安装好 **驱动**（driver），Linux 才能使用它。驱动是一个小程序，让操作系统能和某一类硬件通信。这一篇讲怎样安装 Ubuntu 推荐的 NVIDIA 驱动、让它通过安全启动，以及检查 GPU 是否正常工作。要在 Docker 容器里用 GPU，见 [[docker-engine-setup-and-usage_zh#4. 容器中的 GPU|III-B-01 Docker §4]]。要查看系统给某个设备选了哪个驱动，见 [[linux-hardware-devices-and-drivers_zh#1. 列出 PCIe 设备及其驱动|VII-C-01 PCIe 设备与驱动 §1]]。

## 1. 安装推荐的驱动

Ubuntu 能识别你的 GPU，并根据它和你的 Ubuntu 版本推荐合适的驱动。直接使用推荐的驱动即可：

```bash
sudo apt update
ubuntu-drivers devices                   # 检测到的 GPU 和推荐的驱动
sudo ubuntu-drivers install              # 安装推荐的驱动
# 或指定分支：        sudo ubuntu-drivers install nvidia:VERSION
# 无显示器的计算服务器：sudo ubuntu-drivers install --gpgpu
```

你不需要额外添加 graphics-drivers PPA（一个第三方软件包来源）。更多细节见 [Ubuntu：安装 NVIDIA 驱动](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/)。

## 2. 安全启动与 MOK 注册

安装完成后重启电脑。如果开启了 **安全启动**（Secure Boot），还要多做一步。安全启动是一项开机设置，只允许加载经过签名、可信的软件。驱动是用一把你的电脑还不认识的密钥签名的，所以你必须亲自批准这把密钥一次。这把密钥叫 **MOK**（Machine Owner Key，机器所有者密钥）。

1. 安装过程中，安装程序会让你设置一个密码。
2. 下次重启时，会出现蓝色的 *MOK management* 界面。
3. 选 *Enroll MOK*，输入同一个密码。如果跳过这一步，驱动就无法加载。

## 3. 检查 GPU

`nvidia-smi` 会列出每块 NVIDIA GPU，以及它的显存用量和正在上面运行的程序。只要它能打印出这张表，驱动就在正常工作。

```bash
nvidia-smi
watch -n 1 nvidia-smi                    # 实时查看，每秒刷新
```
