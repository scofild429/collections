---
title: "IV.G.02 Firewall: UFW or firewalld"
permalink: notes/linux_handbook/linux_firewall_ufw_and_firewalld_en
---

[[linux-firewall-ufw-and-firewalld_zh|IV.G.02 中文版]] · [[networking/site-networks/firewalls/index|IV.G.00 Firewalls]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Opening and closing ports on a Linux host with UFW (Ubuntu's default) or firewalld (zone-based), why Docker-published ports slip past UFW, and the difference between stopping and disabling a service. What firewalls and DMZs do on a network is explained in [[firewalls-and-dmz_en|IV.G.01 Firewalls and DMZ]].

## 1. Pick one firewall manager

Use **one** firewall manager; two managers writing rules at the same time conflict. Ubuntu ships **UFW** (installed, inactive by default).

| Manager | Model | Default on |
|---|---|---|
| UFW | Simple allow/deny rules | Ubuntu |
| firewalld | Zones (interfaces belong to zones) | Fedora/RHEL |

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
> Ports published with `docker run -p 8080:80` are reachable from the network **even if UFW denies them**, because Docker inserts its own iptables rules ahead of UFW's. Publish to localhost only (`-p 127.0.0.1:8080:80`) or filter in the `DOCKER-USER` chain.

```mermaid
flowchart LR
  PKT["Incoming packet to :8080"] --> DK["Docker's iptables rules<br/>(evaluated first)"]
  DK -->|"published port: accepted, forwarded"| C["Container :80"]
  DK -.->|"never reached for this port"| UFW["UFW rules"]
```

Publishing ports is explained in [[docker-images-and-dockerfiles_en#3. Dockerfile instructions|III.B.01 Docker Images §3]].

## 5. Stopping versus disabling a service

| Command | Effect |
|---|---|
| `systemctl stop` | Stops it now |
| `systemctl disable` | Only prevents starting at boot |
| `systemctl disable --now` | Both |
