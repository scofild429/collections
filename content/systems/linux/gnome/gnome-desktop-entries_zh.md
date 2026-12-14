---
title: "VII.F.03 桌面条目：启动器与自启动"
unlisted: true
permalink: notes/linux_handbook/gnome_desktop_entries_zh
---

[[gnome-desktop-entries_en|VII.F.03 English]] · [[systems/linux/gnome/index|VII.F.00 GNOME 桌面]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

`.desktop` 文件向桌面描述一个应用。放在哪里，决定了它是出现在应用菜单中，还是在登录时自动启动。本篇介绍存放位置、两个示例、`Exec` 行的规则，以及如何覆盖软件包安装的启动器。覆盖的一个实际用例（添加 Wayland 参数）见 [[gnome-wayland-app-fixes_zh#4. 让参数永久生效|VII.F.04 Wayland 应用修复 §4]]。

## 1. 桌面文件放在哪里

| 位置 | 效果 |
|---|---|
| `~/.local/share/applications/` | 出现在应用菜单中（当前用户） |
| `~/.config/autostart/` | 登录时自动启动（当前用户） |
| `/usr/share/applications/` | 软件包安装的系统级条目：不要修改；复制到自己的目录（第 4 节） |

## 2. 启动器与自启动条目示例

启动器，`~/.local/share/applications/myapp.desktop`：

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

自启动条目，`~/.config/autostart/thunderbird.desktop`：

```ini
[Desktop Entry]
Type=Application
Name=Thunderbird
Exec=/usr/bin/thunderbird
X-GNOME-Autostart-enabled=true
```

## 3. Exec 等字段的规则

- `Exec` **不是** shell 命令行：不能用管道、`~` 或 `$VAR`；参数只能用**双**引号。shell 逻辑要包装成 `Exec=sh -c "…"`。`%U` 等字段代码用于传入打开的文件/URL。参见 [Exec 规范](https://specifications.freedesktop.org/desktop-entry-spec/latest/exec-variables.html)。
- `StartupWMClass` 让 Dock 把窗口和它的启动器图标归为一组；可用 Looking Glass 查找该值（`Alt+F2` → `lg` → Windows）。
- 菜单条目不需要可执行权限。在文件管理器中双击启动 `.desktop` 文件，可能需要先把它标记为*可信*。
- 检查与刷新：`desktop-file-validate FILE` 和 `update-desktop-database ~/.local/share/applications`。

## 4. 覆盖系统自带的启动器

把系统启动器复制到用户目录，只修改副本；用户目录中的副本优先于 `/usr/share/applications/` 中的原件：

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/APP.desktop ~/.local/share/applications/
```

- 修改 `Exec` 时，保留原有的参数和字段代码，并同时更新 `[Desktop Action …]` 小节中的所有 `Exec=` 行。
- 如果条目中有 `DBusActivatable=true`，应用可能通过 D-Bus 启动，完全不经过 `Exec`（[D-Bus 激活](https://specifications.freedesktop.org/desktop-entry-spec/latest/dbus.html)）。
- 然后执行 `update-desktop-database ~/.local/share/applications`。
- **撤销方法：** 删除副本。复制的启动器不会随软件包更新，所以应用更新后要与系统版本对比。
