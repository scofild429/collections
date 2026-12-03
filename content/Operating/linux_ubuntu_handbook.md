---
title: "Linux Handbook: Ubuntu Desktop, Administration, and Development"
aliases:
  - Linux
org_id: "E679EB60-C52C-4489-8164-5892DE601136"
---

# Linux Handbook

Personal reference for **Ubuntu with the GNOME desktop** (this machine: Ubuntu 26.04 LTS, GNOME 50, Wayland). Most commands also work on Debian; package names, paths, and defaults can differ on other releases.

> [!info] Conventions
> - `UPPERCASE` words and `sdX`, `example.com`, `user` are **placeholders** — replace them.
> - ⚠️ marks commands that **destroy data** or lock you out if pointed at the wrong target.
> - **(personal)** marks my own bindings or setup, not system defaults.
> - Ubuntu 26.04's GNOME has **no Xorg session**, only Wayland. X11-only tools (`xinput`, `setxkbmap`, `xscreensaver`) are collected in [[#Legacy X11 tips]].

## Contents

1. [[#Install and Recovery]] — bootable USB, disks, backup, GRUB, boot keys
2. [[#GNOME Desktop]] — keyboard layout, input method, touchpad, shortcuts, launchers, Wayland issues
3. [[#System Administration]] — packages, drivers, locale, hostname, firewall, memory
4. [[#Shell and Command Line]] — files, text processing, links, archives, redirection, processes
5. [[#Networking and Servers]] — DNS, SSH, Docker, Django deployment, TLS
6. [[#C Development]] — GCC, static/shared libraries, `dlopen`, Make
7. [[#IPC and Concurrency]] — pipes, sockets, message queues, shared memory, signals, pthreads
8. [[#Git]] — workflow, branches, undo, Magit, CI triggers
9. [[#Applications]] — PDF, media, dictionary, mail, GPG, IPFS, and more
10. [[#Troubleshooting]] — inotify limits, APT locks

---

## Install and Recovery

### Disk tools at a glance

| Command | Purpose |
|---|---|
| `lsblk -o NAME,SIZE,MODEL,TRAN,FSTYPE,MOUNTPOINTS` | List disks/partitions; `TRAN` shows `usb`, `nvme`, `sata` |
| `sudo blkid` | Show filesystem UUIDs and labels |
| `sudo fdisk -l` | Show partition tables |
| `sudo fdisk /dev/sdX` | Edit a partition table interactively |
| `sudo mkfs.ext4 /dev/sdX1` | ⚠️ Create a filesystem (erases the partition) |

Device names: SATA/USB disks are `/dev/sda`, `/dev/sdb`, … with partitions `sda1`, `sda2`; NVMe disks are `/dev/nvme0n1` with partitions `nvme0n1p1`, `nvme0n1p2`.

### Create a bootable USB stick

```bash
# 1. Verify the download (SHA256SUMS comes from the same release page)
sha256sum -c SHA256SUMS --ignore-missing

# 2. Identify the stick: check SIZE, MODEL, and TRAN=usb
lsblk -o NAME,SIZE,MODEL,TRAN,FSTYPE,MOUNTPOINTS

# 3. Unmount any of its mounted partitions
sudo umount /dev/sdX?*

# 4. ⚠️ Write the image to the WHOLE device (sdX, not sdX1)
sudo dd if=ubuntu.iso of=/dev/sdX bs=4M status=progress conv=fsync
```

- No need to format first: an Ubuntu ISO is a *hybrid image* that contains its own partition table.
- `conv=fsync` makes `dd` flush everything before exiting, so the stick is safe to remove when it returns.
- Alternatives: GNOME **Disks → Restore Disk Image…**, **Rufus** on Windows, **balenaEtcher** on any OS, or **Ventoy** for a stick holding several ISOs.

### Partition and format a data disk

⚠️ Only on a disk whose data you don't need.

```bash
sudo fdisk /dev/sdX
```

| Key in `fdisk` | Action |
|---|---|
| `g` | Create a new, empty GPT partition table |
| `n` | New partition (Enter accepts the defaults = whole disk) |
| `p` | Print the table to review |
| `w` | Write changes and exit |
| `q` | Quit **without** saving |

Then create a filesystem and mount it permanently:

```bash
sudo mkfs.ext4 -L data /dev/sdX1
sudo mkdir -p /mnt/data
sudo blkid /dev/sdX1                     # copy the UUID
# Add to /etc/fstab (nofail = still boot if the disk is missing):
# UUID=THE-UUID  /mnt/data  ext4  defaults,nofail  0  2
sudo mount -a                            # test the fstab entry now
```

### Back up and restore a system

| Method | Tool | Copies | Good for |
|---|---|---|---|
| Block-level clone | `dd`, Clonezilla | Every block, incl. filesystem UUID | Exact image of one partition |
| File-level copy | `rsync` | Files and their metadata | Flexible backup, different-size targets |

Do both from a **live USB**, with the source **unmounted** (or mounted read-only), so the copy is consistent.

#### Block-level clone with `dd`

```bash
# ⚠️ Overwrites DESTINATION. Check both names with lsblk first.
sudo dd if=/dev/SOURCE_PARTITION of=/dev/DESTINATION_PARTITION bs=4M status=progress conv=fsync
```

- The destination must be **at least as large as the whole source partition** — used space doesn't matter, `dd` copies every block. Formatting either side first is pointless.
- To restore, swap the roles: the backup is `if=`, the target is `of=`.
- A larger destination keeps the old filesystem size. Grow it afterwards: `sudo resize2fs /dev/DEST` (ext4) or `sudo xfs_growfs MOUNTPOINT` (XFS).
- The clone has the **same UUID** as the original. Before using both in one system, give the copy a new one: `sudo e2fsck -f /dev/DEST && sudo tune2fs -U random /dev/DEST` (ext4).
- Cloning only the root partition is **not** a complete bootable backup: it misses the partition table, the EFI System Partition, and any separate `/boot` or `/home`.
- Clonezilla does the same job but copies only used blocks, which is much faster.

#### File-level backup with `rsync`

```bash
sudo mkdir -p /mnt/source /mnt/backup
sudo mount -o ro /dev/SOURCE_ROOT_PARTITION /mnt/source
sudo mount /dev/BACKUP_PARTITION /mnt/backup

# Preview first; remove --dry-run when the output looks right.
sudo rsync -aAXHx --numeric-ids --dry-run /mnt/source/ /mnt/backup/LinuxBackup/
```

| Option | Meaning |
|---|---|
| `-a` | Archive: recursive; keep permissions, owners, times, symlinks, devices |
| `-A` / `-X` / `-H` | Also keep ACLs / extended attributes / hard links |
| `-x` | Stay on one filesystem — back up separate filesystems (`/home`, `/boot/efi`) separately |
| `--numeric-ids` | Keep numeric UID/GID instead of mapping names (important when restoring) |
| `--delete` | Make an exact mirror: deletes destination files missing from the source. Only when intended. |

The trailing `/` in `/mnt/source/` means "the contents of" this directory. To make a restored system bootable, update the UUIDs in `/etc/fstab` (see `sudo blkid`) and reinstall GRUB ([[#Repair GRUB]]). See the [rsync manual](https://download.samba.org/pub/rsync/rsync.1).

### Repair GRUB

First find out how the machine boots:

```bash
[ -d /sys/firmware/efi ] && echo UEFI || echo "Legacy BIOS"
```

#### A. Boot once from the `grub>` prompt

Find the partition that contains `/boot/grub`, then load the normal menu. Replace `N` with the partition number:

```text
grub> ls                                  # list disks and partitions
grub> ls (hd0,gptN)/boot/grub/            # found it if this lists files
grub> set root=(hd0,gptN)
grub> set prefix=(hd0,gptN)/boot/grub
grub> insmod normal
grub> normal
```

If `/boot` is a separate partition, the path inside it is `/grub`, not `/boot/grub`.

If the menu files are broken, boot the kernel directly. GRUB's `(hd0,gptN)` and Linux's `/dev/nvme0n1pN` are two names for the same partition:

```text
grub> set root=(hd0,gptN)
grub> linux /boot/vmlinuz root=/dev/nvme0n1pN ro
grub> initrd /boot/initrd.img
grub> boot
```

This only gets you in once. Then make the repair permanent with B.

#### B. Reinstall GRUB from the running system

```bash
# Legacy BIOS: install to the WHOLE DISK (not a partition, not the EFI partition)
sudo grub-install /dev/nvme0n1
sudo update-grub

# UEFI (x86-64): the FAT EFI System Partition must be mounted at /boot/efi
sudo grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ubuntu
sudo update-grub
efibootmgr -v                             # check the firmware's boot entries
```

- BIOS boot from a **GPT** disk needs a tiny (1 MiB) partition of type *BIOS boot* for GRUB.
- **Secure Boot**: on a system booted with Secure Boot, Ubuntu's `grub-install` installs the signed shim + GRUB by default (packages `shim-signed`, `grub-efi-amd64-signed`). Don't force an unsigned installation (`--no-uefi-secure-boot`) — the firmware would refuse to boot it.
- **Boot-Repair** is an optional third-party GUI that automates this; it isn't required. See the [GRUB installation manual](https://www.gnu.org/software/grub/manual/grub/html_node/Installing-GRUB-using-grub_002dinstall.html).

#### C. Repair from a live USB (chroot)

When the installed system doesn't boot at all, boot a live USB, then enter the installed system:

```bash
sudo mount /dev/ROOT_PARTITION /mnt
sudo mount /dev/EFI_PARTITION /mnt/boot/efi            # UEFI only
for d in /dev /dev/pts /proc /sys /run; do sudo mount --bind "$d" "/mnt$d"; done
sudo mount --bind /sys/firmware/efi/efivars /mnt/sys/firmware/efi/efivars   # UEFI only
sudo chroot /mnt
# Inside the chroot: run the commands from B (without sudo), then:
exit
```

### Reinitialize a disk on Windows (diskpart)

⚠️ `clean` wipes the partition table of the selected disk. It does **not** recover data, and it is not a secure erase (`clean all` zeroes every sector, slowly).

Run `diskpart` as administrator. Replace `N`, and **stop after `detail disk`** to make sure it is the right disk:

```text
list disk
select disk N
detail disk
clean
convert gpt
create partition primary
format fs=ntfs quick label=Data
assign
```

`convert gpt` is optional (skip it for an MBR disk). `create partition` alone doesn't format or assign a drive letter; `format` and `assign` do.

### Boot menu and firmware setup keys

**(personal)** My machine (ThinkPad): **F12** during power-on shows the boot menu.

Common keys on other brands (they vary by model):

| Brand | Boot menu | Firmware setup |
|---|---|---|
| Lenovo ThinkPad | F12 (Enter for the interrupt menu) | F1 |
| Dell | F12 | F2 |
| HP | F9 (Esc for the startup menu) | F10 |
| ASUS | F8 or Esc | F2 or Del |
| Acer | F12 | F2 |
| MSI | F11 | Del |

From a running Linux system you can reboot straight into firmware setup: `systemctl reboot --firmware-setup`.

---

## GNOME Desktop

### Remap modifier keys (Caps Lock, Ctrl, Alt, Super)

GNOME manages keyboard options itself; set them with `gsettings`. Each `set` **replaces the whole list**, so pick one line:

```bash
gsettings set org.gnome.desktop.input-sources xkb-options "['altwin:swap_alt_win', 'ctrl:swapcaps']"
gsettings set org.gnome.desktop.input-sources xkb-options "['altwin:swap_lalt_lwin', 'ctrl:swapcaps']"
gsettings set org.gnome.desktop.input-sources xkb-options "['ctrl:nocaps']"
gsettings reset org.gnome.desktop.input-sources xkb-options     # back to default
```

| Option | Effect |
|---|---|
| `altwin:swap_alt_win` | Swap Alt and Super (Windows key), both sides |
| `altwin:swap_lalt_lwin` | Swap only **left** Alt and **left** Super |
| `ctrl:swapcaps` | Swap Caps Lock and left Ctrl |
| `ctrl:nocaps` | Caps Lock becomes another Ctrl (no swap; Caps Lock is gone) |

- On an Apple keyboard, Option = Alt and Command = Super.
- List all options: `grep -E '^ +(ctrl|altwin|caps):' /usr/share/X11/xkb/rules/evdev.lst`. GNOME Tweaks offers the same under **Keyboard → Additional Layout Options**.
- The console and login screen use `XKBOPTIONS="ctrl:nocaps"` in `/etc/default/keyboard` instead.

### Lock the GNOME keyboard layout to German

<!-- Imported from Craft on 2026-09-27: craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=795D0A6D-0158-46B8-ABC0-FF714C0CC66D -->

**Environment:** Ubuntu · GNOME · Wayland · Fcitx5

**Problem.** The keyboard was set to German (`de`), but after every logout and login GNOME's input source was reset to English (`us`). Changing AccountsService didn't help; something overwrote the setting during login.

Check the current values first:

```bash
gsettings get org.gnome.desktop.input-sources sources     # GNOME session layout
localectl status                                          # system / login-screen layout
```

**Solution: a system-wide dconf default plus a lock.** A locked key cannot be changed by the user session, so whatever was overwriting it can't anymore. (The lock fixes the symptom; it doesn't reveal which component was doing the overwriting.)

1. Create the directories:

   ```bash
   sudo mkdir -p /etc/dconf/profile /etc/dconf/db/local.d/locks
   ```

2. Make sure `/etc/dconf/profile/user` contains these two lines (keep any other lines):

   ```text
   user-db:user
   system-db:local
   ```

3. Set German as the default in `/etc/dconf/db/local.d/00-keyboard`:

   ```text
   [org/gnome/desktop/input-sources]
   sources=[('xkb', 'de')]
   ```

4. Lock it in `/etc/dconf/db/local.d/locks/00-keyboard`:

   ```text
   /org/gnome/desktop/input-sources/sources
   ```

5. Compile the database, log out, log in, and verify:

   ```bash
   sudo dconf update
   # after logging in again:
   gsettings get org.gnome.desktop.input-sources sources        # expect [('xkb', 'de')]
   gsettings writable org.gnome.desktop.input-sources sources   # expect false = locked
   ```

**Result on this machine:** GNOME keeps the German QWERTZ layout after login; Pinyin is handled by Fcitx5:

```text
GNOME input source:  German (de, QWERTZ)   ← locked by dconf
Fcitx5 input methods:
├── Keyboard - German
├── Pinyin
└── others
```

**Side effect:** while locked, you can't add or switch input sources in GNOME Settings. **To undo:** delete that line from the lock file, run `sudo dconf update`, and log in again. See the [GNOME dconf lockdown guide](https://help.gnome.org/system-admin-guide/dconf-lockdown.html).

### Chinese input with Fcitx5

```bash
sudo apt install fcitx5 fcitx5-chinese-addons fcitx5-config-qt im-config
im-config -n fcitx5
# Log out and back in, then open "Fcitx 5 Configuration" (fcitx5-configtool)
# and add "Pinyin" and "Keyboard - German".
```

- On GNOME Wayland the candidate window can't draw over GNOME Shell's own UI. Install the **Input Method Panel** (kimpanel) extension from extensions.gnome.org (e.g. with the *Extension Manager* app) for a properly placed candidate window.
- The locale variable `LC_CTYPE=zh_CN.UTF-8` changes character handling, **not** the input method — it doesn't enable Chinese typing.
- **Emacs**: graphical Emacs talks to Fcitx5 through XIM (X11 build) or the GTK input-method module (PGTK build). Alternatively, use Emacs's own input methods (`M-x set-input-method` → `chinese-py`).
- **Legacy:** Sogou Pinyin was a vendor `.deb` built for **Fcitx 4**; it does not work as a Fcitx5 add-on.

See the [Fcitx5 setup guide](https://fcitx-im.org/wiki/Setup_Fcitx_5) and [Fcitx5 on Wayland](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland).

### Touchpad

These work on GNOME under both Wayland and X11:

```bash
# Right-click: 'areas' = press the bottom-right corner, 'fingers' = two-finger click
gsettings set org.gnome.desktop.peripherals.touchpad click-method areas

# Turn the touchpad off / on / off only while a mouse is plugged in
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled
gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled-on-external-mouse
```

**(personal)** Shell aliases for quick toggling, in `~/.bashrc`:

```bash
alias tpOff='gsettings set org.gnome.desktop.peripherals.touchpad send-events disabled'
alias tpOn='gsettings set org.gnome.desktop.peripherals.touchpad send-events enabled'
```

### Keyboard shortcuts

`C` = Ctrl, `M` = Alt (Meta), `S` = Shift, `SPC` = Space.

| Shortcut | Action | Source |
|---|---|---|
| `C-M-t` | Terminal | Ubuntu default |
| `C-M-Del` | Log out | GNOME default |
| `Alt+Tab` | Switch applications | **(personal)** — default is "switch windows"; `Super+Tab` switches applications |
| `Alt+SPC` | Switch windows | **(personal)** — default opens the window menu |
| `C-M-p` | Thunderbird | **(personal)** |
| `C-M-e` | Emacs | **(personal)** |
| `C-M-f` | Firefox | **(personal)** |
| `C-M-j` | Emacs window | **(personal)** |
| `C-M-w` | Emacs dictionary (Wörterbuch) | **(personal)** |

Add custom ones in **Settings → Keyboard → View and Customize Shortcuts → Custom Shortcuts**.

### Desktop entries: launchers and autostart

A `.desktop` file describes an application. Where you put it decides what it does:

| Location | Effect |
|---|---|
| `~/.local/share/applications/` | Appears in the app menu (current user) |
| `~/.config/autostart/` | Starts automatically at login (current user) |
| `/usr/share/applications/` | System-wide entries installed by packages — don't edit; copy to your own folder |

Example launcher, `~/.local/share/applications/myapp.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=MyApp
Exec=/path/to/myapp %U
Icon=/path/to/myapp.png
Terminal=false
Categories=Utility;
StartupWMClass=myapp
```

Example autostart entry, `~/.config/autostart/thunderbird.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Thunderbird
Exec=/usr/bin/thunderbird
X-GNOME-Autostart-enabled=true
```

- `Exec` is **not** a shell command line: no pipes, `~`, or `$VAR`; quote arguments with **double** quotes only. Wrap shell logic as `Exec=sh -c "…"`. Field codes like `%U` pass the opened files/URLs. See the [Exec specification](https://specifications.freedesktop.org/desktop-entry-spec/latest/exec-variables.html).
- `StartupWMClass` makes the dock group the window with its launcher icon; find the value with Looking Glass (`Alt+F2` → `lg` → Windows).
- Menu entries don't need the executable bit. Launching a `.desktop` file by double-clicking it in a file manager may require marking it *trusted* first.
- Check and refresh: `desktop-file-validate FILE` and `update-desktop-database ~/.local/share/applications`.

### Blurry text or wrong keys in Wayland apps

Check the session type with `echo $XDG_SESSION_TYPE` (`wayland` or `x11`).

**Symptom (on a ThinkPad, Ubuntu GNOME Wayland):** fuzzy text and wrong German key mapping in Emacs and in an Electron app launched as `chatgpt`, while native GNOME apps were fine. Running each app **natively on Wayland** instead of through XWayland fixed both.

Why: apps that only speak X11 run through the **XWayland** compatibility layer. With fractional scaling, XWayland windows are rendered small and then stretched (→ blur), and keyboard layout handling goes through an extra translation layer. Native Wayland apps avoid both.

#### Emacs: use the PGTK build

```bash
sudo apt install emacs-pgtk
```

Quit the old Emacs completely (including a running `emacs --daemon`), start the new one, and evaluate `window-system` in a graphical frame: `pgtk` means native Wayland. See [Emacs PGTK](https://www.gnu.org/software/emacs/manual/html_node/efaq/New-in-Emacs-29.html).

#### Electron / Chromium apps: `--ozone-platform=wayland`

Chromium-based apps choose X11 or Wayland with `--ozone-platform=wayland` (or `--ozone-platform-hint=auto`, which picks Wayland in a Wayland session). See [Chromium Ozone](https://chromium.googlesource.com/chromium/src.git/+/HEAD/docs/ozone_overview.md).

Many Electron apps are **single-instance**: a second launch just hands off to the running process and ignores new flags ([Electron single-instance API](https://www.electronjs.org/docs/latest/api/app#apprequestsingleinstancelockadditionaldata)). So quit the app fully first:

```bash
command -v chatgpt                          # which launcher is used
pgrep -af '^/usr/lib/chatgpt/ChatGPT'       # is an instance still running?
# Prefer the app's own Quit. If it keeps running, terminate it:
pkill -x ChatGPT

chatgpt --ozone-platform=wayland            # test: sharp text? Y/Z, @, €, ä ö ü ß correct?
```

If **Fcitx5 typing** (Pinyin) stops working in the app after the switch, add Wayland IME support. GNOME's compositor speaks *text-input-v3*, which needs a recent Chromium/Electron (per the [Fcitx5 Wayland guide](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland)):

```bash
chatgpt --ozone-platform=wayland --enable-wayland-ime --wayland-text-input-version=3
```

(The package at `/usr/lib/chatgpt/ChatGPT` was not identified — it may be a third-party wrapper, not an official OpenAI app.)

#### Make the flag permanent

Copy the system launcher to your user folder and edit only the copy:

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/chatgpt.desktop ~/.local/share/applications/
```

Change the `Exec` line, keeping its existing arguments and field codes, e.g. `Exec=chatgpt %U` becomes:

```ini
Exec=chatgpt --ozone-platform=wayland %U
```

Also update any `Exec=` lines under `[Desktop Action …]` sections. If the entry has `DBusActivatable=true`, the app may be started over D-Bus and skip `Exec` entirely ([D-Bus activation](https://specifications.freedesktop.org/desktop-entry-spec/latest/dbus.html)). Then run `update-desktop-database ~/.local/share/applications`.

**To undo:** delete the copy. A copied launcher doesn't receive package updates, so compare it with the system one when the app changes.

### System monitor

```bash
sudo apt install gnome-system-monitor     # GUI
sudo apt install htop btop                # terminal
```

For a top-bar CPU/RAM indicator, install an extension such as **Vitals** with the *Extension Manager* app (`gnome-shell-extension-manager`). Extensions must support your exact GNOME Shell version.

### Legacy X11 tips

Only for an **X11 session** (older releases such as Ubuntu 24.04, or another X11 desktop). They have no effect on GNOME Wayland.

```bash
# Touchpad on/off with xinput
xinput list                                         # find the touchpad NAME
xinput set-prop 'SYNA1D31:00 06CB:CD48 Touchpad' 'Device Enabled' 0   # (personal) my touchpad

# Caps Lock as Ctrl for the current X session (GNOME overrides this; use gsettings there)
setxkbmap -option ctrl:nocaps
```

- To run `xinput` at login, put it in an autostart entry: `Exec=xinput set-prop "NAME" "Device Enabled" 0` — note the **double quotes** required in `Exec`.
- To force Xorg instead of Wayland on older Ubuntu releases: set `WaylandEnable=false` under `[daemon]` in `/etc/gdm3/custom.conf`, or pick "Ubuntu on Xorg" at the login screen.

**Screensaver: gluqlo (flip clock).** [gluqlo](https://github.com/alexanderk23/gluqlo) is a hack for XScreenSaver, built from source. Install `xscreensaver xscreensaver-data-extra xscreensaver-gl-extra`, add `gluqlo -root \n\` to the `programs:` list in `~/.xscreensaver`, select it as the only screensaver, autostart `xscreensaver -nosplash`, and bind `xscreensaver-command -lock` to a key. XScreenSaver cannot lock a Wayland session, and two screen lockers conflict.

---

## System Administration

### Packages (APT)

```bash
sudo apt update && sudo apt upgrade      # refresh package lists, upgrade everything
apt search KEYWORD
apt show PACKAGE
sudo apt install PACKAGE
sudo apt install ./downloaded.deb        # local .deb, resolves its dependencies
apt list --installed | grep NAME
dpkg -S /usr/bin/dig                     # which package owns a file
dpkg -L PACKAGE                          # files installed by a package
sudo apt remove PACKAGE                  # keep config files
sudo apt purge PACKAGE                   # also delete system config files
sudo apt autoremove                      # remove no-longer-needed dependencies
```

Lock errors and broken installs: see [[#APT lock errors and broken packages]].

### NVIDIA drivers

Use the driver Ubuntu recommends for your GPU and release:

```bash
sudo apt update
ubuntu-drivers devices                   # detected GPU and recommended driver
sudo ubuntu-drivers install              # install the recommended one
# or a specific branch:   sudo ubuntu-drivers install nvidia:VERSION
# headless compute server: sudo ubuntu-drivers install --gpgpu
```

Reboot. With **Secure Boot** on, the installer asks for a password and the next boot shows the blue *MOK management* screen: choose *Enroll MOK* and enter that password, or the driver won't load. Then check:

```bash
nvidia-smi
watch -n 1 nvidia-smi                    # live view, refresh every second
```

A graphics-drivers PPA is optional. See [Ubuntu: install NVIDIA drivers](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/).

### Locale and Chinese support

```bash
sudo apt install language-pack-zh-hans
locale -a | grep zh                      # installed locales (shown as zh_CN.utf8)
sudo locale-gen zh_CN.UTF-8              # generate one if it's missing

export LC_CTYPE=zh_CN.UTF-8              # current shell and its children only
```

For the desktop, set language and formats in **Settings → System → Region & Language**. The system-wide default lives in `/etc/default/locale` (`sudo update-locale LANG=en_US.UTF-8`).

**Chinese PDF with pandoc** needs XeLaTeX, the `xeCJK` package, and an installed Chinese font:

```bash
sudo apt install texlive-xetex texlive-lang-chinese   # also pulls in xeCJK and the AR PL fonts
fc-list -f "%{family}\n" :lang=zh                     # installed Chinese fonts
pandoc test.org -o test.pdf --pdf-engine=xelatex -V CJKmainfont="AR PL KaitiM GB"
```

`CJKmainfont` sets the Chinese font via `xeCJK`; `mainfont` alone does not handle CJK text. `Noto Serif CJK SC` (package `fonts-noto-cjk`) is a good alternative. See [pandoc LaTeX variables](https://pandoc.org/MANUAL.html#variables-for-latex).

### Hostname

```bash
hostnamectl                               # show
sudo hostnamectl set-hostname NEWNAME     # change
```

Also update the `127.0.1.1` line in `/etc/hosts` to the new name. Otherwise `sudo` warns *"unable to resolve host"* and some tools stall.

### Users and the root account

```bash
sudo -i                                   # root shell; the usual way on Ubuntu
sudo usermod -aG GROUP "$USER"            # add yourself to a group (log in again to apply)
sudo passwd root                          # give root a password (unlocks direct root login)
sudo passwd -l root                       # lock it again
```

Ubuntu ships with the root password locked on purpose; `sudo` is enough for almost everything.

### Firewall: UFW or firewalld

Use **one** firewall manager; two managers writing rules at the same time conflict. Ubuntu ships **UFW** (installed, inactive by default).

**UFW:**

```bash
sudo ufw allow OpenSSH                    # ⚠️ do this BEFORE enabling over SSH, or you lock yourself out
sudo ufw enable
sudo ufw status verbose
sudo ufw allow 80/tcp
sudo ufw status numbered                  # rules with numbers
sudo ufw delete allow 80/tcp              # or: sudo ufw delete NUMBER
```

**firewalld** (zone-based; default on Fedora/RHEL):

```bash
sudo apt install firewalld
sudo systemctl enable --now firewalld
sudo firewall-cmd --get-active-zones                 # which zone each interface is in
sudo firewall-cmd --permanent --add-port=80/tcp      # applies to the default zone; add --zone=ZONE otherwise
sudo firewall-cmd --permanent --remove-port=80/tcp
sudo firewall-cmd --reload                           # --permanent changes take effect only after reload
sudo firewall-cmd --list-all
```

Service control: `systemctl stop` stops it now; `systemctl disable` only prevents starting at boot; `systemctl disable --now` does both.

> [!warning] Docker bypasses UFW
> Ports published with `docker run -p 8080:80` are reachable from the network **even if UFW denies them**, because Docker inserts its own iptables rules ahead of UFW's. Publish to localhost only (`-p 127.0.0.1:8080:80`) or filter in the `DOCKER-USER` chain.

### Memory, caches, and swap

```bash
free -h
```

Look at the **`available`** column, not `free`. Linux uses idle RAM as file cache and gives it back automatically when programs need it, so a large `buff/cache` is normal and healthy.

For a controlled benchmark or diagnosis only, you can drop the caches:

```bash
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
```

`1` = page cache, `2` = dentries and inodes, `3` = both. This frees no application memory and slows the system down until the cache refills — it is not maintenance. See [kernel vm sysctls](https://docs.kernel.org/admin-guide/sysctl/vm.html).

To pull swapped-out pages back into RAM: `sudo swapoff -a && sudo swapon -a`. Only do this when `available` memory is clearly larger than the swap in use; otherwise `swapoff` fails or triggers the OOM killer.

---

## Shell and Command Line

### Files and directories

```bash
find ~ -name 'notes.md'                  # by exact name
find . -iname '*.pdf'                    # case-insensitive pattern
find . -type f -mtime -1                 # files modified in the last 24 h
tree -L 2                                # directory tree, 2 levels
du -sh * | sort -h                       # size of each item, smallest first
df -h                                    # free space per filesystem
whereis python3                          # binary, source, and man-page locations
xdg-open .                               # open in the default file manager / app
```

### Text processing

```bash
grep -n 'pattern' file.txt               # matches with line numbers
grep -rn --include='*.md' 'pattern' .    # recursive, only .md files
sort -k3,3 file.txt                      # by the 3rd whitespace-separated field
sort -k3,3n file.txt                     # …numerically
sort -t, -k3,3 data.csv                  # comma-separated (simple CSV only, no quoted commas)
sort -r file.txt                         # reverse
sort file.txt | uniq -c                  # count duplicates (uniq needs sorted input)
awk '!seen[$0]++' file.txt               # remove duplicate lines, keep the original order
printf '%s\n' "$PATH" | tr ':' '\n'      # one PATH entry per line
```

**Search and replace across many files** — preview, then replace:

```bash
grep -rn --include='*.md' 'foo' .                              # 1. see what will change
find . -type f -name '*.md' -exec sed -i 's/foo/bar/g' {} +   # 2. replace in place (GNU sed)
```

Use `sed -i.bak …` to keep a backup copy of each file.

### sed quick reference

| Command | Action |
|---|---|
| `s/old/new/` | Substitute (first match per line; add `g` for all) |
| `d` | Delete the line |
| `p` | Print the line (use with `-n`) |
| `a text` | Append a line after |
| `i text` | Insert a line before |
| `c text` | Replace the whole line |

```bash
sed -n '10,20p' file                     # print lines 10–20
sed '/pattern/d' file                    # delete matching lines
sed -En '/pattern/s/old/new/gp' file     # on matching lines, replace all; print only changed lines
sed 's/^[[:blank:]]*//' file             # strip leading spaces and tabs
sed '/pattern/a new line' file           # add a line after each match (GNU sed)
```

### Links: symbolic and hard

| | Symbolic link (`ln -s`) | Hard link (`ln`) |
|---|---|---|
| What it is | A small file containing a **path** | A second **name** for the same inode |
| Across filesystems | Yes | No |
| To directories | Yes | No (forbidden) |
| If the target is deleted | Dangling (broken) | Data stays until the last name is removed |

```bash
ln -s /absolute/path/to/target linkname  # absolute symlink
ln -sr target linkname                   # relative symlink, computed for you
ln file hardlink                         # hard link
ls -li                                   # inode number and link count
readlink -f linkname                     # final resolved path
```

- An **absolute** symlink still works if you move the link, but breaks if the target moves.
- A **relative** symlink is resolved from the link's own directory, so it survives moving a whole directory tree together.
- A directory's link count is usually 2 + its number of subdirectories (its name in the parent, its own `.`, and each child's `..`). Btrfs and very large ext4 directories report differently.

### Archives (tar)

| Option | Meaning |
|---|---|
| `-c` / `-x` / `-t` | Create / extract / list |
| `-f FILE` | Archive file name (put it last in a group: `-czf`) |
| `-v` | Verbose |
| `-z` / `-j` / `-J` / `--zstd` | gzip / bzip2 / xz / zstd |
| `-a` | Choose compression from the file suffix |
| `-C DIR` | Change to DIR first |

```bash
tar -czvf archive.tar.gz dir/            # create gzip archive
tar -caf archive.tar.zst dir/            # create; compression from the suffix
tar -tvf archive.tar.gz                  # list contents
tar -xvf archive.tar.gz                  # extract (compression auto-detected)
tar -xvf archive.tar.gz -C /target/dir   # extract elsewhere
```

### Redirection

```bash
cmd > file               # stdout to file (overwrite)
cmd >> file              # stdout appended
cmd 2> errors.log        # stderr to file
cmd > file 2>&1          # stdout AND stderr to file
cmd &> file              # same, bash shorthand
cmd 2>/dev/null          # discard errors
cmd | tee file           # show on screen and save
```

Order matters: `cmd 2>&1 > file` sends stderr to the **terminal**, because stderr is duplicated *before* stdout is redirected. To copy a file use `cp a b`; `cat a > b` works too but truncates `b` first, so never use the same file on both sides.

### Processes and ports

```bash
pgrep -af mongo                          # matching processes with full command lines
ps aux | grep '[m]ongo'                  # same; [m] keeps grep from matching itself
sudo ss -ltnp                            # listening TCP ports and their processes
sudo ss -ltnp 'sport = :80'              # only port 80
sudo lsof -i :80                         # who uses port 80
kill PID                                 # ask politely (SIGTERM)
kill -9 PID                              # force (SIGKILL); last resort, no cleanup
```

### less

| Key | Action | Key | Action |
|---|---|---|---|
| `j` / `k` | Line down / up | `/text` | Search forward |
| `Space` / `b` | Page down / up | `n` / `N` | Next / previous match |
| `g` / `G` | Top / bottom | `F` | Follow (like `tail -f`); `Ctrl-C` to stop |
| `q` | Quit | `-R` (option) | Show colors: `less -R` |

### Terminal and shell shortcuts

Copy/paste depend on the terminal app; the rest are bash/zsh (readline, Emacs mode) defaults.

| Keys | Action | Keys | Action |
|---|---|---|---|
| `Ctrl+Shift+C` / `V` | Copy / paste in terminal | `Ctrl+A` / `Ctrl+E` | Start / end of line |
| `Ctrl+R` | Search history | `Ctrl+W` | Cut previous word |
| `Ctrl+K` | Cut to end of line | `Ctrl+U` | Cut to start of line |
| `Ctrl+Y` | Paste last cut | `Ctrl+L` | Clear screen |
| `Ctrl+H` | Backspace | `Ctrl+J` | Enter |

### Zsh with Powerlevel10k

```bash
sudo apt install zsh
git clone --depth=1 https://github.com/romkatv/powerlevel10k.git ~/powerlevel10k
echo 'source ~/powerlevel10k/powerlevel10k.zsh-theme' >> ~/.zshrc
chsh -s "$(command -v zsh)"              # default shell for future logins
exec zsh                                 # switch this terminal now; the wizard starts
```

Install the **MesloLGS NF** font (linked in the Powerlevel10k README) and select it in the terminal's profile so the icons render. Re-run the wizard with `p10k configure`.

### hstr: better history search

```bash
sudo apt install hstr
hstr --show-configuration >> ~/.bashrc   # binds Ctrl-R to hstr and adds the `hh` alias
```

Run `hstr --show-configuration` first to see what it will add. For zsh, append to `~/.zshrc` instead.

### Handy one-liners

```bash
curl -4 https://ifconfig.me                                   # public IPv4 address
cd "$(dirname "$(readlink -f "$(command -v cling)")")"        # go to a program's real install dir
```

`command -v` may return a symlink like `/usr/bin/cling`; `readlink -f` follows it to the real location.

---

## Networking and Servers

### DNS and Name Resolution

<!-- Merged from Linux_DNS_Resolution.org (Org ID C28DE385-19F7-4B66-AB36-7A12DD2CF6DA). -->

How name resolution fits together with routes, gateways, and NAT: see [[Network]].

#### How a lookup works

```text
application ── getaddrinfo() ──► glibc NSS ── reads "hosts:" in /etc/nsswitch.conf
                                   │
                                   ├─ files  → /etc/hosts
                                   ├─ mdns4_minimal → *.local names via Avahi (mDNS)
                                   └─ dns    → /etc/resolv.conf → 127.0.0.53 (systemd-resolved stub)
                                                                   └─► upstream DNS servers (per interface / VPN)
```

1. Applications using the system resolver (`getaddrinfo()`) follow the `hosts:` line in `/etc/nsswitch.conf`, trying sources from left to right.
2. A source either answers, says *not found*, or is *unavailable*. By default lookup **stops on success** and **continues** otherwise.
3. A bracketed action overrides that: `[NOTFOUND=return]` stops if the previous source said "not found".

Ubuntu's default line:

```conf
hosts: files mdns4_minimal [NOTFOUND=return] dns
```

That is: check `/etc/hosts`; then mDNS for `.local` names (and stop there if mDNS says the `.local` name doesn't exist); then DNS. See [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

#### Configuration files

| File | Role |
|---|---|
| `/etc/nsswitch.conf` | `hosts:` line = which sources, in which order |
| `/etc/hosts` | Static name → address map: `IP canonical_name [aliases…]`. Good for local overrides and labs. Applications with their own resolver may ignore it, so it is not a reliable website blocker. |
| `/etc/resolv.conf` | DNS servers, search domains, options. On Ubuntu a symlink to `/run/systemd/resolve/stub-resolv.conf` pointing at `127.0.0.53`. **Generated — don't edit it.** |
| `/etc/networks` | Legacy network-name table; configures nothing. |

#### systemd-resolved

- `127.0.0.53` is resolved's local **stub** resolver. The real upstream servers are listed by `resolvectl status`.
- resolved routes each query to the right interface's DNS servers by domain, which is how VPN-only names work.
- It also answers from `/etc/hosts` itself.
- If `/etc/resolv.conf` instead links to `/run/systemd/resolve/resolv.conf`, programs bypass the stub and talk to the upstream servers directly.
- `.local` is reserved for mDNS; use `example.com` or your real domain for DNS tests.

See [systemd-resolved(8)](https://www.man7.org/linux/man-pages/man8/systemd-resolved.service.8.html).

#### Inspect and troubleshoot

```bash
grep '^hosts:' /etc/nsswitch.conf
readlink -f /etc/resolv.conf
resolvectl status                        # upstream DNS per interface

getent ahosts example.com                # the full system path (NSS) — what apps see
resolvectl query example.com             # through systemd-resolved
dig example.com                          # raw DNS query to the configured server
dig @1.1.1.1 example.com                 # ask a public server directly (bypasses local/VPN DNS)
sudo resolvectl flush-caches             # clear resolved's cache
```

- `getent` and `dig` can legitimately disagree: `dig` asks DNS only and skips `/etc/hosts` and mDNS. Browsers using DNS-over-HTTPS bypass the system resolver entirely.
- A public server like `1.1.1.1` can't resolve private, VPN-only names.
- `dig` comes from the `bind9-dnsutils` package.

#### Change DNS servers permanently

Configure the network manager, not `/etc/resolv.conf`. With NetworkManager (Ubuntu desktop):

```bash
nmcli connection show                                       # find the connection name
nmcli connection modify "CONNECTION" ipv4.dns "1.1.1.1 9.9.9.9" ipv4.ignore-auto-dns yes
nmcli connection up "CONNECTION"
```

On servers, set `nameservers:` in the Netplan YAML and run `sudo netplan apply`.

### SSH

#### Keys and passwordless login

```bash
ssh-keygen -t ed25519 -C "LABEL"         # keep the default path unless a key exists; use a passphrase
ssh-copy-id user@host                    # append your public key to the server's authorized_keys
ssh user@host                            # now logs in with the key
```

- `ssh-copy-id localhost` installs your key for logging into **your own machine** as the current user — needed by tools that SSH to `localhost` (e.g. Hadoop, some MPI setups).
- Key login fails silently if permissions are too open: `chmod 700 ~/.ssh` and `chmod 600 ~/.ssh/authorized_keys ~/.ssh/id_ed25519`.
- For scripts, use keys with `ssh-agent` — never a literal password.

#### Client config: short host names

`~/.ssh/config`:

```text
Host gwdg
    HostName 203.0.113.10
    User cloud
    IdentityFile ~/.ssh/id_ed25519
```

Now `ssh gwdg` is enough, and `scp`/`rsync`/Git use the same alias.

#### SSH agent

GNOME already runs an agent. Elsewhere:

```bash
eval "$(ssh-agent -s)"                   # start one only if `ssh-add -l` can't connect
ssh-add ~/.ssh/id_ed25519                # unlock the key once per session
```

#### Server hardening

Put settings in a drop-in file such as `/etc/ssh/sshd_config.d/10-local.conf`:

```text
PasswordAuthentication no
PermitRootLogin prohibit-password
# AllowUsers alice bob        # if present, ONLY these users may log in
```

- For each setting **the first value read wins**, and drop-ins are read in name order before the main file. Name yours with a low number so it beats e.g. `50-cloud-init.conf`.
- Log in as a normal user and use `sudo`; root SSH login is rarely needed. `prohibit-password` allows root only with a key; `no` blocks it.
- ⚠️ Test before applying, and **keep your current session open** while you test a new connection:

```bash
sudo sshd -t                              # syntax check; silent = OK
sudo systemctl reload ssh
```

- Ubuntu starts sshd through **socket activation** (`ssh.socket`). After changing `Port` or `ListenAddress`, run `sudo systemctl daemon-reload && sudo systemctl restart ssh.socket`.

### Docker

Install Docker Engine from [Docker's Ubuntu guide](https://docs.docker.com/engine/install/ubuntu/). Then, to run `docker` without `sudo`:

```bash
sudo usermod -aG docker "$USER"           # the package already created the docker group
newgrp docker                             # apply in this shell, or log out and in
```

> [!warning] The `docker` group is root-equivalent
> Anyone in it can mount the host filesystem into a container as root. For untrusted users, use [rootless mode](https://docs.docker.com/engine/security/rootless/) instead. See also [Docker post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/).

```bash
docker pull IMAGE
docker run --rm -it IMAGE /bin/bash       # --rm deletes the container on exit
docker ps -a                              # all containers, including stopped
docker system df                          # disk usage by images, containers, volumes

# Cleanup (each asks for confirmation)
docker container prune                    # all stopped containers
docker image prune                        # dangling (untagged) images
docker image prune -a                     # every image not used by a container
```

**GPUs in containers** need the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html):

```bash
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
docker run --rm --gpus all ubuntu nvidia-smi   # test
```

### Deploy Django with uWSGI and Nginx

```text
browser ──HTTP──► Nginx ──┬── /static/, /media/ → served from disk
                          └── everything else ──uwsgi protocol──► unix socket ──► uWSGI workers ──► Django
```

Example values: app user `user`, Nginx group `www-data`, project `/srv/project` with a virtual environment `/srv/project/.venv`.

**1. Install and test uWSGI inside the virtualenv** (it compiles, so `build-essential python3-dev` may be needed; never `sudo pip`):

```bash
/srv/project/.venv/bin/python -m pip install uwsgi
cd /srv/project
/srv/project/.venv/bin/uwsgi --http 127.0.0.1:8000 --module project.wsgi    # test, then Ctrl-C
```

**2. uWSGI config** `/etc/uwsgi/project.ini`:

```ini
[uwsgi]
chdir = /srv/project
module = project.wsgi:application
home = /srv/project/.venv
master = true
processes = 2
socket = /run/uwsgi/project.sock
chmod-socket = 660
vacuum = true
die-on-term = true
```

**3. systemd service** `/etc/systemd/system/uwsgi.service`:

```ini
[Unit]
Description=Django application via uWSGI
After=network.target

[Service]
User=user
Group=www-data
WorkingDirectory=/srv/project
RuntimeDirectory=uwsgi
RuntimeDirectoryMode=0750
ExecStart=/srv/project/.venv/bin/uwsgi --ini /etc/uwsgi/project.ini
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

How the permissions fit: systemd creates `/run/uwsgi` owned by `user:www-data` (mode 0750); uWSGI creates the socket there with mode 660; Nginx runs as `www-data` and therefore may connect. Nothing is world-writable. `die-on-term` makes uWSGI exit on SIGTERM (as systemd expects) instead of reloading.

**4. Nginx site** `/etc/nginx/sites-available/project`:

```nginx
server {
    listen 80;
    server_name example.com;

    location /static/ { alias /srv/project/static/; }
    location /media/  { alias /srv/project/media/; }
    location / {
        include /etc/nginx/uwsgi_params;
        uwsgi_pass unix:/run/uwsgi/project.sock;
    }
}
```

**5. Django settings:** `DEBUG = False`, set `ALLOWED_HOSTS`, `STATIC_ROOT = "/srv/project/static"`, read secrets from the environment, then:

```bash
/srv/project/.venv/bin/python manage.py collectstatic
/srv/project/.venv/bin/python manage.py check --deploy
```

**6. Start everything:**

```bash
sudo ln -s /etc/nginx/sites-available/project /etc/nginx/sites-enabled/
sudo systemctl daemon-reload
sudo systemctl enable --now uwsgi
sudo nginx -t && sudo systemctl reload nginx
journalctl -u uwsgi -f                    # follow the logs
```

Nginx needs read access to the static/media directories (and execute on every parent directory). Don't serve private uploads from a public `/media/`. Add HTTPS before production — see [[#TLS certificates]]. Reference: [uWSGI Django + Nginx tutorial](https://uwsgi-docs.readthedocs.io/en/latest/tutorials/Django_and_nginx.html).

### TLS certificates

#### Public site: Let's Encrypt with Certbot

```bash
sudo apt install certbot python3-certbot-nginx
sudo certbot --nginx -d example.com       # get the certificate AND configure Nginx
sudo certbot renew --dry-run              # test automatic renewal (systemd timer certbot.timer)
```

Requirements: public DNS for `example.com` points to this server, and port 80 is reachable from the internet.

Without the Nginx plugin:

- `certbot certonly --webroot -w /var/www/html -d example.com` — works next to a running web server.
- `certbot certonly --standalone -d example.com` — Certbot runs its own server on port 80, so Nginx must be stopped during issuance and renewal.

With `certonly`, you configure the web server and reload it after each renewal yourself.

#### Local development: self-signed certificate

Browsers require a **Subject Alternative Name** (SAN) matching the hostname; the CN alone is ignored.

```bash
(umask 077; openssl req -x509 -newkey rsa:2048 -noenc -sha256 -days 365 \
  -keyout key.pem -out cert.pem -subj "/CN=example.test" \
  -addext "subjectAltName=DNS:example.test" \
  -addext "basicConstraints=critical,CA:FALSE")
```

- `umask 077` keeps `key.pem` private. `-noenc` (OpenSSL 3; older: `-nodes`) leaves the key without a passphrase.
- Simpler: [`mkcert`](https://github.com/FiloSottile/mkcert) creates a local CA, trusts it, and issues certificates: `mkcert -install` then `mkcert example.test localhost 127.0.0.1`.
- A leaf certificate is not a CA. For your own CA, create a separate CA key and certificate (`CA:TRUE`), then sign server certificates with it. See [openssl-req](https://docs.openssl.org/master/man1/openssl-req/).

#### Trust a CA certificate system-wide

```bash
# Ubuntu/Debian: PEM format, file name must end in .crt
sudo cp my-root-ca.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates

# Fedora/RHEL
sudo cp my-root-ca.crt /etc/pki/ca-trust/source/anchors/
sudo update-ca-trust
```

Firefox, Java, and Python's `certifi` keep **their own** trust stores.

#### Inspect certificates

```bash
openssl x509 -in cert.pem -noout -subject -issuer -dates -ext subjectAltName
openssl s_client -connect example.com:443 -servername example.com </dev/null | openssl x509 -noout -dates
```

### GWDG cloud server (historical)

**(personal)** How I got a GWDG cloud VM. Not re-checked against GWDG's current service — confirm with GWDG before following.

1. Email support@gwdg.de from the university address to request cloud-server access.
2. GWDG website → Cloud Server → Self-service → Create Instance.
3. Open the VNC console to activate the account; save the password.
4. Connect: `ssh cloud@IP` (or a `Host gwdg` entry in `~/.ssh/config`, see [[#SSH]]).

---

## C Development

### GCC basics

```bash
gcc -Wall -Wextra -g -O2 main.c -o app          # warnings, debug info, optimization
gcc -c file.c -o file.o                          # compile only
gcc file1.o file2.o -o app                       # link
gcc -I ./include main.c -L ./lib -lmylib -o app  # headers in ./include, libmylib in ./lib
```

`-I` adds a header directory, `-L` a library directory, `-lNAME` links `libNAME.so` or `libNAME.a`. Put `-l` options **after** the sources/objects that use them; the linker resolves left to right.

### Static libraries (`.a`)

```bash
gcc -c *.c -I ../include                 # 1. compile to object files
ar rcs libtest.a *.o                     # 2. bundle them into an archive
nm libtest.a                             # 3. inspect its symbols
gcc main.c -I ./include -L ./lib -ltest -o app   # 4. link into a program
```

- The linker copies the needed object files **into** the executable: no runtime dependency, but every library update means relinking, and each program carries its own copy.
- If both `libtest.so` and `libtest.a` exist, `-ltest` prefers the `.so`. Force the static one with `-l:libtest.a`.
- Linking one `.a` doesn't make the whole program static (that's `-static`).

### Shared libraries (`.so`)

```bash
gcc -c -fPIC add.c sub.c                 # position-independent code
gcc -shared -Wl,-soname,libmymath.so.1 -o libmymath.so.1.0.0 add.o sub.o
ln -s libmymath.so.1.0.0 libmymath.so.1  # runtime name (the soname)
ln -s libmymath.so.1 libmymath.so        # link-time name, used by -lmymath

gcc -Wall -o mathDemo mathDemo.c -L. -lmymath -Wl,-rpath,'$ORIGIN'
./mathDemo
ldd ./mathDemo                           # which .so files will be loaded, from where
```

- The **soname** (`libmymath.so.1`) is recorded in the program; bump the major number only for incompatible changes. Check with `readelf -d`.
- `$ORIGIN` means "the directory of the executable"; single quotes stop the shell from expanding it.

**Where the dynamic loader looks**, in order (see `man ld.so`):

1. `DT_RPATH` in the binary (legacy; ignored when `DT_RUNPATH` exists)
2. `LD_LIBRARY_PATH`
3. `DT_RUNPATH` in the binary — what `-Wl,-rpath` produces with modern linkers
4. `/etc/ld.so.cache`, built by `sudo ldconfig` from `/etc/ld.so.conf.d/*.conf`
5. `/lib`, `/usr/lib` (and their multiarch subdirectories)

So the options are:

- **Per shell:** `export LD_LIBRARY_PATH="$PWD/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"` — quick for testing; avoid setting it globally.
- **System-wide:** add the directory to a file in `/etc/ld.so.conf.d/`, then `sudo ldconfig`.
- **In the binary:** `-Wl,-rpath,/absolute/dir` or `-Wl,-rpath,'$ORIGIN'`.

See [GCC link options](https://gcc.gnu.org/onlinedocs/gcc/Link-Options.html).

**Go / cgo:** pass linker flags with `#cgo LDFLAGS: -L… -l…` in the source or `CGO_LDFLAGS`; an rpath can be set the same way. See [cgo](https://go.dev/cmd/cgo/).

### Load a library at runtime: `dlopen`

```c
#include <dlfcn.h>
#include <stdio.h>

int main(void) {
    void *handle = dlopen("./libmymath.so", RTLD_NOW);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }

    dlerror();                                            /* clear old errors */
    int (*add)(int, int) = (int (*)(int, int))dlsym(handle, "add");
    const char *err = dlerror();
    if (err) { fprintf(stderr, "%s\n", err); dlclose(handle); return 1; }

    printf("%d\n", add(2, 3));
    dlclose(handle);
    return 0;
}
```

Used for plugins and optional features. On glibc 2.34+ these functions are in libc; older systems need `-ldl`. For C++ libraries, export the symbols with `extern "C"` so the names aren't mangled.

### Makefiles

A rule is `target: prerequisites` followed by recipe lines that **start with a TAB** (not spaces). Make rebuilds a target when a prerequisite is newer.

**V1 — simplest** (rebuilds everything every time):

```makefile
app: main.c add.c sub.c mul.c
	gcc main.c add.c sub.c mul.c -o app
```

**V2 — incremental** (recompiles only changed `.c` files):

```makefile
app: main.o add.o sub.o mul.o
	gcc main.o add.o sub.o mul.o -o app

%.o: %.c
	gcc -c $< -o $@
```

**V3 — automatic file list, header tracking, clean target:**

```makefile
CC      := gcc
CFLAGS  := -Wall -Wextra -O2 -MMD -MP
src     := $(wildcard *.c)
obj     := $(src:.c=.o)
target  := app

$(target): $(obj)
	$(CC) $^ -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

-include $(obj:.o=.d)

.PHONY: clean
clean:
	rm -f $(obj) $(obj:.o=.d) $(target)
```

`-MMD -MP` makes GCC write a `.d` file per object listing the headers it included; `-include` loads them, so editing a header rebuilds exactly the objects that use it.

| Variable | Meaning |
|---|---|
| `$@` | The target |
| `$<` | The first prerequisite |
| `$^` | All prerequisites (without duplicates) |
| `$?` | Prerequisites newer than the target |

---

## IPC and Concurrency

### Concepts

- **Concurrency** — several tasks make progress during overlapping time periods. They may interleave on one core or run at the same time.
- **Parallelism** — work literally executes at the same time, on several cores.
- **Synchronous vs asynchronous** — whether a call returns with the result, or returns immediately and reports completion later.
- **Blocking vs non-blocking** — whether a call waits when it can't proceed (e.g., no data yet). This is a property of the API/file descriptor, not of the number of threads.

### Choosing an IPC mechanism

| Mechanism | Who can talk | Data | Notes |
|---|---|---|---|
| Pipe `pipe()` | Related processes (after `fork`) | Byte stream, one way | Simplest |
| FIFO `mkfifo` | Any local processes | Byte stream, one way | Has a filesystem name |
| Unix domain socket | Any local processes | Stream or datagrams, two way | Most common modern choice; can pass file descriptors and check the peer's UID |
| Message queue (SysV `msg*`, POSIX `mq_*`) | Any local processes | Discrete messages with type/priority | Persists in the kernel until removed |
| Shared memory (SysV `shm*`, POSIX `shm_open` + `mmap`) | Any local processes | Shared bytes | Fastest; needs separate synchronization |
| Semaphore (SysV `sem*`, POSIX `sem_*`) | Any local processes | Counter | Synchronization only |
| Signal | Any local processes (permission permitting) | Signal number only | Notification, not data transfer |

### Pipes

```c
int fd[2];
pipe(fd);              /* fd[0] = read end, fd[1] = write end */
/* fork(); then each process closes the end it doesn't use. */
```

- A writer blocks when the pipe buffer (64 KiB by default on Linux) is full, until someone reads.
- The reader gets end-of-file only after **every** write end is closed — forgetting to close unused ends makes programs hang.

### Named pipes (FIFO)

```bash
mkfifo ./myfifo
```

One process opens it `O_WRONLY`, another `O_RDONLY`. By default each `open()` blocks until the other side opens too (`O_NONBLOCK` changes that). Like a pipe, it is a byte stream: message boundaries are not preserved.

### System V message queues

| Function | Purpose |
|---|---|
| `ftok()` | Derive an IPC key from a path + id (collisions are possible) |
| `msgget()` | Create or open a queue |
| `msgsnd()` | Send a message |
| `msgrcv()` | Receive a message, optionally by type |
| `msgctl()` | Control; `IPC_RMID` deletes the queue |

- A message is a struct that **starts with a positive `long mtype`**, followed by the payload. The size argument `msgsz` counts only the payload, not `mtype`.
- `msgrcv`'s `msgtyp`: `0` = first message of any type; `> 0` = first message of that type; `< 0` = first message with the lowest type ≤ |msgtyp|.
- **One-way pattern:** the server sends type 100, the client receives type 100.
- **Two-way pattern:** use two types, e.g. server → client = 100, client → server = 200; each side sends one type and receives the other (e.g. after `fork`, the parent sends while the child receives).

### Shared memory and semaphores (System V)

| Function | Purpose |
|---|---|
| `shmget()` | Create or open a segment |
| `shmat()` / `shmdt()` | Attach to / detach from this process's address space |
| `shmctl()` | Control; `IPC_RMID` marks the segment for deletion |
| `semget()` | Create or open a semaphore set |
| `semop()` | Wait / signal (decrement / increment) |
| `semctl()` | Initialize, query, or remove (`IPC_RMID`) |

A segment marked `IPC_RMID` is destroyed only after the **last** process detaches; `shmdt()` detaches only the caller. See [shmctl(2)](https://man7.org/linux/man-pages/man2/shmctl.2.html). Shared memory gives no synchronization of its own — protect it with a semaphore or a process-shared mutex. The POSIX equivalents (`shm_open` + `mmap`, `sem_open`) have a simpler, file-like API.

Inspect and clean up leftovers:

```bash
ipcs -m                  # shared memory segments
ipcs -q                  # message queues
ipcs -s                  # semaphore sets
ipcrm -m SHMID           # remove one segment by its ID
```

### Signals

| Function | Purpose |
|---|---|
| `sigaction()` | Install a handler — **use this** |
| `signal()` | Older, less portable way to set a handler, `SIG_IGN`, or `SIG_DFL` |
| `kill(pid, sig)` | Send a signal to a process |
| `raise(sig)` | Send a signal to yourself |
| `alarm(n)` | Deliver `SIGALRM` after n seconds; `alarm(0)` cancels |
| `pause()` | Sleep until a signal arrives; returns only if a handler ran and returned |

```c
static volatile sig_atomic_t stop = 0;
static void on_sigint(int sig) { (void)sig; stop = 1; }   /* just set a flag */

struct sigaction sa = {0};
sa.sa_handler = on_sigint;
sigemptyset(&sa.sa_mask);
sigaction(SIGINT, &sa, NULL);
```

- A handler may only call **async-signal-safe** functions (`write` yes; `printf`, `malloc` no). Setting a `volatile sig_atomic_t` flag and handling it in the main loop is the safe pattern.
- `SIGKILL` and `SIGSTOP` can't be caught, blocked, or ignored.

### Threads (pthreads)

Compile and link with `-pthread`. Most pthread functions **return** an error number (0 = success) instead of setting `errno`; check it in real code. The snippets below assume `#include <pthread.h>`, a `pthread_t tid`, and a thread function `void *func(void *arg)`.

| Function | Purpose |
|---|---|
| `pthread_create()` | Start a thread |
| `pthread_join()` | Wait for it and get its return value |
| `pthread_detach()` | Let it clean up by itself (can no longer be joined) |
| `pthread_exit()` | End the calling thread |
| `pthread_self()` | Own thread ID |
| `pthread_cancel()` | **Request** cancellation; acted on at cancellation points |
| `pthread_setcancelstate()` / `pthread_setcanceltype()` | Enable/disable cancellation; deferred vs asynchronous (asynchronous is rarely safe) |

**Mutex** — one thread at a time in the critical section:

```c
pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;

pthread_mutex_lock(&mutex);
/* critical section */
pthread_mutex_unlock(&mutex);
```

**Condition variable** — wait until some condition becomes true:

```c
pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
pthread_cond_t  cond  = PTHREAD_COND_INITIALIZER;
bool ready = false;

/* waiting thread */
pthread_mutex_lock(&mutex);
while (!ready)                        /* loop: wakeups can be spurious */
    pthread_cond_wait(&cond, &mutex); /* unlocks while waiting, relocks on wakeup */
pthread_mutex_unlock(&mutex);

/* signaling thread */
pthread_mutex_lock(&mutex);
ready = true;
pthread_cond_signal(&cond);           /* or pthread_cond_broadcast() to wake all */
pthread_mutex_unlock(&mutex);
```

**Read-write lock** — many readers *or* one writer:

```c
pthread_rwlock_t rwlock;
pthread_rwlock_init(&rwlock, NULL);

pthread_rwlock_rdlock(&rwlock);   /* shared: several readers at once */
/* read protected data */
pthread_rwlock_unlock(&rwlock);

pthread_rwlock_wrlock(&rwlock);   /* exclusive: one writer, no readers */
/* modify protected data */
pthread_rwlock_unlock(&rwlock);

pthread_rwlock_destroy(&rwlock);
```

Never take a read lock while holding the write lock on the same rwlock — it may deadlock or fail with `EDEADLK`. See [pthread_rwlock_rdlock](https://www.man7.org/linux/man-pages/man3/pthread_rwlock_rdlock.3p.html).

**Thread attributes:**

```c
pthread_attr_t attr;
pthread_attr_init(&attr);
pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);  /* or PTHREAD_CREATE_JOINABLE (default) */
/* optional: pthread_attr_setstacksize(&attr, size);  size must meet PTHREAD_STACK_MIN */
pthread_create(&tid, &attr, func, arg);
pthread_attr_destroy(&attr);
```

For simple shared counters and flags, C11 atomics (`<stdatomic.h>`) avoid a lock altogether.

---

## Git

### Setup

```bash
sudo apt install git
git config --global user.name "NAME"
git config --global user.email "EMAIL"
git config --global init.defaultBranch main
ssh-keygen -t ed25519 -C "EMAIL"          # then add ~/.ssh/id_ed25519.pub to GitHub → Settings → SSH keys
ssh -T git@github.com                      # test: "Hi USER! You've successfully authenticated"
```

### Everyday workflow

```bash
git init -b main
git remote add origin git@github.com:USER/REPO.git
git status
git add -A                                 # stage everything (new, changed, deleted)
git commit -m "message"
git push -u origin main                    # -u: remember the upstream for later push/pull

git log --oneline --graph --decorate --all
git diff                                   # unstaged changes (working tree vs index)
git diff --staged                          # staged changes (index vs HEAD)
git diff HEAD                              # all changes since the last commit
```

### Branches

```bash
git switch -c feature                      # create and switch
git push -u origin feature
git branch -vv                             # branches with their upstream and ahead/behind

git switch main                            # merge back
git pull --ff-only                         # update main; refuses if it would need a merge
git merge feature
git push

git branch -d feature                      # delete locally (refuses if unmerged)
git push origin --delete feature           # delete on the remote

git switch other-branch                    # auto-creates a tracking branch if exactly one remote has it
git switch --track origin/ui-mockup        # explicit form
```

- **Fast-forward merge**: if `main` hasn't moved, Git just moves the pointer; no merge commit. Otherwise a merge commit is created (`--no-ff` always makes one).
- **Rebase** (`git rebase main` while on `feature`) replays your commits on top of `main`, creating new commit IDs. On conflicts: fix, `git add`, `git rebase --continue`; or `git rebase --abort` to go back. Don't rebase commits others have already pulled. See [git-rebase](https://git-scm.com/docs/git-rebase).
- You need to commit or stash before switching branches only when your uncommitted changes would conflict.

### Stash

```bash
git stash push -u -m "wip"                 # save changes, incl. untracked files (ignored files excluded)
git stash list
git stash pop                              # re-apply and drop; may need conflict resolution
```

### Undo and recover

| Goal | Command | Notes |
|---|---|---|
| Discard unstaged edits to a file | `git restore -- FILE` | ⚠️ Edits are lost |
| Unstage a file | `git restore --staged -- FILE` | Keeps the edits |
| Fix the last commit (message/content) | `git commit --amend` | Rewrites it; if already pushed: `git push --force-with-lease` |
| Undo a commit that is already pushed | `git revert COMMIT` | Adds a new inverse commit; safe for shared history |
| Remove the last commit, keep changes staged | `git reset --soft HEAD~1` | |
| Remove the last commit, keep changes unstaged | `git reset HEAD~1` | `--mixed` is the default |
| Remove the last commit and its changes | `git reset --hard HEAD~1` | ⚠️ Discards tracked changes; may overwrite untracked files in the way |
| Find a "lost" commit | `git reflog`, then `git branch rescued COMMIT` | |
| Stop tracking a file but keep it on disk | `git rm --cached -- FILE` | Then add it to `.gitignore` and commit |

- `git revert HEAD~1` reverts the commit **before** `HEAD`, not `HEAD` itself.
- The reflog is local and expires (by default 90 days for reachable entries, 30 days for unreachable ones). Changes that were never committed or stashed cannot be recovered by Git.

### Magit (Emacs)

Magit binds `C-x g` to `magit-status` by default (unless that key is already taken).

| Key | Action |
|---|---|
| `C-x g` | Open the status buffer |
| `s` / `S` | Stage item at point / stage all |
| `u` / `U` | Unstage item / unstage all |
| `c c` | Commit (opens the message buffer) |
| `C-c C-c` / `C-c C-k` | Finish / abort the commit message |
| `P p` | Push to the push-remote |
| `F p` | Pull |
| `b b` | Switch branch |
| `l l` | Log of current branch |

### GitHub tips

- Raw file URL: open the file on GitHub and click **Raw** (`raw.githubusercontent.com/...`).
- Checking out a pull request locally: `gh pr checkout NUMBER` (GitHub CLI).

### CI/CD triggers

CI workflows start on events. In GitHub Actions they are listed under `on:`:

```yaml
on:
  push:
    branches: [main]
  pull_request:                 # PR opened or updated
  workflow_dispatch:            # manual "Run workflow" button
  schedule:
    - cron: "0 3 * * 1"         # Mondays 03:00 UTC
  workflow_run:                 # after another workflow finishes
    workflows: [Build]
    types: [completed]
  repository_dispatch:          # external event via the REST API
```

---

## Applications

### PDF

**Okular** (`sudo apt install okular`) — feature-rich viewer with annotations. Default presentation mode: `Ctrl+Shift+P`. See the [Okular handbook](https://docs.kde.org/trunk_kf6/en/okular/okular/menuview.html).

**(personal)** My custom Okular bindings:

| Key | Action |
|---|---|
| `F2` | Configure shortcuts |
| `F7` | Presentation mode |
| `C-g g` | Go to page |
| `C-n` / `C-p` | Next / previous page |
| `M-n` / `M-p` | Scroll down / up |
| `C-b C-b 1` | Add note |
| `SPC-b` | Add bookmark |
| `SPC-SPC` | Rename bookmark |

**Evince** (GNOME Document Viewer): `evince file.pdf`.

**Xournal++** — handwriting and PDF annotation: `sudo apt install xournalpp`. (The old `xournal` is still packaged but unmaintained.)

**Ghostscript** — rewrite or shrink PDFs (`-o` implies `-dBATCH -dNOPAUSE`):

```bash
gs -o out.pdf -sDEVICE=pdfwrite in.pdf                                    # rewrite / repair
gs -o small.pdf -sDEVICE=pdfwrite -dPDFSETTINGS=/ebook -dQUIET in.pdf     # shrink
```

| `-dPDFSETTINGS` | Image resolution | Use |
|---|---|---|
| `/screen` | 72 dpi | Smallest, on-screen only |
| `/ebook` | 150 dpi | Good balance for sharing |
| `/printer` | 300 dpi | Printing |
| `/prepress` | 300 dpi, color-preserving | Print production; often **larger** than the input |

Rewriting can drop forms, annotations, or other interactive features, and it is **not** a security sanitizer.

### Media

**mpv** (`sudo apt install mpv`) — config in `~/.config/mpv/mpv.conf`:

```conf
no-osd-bar               # hide the on-screen seek bar
save-position-on-quit    # resume where you stopped
no-border                # borderless window
hwdec=auto-safe          # hardware decoding where known to be reliable
autofit-larger=92%       # never open larger than 92% of the screen
sub-auto=fuzzy           # load subtitles whose names roughly match
sub-font-size=40
screenshot-format=png
```

See the [mpv manual](https://mpv.io/manual/stable/). To play the rest of a folder as a playlist, use the [autoload.lua](https://github.com/mpv-player/mpv/blob/master/TOOLS/lua/autoload.lua) script.

**Screen recording:**

- GNOME built-in: `Ctrl+Shift+Alt+R` (or the Print Screen dialog → video mode). Works on Wayland.
- **OBS Studio** (`obs-studio`) for anything more advanced; captures Wayland through PipeWire.
- **SimpleScreenRecorder** (`simplescreenrecorder`) is X11-only and can't capture a GNOME Wayland desktop. **(personal)** On X11 I used `alias ssr='simplescreenrecorder'` and its configurable hotkey `Ctrl+Shift+Alt+V` to start/pause.

**KMPlayer** is no longer packaged in Ubuntu; use mpv or VLC.

### Dictionary (StarDict format)

```bash
sudo apt install goldendict-ng           # GUI; reads StarDict, DSL, MDX dictionaries
sudo apt install sdcv                    # command-line StarDict lookup
mkdir -p ~/.stardict/dic
tar -tjf dictionary.tar.bz2              # inspect the archive first
tar -xjf dictionary.tar.bz2 -C ~/.stardict/dic
```

`tar -j` already handles bzip2, so don't run `bunzip2` first. System-wide dictionaries go in `/usr/share/stardict/dic/`. The classic StarDict collection was at `http://download.huzheng.org/`; check each dictionary's license. The original `stardict` GUI is still packaged too.

### Email: Thunderbird

- Press `Alt` to show the menu bar.
- Filter rules file: `PROFILE/ImapMail/imap.gmail.com/msgFilterRules.dat`, where `PROFILE` is under `~/.thunderbird/` — or `~/snap/thunderbird/common/.thunderbird/` for the snap version that Ubuntu installs by default.

### GPG

| Action | Command |
|---|---|
| Create a key pair | `gpg --full-generate-key` |
| List public / secret keys | `gpg --list-keys` / `gpg --list-secret-keys` |
| Export public key | `gpg --armor --export KEYID > pub.asc` |
| Import a key | `gpg --import key.asc` |
| Encrypt for someone | `gpg -r RECIPIENT -e file` → `file.gpg` |
| Encrypt with a password | `gpg -c file` |
| Decrypt | `gpg -d file.gpg > file` |
| Sign (detached) | `gpg --detach-sign file` → `file.sig` |
| Verify | `gpg --verify file.sig file` |
| Encrypt / decrypt in Emacs | `M-x epa-encrypt-file` / `M-x epa-decrypt-file` |

### IPFS (Kubo)

Install Kubo (the reference IPFS implementation, formerly go-ipfs), then:

```bash
ipfs init                                # once: create the local repository
ipfs config edit                         # optional: edit the config in $EDITOR
ipfs id                                  # your peer ID
ipfs daemon                              # keep running in its own terminal
```

In another terminal:

```bash
printf 'hello\n' > file.txt
cid=$(ipfs add -Q file.txt)              # -Q prints only the content ID (CID)
ipfs cat "$cid"

dir_cid=$(ipfs add -Qr ./public-directory)
ipfs name publish "/ipfs/$dir_cid"       # point your IPNS name at it
```

- A **CID** is derived from the content: change the content, get a new CID. **IPNS** is a stable, updatable name that points to a CID.
- Adding a file doesn't upload it anywhere — it stays available only while some node (yours or a pinning service) keeps serving it.
- Publish only directories meant to be public. Web UI while the daemon runs: `http://127.0.0.1:5001/webui`. See [Kubo CLI](https://docs.ipfs.tech/reference/kubo/cli/).

### Graphviz

```bash
dot -Tpng -O graph.dot                   # writes graph.dot.png
dot -Tsvg graph.dot -o graph.svg         # choose the output name
```

### Phone ↔ PC: KDE Connect / GSConnect

Install **KDE Connect** on the phone and **GSConnect** on GNOME (`gnome-shell-extension-gsconnect`, a GNOME implementation of the same protocol) or KDE Connect on KDE. Pair them on the same network. If they don't find each other, open the ports or check VPN / guest-Wi-Fi client isolation:

```bash
sudo ufw allow 1714:1764/udp
sudo ufw allow 1714:1764/tcp
```

Received files usually land in `~/Downloads/`.

### Small tools

| Tool | Install / run | Note |
|---|---|---|
| ranger | `sudo apt install ranger` | Terminal file manager with vim keys |
| Image viewer | `loupe image.png` or `eog image.png` | Loupe is GNOME's newer viewer; Eye of GNOME (`eog`) is the classic one |
| Photopea | photopea.com (browser) | Whiten a scanned background: Image → Adjustments → Levels → white eyedropper on the background. Remove a solid background: Magic Wand with *Contiguous* off → Delete. |

**Warp terminal (personal keymap)** — confirm in the installed version:

| Key | Action |
|---|---|
| `Ctrl+F` | Accept autosuggestion (context-dependent) |
| `Ctrl+N` / `Ctrl+P` | Next / previous block |

---

## Troubleshooting

### "System limit for number of file watchers reached"

Editors, IDEs, and sync tools watch files through **inotify**, and there is a per-user limit.

```bash
sysctl fs.inotify.max_user_watches fs.inotify.max_user_instances
```

Raise the limit only if it is lower than you need. Since Linux 5.11 the kernel default scales with RAM, and packages can set their own value (on this machine `localsearch` sets 65 536 in `/usr/lib/sysctl.d/30-localsearch.conf`).

```bash
sudo sysctl -w fs.inotify.max_user_watches=524288             # now, until reboot
echo 'fs.inotify.max_user_watches = 524288' | sudo tee /etc/sysctl.d/99-inotify.conf
sudo sysctl -p /etc/sysctl.d/99-inotify.conf                   # permanent
```

At boot, files from all `sysctl.d` directories are applied in file-name order, so `99-inotify.conf` comes after `30-localsearch.conf` and wins. The error can also mean too many inotify **instances** — that's the separate `max_user_instances` limit. See [inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html).

### APT lock errors and broken packages

*"Could not get lock /var/lib/dpkg/lock-frontend"* means another package operation is running — often the automatic updater (`unattended-upgrades`) or the Software app. Wait for it; **never delete the lock files**.

```bash
sudo lsof /var/lib/dpkg/lock-frontend    # who holds the lock
```

After an interrupted installation or with broken dependencies:

```bash
sudo dpkg --configure -a                 # finish configuring half-installed packages
sudo apt --fix-broken install            # resolve missing dependencies
```

### Other problems covered above

- Touchpad right-click doesn't work → [[#Touchpad]] (`click-method`).
- Blurry text or wrong keys in Emacs/Electron apps → [[#Blurry text or wrong keys in Wayland apps]].
- Keyboard layout resets to English after login → [[#Lock the GNOME keyboard layout to German]].
- System doesn't boot → [[#Repair GRUB]].
