---
title: "Linux Handbook Overview"
aliases:
  - Linux
org_id: "E679EB60-C52C-4489-8164-5892DE601136"
---

# Linux Handbook Overview

中文版：[[Linux_Handbook_Overview_ZH]] · Index: [[Notes/Linux_Handbook/index|Linux Handbook]]

My personal reference for **Ubuntu with the GNOME desktop**: installing and repairing the system, the desktop, administration, the shell, servers, C development, Git and everyday applications. This overview states the machine and the conventions all handbook notes use, maps the notes, and lists problems by symptom.

## 1. This machine and conventions

This machine runs **Ubuntu 26.04 LTS, GNOME 50, Wayland**. Most commands also work on Debian; package names, paths, and defaults can differ on other releases.

| Marker | Meaning |
|---|---|
| `UPPERCASE` words, `sdX`, `example.com`, `user` | **Placeholders**: replace them |
| ⚠️ | Commands that **destroy data** or lock you out if pointed at the wrong target |
| **(personal)** | My own bindings or setup, not system defaults |

Ubuntu 26.04's GNOME has **no Xorg session**, only Wayland. X11-only tools (`xinput`, `setxkbmap`, `xscreensaver`) are collected in [[Linux_Legacy_X11_Tips_EN|Legacy X11 Tips]].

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
| Install and boot | [[Linux_Disks_and_Bootable_USB_EN\|Disks and Bootable USB]], [[Linux_System_Backup_and_Restore_EN\|Backup and Restore]], [[Linux_GRUB_Repair_and_Boot_Keys_EN\|GRUB Repair and Boot Keys]] |
| GNOME desktop | [[GNOME_Keyboard_and_Touchpad_EN\|Keyboard and Touchpad]], [[Ubuntu_Chinese_Language_Support_EN\|Chinese Language Support]], [[GNOME_Desktop_Entries_EN\|Desktop Entries]], [[GNOME_Wayland_App_Fixes_EN\|Wayland App Fixes]], [[Linux_Legacy_X11_Tips_EN\|Legacy X11 Tips]], [[Ubuntu_Lid_Close_Suspend_External_Monitor_EN\|Lid Close with External Monitor]] |
| System administration | [[Ubuntu_APT_Package_Management_EN\|APT]], [[Ubuntu_pipx_Python_Applications_EN\|pipx]], [[Ubuntu_NVIDIA_Drivers_EN\|NVIDIA Drivers]], [[Linux_Hardware_Devices_and_Drivers_EN\|PCIe Devices and NPU]], [[Linux_Hostname_and_Users_EN\|Hostname and Users]], [[Linux_Firewall_UFW_and_firewalld_EN\|Firewall]], [[Linux_Memory_and_System_Monitoring_EN\|Memory and Monitoring]], [[Linux_inotify_Watch_Limit_EN\|inotify Limit]] |
| Shell and command line | [[Linux_File_Management_EN\|Files, Links and Archives]], [[Linux_Text_Processing_EN\|Text Processing]], [[Linux_Shell_Redirection_and_Terminal_EN\|Redirection and Terminal]], [[Linux_Processes_and_Ports_EN\|Processes and Ports]], [[Linux_Dropbox_Ignore_with_attr_EN\|Dropbox Ignore Flag]] |
| Networking and servers | [[Ubuntu_DNS_Resolver_Configuration_EN\|DNS Resolver]], [[Linux_SSH_Client_and_Server_EN\|SSH]], [[Linux_TLS_Certificates_in_Practice_EN\|TLS Certificates]], [[Django_Deployment_uWSGI_Nginx_EN\|Django Deployment]]; Docker is in [[Docker_Engine_Setup_and_Usage_EN\|Docker Engine Setup]] |
| C and systems programming | [[C_GCC_and_Libraries_EN\|GCC and Libraries]], [[C_Makefiles_EN\|Makefiles]], [[Linux_IPC_Mechanisms_EN\|IPC and Signals]], [[C_POSIX_Threads_EN\|POSIX Threads]] |
| Git | [[Git_Workflow_and_Undo_EN\|Git Workflow and Undo]], [[GitHub_Tips_and_Actions_Triggers_EN\|GitHub and Actions]] |
| Applications | [[Linux_PDF_Tools_EN\|PDF Tools]], [[Linux_Media_Playback_and_Recording_EN\|Media]], [[Linux_Desktop_Utilities_EN\|Desktop Utilities]], [[GPG_Encryption_and_Signing_EN\|GPG]], [[Linux_Encrypted_Folder_gocryptfs_EN\|gocryptfs]], [[IPFS_Kubo_Basics_EN\|IPFS]] |

## 3. Troubleshooting by symptom

| Symptom | Go to |
|---|---|
| System doesn't boot | [[Linux_GRUB_Repair_and_Boot_Keys_EN#1. Which repair do you need?\|GRUB Repair §1]] |
| Keyboard layout resets to English after login | [[GNOME_Keyboard_and_Touchpad_EN#2. Lock the keyboard layout to German\|Keyboard §2]] |
| Touchpad right-click doesn't work | [[GNOME_Keyboard_and_Touchpad_EN#4. Touchpad\|Touchpad]] (`click-method`) |
| Blurry text or wrong keys in Emacs/Electron apps | [[GNOME_Wayland_App_Fixes_EN#1. Symptom and cause\|Wayland App Fixes §1]] |
| Pinyin stops working in an Electron app on Wayland | [[GNOME_Wayland_App_Fixes_EN#3. Electron and Chromium apps\|Wayland App Fixes §3]] |
| "System limit for number of file watchers reached" | [[Linux_inotify_Watch_Limit_EN\|inotify Limit]] |
| A file watcher (e.g. `quartz build --serve`) in Dropbox rebuilds again and again | [[Linux_Dropbox_Ignore_with_attr_EN#4. How Dropbox notices the flag\|Dropbox Ignore §4]] |
| "Could not get lock /var/lib/dpkg/lock-frontend" | [[Ubuntu_APT_Package_Management_EN#2. Lock errors\|APT §2]] |
| NVIDIA driver doesn't load with Secure Boot on | [[Ubuntu_NVIDIA_Drivers_EN#2. Secure Boot and MOK enrollment\|NVIDIA §2]] |
| `sudo` warns "unable to resolve host" | [[Linux_Hostname_and_Users_EN#1. Hostname\|Hostname §1]] |
| A Docker port is reachable although UFW denies it | [[Linux_Firewall_UFW_and_firewalld_EN#4. Docker bypasses UFW\|Firewall §4]] |
| `getent` and `dig` give different answers | [[Ubuntu_DNS_Resolver_Configuration_EN#4. Inspect and troubleshoot\|DNS §4]] |
| SSH key login fails silently | [[Linux_SSH_Client_and_Server_EN#1. Keys and passwordless login\|SSH §1]] |
| A port is already in use | [[Linux_Processes_and_Ports_EN#2. Which process uses a port\|Processes §2]] |
| Laptop stays on when the lid closes with an external monitor | [[Ubuntu_Lid_Close_Suspend_External_Monitor_EN#1. Problem\|Lid Close §1]] |
| No network connection | [[Linux_Network_Troubleshooting_EN#3. Narrowing down a fault\|Network Troubleshooting §3]] |

## 4. Not yet written

Planned in my notes of 2026-10-16: an Emacs configuration for Markdown that

1. shows each code block with its programming language,
2. executes a source block with `C-c C-c`,
3. uses the markdown-babel package,
4. adds `bash` to `sh` (so `bash` blocks run like shell blocks).
