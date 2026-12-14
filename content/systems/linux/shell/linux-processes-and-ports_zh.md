---
title: "VII.E.04 进程与端口"
unlisted: true
permalink: notes/linux_handbook/linux_processes_and_ports_zh
---

[[linux-processes-and-ports_en|VII.E.04 English]] · [[systems/linux/shell/index|VII.E.00 Linux 命令行]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍查找正在运行的进程、查找占用某个网络端口的进程，以及礼貌地或强制地结束进程。`kill` 背后的信号见 [[linux-ipc-mechanisms_zh#7. 信号|V.A.03 进程间通信 §7]]；整体的 CPU 和内存用量见 [[linux-memory-and-system-monitoring_zh|VII.A.03 内存与监视]]。

## 1. 查找进程

```bash
pgrep -af mongo                          # 匹配的进程及其完整命令行
ps aux | grep '[m]ongo'                  # 同上；[m] 使 grep 不会匹配到自己
```

## 2. 哪个进程占用了端口

```bash
sudo ss -ltnp                            # 正在监听的 TCP 端口及其进程
sudo ss -ltnp 'sport = :80'              # 只看 80 端口
sudo lsof -i :80                         # 谁在使用 80 端口
```

端口是什么、TCP 端口和 UDP 端口有何不同，见[[network-building-blocks_zh#4. 端口、TCP 与 UDP|IV.B.02 网络基本组成第 4 节]]。

## 3. 结束进程

| 命令 | 信号 | 效果 |
|---|---|---|
| `kill PID` | SIGTERM | 礼貌地请求退出；程序可以做清理 |
| `kill -9 PID` | SIGKILL | 强制结束；最后手段，不做清理 |
