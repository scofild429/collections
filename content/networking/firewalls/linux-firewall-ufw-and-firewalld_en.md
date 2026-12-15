---
title: "IV-H-02 UFW and firewalld"
permalink: notes/linux_handbook/linux_firewall_ufw_and_firewalld_en
---

[[linux-firewall-ufw-and-firewalld_zh|IV-H-02 中文版]] · [[networking/firewalls/index|IV-H Firewalls]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

This page shows how to open and close ports on a Linux machine with its built-in firewall: UFW (Ubuntu's default) or firewalld (which groups connections into **zones**). It also explains why ports opened by Docker slip past UFW, and the difference between stopping and disabling a service. What firewalls and DMZs do on a network is explained in [[firewalls-and-dmz_en|IV-H-01 Firewalls and DMZ]].

## 1. Pick one firewall manager

Use **one** firewall manager only; two tools writing rules at the same time get in each other's way. Ubuntu comes with **UFW** (installed, but switched off by default).

| Manager | Model | Default on |
|---|---|---|
| UFW | Simple allow/block rules | Ubuntu |
| firewalld | Zones (each network connection belongs to a zone) | Fedora/RHEL |

## 2. UFW

```bash
sudo ufw allow OpenSSH                    # ⚠️ do this BEFORE enabling over SSH, or you lock yourself out
sudo ufw enable
sudo ufw status verbose
sudo ufw allow 80/tcp
sudo ufw status numbered                  # rules with numbers
sudo ufw delete allow 80/tcp              # or: sudo ufw delete NUMBER
```

## 3. firewalld

```bash
sudo apt install firewalld
sudo systemctl enable --now firewalld
sudo firewall-cmd --get-active-zones                 # which zone each interface is in
sudo firewall-cmd --permanent --add-port=80/tcp      # applies to the default zone; add --zone=ZONE otherwise
sudo firewall-cmd --permanent --remove-port=80/tcp
sudo firewall-cmd --reload                           # --permanent changes take effect only after reload
sudo firewall-cmd --list-all
```

## 4. Docker bypasses UFW

> [!warning] Docker bypasses UFW
> Ports opened with `docker run -p 8080:80` can be reached from the network **even if UFW blocks them**, because Docker puts its own firewall (iptables) rules in front of UFW's. Either open them to the machine itself only (`-p 127.0.0.1:8080:80`) or filter them in the `DOCKER-USER` chain.

```mermaid
flowchart LR
  PKT["Incoming packet to :8080"] --> DK["Docker's iptables rules<br/>(evaluated first)"]
  DK -->|"published port: accepted, forwarded"| C["Container :80"]
  DK -.->|"never reached for this port"| UFW["UFW rules"]
```

Opening (publishing) ports in Docker is explained in [[docker-images-and-dockerfiles_en#3. Dockerfile instructions|III-B-01 Docker Images §3]].

## 5. Stopping versus disabling a service

| Command | Effect |
|---|---|
| `systemctl stop` | Stops it now |
| `systemctl disable` | Only stops it starting automatically at boot |
| `systemctl disable --now` | Both |
