---
title: "VII.F.02 Ubuntu 中文支持"
unlisted: true
permalink: notes/linux_handbook/ubuntu_chinese_language_support_zh
---

[[ubuntu-chinese-language-support_en|VII.F.02 English]] · [[systems/linux/gnome/index|VII.F.00 GNOME 桌面]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

在 Ubuntu 上使用中文涉及三个相互独立的部分：区域设置（字符如何处理）、输入法（如何输入中文）和字体（文档如何显示中文，以 pandoc 为例）。与 Fcitx5 一起使用的德语键盘布局见 [[gnome-keyboard-and-touchpad_zh#2. 把键盘布局锁定为德语|VII.F.01 键盘 §2]]。

| 部分 | 控制的内容 | 章节 |
|---|---|---|
| 区域设置（`LANG`、`LC_CTYPE`） | 字符处理、语言和格式 | 第 1 节 |
| 输入法（Fcitx5） | 输入中文 | 第 2 节 |
| 字体 + XeLaTeX | 在 PDF 中显示中文 | 第 3 节 |

## 1. 区域设置（locale）

```bash
sudo apt install language-pack-zh-hans
locale -a | grep zh                      # 已安装的 locale（显示为 zh_CN.utf8）
sudo locale-gen zh_CN.UTF-8              # 缺少时生成

export LC_CTYPE=zh_CN.UTF-8              # 只对当前 shell 及其子进程有效
```

- 桌面的语言和格式在 **设置 → 系统 → 区域与语言** 中设置。
- 系统级默认值在 `/etc/default/locale` 中（`sudo update-locale LANG=en_US.UTF-8`）。
- `LC_CTYPE=zh_CN.UTF-8` 改变的是字符处理，**不是**输入法：它不能让你输入中文。

## 2. 用 Fcitx5 输入中文

```bash
sudo apt install fcitx5 fcitx5-chinese-addons fcitx5-config-qt im-config
im-config -n fcitx5
# 注销后重新登录，然后打开“Fcitx 5 配置”（fcitx5-configtool），
# 添加“拼音”和“键盘 - 德语”。
```

- 在 GNOME Wayland 上，候选窗口无法绘制在 GNOME Shell 自身的界面之上。从 extensions.gnome.org 安装 **Input Method Panel**（kimpanel）扩展（例如用 *Extension Manager* 应用），候选窗口就能正确定位。
- **Emacs**：图形界面的 Emacs 通过 XIM（X11 版本）或 GTK 输入法模块（PGTK 版本，见 [[gnome-wayland-app-fixes_zh#2. Emacs：使用 PGTK 版本|VII.F.04 Wayland 应用修复 §2]]）与 Fcitx5 通信。也可以使用 Emacs 自带的输入法（`M-x set-input-method` → `chinese-py`）。
- 原生 Wayland 下的 **Electron 应用**需要额外参数：[[gnome-wayland-app-fixes_zh#3. Electron 与 Chromium 应用|VII.F.04 Wayland 应用修复 §3]]。
- **旧方案：** 搜狗拼音是为 **Fcitx 4** 打包的厂商 `.deb`；它不能作为 Fcitx5 的插件使用。

参见 [Fcitx5 安装指南](https://fcitx-im.org/wiki/Setup_Fcitx_5) 和 [Wayland 下的 Fcitx5](https://fcitx-im.org/wiki/Using_Fcitx_5_on_Wayland)。

## 3. 用 pandoc 生成中文 PDF

需要 XeLaTeX、`xeCJK` 宏包和已安装的中文字体：

```bash
sudo apt install texlive-xetex texlive-lang-chinese   # 同时会装上 xeCJK 和 AR PL 字体
fc-list -f "%{family}\n" :lang=zh                     # 已安装的中文字体
pandoc test.org -o test.pdf --pdf-engine=xelatex -V CJKmainfont="AR PL KaitiM GB"
```

`CJKmainfont` 通过 `xeCJK` 设置中文字体；只设 `mainfont` 处理不了中日韩文字。`Noto Serif CJK SC`（软件包 `fonts-noto-cjk`）是不错的替代选择。参见 [pandoc 的 LaTeX 变量](https://pandoc.org/MANUAL.html#variables-for-latex)。
