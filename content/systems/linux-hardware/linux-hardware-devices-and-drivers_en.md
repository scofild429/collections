---
title: "VII-C-01 PCIe and Drivers"
permalink: notes/linux_handbook/linux_hardware_devices_and_drivers_en
---

[[linux-hardware-devices-and-drivers_zh|VII-C-01 中文版]] · [[systems/linux-hardware/index|VII-C Hardware drivers]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Most add-on hardware inside a computer, such as the graphics card, network card or AI chip, plugs into a connection called **PCIe**. This page shows how to list those devices and see which **driver** (the program that lets Linux use the device) each one has. It then checks the NPU, the AI chip in this laptop. To install the NVIDIA graphics driver, see [[ubuntu-nvidia-drivers_en|VII-C-02 NVIDIA Drivers]]. To check whether a network card has a working connection, see [[linux-network-troubleshooting_en#1. Commands by layer|IV-J-01 Network Troubleshooting §1]].

## 1. List PCIe devices and their drivers

```bash
lspci -nnk                               # every PCIe function, with IDs and drivers
lspci -nnk -s 00:0b.0                    # one device, by its bus address
```

How to read one entry:

| Part of the output | Meaning |
|---|---|
| `00:0b.0` | The device's address on the PCIe bus |
| `Processing accelerators [1200]` | The kind of device, with its number code |
| `[8086:b03e]` | Maker ID : device ID (`8086` is Intel). Search for this pair to find the right driver |
| `Kernel driver in use:` | The driver using the device right now. If this line is missing, no driver has taken it |
| `Kernel modules:` | Drivers that *could* handle the device |

## 2. The NPU in this machine

My machine has an **NPU** (neural processing unit), a chip built to run AI models with little power. To do: install its driver and test whether programs can use it.

Checked on 2026-12-04:

```text
00:0b.0 Processing accelerators [1200]: Intel Corporation Panther Lake NPU [8086:b03e] (rev 08)
	Subsystem: Lenovo Device [17aa:513e]
	Kernel driver in use: intel_vpu
	Kernel modules: intel_vpu
```

An application reaches the NPU through several layers, and each one has to work:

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
| Device file | `ls -l /dev/accel/` | ✅ `accel0`, owned by `root:render` |
| My user may use it | `id -nG` lists `render` | ✅ |
| Driver that applications talk to | Intel's [linux-npu-driver](https://github.com/intel/linux-npu-driver) | ⏳ Still to install and test with an application |
