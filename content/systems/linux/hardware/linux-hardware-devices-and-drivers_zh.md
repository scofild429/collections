---
title: "VII.C.01 PCIe 设备、驱动与 NPU"
unlisted: true
permalink: notes/linux_handbook/linux_hardware_devices_and_drivers_zh
---

[[linux-hardware-devices-and-drivers_en|VII.C.01 English]] · [[systems/linux/hardware/index|VII.C.00 硬件驱动]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

如何查看 PCIe 总线上有哪些设备、每个设备使用哪个内核驱动，以及这对本机笔记本中的 NPU 说明了什么。安装 NVIDIA GPU 驱动见 [[ubuntu-nvidia-drivers_zh|VII.C.02 NVIDIA 驱动]]；检查网络接口的链路见 [[linux-network-troubleshooting_zh#1. 按层次的常用命令|IV.I.01 网络排错 §1]]。

## 1. 列出 PCIe 设备及其驱动

```bash
lspci -nnk                               # 所有 PCIe 功能，带 ID 和驱动
lspci -nnk -s 00:0b.0                    # 按总线地址只看一个设备
```

解读一条输出：

| 输出中的部分 | 含义 |
|---|---|
| `00:0b.0` | 设备的总线地址 |
| `Processing accelerators [1200]` | 设备类别及其数字代码 |
| `[8086:b03e]` | 厂商 ID : 设备 ID（`8086` = Intel）；用这对 ID 搜索合适的驱动 |
| `Kernel driver in use:` | 当前绑定到该设备的驱动；没有这一行，说明还没有驱动接管它 |
| `Kernel modules:` | *可以*处理该设备的驱动 |

## 2. 本机的 NPU

我的机器有一个 NPU。待办：安装驱动，并测试设备是否可用。

2026-12-04 的检查结果：

```text
00:0b.0 Processing accelerators [1200]: Intel Corporation Panther Lake NPU [8086:b03e] (rev 08)
	Subsystem: Lenovo Device [17aa:513e]
	Kernel driver in use: intel_vpu
	Kernel modules: intel_vpu
```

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
| 设备节点 | `ls -l /dev/accel/` | ✅ `accel0`，属主为 `root:render` |
| 当前用户的访问权限 | `id -nG` 中有 `render` | ✅ |
| 供应用程序使用的用户态驱动 | Intel 的 [linux-npu-driver](https://github.com/intel/linux-npu-driver) | ⏳ 尚待安装，并用应用程序测试 |
