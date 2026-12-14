---
title: "VII.G.03 Desktop Utilities"
permalink: notes/linux_handbook/linux_desktop_utilities_en
---

[[linux-desktop-utilities_zh|VII.G.03 中文版]] · [[systems/linux/applications/index|VII.G.00 Linux applications]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Small everyday programs on the Ubuntu desktop: offline dictionaries, Thunderbird, phone ↔ PC with KDE Connect, Graphviz, a few single-purpose tools, and my Warp terminal keys. PDF and media programs have their own notes: [[linux-pdf-tools_en|VII.G.01 PDF Tools]] and [[linux-media-playback-and-recording_en|VII.G.02 Media]].

## 1. Dictionaries (StarDict format)

```bash
sudo apt install goldendict-ng           # GUI; reads StarDict, DSL, MDX dictionaries
sudo apt install sdcv                    # command-line StarDict lookup
mkdir -p ~/.stardict/dic
tar -tjf dictionary.tar.bz2              # inspect the archive first
tar -xjf dictionary.tar.bz2 -C ~/.stardict/dic
```

- `tar -j` already handles bzip2, so don't run `bunzip2` first.
- System-wide dictionaries go in `/usr/share/stardict/dic/`.
- The classic StarDict collection was at `http://download.huzheng.org/`; check each dictionary's license.
- The original `stardict` GUI is still packaged too.

## 2. Email: Thunderbird

- Press `Alt` to show the menu bar.
- Filter rules file: `PROFILE/ImapMail/imap.gmail.com/msgFilterRules.dat`, where `PROFILE` is under:

  | Install | Profile directory |
  |---|---|
  | Deb / tarball | `~/.thunderbird/` |
  | Snap (Ubuntu's default) | `~/snap/thunderbird/common/.thunderbird/` |

- Signing and encrypting mail with a certificate (S/MIME), including why you need a signed mail from someone before you can send them an encrypted one: [[smime-email-encryption_en#6. A university e-mail certificate in Thunderbird|VI.A.06 S/MIME §6]].

## 3. Phone ↔ PC: KDE Connect / GSConnect

```mermaid
flowchart LR
  P["Phone: KDE Connect app"] <-->|"same network,<br/>ports 1714–1764 UDP/TCP"| D["PC: GSConnect (GNOME)<br/>or KDE Connect (KDE)"]
```

1. Install **KDE Connect** on the phone.
2. Install **GSConnect** on GNOME (`gnome-shell-extension-gsconnect`, a GNOME implementation of the same protocol) or KDE Connect on KDE.
3. Pair them on the same network.
4. If they don't find each other, open the ports (UFW itself is in [[linux-firewall-ufw-and-firewalld_en#2. UFW|IV.G.02 Firewall §2]]) or check VPN / guest-Wi-Fi client isolation:

   ```bash
   sudo ufw allow 1714:1764/udp
   sudo ufw allow 1714:1764/tcp
   ```

Received files usually land in `~/Downloads/`.

## 4. Graphviz

```bash
dot -Tpng -O graph.dot                   # writes graph.dot.png
dot -Tsvg graph.dot -o graph.svg         # choose the output name
```

## 5. Small tools

| Tool | Install / run | Note |
|---|---|---|
| ranger | `sudo apt install ranger` | Terminal file manager with vim keys |
| Image viewer | `loupe image.png` or `eog image.png` | Loupe is GNOME's newer viewer; Eye of GNOME (`eog`) is the classic one |
| Photopea | photopea.com (browser) | See the tips below |

Photopea tips:

| Goal | Steps |
|---|---|
| Whiten a scanned background | Image → Adjustments → Levels → white eyedropper on the background |
| Remove a solid background | Magic Wand with *Contiguous* off → Delete |

## 6. Warp terminal keymap (personal)

**(personal)** Confirm in the installed version:

| Key | Action |
|---|---|
| `Ctrl+F` | Accept autosuggestion (context-dependent) |
| `Ctrl+N` / `Ctrl+P` | Next / previous block |
