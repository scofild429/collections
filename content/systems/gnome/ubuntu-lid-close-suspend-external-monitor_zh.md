---
title: "VII-F-05 合盖与挂起"
unlisted: true
permalink: notes/linux_handbook/ubuntu_lid_close_suspend_external_monitor_zh
---

[[ubuntu-lid-close-suspend-external-monitor_en|VII-F-05 English]] · [[systems/gnome/index|VII-F GNOME 桌面]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

在 Ubuntu 26.04 上，如果插着外接显示器，合上笔记本盖子并不会让它睡眠（挂起）。这一篇讲原因，并给出一条简短的 `acpid` 规则，让合盖仍然能让笔记本睡眠。另外也讲不起作用时该查什么，以及怎样撤销。

## 1. 问题

插着外接显示器时合上盖子，Ubuntu 会切换到**合盖模式**（clamshell mode）。它以为你想继续在大屏幕上工作，所以外接显示器继续开着，当作主显示器。把 `lid-close-suspend-with-external-monitor` 设为 `true` 也改变不了这一点。

## 2. 解决原理

你合上盖子时，笔记本的硬件会通过 **ACPI** 发出一个信号。ACPI 是硬件向操作系统报告电源事件的标准方式。一个小型的后台服务，也就是 ACPI 守护进程（`acpid`），可以监听这个信号并运行一条命令。这里的命令就是 `systemctl suspend`。笔记本睡眠后，外接显示器收不到画面，通常就会进入待机。

```mermaid
flowchart LR
  L["合上盖子"] --> E["ACPI 事件<br/>button/lid LID close"]
  E --> A["acpid 匹配规则<br/>/etc/acpi/events/force-suspend-on-lid-close"]
  A --> S["systemctl suspend"]
  S --> M["笔记本睡眠；<br/>显示器失去信号 → 待机"]
```

> [!note]
> 这会**让整台电脑睡眠**。它不是只关掉屏幕，同时让 Ubuntu、SSH 会话或容器继续运行。

## 3. 设置步骤

1. **先确认睡眠功能本身正常：**

   ```bash
   systemctl suspend
   ```

   如果笔记本进入睡眠，两个屏幕都黑了，就继续往下做。

2. **安装并启动 `acpid`：**

   ```bash
   sudo apt install acpid
   sudo systemctl enable --now acpid
   ```

3. **检查它能否检测到合盖：**

   ```bash
   acpi_listen
   ```

   合上盖子再打开。你应该会看到类似这样的输出：

   ```text
   button/lid LID close
   button/lid LID open
   ```

   按 `Ctrl+C` 停止监听。

4. **添加睡眠规则：**

   ```bash
   sudo nano /etc/acpi/events/force-suspend-on-lid-close
   ```

   在文件里写入：

   ```ini
   event=button/lid.*close
   action=/usr/bin/systemctl suspend
   ```

5. **启用并测试一下：**

   ```bash
   sudo systemctl restart acpid
   ```

   合上盖子：**Ubuntu 进入睡眠，外接显示器应该进入待机。** 如果你的笔记本支持，打开盖子就能把它唤醒。

## 4. 排错

| 现象 | 检查 |
|---|---|
| 合上盖子什么都没发生 | `acpi_listen` 是否显示了合盖事件？`acpid` 是否在运行（`systemctl status acpid`）？ |
| 单独运行 `systemctl suspend` 就失败 | 先修复睡眠功能。这条规则只负责触发睡眠。 |
| 显示器的电源灯还亮着 | *待机*时这是正常的，不代表 Ubuntu 还在输出画面。 |

## 5. 撤销

```bash
sudo rm /etc/acpi/events/force-suspend-on-lid-close
sudo systemctl restart acpid
```
