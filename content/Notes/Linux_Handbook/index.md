---
title: "Linux Handbook"
---

# Linux Handbook

My personal reference for Ubuntu with the GNOME desktop, from installing and repairing the system to everyday applications. Start with [[Linux_Handbook_Overview_EN|Linux Handbook Overview]], which describes the machine, the conventions all notes use, and lists common problems by symptom. Every note below links to its Chinese version at the top.

中文：从 [[Linux_Handbook_Overview_ZH|Linux 手册总览]] 开始；每篇笔记顶部都有中文版链接。

## Install and boot

Getting a system onto a disk, keeping a copy, and making it boot again.

1. [[Linux_Disks_and_Bootable_USB_EN|Disks, Partitions and Bootable USB Sticks]]: identifying disks, writing an installer stick, and formatting a data disk.
2. [[Linux_System_Backup_and_Restore_EN|System Backup and Restore]]: an exact `dd` clone or a flexible `rsync` copy.
3. [[Linux_GRUB_Repair_and_Boot_Keys_EN|GRUB Repair and Boot Keys]]: booting from the `grub>` prompt, reinstalling GRUB, and repairing from a live USB.

## GNOME desktop

Input, language, laptop-lid and application fixes on GNOME with Wayland.

1. [[GNOME_Keyboard_and_Touchpad_EN|GNOME Keyboard and Touchpad]]: remapping modifier keys, a fixed German layout, shortcuts, and the touchpad.
2. [[Ubuntu_Chinese_Language_Support_EN|Chinese Language Support on Ubuntu]]: locales, Fcitx5 input, and fonts.
3. [[GNOME_Desktop_Entries_EN|Desktop Entries: Launchers and Autostart]]: `.desktop` files and where to put them.
4. [[GNOME_Wayland_App_Fixes_EN|Blurry Text and Wrong Keys in Wayland Apps]]: running Emacs and Electron apps natively on Wayland.
5. [[Linux_Legacy_X11_Tips_EN|Legacy X11 Tips]]: tricks that only work in an X11 session.
6. [[Ubuntu_Lid_Close_Suspend_External_Monitor_EN|Suspend on Lid Close with an External Monitor]]: an `acpid` rule that suspends the laptop despite GNOME's clamshell mode.

## System administration

Packages, drivers, users, the firewall and system resources.

1. [[Ubuntu_APT_Package_Management_EN|APT Package Management]]: installing and removing software, lock errors and broken installs.
2. [[Ubuntu_pipx_Python_Applications_EN|Python Command-Line Apps with pipx]]: one isolated venv per tool, with Ansible as the example.
3. [[Ubuntu_NVIDIA_Drivers_EN|NVIDIA Drivers on Ubuntu]]: the recommended driver, Secure Boot, and checking the GPU.
4. [[Linux_Hardware_Devices_and_Drivers_EN|PCIe Devices, Drivers and the NPU]]: which driver each device uses, and the state of this laptop's NPU.
5. [[Linux_Hostname_and_Users_EN|Hostname, Users and the Root Account]]: renaming the machine, groups, and Ubuntu's locked root.
6. [[Linux_Firewall_UFW_and_firewalld_EN|Firewall: UFW or firewalld]]: opening ports, and why Docker bypasses UFW.
7. [[Linux_Memory_and_System_Monitoring_EN|Memory, Caches, Swap and System Monitors]]: reading memory figures and watching CPU and memory.
8. [[Linux_inotify_Watch_Limit_EN|inotify: File Watcher Limit]]: the "file watchers reached" error and raising the limit.

## Shell and command line

Working with files, text and processes in the terminal.

1. [[Linux_File_Management_EN|Files, Links and Archives]]: finding files, disk usage, links, and `tar`.
2. [[Linux_Text_Processing_EN|Text Processing: grep, sort, awk and sed]]: searching, sorting, and replacing across files.
3. [[Linux_Shell_Redirection_and_Terminal_EN|Shell Redirection and Terminal Tools]]: redirection, readline keys, `less`, Zsh, and history search.
4. [[Linux_Processes_and_Ports_EN|Processes and Ports]]: finding a process or the holder of a port, and stopping it.
5. [[Linux_Dropbox_Ignore_with_attr_EN|Dropbox Ignore Flag with attr]]: extended attributes, and keeping a folder local while Dropbox skips it.

## Networking and servers

Name resolution, remote login, certificates, and serving a web application.

1. [[Ubuntu_DNS_Resolver_Configuration_EN|DNS Resolver Configuration on Ubuntu]]: NSS, systemd-resolved, and changing DNS servers permanently.
2. [[Linux_SSH_Client_and_Server_EN|SSH Client and Server]]: keys, host aliases, the agent, and hardening `sshd`.
3. [[Linux_TLS_Certificates_in_Practice_EN|TLS Certificates in Practice]]: Let's Encrypt, self-signed certificates, and the system trust store.
4. [[Django_Deployment_uWSGI_Nginx_EN|Deploy Django with uWSGI and Nginx]]: a production setup behind Nginx, run by systemd.

## C and systems programming

Building C programs and coordinating processes and threads.

1. [[C_GCC_and_Libraries_EN|GCC, Static and Shared Libraries]]: compiling, linking, the dynamic loader, and `dlopen`.
2. [[C_Makefiles_EN|Makefiles]]: three Makefiles, from the simplest to automatic header tracking.
3. [[Linux_IPC_Mechanisms_EN|IPC Mechanisms and Signals]]: pipes, FIFOs, message queues, shared memory, and signals.
4. [[C_POSIX_Threads_EN|POSIX Threads (pthreads)]]: mutexes, condition variables, read-write locks, and atomics.

## Git

Version control from the command line and on GitHub.

1. [[Git_Workflow_and_Undo_EN|Git Workflow and Undo]]: daily commands, branches, stash, undo, and Magit.
2. [[GitHub_Tips_and_Actions_Triggers_EN|GitHub Tips and Actions Triggers]]: small GitHub tips and the events that start a workflow.

## Applications

Everyday programs on the desktop. An Emacs setup for Markdown code blocks is planned but not yet written ([[Linux_Handbook_Overview_EN#4. Not yet written|Overview §4]]).

1. [[Linux_PDF_Tools_EN|PDF Tools on Linux]]: viewers, annotation, and shrinking PDFs with Ghostscript.
2. [[Linux_Media_Playback_and_Recording_EN|Media Playback and Screen Recording]]: mpv, and screen recorders that work on Wayland.
3. [[Linux_Desktop_Utilities_EN|Desktop Utilities]]: dictionaries, Thunderbird, KDE Connect, Graphviz, and small tools.
4. [[GPG_Encryption_and_Signing_EN|GPG Encryption and Signing]]: keys, encryption, and signatures.
5. [[Linux_Encrypted_Folder_gocryptfs_EN|Encrypted Folder with gocryptfs]]: an encrypted directory that appears decrypted only while mounted.
6. [[IPFS_Kubo_Basics_EN|IPFS with Kubo]]: running a node, CIDs, and IPNS names.
