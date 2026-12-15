---
title: "VII-E-01 File Management"
permalink: notes/linux_handbook/linux_file_management_en
---

[[linux-file-management_zh|VII-E-01 中文版]] · [[systems/linux-shell/index|VII-E Linux shell]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

This page covers everyday file jobs in the terminal: finding files, seeing what fills up the disk, making links (shortcuts) to files, and packing folders into `tar` archives. To search for text *inside* files, see [[linux-text-processing_en|VII-E-02 Text Processing]].

## 1. Find files and check disk usage

```bash
find ~ -name 'notes.md'                  # by exact name
find . -iname '*.pdf'                    # case-insensitive pattern
find . -type f -mtime -1                 # files modified in the last 24 h
tree -L 2                                # directory tree, 2 levels
du -sh * | sort -h                       # size of each item, smallest first
df -h                                    # free space per filesystem
whereis python3                          # binary, source, and man-page locations
xdg-open .                               # open in the default file manager / app
```

## 2. Symbolic and hard links

Linux has two kinds of links. A **symbolic link** (symlink) is like a shortcut on Windows: a tiny file that points to another file's location. A **hard link** is a second name for the very same file. Behind every name is an **inode**, the record where Linux keeps the file's data and details, and a hard link is just one more name for that inode.

| | Symbolic link (`ln -s`) | Hard link (`ln`) |
|---|---|---|
| What it is | A small file that holds a **path** | A second **name** for the same inode |
| Can point to another disk or partition | Yes | No |
| Can point to a folder | Yes | No (not allowed) |
| If the original is deleted | The link is broken | The data stays until the last name is removed |

```bash
ln -s /absolute/path/to/target linkname  # absolute symlink
ln -sr target linkname                   # relative symlink, computed for you
ln file hardlink                         # hard link
ls -li                                   # inode number and link count
readlink -f linkname                     # final resolved path
```

- An **absolute** symlink holds the full path. It keeps working if you move the link, but breaks if you move the target.
- A **relative** symlink holds a path starting from the link's own folder. If you move the whole folder tree together, it keeps working.
- A folder's link count is usually 2 plus the number of folders inside it: one for its name in the parent folder, one for its own `.` entry and one for each subfolder's `..` entry. Btrfs and very large ext4 folders show different numbers.

Shared libraries use chains of symlinks for their version names: [[c-gcc-and-libraries_en#3. Shared libraries (.so)|V-A-01 GCC and Libraries §3]].

## 3. Archives with tar

`tar` packs many files and folders into one archive file and can compress it, much like a zip file.

| Option | Meaning |
|---|---|
| `-c` / `-x` / `-t` | Create / extract / list |
| `-f FILE` | Archive file name (put it last when you combine options: `-czf`) |
| `-v` | Show each file as it's processed |
| `-z` / `-j` / `-J` / `--zstd` | gzip / bzip2 / xz / zstd compression |
| `-a` | Pick the compression from the file name ending |
| `-C DIR` | Change to DIR first |

```bash
tar -czvf archive.tar.gz dir/            # create gzip archive
tar -caf archive.tar.zst dir/            # create; compression from the suffix
tar -tvf archive.tar.gz                  # list contents
tar -xvf archive.tar.gz                  # extract (compression auto-detected)
tar -xvf archive.tar.gz -C /target/dir   # extract elsewhere
```
