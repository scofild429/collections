---
title: "VII-E-04 进程与端口"
unlisted: true
permalink: notes/linux_handbook/linux_processes_and_ports_zh
---

[[linux-processes-and-ports_en|VII-E-04 English]] · [[systems/linux-shell/index|VII-E Linux 命令行]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

**进程**（process）就是正在运行的程序。这一篇讲怎样找到一个进程、怎样查出哪个进程占用着某个网络端口，以及怎样结束一个进程：先礼貌地请它退出，不行再强制结束。`kill` 发出的信号见 [[linux-ipc-mechanisms_zh#7. 信号|V-A-03 进程间通信 §7]]；整体的 CPU 和内存用量见 [[linux-memory-and-system-monitoring_zh|VII-A-03 内存与监视]]。

## 1. 查找进程

```bash
pgrep -af mongo                          # 匹配的进程及其完整命令行
ps aux | grep '[m]ongo'                  # 同上；[m] 使 grep 不会匹配到自己
```

## 2. 哪个进程占用了端口

**端口**（port）就像电脑上一扇扇编了号的门，网络数据从这些门进来。比如网站服务器通常在 80 号端口等待连接。同一时间只有一个程序能占用一个端口，所以看到 “address already in use”（地址已被占用），通常就是另一个进程已经占用了它。

```bash
sudo ss -ltnp                            # 正在监听的 TCP 端口及其进程
sudo ss -ltnp 'sport = :80'              # 只看 80 端口
sudo lsof -i :80                         # 谁在使用 80 端口
```

端口的更多细节，以及 TCP 端口和 UDP 端口有什么不同，见 [[network-building-blocks_zh#4. 端口、TCP 与 UDP|IV-A-02 网络基本组成第 4 节]]。

## 3. 结束进程

每个进程都有一个编号，叫 **PID**（进程号）。上面的命令都会显示它。

| 命令 | 信号 | 效果 |
|---|---|---|
| `kill PID` | SIGTERM | 请程序停止，它可以先保存、清理好再退出 |
| `kill -9 PID` | SIGKILL | 立刻结束，不给它清理的机会；只在别无办法时使用 |
