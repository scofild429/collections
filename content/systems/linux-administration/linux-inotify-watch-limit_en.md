---
title: "VII-A-04 inotify Watch Limit"
permalink: notes/linux_handbook/linux_inotify_watch_limit_en
---

[[linux-inotify-watch-limit_zh|VII-A-04 中文版]] · [[systems/linux-administration/index|VII-A Linux administration]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Sometimes an editor or sync tool stops with the error *"System limit for number of file watchers reached"*. This page explains what that means, how to check the limits and how to raise one for good with a `sysctl.d` file.

## 1. The error and its cause

Editors, IDEs and sync tools want to know the moment a file changes. Instead of checking every file again and again, they ask Linux to tell them, through a feature called **inotify**. Each file or folder they keep an eye on is a **watch**, and Linux limits how many watches each user may have. The error can come from either of two limits:

| Limit | Counts |
|---|---|
| `fs.inotify.max_user_watches` | Files and folders being watched |
| `fs.inotify.max_user_instances` | inotify instances (roughly, how many programs are watching) |

## 2. Check the current limits

```bash
sysctl fs.inotify.max_user_watches fs.inotify.max_user_instances
```

Only raise a limit if it's lower than you need. Since Linux 5.11, the default grows with the amount of RAM, and some packages set their own value. On this machine, `localsearch` sets 65 536 in `/usr/lib/sysctl.d/30-localsearch.conf`.

## 3. Raise the limit

The first command changes the limit right away, but only until the next restart. The other two save it in a file so it lasts:

```bash
sudo sysctl -w fs.inotify.max_user_watches=524288             # now, until reboot
echo 'fs.inotify.max_user_watches = 524288' | sudo tee /etc/sysctl.d/99-inotify.conf
sudo sysctl -p /etc/sysctl.d/99-inotify.conf                   # permanent
```

At startup, Linux reads the files in every `sysctl.d` folder in order of their names. `99-inotify.conf` comes after `30-localsearch.conf`, so your value is applied last and wins. See [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html).
