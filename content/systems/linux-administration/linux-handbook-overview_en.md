---
title: "VII-A-01 Linux Handbook"
aliases:
  - Linux
org_id: "E679EB60-C52C-4489-8164-5892DE601136"
permalink: notes/linux_handbook/linux_handbook_overview_en
---

[[linux-handbook-overview_zh|VII-A-01 中文版]] · [[systems/linux-administration/index|VII-A Linux administration]] · [[systems/index|VII Operating systems]]

This is my personal handbook for **Ubuntu with the GNOME desktop**. It covers installing and repairing the system, the desktop, looking after the system, working in the terminal, running servers, writing C programs, Git and everyday apps. This page describes my machine and the conventions every handbook page follows. It then gives a map of the pages and a list of problems, so you can jump straight to the fix.

## 1. This machine and conventions

This machine runs **Ubuntu 26.04 LTS, GNOME 50, Wayland**. Most commands also work on Debian. On other versions, package names, file locations and default settings can be different.

| Marker | Meaning |
|---|---|
| `UPPERCASE` words, `sdX`, `example.com`, `user` | **Placeholders**: put your own value in their place |
| ⚠️ | Commands that **erase data**, or lock you out, if you point them at the wrong thing |
| **(personal)** | My own shortcuts or setup, not what the system does by default |

On Ubuntu 26.04, GNOME **only runs on Wayland**, the newer display system. The older X11 session (Xorg) is gone. Tools that only work with X11 (`xinput`, `setxkbmap`, `xscreensaver`) are collected in [[linux-legacy-x11-tips_en|VII-F-05 Legacy X11 Tips]].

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

The handbook runs from setting up the computer to using apps on it. Each group below lists its pages:

| Group | Notes |
|---|---|
| Install and boot | [[linux-disks-and-bootable-usb_en\|VII-B-01 Disks and Bootable USB]], [[linux-system-backup-and-restore_en\|VII-B-02 Backup and Restore]], [[linux-grub-repair-and-boot-keys_en\|VII-B-03 GRUB Repair and Boot Keys]] |
| GNOME desktop | [[gnome-keyboard-and-touchpad_en\|VII-F-01 Keyboard and Touchpad]], [[ubuntu-chinese-language-support_en\|VII-F-02 Chinese Language Support]], [[gnome-desktop-entries_en\|VII-F-03 Desktop Entries]], [[gnome-wayland-app-fixes_en\|VII-F-04 Wayland App Fixes]], [[linux-legacy-x11-tips_en\|VII-F-05 Legacy X11 Tips]], [[ubuntu-lid-close-suspend-external-monitor_en\|VII-F-06 Lid Close with External Monitor]] |
| System administration | [[ubuntu-apt-package-management_en\|VII-D-01 APT]], [[ubuntu-pipx-python-applications_en\|VII-D-02 pipx]], [[ubuntu-nvidia-drivers_en\|VII-C-02 NVIDIA Drivers]], [[linux-hardware-devices-and-drivers_en\|VII-C-01 PCIe Devices and NPU]], [[linux-hostname-and-users_en\|VII-A-02 Hostname and Users]], [[linux-firewall-ufw-and-firewalld_en\|IV-H-02 Firewall]], [[linux-memory-and-system-monitoring_en\|VII-A-03 Memory and Monitoring]], [[linux-inotify-watch-limit_en\|VII-A-04 inotify Limit]] |
| Shell and command line | [[linux-file-management_en\|VII-E-01 Files, Links and Archives]], [[linux-text-processing_en\|VII-E-02 Text Processing]], [[linux-shell-redirection-and-terminal_en\|VII-E-03 Redirection and Terminal]], [[linux-processes-and-ports_en\|VII-E-04 Processes and Ports]], [[linux-dropbox-ignore-with-attr_en\|VII-E-05 Dropbox Ignore Flag]] |
| Networking and servers | [[ubuntu-dns-resolver-configuration_en\|IV-I-02 DNS Resolver]], [[linux-ssh-client-and-server_en\|VI-D-02 SSH]], [[linux-tls-certificates-in-practice_en\|VI-B-02 TLS Certificates]], [[django-deployment-uwsgi-nginx_en\|V-E-01 Django Deployment]]; Docker is in [[docker-engine-setup-and-usage_en\|III-B-02 Docker Engine Setup]] |
| C and systems programming | [[c-gcc-and-libraries_en\|V-A-01 GCC and Libraries]], [[c-makefiles_en\|V-A-02 Makefiles]], [[linux-ipc-mechanisms_en\|V-A-03 IPC and Signals]], [[c-posix-threads_en\|V-A-04 POSIX Threads]] |
| Git | [[git-workflow-and-undo_en\|V-D-01 Git Workflow and Undo]], [[github-tips-and-actions-triggers_en\|V-D-02 GitHub and Actions]] |
| Applications | [[linux-pdf-tools_en\|VII-G-01 PDF Tools]], [[linux-media-playback-and-recording_en\|VII-G-02 Media]], [[linux-desktop-utilities_en\|VII-G-03 Desktop Utilities]], [[gpg-encryption-and-signing_en\|VI-C-01 GPG]], [[linux-encrypted-folder-gocryptfs_en\|VI-C-02 gocryptfs]], [[ipfs-kubo-basics_en\|III-F-01 IPFS]] |

