---
title: "VII.F.03 Desktop Entries: Launchers and Autostart"
permalink: notes/linux_handbook/gnome_desktop_entries_en
---

[[gnome-desktop-entries_zh|VII.F.03 中文版]] · [[systems/linux/gnome/index|VII.F.00 GNOME desktop]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

A `.desktop` file describes an application to the desktop. Where you put it decides whether it appears in the app menu or starts at login. This note covers the locations, two examples, the rules for the `Exec` line, and how to override a launcher a package installed. A real use of the override (adding a Wayland flag) is in [[gnome-wayland-app-fixes_en#4. Make the flag permanent|VII.F.04 Wayland App Fixes §4]].

## 1. Where a desktop file goes

| Location | Effect |
|---|---|
| `~/.local/share/applications/` | Appears in the app menu (current user) |
| `~/.config/autostart/` | Starts automatically at login (current user) |
| `/usr/share/applications/` | System-wide entries installed by packages: don't edit; copy to your own folder (§4) |

## 2. Example launcher and autostart entry

Launcher, `~/.local/share/applications/myapp.desktop`:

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

Autostart entry, `~/.config/autostart/thunderbird.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=Thunderbird
Exec=/usr/bin/thunderbird
X-GNOME-Autostart-enabled=true
```

## 3. Rules for Exec and other keys

- `Exec` is **not** a shell command line: no pipes, `~`, or `$VAR`; quote arguments with **double** quotes only. Wrap shell logic as `Exec=sh -c "…"`. Field codes like `%U` pass the opened files/URLs. See the [Exec specification](https://specifications.freedesktop.org/desktop-entry-spec/latest/exec-variables.html).
- `StartupWMClass` makes the dock group the window with its launcher icon; find the value with Looking Glass (`Alt+F2` → `lg` → Windows).
- Menu entries don't need the executable bit. Launching a `.desktop` file by double-clicking it in a file manager may require marking it *trusted* first.
- Check and refresh: `desktop-file-validate FILE` and `update-desktop-database ~/.local/share/applications`.

## 4. Override a system launcher

Copy the system launcher to your user folder and edit only the copy; the user copy wins over the one in `/usr/share/applications/`:

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/APP.desktop ~/.local/share/applications/
```

- When changing `Exec`, keep its existing arguments and field codes, and also update any `Exec=` lines under `[Desktop Action …]` sections.
- If the entry has `DBusActivatable=true`, the app may be started over D-Bus and skip `Exec` entirely ([D-Bus activation](https://specifications.freedesktop.org/desktop-entry-spec/latest/dbus.html)).
- Then run `update-desktop-database ~/.local/share/applications`.
- **To undo:** delete the copy. A copied launcher doesn't receive package updates, so compare it with the system one when the app changes.
