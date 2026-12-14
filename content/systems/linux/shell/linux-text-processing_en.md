---
title: "VII.E.02 Text Processing: grep, sort, awk and sed"
permalink: notes/linux_handbook/linux_text_processing_en
---

[[linux-text-processing_zh|VII.E.02 中文版]] · [[systems/linux/shell/index|VII.E.00 Linux shell]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Searching, sorting and de-duplicating text on the command line, replacing text across many files safely, and a `sed` quick reference. Finding files by name is in [[linux-file-management_en#1. Find files and check disk usage|VII.E.01 Files §1]]; sending output into files is in [[linux-shell-redirection-and-terminal_en#1. Redirection|VII.E.03 Redirection]].

## 1. Search, sort and deduplicate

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

Preview, then replace:

```bash
grep -rn --include='*.md' 'foo' .                              # 1. see what will change
find . -type f -name '*.md' -exec sed -i 's/foo/bar/g' {} +   # 2. replace in place (GNU sed)
```

Use `sed -i.bak …` to keep a backup copy of each file.

## 3. sed quick reference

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
