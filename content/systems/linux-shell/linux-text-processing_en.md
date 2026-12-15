---
title: "VII-E-02 Text Processing"
permalink: notes/linux_handbook/linux_text_processing_en
---

[[linux-text-processing_zh|VII-E-02 中文版]] · [[systems/linux-shell/index|VII-E Linux shell]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

The command line is good at working through text files quickly. This page shows how to search, sort and remove duplicate lines, how to replace a word across many files without surprises, and a short `sed` reference. To find files by name, see [[linux-file-management_en#1. Find files and check disk usage|VII-E-01 Files §1]]. To save a command's output to a file, see [[linux-shell-redirection-and-terminal_en#1. Redirection|VII-E-03 Redirection]].

## 1. Search, sort and deduplicate

Each line below is a separate example. The comment on the right says what it does:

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

## 2. Search and replace across files

Look first, then change. The first command lists every line that would change, so you can check them before anything is touched:

```bash
grep -rn --include='*.md' 'foo' .                              # 1. see what will change
find . -type f -name '*.md' -exec sed -i 's/foo/bar/g' {} +   # 2. replace in place (GNU sed)
```

To keep a backup of each file as it was, use `sed -i.bak …`.

## 3. sed quick reference

`sed` reads text line by line and changes it as it goes. These are its most common commands:

| Command | Action |
|---|---|
| `s/old/new/` | Replace the first match on each line; add `g` to replace every match |
| `d` | Delete the line |
| `p` | Print the line (use with `-n`) |
| `a text` | Add a line after it |
| `i text` | Add a line before it |
| `c text` | Replace the whole line |

```bash
sed -n '10,20p' file                     # print lines 10–20
sed '/pattern/d' file                    # delete matching lines
sed -En '/pattern/s/old/new/gp' file     # on matching lines, replace all; print only changed lines
sed 's/^[[:blank:]]*//' file             # strip leading spaces and tabs
sed '/pattern/a new line' file           # add a line after each match (GNU sed)
```