## 3. Troubleshooting by symptom

Find what you're seeing in the left column, then follow the link to the fix.

| Symptom | Go to |
|---|---|
| The computer doesn't start | [[linux-grub-repair-and-boot-keys_en#1. Which repair do you need?\|VII-B-03 GRUB Repair §1]] |
| Keyboard layout resets to English after login | [[gnome-keyboard-and-touchpad_en#2. Lock the keyboard layout to German\|VII-F-01 Keyboard §2]] |
| Right-click on the touchpad doesn't work | [[gnome-keyboard-and-touchpad_en#4. Touchpad\|VII-F-01 Touchpad]] (`click-method`) |
| Blurry text or wrong keys in Emacs/Electron apps | [[gnome-wayland-app-fixes_en#1. Symptom and cause\|VII-F-04 Wayland App Fixes §1]] |
| Pinyin stops working in an Electron app on Wayland | [[gnome-wayland-app-fixes_en#3. Electron and Chromium apps\|VII-F-04 Wayland App Fixes §3]] |
| "System limit for number of file watchers reached" | [[linux-inotify-watch-limit_en\|VII-A-04 inotify Limit]] |
| A tool that watches files (for example `quartz build --serve`) keeps rebuilding inside a Dropbox folder | [[linux-dropbox-ignore-with-attr_en#4. How Dropbox notices the flag\|VII-E-05 Dropbox Ignore §4]] |
| "Could not get lock /var/lib/dpkg/lock-frontend" | [[ubuntu-apt-package-management_en#2. Lock errors\|VII-D-01 APT §2]] |
| The NVIDIA driver doesn't load when Secure Boot is on | [[ubuntu-nvidia-drivers_en#2. Secure Boot and MOK enrollment\|VII-C-02 NVIDIA §2]] |
| `sudo` warns "unable to resolve host" | [[linux-hostname-and-users_en#1. Hostname\|VII-A-02 Hostname §1]] |
| A Docker port can be reached even though the UFW firewall blocks it | [[linux-firewall-ufw-and-firewalld_en#4. Docker bypasses UFW\|IV-H-02 Firewall §4]] |
| `getent` and `dig` give different addresses for the same name | [[ubuntu-dns-resolver-configuration_en#4. Inspect and troubleshoot\|IV-I-02 DNS §4]] |
| Logging in with an SSH key fails without saying why | [[linux-ssh-client-and-server_en#1. Keys and passwordless login\|VI-D-02 SSH §1]] |
| A port is already in use | [[linux-processes-and-ports_en#2. Which process uses a port\|VII-E-04 Processes §2]] |
| The laptop stays on when you close the lid with an external monitor plugged in | [[ubuntu-lid-close-suspend-external-monitor_en#1. Problem\|VII-F-06 Lid Close §1]] |
| No network connection | [[linux-network-troubleshooting_en#3. Narrowing down a fault\|IV-J-01 Network Troubleshooting §3]] |

## 4. Not yet written

Planned in my notes of 2026-10-16: an Emacs setup for Markdown files that

1. shows each code block with its programming language,
2. runs a code block when you press `C-c C-c`,
3. uses the markdown-babel package,
4. adds `bash` to `sh` (so `bash` blocks run the same way as shell blocks).
