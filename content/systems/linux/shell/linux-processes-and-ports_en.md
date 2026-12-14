---
title: "VII.E.04 Processes and Ports"
permalink: notes/linux_handbook/linux_processes_and_ports_en
---

[[linux-processes-and-ports_zh|VII.E.04 中文版]] · [[systems/linux/shell/index|VII.E.00 Linux shell]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Finding a running process, finding which process holds a network port, and stopping a process politely or by force. What the signals behind `kill` are is explained in [[linux-ipc-mechanisms_en#7. Signals|V.A.03 IPC §7]]; overall CPU and memory use is in [[linux-memory-and-system-monitoring_en|VII.A.03 Memory and Monitoring]].

## 1. Find processes

```bash
pgrep -af mongo                          # matching processes with full command lines
ps aux | grep '[m]ongo'                  # same; [m] keeps grep from matching itself
```

## 2. Which process uses a port

```bash
sudo ss -ltnp                            # listening TCP ports and their processes
sudo ss -ltnp 'sport = :80'              # only port 80
sudo lsof -i :80                         # who uses port 80
```

What a port is, and how TCP and UDP ports differ, is explained in [[network-building-blocks_en#4. Ports, TCP and UDP|IV.B.02 Network Building Blocks, section 4]].

## 3. Stop a process

| Command | Signal | Effect |
|---|---|---|
| `kill PID` | SIGTERM | Ask politely; the program can clean up |
| `kill -9 PID` | SIGKILL | Force; last resort, no cleanup |
