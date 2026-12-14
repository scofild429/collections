---
title: "Linux Handbook Overview"
aliases:
  - Linux
org_id: "E679EB60-C52C-4489-8164-5892DE601136"
permalink: notes/linux_handbook/linux_handbook_overview_en
---

[[linux-handbook-overview_zh|中文版]] · [[systems/linux/administration/index|Linux administration]] · [[systems/linux/index|Linux Handbook]]

My personal reference for **Ubuntu with the GNOME desktop**: installing and repairing the system, the desktop, administration, the shell, servers, C development, Git and everyday applications. This overview states the machine and the conventions all handbook notes use, maps the notes, and lists problems by symptom.

## 1. This machine and conventions

This machine runs **Ubuntu 26.04 LTS, GNOME 50, Wayland**. Most commands also work on Debian; package names, paths, and defaults can differ on other releases.

| Marker | Meaning |
|---|---|
| `UPPERCASE` words, `sdX`, `example.com`, `user` | **Placeholders**: replace them |
| ⚠️ | Commands that **destroy data** or lock you out if pointed at the wrong target |
| **(personal)** | My own bindings or setup, not system defaults |

Ubuntu 26.04's GNOME has **no Xorg session**, only Wayland. X11-only tools (`xinput`, `setxkbmap`, `xscreensaver`) are collected in [[linux-legacy-x11-tips_en|Legacy X11 Tips]].

## 2. Map of the handbook

```mermaid
flowchart LR
  A["Install and boot"] --> B["GNOME desktop"]
  B --> C["System administration"]
  C --> D["Shell and command line"]
  D --> E["Networking and servers"]
  E --> F["C and systems programming"]
  F --> G["Git"]
  G --> H["Applications"]
```

| Group | Notes |
|---|---|
| Install and boot | [[linux-disks-and-bootable-usb_en\|Disks and Bootable USB]], [[linux-system-backup-and-restore_en\|Backup and Restore]], [[linux-grub-repair-and-boot-keys_en\|GRUB Repair and Boot Keys]] |
| GNOME desktop | [[gnome-keyboard-and-touchpad_en\|Keyboard and Touchpad]], [[ubuntu-chinese-language-support_en\|Chinese Language Support]], [[gnome-desktop-entries_en\|Desktop Entries]], [[gnome-wayland-app-fixes_en\|Wayland App Fixes]], [[linux-legacy-x11-tips_en\|Legacy X11 Tips]], [[ubuntu-lid-close-suspend-external-monitor_en\|Lid Close with External Monitor]] |
| System administration | [[ubuntu-apt-package-management_en\|APT]], [[ubuntu-pipx-python-applications_en\|pipx]], [[ubuntu-nvidia-drivers_en\|NVIDIA Drivers]], [[linux-hardware-devices-and-drivers_en\|PCIe Devices and NPU]], [[linux-hostname-and-users_en\|Hostname and Users]], [[linux-firewall-ufw-and-firewalld_en\|Firewall]], [[linux-memory-and-system-monitoring_en\|Memory and Monitoring]], [[linux-inotify-watch-limit_en\|inotify Limit]] |
| Shell and command line | [[linux-file-management_en\|Files, Links and Archives]], [[linux-text-processing_en\|Text Processing]], [[linux-shell-redirection-and-terminal_en\|Redirection and Terminal]], [[linux-processes-and-ports_en\|Processes and Ports]], [[linux-dropbox-ignore-with-attr_en\|Dropbox Ignore Flag]] |
| Networking and servers | [[ubuntu-dns-resolver-configuration_en\|DNS Resolver]], [[linux-ssh-client-and-server_en\|SSH]], [[linux-tls-certificates-in-practice_en\|TLS Certificates]], [[django-deployment-uwsgi-nginx_en\|Django Deployment]]; Docker is in [[docker-engine-setup-and-usage_en\|Docker Engine Setup]] |
| C and systems programming | [[c-gcc-and-libraries_en\|GCC and Libraries]], [[c-makefiles_en\|Makefiles]], [[linux-ipc-mechanisms_en\|IPC and Signals]], [[c-posix-threads_en\|POSIX Threads]] |
| Git | [[git-workflow-and-undo_en\|Git Workflow and Undo]], [[github-tips-and-actions-triggers_en\|GitHub and Actions]] |
| Applications | [[linux-pdf-tools_en\|PDF Tools]], [[linux-media-playback-and-recording_en\|Media]], [[linux-desktop-utilities_en\|Desktop Utilities]], [[gpg-encryption-and-signing_en\|GPG]], [[linux-encrypted-folder-gocryptfs_en\|gocryptfs]], [[ipfs-kubo-basics_en\|IPFS]] |

## 3. Troubleshooting by symptom

| Symptom | Go to |
|---|---|
| System doesn't boot | [[linux-grub-repair-and-boot-keys_en#1. Which repair do you need?\|GRUB Repair §1]] |
| Keyboard layout resets to English after login | [[gnome-keyboard-and-touchpad_en#2. Lock the keyboard layout to German\|Keyboard §2]] |
| Touchpad right-click doesn't work | [[gnome-keyboard-and-touchpad_en#4. Touchpad\|Touchpad]] (`click-method`) |
| Blurry text or wrong keys in Emacs/Electron apps | [[gnome-wayland-app-fixes_en#1. Symptom and cause\|Wayland App Fixes §1]] |
| Pinyin stops working in an Electron app on Wayland | [[gnome-wayland-app-fixes_en#3. Electron and Chromium apps\|Wayland App Fixes §3]] |
| "System limit for number of file watchers reached" | [[linux-inotify-watch-limit_en\|inotify Limit]] |
| A file watcher (e.g. `quartz build --serve`) in Dropbox rebuilds again and again | [[linux-dropbox-ignore-with-attr_en#4. How Dropbox notices the flag\|Dropbox Ignore §4]] |
| "Could not get lock /var/lib/dpkg/lock-frontend" | [[ubuntu-apt-package-management_en#2. Lock errors\|APT §2]] |
| NVIDIA driver doesn't load with Secure Boot on | [[ubuntu-nvidia-drivers_en#2. Secure Boot and MOK enrollment\|NVIDIA §2]] |
| `sudo` warns "unable to resolve host" | [[linux-hostname-and-users_en#1. Hostname\|Hostname §1]] |
| A Docker port is reachable although UFW denies it | [[linux-firewall-ufw-and-firewalld_en#4. Docker bypasses UFW\|Firewall §4]] |
| `getent` and `dig` give different answers | [[ubuntu-dns-resolver-configuration_en#4. Inspect and troubleshoot\|DNS §4]] |
| SSH key login fails silently | [[linux-ssh-client-and-server_en#1. Keys and passwordless login\|SSH §1]] |
| A port is already in use | [[linux-processes-and-ports_en#2. Which process uses a port\|Processes §2]] |
| Laptop stays on when the lid closes with an external monitor | [[ubuntu-lid-close-suspend-external-monitor_en#1. Problem\|Lid Close §1]] |
| No network connection | [[linux-network-troubleshooting_en#3. Narrowing down a fault\|Network Troubleshooting §3]] |

## 4. Not yet written

Planned in my notes of 2026-10-16: an Emacs configuration for Markdown that

1. shows each code block with its programming language,
2. executes a source block with `C-c C-c`,
3. uses the markdown-babel package,
4. adds `bash` to `sh` (so `bash` blocks run like shell blocks).
