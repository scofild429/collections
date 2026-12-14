---
title: "VII.E.02 文本处理：grep、sort、awk 与 sed"
unlisted: true
permalink: notes/linux_handbook/linux_text_processing_zh
---

[[linux-text-processing_en|VII.E.02 English]] · [[systems/linux/shell/index|VII.E.00 Linux 命令行]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍在命令行中搜索、排序和去重文本，安全地在多个文件中批量替换，以及 `sed` 速查。按文件名查找文件见 [[linux-file-management_zh#1. 查找文件与查看磁盘用量|VII.E.01 文件 §1]]；把输出写入文件见 [[linux-shell-redirection-and-terminal_zh#1. 重定向|VII.E.03 重定向]]。

## 1. 搜索、排序与去重

```bash
grep -n 'pattern' file.txt               # 匹配行及行号
grep -rn --include='*.md' 'pattern' .    # 递归搜索，只看 .md 文件
sort -k3,3 file.txt                      # 按第 3 个空白分隔字段排序
sort -k3,3n file.txt                     # ……按数值排序
sort -t, -k3,3 data.csv                  # 逗号分隔（仅限简单 CSV，字段中不能有带引号的逗号）
sort -r file.txt                         # 逆序
sort file.txt | uniq -c                  # 统计重复次数（uniq 需要已排序的输入）
awk '!seen[$0]++' file.txt               # 删除重复行，保持原有顺序
printf '%s\n' "$PATH" | tr ':' '\n'      # PATH 每项一行
```

## 2. 跨文件搜索替换

先预览，再替换：

```bash
grep -rn --include='*.md' 'foo' .                              # 1. 查看将被修改的内容
find . -type f -name '*.md' -exec sed -i 's/foo/bar/g' {} +   # 2. 原地替换（GNU sed）
```

用 `sed -i.bak …` 可以为每个文件保留一份备份。

## 3. sed 速查

| 命令 | 动作 |
|---|---|
| `s/old/new/` | 替换（每行第一个匹配；加 `g` 替换全部） |
| `d` | 删除该行 |
| `p` | 打印该行（与 `-n` 一起用） |
| `a text` | 在后面追加一行 |
| `i text` | 在前面插入一行 |
| `c text` | 替换整行 |

```bash
sed -n '10,20p' file                     # 打印第 10–20 行
sed '/pattern/d' file                    # 删除匹配的行
sed -En '/pattern/s/old/new/gp' file     # 在匹配的行上全部替换；只打印被修改的行
sed 's/^[[:blank:]]*//' file             # 删除行首的空格和制表符
sed '/pattern/a new line' file           # 在每个匹配行之后加一行（GNU sed）
```
