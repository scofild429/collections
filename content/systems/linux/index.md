---
title: "Linux handbook"
permalink: notes/linux_handbook/index
---

Start with my Ubuntu and GNOME setup, then choose a task from installation and recovery to everyday commands and applications.

For a problem on an existing machine, start with [[linux-handbook-overview_en#3. Troubleshooting by symptom|Troubleshooting by symptom]]. The [[linux-handbook-overview_en|handbook overview]] ([[linux-handbook-overview_zh|Linux 手册总览]]) describes the setup and conventions.

## Topics

1. **[[systems/linux/administration/index|Linux administration]]** — Manage users, the host name, memory and file watcher limits.
2. **[[systems/linux/boot-recovery/index|Boot and recovery]]** — Prepare a disk, keep a backup and make an installed system boot again.
3. **[[systems/linux/gnome/index|GNOME desktop]]** — Set up keyboard input, language support, laptop suspend and applications on Wayland or X11.
4. **[[systems/linux/packages/index|Package management]]** — Install software with APT or isolate Python applications with pipx.
5. **[[systems/linux/hardware/index|Hardware drivers]]** — Identify a device, check the loaded driver and troubleshoot NVIDIA with Secure Boot.
6. **[[systems/linux/shell/index|Linux shell]]** — Work with files, text and processes in the terminal. The Dropbox example uses extended attributes.
7. **[[systems/linux/applications/index|Linux applications]]** — Choose PDF, media and desktop tools. The [[linux-handbook-overview_en#4. Not yet written|Emacs setup for Markdown code blocks]] is still planned.

## Networking and servers

- Check [[ubuntu-dns-resolver-configuration_en|name resolution]], [[linux-firewall-ufw-and-firewalld_en|the host firewall]] and [[linux-ssh-client-and-server_en|remote login]].
- Set up [[linux-tls-certificates-in-practice_en|TLS certificates]] and [[django-deployment-uwsgi-nginx_en|serve Django behind Nginx]].

## Development and storage

- [[programming/languages/c/index|C and systems programming]] covers compiling and linking, processes and threads. Use [[programming/delivery/git/index|Git]] for version control and GitHub Actions.
- [[security/cryptography/file-encryption/index|File encryption]] covers GPG and gocryptfs. [[infrastructure/storage/ipfs/index|IPFS]] covers running Kubo locally.
