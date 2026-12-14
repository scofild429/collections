---
title: "VII.A.04 inotify: File Watcher Limit"
permalink: notes/linux_handbook/linux_inotify_watch_limit_en
---

[[linux-inotify-watch-limit_zh|VII.A.04 中文版]] · [[systems/linux/administration/index|VII.A.00 Linux administration]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

What the error *"System limit for number of file watchers reached"* means, how to check the limits, and how to raise one permanently with a `sysctl.d` file.

## 1. The error and its cause

Editors, IDEs, and sync tools watch files through **inotify**, and there is a per-user limit. The error can mean either of two separate limits:

| Limit | Counts |
|---|---|
| `fs.inotify.max_user_watches` | Watched files and directories |
| `fs.inotify.max_user_instances` | inotify instances (roughly, programs watching) |

## 2. Check the current limits

```bash
sysctl fs.inotify.max_user_watches fs.inotify.max_user_instances
```

Raise a limit only if it is lower than you need. Since Linux 5.11 the kernel default scales with RAM, and packages can set their own value (on this machine `localsearch` sets 65 536 in `/usr/lib/sysctl.d/30-localsearch.conf`).

## 3. Raise the limit

```bash
sudo sysctl -w fs.inotify.max_user_watches=524288             # now, until reboot
echo 'fs.inotify.max_user_watches = 524288' | sudo tee /etc/sysctl.d/99-inotify.conf
sudo sysctl -p /etc/sysctl.d/99-inotify.conf                   # permanent
```

At boot, files from all `sysctl.d` directories are applied in file-name order, so `99-inotify.conf` comes after `30-localsearch.conf` and wins. See [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html).
