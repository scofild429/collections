---
title: "VII-C-01 PCIe 设备与驱动"
unlisted: true
permalink: notes/linux_handbook/linux_hardware_devices_and_drivers_zh
---

[[linux-hardware-devices-and-drivers_en|VII-C-01 English]] · [[systems/linux-hardware/index|VII-C 硬件驱动]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

电脑里大多数额外加装的硬件，比如显卡、网卡或 AI 芯片，都插在一种叫 **PCIe** 的接口上。这一篇讲怎么列出这些设备，看看每个设备用的是哪个 **驱动**（让 Linux 能使用这个设备的程序），然后检查这台笔记本里的 AI 芯片 NPU。要安装 NVIDIA 显卡驱动，见 [[ubuntu-nvidia-drivers_zh|VII-C-02 NVIDIA 驱动]]。要检查网卡的连接是否正常，见 [[linux-network-troubleshooting_zh#1. 按层次的常用命令|IV-J-01 网络排错 §1]]。

## 1. 列出 PCIe 设备及其驱动

```bash
lspci -nnk                               # 所有 PCIe 功能，带 ID 和驱动
lspci -nnk -s 00:0b.0                    # 按总线地址只看一个设备
```

怎么读其中一条：

| 输出里的部分 | 意思 |
|---|---|
| `00:0b.0` | 设备在 PCIe 总线上的地址 |
| `Processing accelerators [1200]` | 设备的种类，以及它的数字代码 |
| `[8086:b03e]` | 厂商 ID : 设备 ID（`8086` 是 Intel）。用这一对 ID 去搜，就能找到合适的驱动 |
| `Kernel driver in use:` | 正在使用这个设备的驱动。如果没有这一行，说明还没有驱动接管它 |
| `Kernel modules:` | *能够*处理这个设备的驱动 |

## 2. 本机的 NPU

我的机器有一个 **NPU**（neural processing unit，神经网络处理器），这是一块专门用来低功耗运行 AI 模型的芯片。待办：安装它的驱动，并测试程序能不能用上它。

2026-12-04 的检查结果：

```text
00:0b.0 Processing accelerators [1200]: Intel Corporation Panther Lake NPU [8086:b03e] (rev 08)
	Subsystem: Lenovo Device [17aa:513e]
	Kernel driver in use: intel_vpu
	Kernel modules: intel_vpu
```

应用程序要经过好几层才能用到 NPU，每一层都得正常工作：

```mermaid
flowchart LR
  H["PCIe 上的 NPU<br/>8086:b03e"] --> K["内核驱动 intel_vpu"]
  K --> D["/dev/accel/accel0<br/>（render 组）"]
  D --> U["用户态 NPU 驱动<br/>（尚待安装）"]
  U --> A["应用程序，例如 OpenVINO"]
```

| 层次 | 检查 | 2026-12-04 的状态 |
|---|---|---|
| 内核驱动 | `lspci -nnk -s 00:0b.0` | ✅ 正在使用 `intel_vpu` |
| 设备文件 | `ls -l /dev/accel/` | ✅ `accel0`，属于 `root:render` |
| 我的用户能不能用 | `id -nG` 里有 `render` | ✅ |
| 应用程序直接打交道的驱动 | Intel 的 [linux-npu-driver](https://github.com/intel/linux-npu-driver) | ⏳ 还没安装，还要用一个应用程序测试 |
