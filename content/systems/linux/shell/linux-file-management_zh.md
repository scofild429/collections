---
title: "VII.E.01 文件、链接与归档"
unlisted: true
permalink: notes/linux_handbook/linux_file_management_zh
---

[[linux-file-management_en|VII.E.01 English]] · [[systems/linux/shell/index|VII.E.00 Linux 命令行]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍查找文件和统计磁盘用量、符号链接与硬链接的区别，以及用 `tar` 打包目录。在文件*内容*中搜索见 [[linux-text-processing_zh|VII.E.02 文本处理]]。

## 1. 查找文件与查看磁盘用量

```bash
find ~ -name 'notes.md'                  # 按精确文件名
find . -iname '*.pdf'                    # 不区分大小写的模式
find . -type f -mtime -1                 # 最近 24 小时内修改过的文件
tree -L 2                                # 目录树，2 层
du -sh * | sort -h                       # 每一项的大小，从小到大
df -h                                    # 每个文件系统的剩余空间
whereis python3                          # 可执行文件、源码和手册页的位置
xdg-open .                               # 用默认的文件管理器 / 应用打开
```

## 2. 符号链接与硬链接

| | 符号链接（`ln -s`） | 硬链接（`ln`） |
|---|---|---|
| 是什么 | 一个包含**路径**的小文件 | 同一个 inode 的第二个**名字** |
| 跨文件系统 | 可以 | 不可以 |
| 指向目录 | 可以 | 不可以（禁止） |
| 目标被删除后 | 悬空（失效） | 数据保留，直到最后一个名字被删除 |

```bash
ln -s /absolute/path/to/target linkname  # 绝对路径符号链接
ln -sr target linkname                   # 相对路径符号链接，自动计算
ln file hardlink                         # 硬链接
ls -li                                   # inode 编号和链接计数
readlink -f linkname                     # 最终解析出的路径
```

- **绝对**符号链接在链接本身被移动后仍然有效，但目标移动后会失效。
- **相对**符号链接以链接所在目录为起点解析，所以整个目录树一起移动后仍然有效。
- 目录的链接计数通常是 2 + 子目录数（它在父目录中的名字、它自己的 `.`，以及每个子目录的 `..`）。Btrfs 和非常大的 ext4 目录的计数方式不同。

共享库用符号链接链来表示版本名：[[c-gcc-and-libraries_zh#3. 共享库（.so）|V.A.01 GCC 与库 §3]]。

## 3. 用 tar 归档

| 选项 | 含义 |
|---|---|
| `-c` / `-x` / `-t` | 创建 / 解包 / 列出 |
| `-f FILE` | 归档文件名（在组合选项中放最后：`-czf`） |
| `-v` | 显示详细信息 |
| `-z` / `-j` / `-J` / `--zstd` | gzip / bzip2 / xz / zstd |
| `-a` | 根据文件后缀选择压缩方式 |
| `-C DIR` | 先切换到 DIR |

```bash
tar -czvf archive.tar.gz dir/            # 创建 gzip 归档
tar -caf archive.tar.zst dir/            # 创建；按后缀选择压缩
tar -tvf archive.tar.gz                  # 列出内容
tar -xvf archive.tar.gz                  # 解包（自动识别压缩格式）
tar -xvf archive.tar.gz -C /target/dir   # 解包到其他目录
```
