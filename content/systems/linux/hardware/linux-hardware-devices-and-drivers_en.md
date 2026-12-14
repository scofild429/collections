---
title: "VII.C.01 PCIe Devices, Drivers and the NPU"
permalink: notes/linux_handbook/linux_hardware_devices_and_drivers_en
---

[[linux-hardware-devices-and-drivers_zh|VII.C.01 中文版]] · [[systems/linux/hardware/index|VII.C.00 Hardware drivers]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

How to see which devices sit on the PCIe bus and which kernel driver each one uses, and what that shows for the NPU in this laptop. Installing the NVIDIA GPU driver is in [[ubuntu-nvidia-drivers_en|VII.C.02 NVIDIA Drivers]]; checking a network interface's link is in [[linux-network-troubleshooting_en#1. Commands by layer|IV.I.01 Network Troubleshooting §1]].

## 1. List PCIe devices and their drivers

```bash
lspci -nnk                               # every PCIe function, with IDs and drivers
lspci -nnk -s 00:0b.0                    # one device, by its bus address
```

Reading one entry:

| Part of the output | Meaning |
|---|---|
| `00:0b.0` | Bus address of the device |
| `Processing accelerators [1200]` | Device class and its numeric code |
| `[8086:b03e]` | Vendor ID : device ID (`8086` = Intel); search for this pair to find the right driver |
| `Kernel driver in use:` | The driver bound to the device right now; if this line is missing, no driver has claimed it |
| `Kernel modules:` | Drivers that *could* handle the device |

## 2. The NPU in this machine

My machine has an NPU. To do: install the driver and test whether the device is available.

Checked on 2026-12-04:

```text
00:0b.0 Processing accelerators [1200]: Intel Corporation Panther Lake NPU [8086:b03e] (rev 08)
	Subsystem: Lenovo Device [17aa:513e]
	Kernel driver in use: intel_vpu
	Kernel modules: intel_vpu
```

```mermaid
flowchart LR
  H["NPU on PCIe<br/>8086:b03e"] --> K["Kernel driver intel_vpu"]
  K --> D["/dev/accel/accel0<br/>(group render)"]
  D --> U["User-space NPU driver<br/>(still to install)"]
  U --> A["Applications, e.g. OpenVINO"]
```

| Layer | Check | Status on 2026-12-04 |
|---|---|---|
| Kernel driver | `lspci -nnk -s 00:0b.0` | ✅ `intel_vpu` in use |
| Device node | `ls -l /dev/accel/` | ✅ `accel0`, owned by `root:render` |
| Access as my user | `id -nG` lists `render` | ✅ |
| User-space driver for applications | Intel's [linux-npu-driver](https://github.com/intel/linux-npu-driver) | ⏳ Still to install and test with an application |
