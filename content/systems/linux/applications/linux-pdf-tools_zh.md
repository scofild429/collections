---
title: "VII.G.01 Linux 上的 PDF 工具"
unlisted: true
permalink: notes/linux_handbook/linux_pdf_tools_zh
---

[[linux-pdf-tools_en|VII.G.01 English]] · [[systems/linux/applications/index|VII.G.00 Linux 桌面应用]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

在 Ubuntu 上阅读、批注和重写 PDF 的程序：三款阅读/批注工具，我自己的 Okular 快捷键，以及用 Ghostscript 修复或压缩文件。

## 1. 阅读与批注

| 程序 | 安装 / 运行 | 适合 |
|---|---|---|
| **Okular** | `sudo apt install okular` | 功能丰富、支持批注的阅读器。默认的演示模式：`Ctrl+Shift+P`。参见 [Okular 手册](https://docs.kde.org/trunk_kf6/en/okular/okular/menuview.html)。 |
| **Evince**（GNOME 文档查看器） | `evince file.pdf` | 简单、预装的阅读器 |
| **Xournal++** | `sudo apt install xournalpp` | 手写和 PDF 批注。（旧的 `xournal` 仍有软件包，但已无人维护。） |

## 2. Okular 快捷键（个人）

**（个人）** 我自定义的 Okular 快捷键：

| 按键 | 操作 |
|---|---|
| `F2` | 配置快捷键 |
| `F7` | 演示模式 |
| `C-g g` | 跳转到页 |
| `C-n` / `C-p` | 下一页 / 上一页 |
| `M-n` / `M-p` | 向下 / 向上滚动 |
| `C-b C-b 1` | 添加注释 |
| `SPC-b` | 添加书签 |
| `SPC-SPC` | 重命名书签 |

## 3. 用 Ghostscript 重写或压缩 PDF

`-o` 隐含 `-dBATCH -dNOPAUSE`：

```bash
gs -o out.pdf -sDEVICE=pdfwrite in.pdf                                    # 重写 / 修复
gs -o small.pdf -sDEVICE=pdfwrite -dPDFSETTINGS=/ebook -dQUIET in.pdf     # 压缩
```

| `-dPDFSETTINGS` | 图像分辨率 | 用途 |
|---|---|---|
| `/screen` | 72 dpi | 最小，仅供屏幕阅读 |
| `/ebook` | 150 dpi | 分享时较好的折中 |
| `/printer` | 300 dpi | 打印 |
| `/prepress` | 300 dpi，保留色彩 | 印刷生产；往往比输入文件**更大** |

重写可能会丢失表单、批注或其他交互功能，而且它**不是**安全清洗工具。
