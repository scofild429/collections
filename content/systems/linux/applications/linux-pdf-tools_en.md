---
title: "VII.G.01 PDF Tools on Linux"
permalink: notes/linux_handbook/linux_pdf_tools_en
---

[[linux-pdf-tools_zh|VII.G.01 中文版]] · [[systems/linux/applications/index|VII.G.00 Linux applications]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Programs for reading, annotating, and rewriting PDFs on Ubuntu: three viewers/annotators, my own Okular key bindings, and Ghostscript for repairing or shrinking files.

## 1. Viewers and annotation

| Program | Install / run | Good for |
|---|---|---|
| **Okular** | `sudo apt install okular` | Feature-rich viewer with annotations. Default presentation mode: `Ctrl+Shift+P`. See the [Okular handbook](https://docs.kde.org/trunk_kf6/en/okular/okular/menuview.html). |
| **Evince** (GNOME Document Viewer) | `evince file.pdf` | Simple, preinstalled viewer |
| **Xournal++** | `sudo apt install xournalpp` | Handwriting and PDF annotation. (The old `xournal` is still packaged but unmaintained.) |

## 2. Okular key bindings (personal)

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

## 3. Rewrite or shrink PDFs with Ghostscript

`-o` implies `-dBATCH -dNOPAUSE`:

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
