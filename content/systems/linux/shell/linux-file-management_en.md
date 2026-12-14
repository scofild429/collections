---
title: "VII.E.01 Files, Links and Archives"
permalink: notes/linux_handbook/linux_file_management_en
---

[[linux-file-management_zh|VII.E.01 中文版]] · [[systems/linux/shell/index|VII.E.00 Linux shell]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Finding files and measuring disk usage, symbolic versus hard links, and packing directories into `tar` archives. Searching *inside* files is in [[linux-text-processing_en|VII.E.02 Text Processing]].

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

| | Symbolic link (`ln -s`) | Hard link (`ln`) |
|---|---|---|
| What it is | A small file containing a **path** | A second **name** for the same inode |
| Across filesystems | Yes | No |
| To directories | Yes | No (forbidden) |
| If the target is deleted | Dangling (broken) | Data stays until the last name is removed |

```bash
ln -s /absolute/path/to/target linkname  # absolute symlink
ln -sr target linkname                   # relative symlink, computed for you
ln file hardlink                         # hard link
ls -li                                   # inode number and link count
readlink -f linkname                     # final resolved path
```

- An **absolute** symlink still works if you move the link, but breaks if the target moves.
- A **relative** symlink is resolved from the link's own directory, so it survives moving a whole directory tree together.
- A directory's link count is usually 2 + its number of subdirectories (its name in the parent, its own `.`, and each child's `..`). Btrfs and very large ext4 directories report differently.

Shared libraries use symlink chains for their version names: [[c-gcc-and-libraries_en#3. Shared libraries (.so)|V.A.01 GCC and Libraries §3]].

## 3. Archives with tar

| Option | Meaning |
|---|---|
| `-c` / `-x` / `-t` | Create / extract / list |
| `-f FILE` | Archive file name (put it last in a group: `-czf`) |
| `-v` | Verbose |
| `-z` / `-j` / `-J` / `--zstd` | gzip / bzip2 / xz / zstd |
| `-a` | Choose compression from the file suffix |
| `-C DIR` | Change to DIR first |

```bash
tar -czvf archive.tar.gz dir/            # create gzip archive
tar -caf archive.tar.zst dir/            # create; compression from the suffix
tar -tvf archive.tar.gz                  # list contents
tar -xvf archive.tar.gz                  # extract (compression auto-detected)
tar -xvf archive.tar.gz -C /target/dir   # extract elsewhere
```
