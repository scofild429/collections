---
title: "VII.F.06 接外接显示器时合盖挂起"
unlisted: true
permalink: notes/linux_handbook/ubuntu_lid_close_suspend_external_monitor_zh
---

[[ubuntu-lid-close-suspend-external-monitor_en|VII.F.06 English]] · [[systems/linux/gnome/index|VII.F.00 GNOME 桌面]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

在 Ubuntu 26.04 上，笔记本连着外接显示器时合上盖子，机器不会挂起。本篇说明原因，以及如何用一条简单的 `acpid` 规则让合盖照样挂起笔记本，并给出排错方法和撤销方法。

## 1. 问题

连接外接显示器时合上笔记本盖子，Ubuntu/GNOME 会切换到**合盖模式**（clamshell mode）：外接显示器继续作为主显示器保持开启。把 `lid-close-suspend-with-external-monitor` 设为 `true` 并不能解决这个问题。

## 2. 解决原理

用 ACPI 守护进程（`acpid`）在每次合盖时运行 `systemctl suspend`。笔记本挂起后，外接显示器在失去视频信号后通常会进入待机。

```mermaid
flowchart LR
  L["合上盖子"] --> E["ACPI 事件<br/>button/lid LID close"]
  E --> A["acpid 匹配规则<br/>/etc/acpi/events/force-suspend-on-lid-close"]
  A --> S["systemctl suspend"]
  S --> M["笔记本睡眠；<br/>显示器失去信号 → 待机"]
```

> [!note]
> 这种方法会**挂起整台电脑**；它不只是关闭显示器、同时让 Ubuntu、SSH 或容器继续运行。

## 3. 设置步骤

1. **确认挂起本身可用：**

   ```bash
   systemctl suspend
   ```

   如果笔记本挂起，两个显示器都黑屏，就继续。

2. **安装并启动 `acpid`：**

   ```bash
   sudo apt install acpid
   sudo systemctl enable --now acpid
   ```

3. **检查合盖事件：**

   ```bash
   acpi_listen
   ```

   合上再打开盖子。典型的事件：

   ```text
   button/lid LID close
   button/lid LID open
   ```

   按 `Ctrl+C` 停止监听。

4. **添加挂起规则：**

   ```bash
   sudo nano /etc/acpi/events/force-suspend-on-lid-close
   ```

   文件内容：

   ```ini
   event=button/lid.*close
   action=/usr/bin/systemctl suspend
   ```

5. **启用并测试：**

   ```bash
   sudo systemctl restart acpid
   ```

   合上盖子：**Ubuntu 挂起，外接显示器应进入待机。** 打开盖子即可唤醒机器（如果你的笔记本支持）。

## 4. 排错

| 现象 | 检查 |
|---|---|
| 合盖后没有任何反应 | `acpi_listen` 是否报告合盖事件？`acpid` 是否在运行（`systemctl status acpid`）？ |
| 单独运行 `systemctl suspend` 就失败 | 先修好挂起；这条规则只负责触发它。 |
| 显示器的电源灯仍然亮着 | *待机*时这是正常的；并不表示 Ubuntu 仍在输出画面。 |

## 5. 撤销

```bash
sudo rm /etc/acpi/events/force-suspend-on-lid-close
sudo systemctl restart acpid
```
