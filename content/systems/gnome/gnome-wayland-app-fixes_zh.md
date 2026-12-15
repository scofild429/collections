---
title: "VII-F-04 Wayland 应用修复"
unlisted: true
permalink: notes/linux_handbook/gnome_wayland_app_fixes_zh
---

[[gnome-wayland-app-fixes_en|VII-F-04 English]] · [[systems/gnome/index|VII-F GNOME 桌面]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

在 GNOME + Wayland 上，有些应用显示模糊、德语按键也不对，而 GNOME 自己的应用却一切正常。这一篇讲为什么会这样，以及怎样通过让这些应用直接使用 Wayland 来解决。对 Emacs 来说，就是安装它的 PGTK 版本；对基于 Electron 或 Chromium 的应用，就是加一个启动选项，并把它存进启动器。Fcitx5 本身的设置见 [[ubuntu-chinese-language-support_zh#2. 用 Fcitx5 输入中文|VII-F-02 中文支持 §2]]。

## 1. 现象与原因

想知道你用的是哪种显示系统，输入 `echo $XDG_SESSION_TYPE`。它会显示 `wayland` 或 `x11`。

**我遇到的情况（ThinkPad，Ubuntu GNOME Wayland）：** 在 Emacs 和一个用 `chatgpt` 启动的 Electron 应用里，文字模糊，德语按键也不对，而 GNOME 自己的应用都正常。让每个应用**直接运行在 Wayland 上**、不再经过 XWayland 之后，两个问题都解决了。

```mermaid
flowchart LR
  subgraph X["只支持 X11 的应用"]
    A1["应用"] --> XW["XWayland<br/>先小尺寸渲染再拉伸；<br/>键盘多一层转换"]
  end
  subgraph W["原生 Wayland 应用"]
    A2["应用"]
  end
  XW --> GS["GNOME Shell（Wayland 合成器）"]
  A2 --> GS
  GS --> SCR["屏幕：分数缩放时 X11 路径模糊，<br/>原生路径清晰"]
```

原因是：只支持较老的 X11 系统的应用，要通过 **XWayland** 来运行，它是一个替它们“翻译”的中间层。如果开启了 **分数缩放**（fractional scaling，比如把屏幕放大到 125% 或 150%），XWayland 会先把窗口画小，再把它拉大，于是画面就变模糊了。按键也要多经过一道翻译，德语布局就是在这一步出错的。直接用 Wayland 的应用，这两步都不用经过。

## 2. Emacs：使用 PGTK 版本

```bash
sudo apt install emacs-pgtk
```

把旧的 Emacs 完全关掉，包括在后台运行的 `emacs --daemon`。启动新的 Emacs，在图形窗口里对 `window-system` 求值。如果结果是 `pgtk`，说明 Emacs 正直接运行在 Wayland 上。参见 [Emacs PGTK](https://www.gnu.org/software/emacs/manual/html_node/efaq/New-in-Emacs-29.html)。

## 3. Electron 与 Chromium 应用

很多桌面应用是用 Electron 开发的，而 Electron 基于 Chromium 浏览器。它们用 `--ozone-platform=wayland` 这个选项来选择 X11 还是 Wayland。也可以用 `--ozone-platform-hint=auto`，只要你在 Wayland 会话里，它就会选 Wayland。参见 [Chromium Ozone](https://chromium.googlesource.com/chromium/src.git/+/HEAD/docs/ozone_overview.md)。

很多 Electron 应用**同一时间只允许运行一个**。如果已经有一个在运行，再启动一次只会把请求转给正在运行的那个，新加的选项都会被忽略（[Electron 单实例 API](https://www.electronjs.org/docs/latest/api/app#apprequestsingleinstancelockadditionaldata)）。所以要先把应用完全关掉：

```bash
command -v chatgpt                          # 使用的是哪个启动程序
pgrep -af '^/usr/lib/chatgpt/ChatGPT'       # 是否还有实例在运行？
# 优先使用应用自己的“退出”。如果它仍在运行，就终止它：
pkill -x ChatGPT

chatgpt --ozone-platform=wayland            # 测试：文字清晰吗？Y/Z、@、€、ä ö ü ß 正确吗？
```

如果切换之后，在应用里**用 Fcitx5 输入中文**（拼音）失效了，就启用 Wayland 的输入法支持。GNOME 用的是一种叫 *text-input-v3* 的方式，需要较新版本的 Chromium 或 Electron（根据 [Fcitx5 Wayland 指南](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland)）：

```bash
chatgpt --ozone-platform=wayland --enable-wayland-ime --wayland-text-input-version=3
```

（我没查清 `/usr/lib/chatgpt/ChatGPT` 这个软件包的来源。它可能是第三方做的封装，而不是 OpenAI 的官方应用。）

## 4. 让参数永久生效

按 [[gnome-desktop-entries_zh#4. 覆盖系统自带的启动器|VII-F-03 桌面条目 §4]] 的方法，给应用的启动器做一份你自己的副本：

```bash
mkdir -p ~/.local/share/applications
cp -i /usr/share/applications/chatgpt.desktop ~/.local/share/applications/
```

然后修改副本里的 `Exec` 行：保留这一行原有的内容，再加上这个选项。例如 `Exec=chatgpt %U` 改成：

```ini
Exec=chatgpt --ozone-platform=wayland %U
```

`[Desktop Action …]` 下的行也要同样修改，然后运行 `update-desktop-database ~/.local/share/applications`。要撤销，删掉副本即可。
