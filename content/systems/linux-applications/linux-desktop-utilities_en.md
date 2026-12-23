---
title: "VII-G-03 Desktop Utilities"
permalink: notes/linux_handbook/linux_desktop_utilities_en
---

[[linux-desktop-utilities_zh|VII-G-03 中文版]] · [[systems/linux-applications/index|VII-G Linux applications]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

These are small programs I use every day on the Ubuntu desktop: offline dictionaries, Thunderbird for email, KDE Connect to link my phone and PC, Graphviz for drawing diagrams, a few single-purpose tools and my Warp terminal shortcuts. PDF and media programs have their own pages: [[linux-pdf-tools_en|VII-G-01 PDF Tools]] and [[linux-media-playback-and-recording_en|VII-G-02 Media]].

## 1. Dictionaries (StarDict format)

StarDict is a common file format for offline dictionaries. These programs can read it:

```bash
sudo apt install goldendict-ng           # GUI; reads StarDict, DSL, MDX dictionaries
sudo apt install sdcv                    # command-line StarDict lookup
mkdir -p ~/.stardict/dic
tar -tjf dictionary.tar.bz2              # inspect the archive first
tar -xjf dictionary.tar.bz2 -C ~/.stardict/dic
```

- `tar -j` already unpacks bzip2 files, so you don't need `bunzip2` first.
- Dictionaries for every user on the computer go in `/usr/share/stardict/dic/`.
- The well-known StarDict collection used to be at `http://download.huzheng.org/`. Check each dictionary's license.
- The original `stardict` program is still available too.

## 2. Email: Thunderbird

- Press `Alt` to show the menu bar.
- Mail filter rules are saved in `PROFILE/ImapMail/imap.gmail.com/msgFilterRules.dat`. `PROFILE` is your Thunderbird profile folder, found here:

  | Install | Profile directory |
  |---|---|
  | Deb / tarball | `~/.thunderbird/` |
  | Snap (Ubuntu's default) | `~/snap/thunderbird/common/.thunderbird/` |

- To sign and encrypt mail with a certificate (S/MIME), see [[smime-email-encryption_en#6. A university e-mail certificate in Thunderbird|VI-A-06 S/MIME §6]]. It also explains why someone has to send you a signed email before you can send them an encrypted one.

## 3. Phone ↔ PC: KDE Connect / GSConnect

KDE Connect links a phone and a computer over the local network. You can send files both ways, share the clipboard and see phone notifications on the PC.

```mermaid
flowchart LR
  P["Phone: KDE Connect app"] <-->|"same network,<br/>ports 1714–1764 UDP/TCP"| D["PC: GSConnect (GNOME)<br/>or KDE Connect (KDE)"]
```

1. Install **KDE Connect** on the phone.
2. On GNOME, install **GSConnect** (`gnome-shell-extension-gsconnect`), GNOME's version of the same app. On KDE, install KDE Connect.
3. Pair them while both are on the same network.
4. If they can't find each other, the firewall may be blocking them. Open the ports below (the UFW firewall is explained in [[linux-firewall-ufw-and-firewalld_en#2. UFW|IV-F-02 Firewall §2]]). Also check that a VPN or a guest Wi-Fi isn't keeping devices apart:

   ```bash
   sudo ufw allow 1714:1764/udp
   sudo ufw allow 1714:1764/tcp
   ```

Files you receive usually go to `~/Downloads/`.

## 4. Graphviz

Graphviz draws diagrams from a short text description of boxes and arrows:

```bash
dot -Tpng -O graph.dot                   # writes graph.dot.png
dot -Tsvg graph.dot -o graph.svg         # choose the output name
```

## 5. Small tools

| Tool | Install / run | Note |
|---|---|---|
| ranger | `sudo apt install ranger` | A file manager inside the terminal, using vim keys |
| Image viewer | `loupe image.png` or `eog image.png` | Loupe is GNOME's newer viewer; Eye of GNOME (`eog`) is the classic one |
| Photopea | photopea.com (browser) | A free, Photoshop-like editor in the browser. Tips below |

Photopea tips:

| Goal | Steps |
|---|---|
| Make a scanned page's background white | Image → Adjustments → Levels → click the white eyedropper on the background |
| Remove a single-color background | Magic Wand with *Contiguous* off → Delete |

## 6. Warp terminal keymap (personal)

**(personal)** Check these in the version you have installed:

| Key | Action |
|---|---|
| `Ctrl+F` | Accept the suggested completion (depends on context) |
| `Ctrl+N` / `Ctrl+P` | Next / previous block |
