---
title: "VII-E-04 Processes and Ports"
permalink: notes/linux_handbook/linux_processes_and_ports_en
---

[[linux-processes-and-ports_zh|VII-E-04 中文版]] · [[systems/linux-shell/index|VII-E Linux shell]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

A **process** is a program while it's running. This page shows how to find a process, how to find which process is using a network port, and how to stop a process, first politely and then by force. The signals that `kill` sends are explained in [[linux-ipc-mechanisms_en#7. Signals|V-A-03 IPC §7]]. For overall CPU and memory use, see [[linux-memory-and-system-monitoring_en|VII-A-03 Memory and Monitoring]].

## 1. Find processes

```bash
pgrep -af mongo                          # matching processes with full command lines
ps aux | grep '[m]ongo'                  # same; [m] keeps grep from matching itself
```

## 2. Which process uses a port

A **port** is a numbered door on a computer that network traffic comes through. Web servers usually listen on port 80, for example. Only one program at a time can listen on a port, so "address already in use" usually means another process already has it.

```bash
sudo ss -ltnp                            # listening TCP ports and their processes
sudo ss -ltnp 'sport = :80'              # only port 80
sudo lsof -i :80                         # who uses port 80
```

Ports, and how TCP and UDP ports differ, are explained in [[network-building-blocks_en#4. Ports, TCP and UDP|IV-A-02 Network Building Blocks, section 4]].

## 3. Stop a process

Every process has a number, its **PID** (process ID). The commands above show it.

| Command | Signal | Effect |
|---|---|---|
| `kill PID` | SIGTERM | Asks the program to stop, so it can save and tidy up first |
| `kill -9 PID` | SIGKILL | Stops it at once with no tidying up; use it only as a last resort |
