---
title: "VII.E.05 Dropbox Ignore Flag with attr"
permalink: notes/linux_handbook/linux_dropbox_ignore_with_attr_en
---

[[linux-dropbox-ignore-with-attr_zh|VII.E.05 中文版]] · [[systems/linux/shell/index|VII.E.00 Linux shell]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

How to keep a folder such as `node_modules` on this computer while Dropbox stops syncing it. The method is a label on the folder: a Linux **extended attribute** named `com.dropbox.ignored`. This note explains extended attributes, the `attr` tools, what Dropbox does with the label, and how it differs from selective sync. inotify, which Dropbox uses to notice the label, is covered in [[linux-inotify-watch-limit_en|VII.A.04 inotify: File Watcher Limit]].

![VII.E.06 Dropbox ignore flag: ① what a file carries, ② how Dropbox learns about the flag, ③ ignore compared with selective sync](dropbox_ignore_flag.svg)

## 1. Extended attributes

Besides its content, a file has standard metadata: name, size, owner, permissions and timestamps (diagram panel ①). Linux file systems such as ext4, btrfs and xfs can also store extra **name = value labels** on any file or folder. These are extended attributes, or *xattrs*.

- They are stored beside the content, not in it. `cat` shows the same bytes before and after.
- The kernel only stores the bytes and hands them back. It doesn't know what a label means; only the programs that read it do.
- A name starts with a **namespace**:

| Namespace | Who may use it | Example |
|---|---|---|
| `user.` | Any program, on files and folders it may write | `user.com.dropbox.ignored` |
| `security.` | Security modules | SELinux labels, file capabilities |
| `system.` | The kernel | POSIX ACLs (`system.posix_acl_access`) |
| `trusted.` | Root only | Internal use by system tools |

`user.` attributes can't be set on symbolic links (`Operation not permitted`), and on ext4 all of a file's attributes together must fit in one block, about 4 KB.

## 2. The attr package

```bash
sudo apt install attr
```

The package installs three commands. They all read and write the same attributes:

| Command | Purpose | Name you type |
|---|---|---|
| `attr` | Older tool, used in Dropbox's help pages | `com.dropbox.ignored` (it adds `user.` itself) |
| `getfattr` | Read attributes | `user.com.dropbox.ignored` (full name) |
| `setfattr` | Set or remove attributes | `user.com.dropbox.ignored` (full name) |

### 2.1 Reading the Dropbox command

```text
attr  -s com.dropbox.ignored  -V 1  ~/Dropbox/quartz/node_modules
│     │  │                    │  │  └─ target file or folder (the only part that changes)
│     │  │                    │  └──── the value to store: the text "1"
│     │  │                    └─────── -V: "the value is…"
│     │  └──────────────────────────── the attribute's name
│     └─────────────────────────────── -s: set
└───────────────────────────────────── the tool
```

| `attr` option | Meaning |
|---|---|
| `-s NAME -V VALUE` | Set `NAME` to `VALUE` (without `-V` the value is read from standard input) |
| `-g NAME` | Get (print) the value |
| `-r NAME` | Remove the attribute |
| `-l` | List the attribute names |
| `-q` | Quiet: print only the value, or nothing |

`attr` takes **one** path per run. `setfattr` and `getfattr` take several:

```bash
getfattr -d PATH                                 # all user. attributes
getfattr -m - -d PATH                            # attributes in every namespace
getfattr -n user.com.dropbox.ignored PATH1 PATH2
setfattr -n user.com.dropbox.ignored -v 1 PATH1 PATH2
setfattr -x user.com.dropbox.ignored PATH        # remove
```

All of them make the same system calls, `setxattr()` and `getxattr()`. Python can make them too: `os.setxattr(PATH, "user.com.dropbox.ignored", b"1")`.

### 2.2 Try it on a scratch file

```bash
touch /tmp/demo.txt && attr -s mynote -V hello /tmp/demo.txt
attr -g mynote /tmp/demo.txt          # prints: hello
getfattr -d /tmp/demo.txt             # user.mynote="hello"
cat /tmp/demo.txt                     # still empty: the label is not content
```

## 3. Make Dropbox ignore a file or folder

```bash
attr -s com.dropbox.ignored -V 1 ~/Dropbox/PROJECT/node_modules   # ignore
attr -g com.dropbox.ignored ~/Dropbox/PROJECT/node_modules        # check: prints 1
attr -l ~/Dropbox/PROJECT/node_modules                            # list all names
attr -r com.dropbox.ignored ~/Dropbox/PROJECT/node_modules        # sync it again
dropbox filestatus ~/Dropbox/PROJECT/node_modules                 # shows: ignored
```

Use `1` as the value; that is what Dropbox's documentation specifies. `attr -l` also lists `com.dropbox.attrs`, where Dropbox keeps its own sync state. Leave that one alone.

Flagging a folder covers everything inside it. To flag every `node_modules` folder in Dropbox at once (`-prune` stops `find` from also visiting the nested ones):

```bash
find ~/Dropbox -type d -name node_modules -prune -exec attr -q -s com.dropbox.ignored -V 1 {} \;
```

The item must exist before it can carry a label. For a new project, create the folder first so nothing gets uploaded in the meantime:

```bash
mkdir node_modules && attr -s com.dropbox.ignored -V 1 node_modules && npm install
```

**(personal)** In `~/Dropbox/quartz`, the folders `node_modules` and `.quartz` (Quartz's plugin cache) are ignored. `public/` is not: Quartz deletes and recreates it on every build, so a flag on it would not last.

## 4. How Dropbox notices the flag

The name `com.dropbox.ignored` is a convention Dropbox chose. It is written in reverse-domain style (Dropbox owns dropbox.com) so that no other program uses the same name. Diagram panel ② shows the steps:

1. `attr -s` calls `setxattr()`.
2. The kernel stores the label on the folder's inode.
3. Dropbox watches `~/Dropbox` with **inotify**. Changing an attribute produces an `IN_ATTRIB` event ("attributes changed").
4. Dropbox reads the folder's attributes with `getxattr()` and finds `user.com.dropbox.ignored = "1"`.
5. Dropbox stops syncing the folder and deletes the cloud copy. For a large folder `dropbox filestatus` shows `syncing` for a minute or two, then `ignored`.

Because Dropbox depends on extended attributes, the Linux client only supports file systems that have them, such as ext4.

Every other program watching the same files gets the same `IN_ATTRIB` events. **(personal)** On 2026-12-11, `npx quartz build --serve` restarted its build again and again. Quartz's serve mode watches about 1,300 files, 1,169 of them inside `node_modules`. After each `npm install`, Dropbox wrote its `com.dropbox.attrs` label on all 4,744 new files, at about 65 files per second. The watcher counted each label as a code change. Ignoring `node_modules` ended it, because Dropbox no longer touches the files.

## 5. Ignore or selective sync

The `dropbox` command also has **selective sync**, which does the opposite of ignoring (diagram panel ③):

| | Ignore (`attr` flag) | Selective sync (`dropbox exclude`) |
|---|---|---|
| This computer | **Keeps** the files | **Deletes** the local copy |
| Cloud and other computers | **Deleted** | **Keep** the files |
| Typical use | Dependencies and build output: `node_modules`, `.quartz`, `.venv`, `target/` | Large folders this computer doesn't need |

```bash
dropbox exclude list
dropbox exclude add ~/Dropbox/BIG_FOLDER      # removes the local copy
dropbox exclude remove ~/Dropbox/BIG_FOLDER   # downloads it again
```

⚠️ Don't use `dropbox exclude add` on `node_modules`: it deletes the local copy, the one you need.

## 6. Pitfalls

| Situation | What happens | What to do |
|---|---|---|
| Folder deleted and recreated (`npm ci`, `rm -rf`) | The new folder has no flag and syncs again | Set the flag again; a plain `npm install` keeps it |
| Copied with plain `cp` | Copy has no attributes | Use `cp -a` or `cp --preserve=xattr`; `mv` on the same disk keeps them |
| Moved to a FAT or exFAT disk | These file systems have no extended attributes | Flag it again after moving back |
| Another computer syncs the same folder | The flag lives on this disk only and doesn't sync | Set it on each computer. Otherwise that computer uploads its copy, and this one gets a `(Ignored Item Conflict)` copy |
| Ignoring a folder that is already synced | The cloud copy is deleted from Dropbox and from other computers | Restore it from Dropbox's deleted files if that was a mistake |

## 7. Other systems

The same idea, with each system's own way of storing labels:

| System | Command |
|---|---|
| macOS | `xattr -w com.dropbox.ignored 1 PATH` |
| Windows (PowerShell) | `Set-Content -Path PATH -Stream com.dropbox.ignored -Value 1` (an NTFS alternate data stream) |

See [attr(1)](https://man7.org/linux/man-pages/man1/attr.1.html), [xattr(7)](https://man7.org/linux/man-pages/man7/xattr.7.html) and Dropbox's help article "How to set a Dropbox file or folder to be ignored".
