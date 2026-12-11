---
title: "Processes and Ports"
---

# Processes and Ports

中文版：[[Linux_Processes_and_Ports_ZH]] · Overview: [[Linux_Handbook_Overview_EN|Linux Handbook]]

Finding a running process, finding which process holds a network port, and stopping a process politely or by force. What the signals behind `kill` are is explained in [[Linux_IPC_Mechanisms_EN#7. Signals|IPC §7]]; overall CPU and memory use is in [[Linux_Memory_and_System_Monitoring_EN|Memory and Monitoring]].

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

What a port is, and how TCP and UDP ports differ, is explained in [[Network_Building_Blocks_EN#4. Ports, TCP and UDP|Network Building Blocks, section 4]].

## 3. Stop a process

| Command | Signal | Effect |
|---|---|---|
| `kill PID` | SIGTERM | Ask politely; the program can clean up |
| `kill -9 PID` | SIGKILL | Force; last resort, no cleanup |
