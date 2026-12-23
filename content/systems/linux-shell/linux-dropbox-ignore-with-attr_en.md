---
title: "VII-E-05 Dropbox Ignore Flag"
permalink: notes/linux_handbook/linux_dropbox_ignore_with_attr_en
---

[[linux-dropbox-ignore-with-attr_zh|VII-E-05 中文版]] · [[systems/linux-shell/index|VII-E Linux shell]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Some folders, such as `node_modules`, should stay on this computer but have no business in Dropbox. They're huge, and the computer can rebuild them at any time. You can tell Dropbox to leave such a folder alone by sticking a label on it: a Linux **extended attribute** named `com.dropbox.ignored`.

This page explains what extended attributes are, the `attr` tools that set them, what Dropbox does when it sees the label, and how this differs from selective sync. inotify, the feature Dropbox uses to notice the label, is covered in [[linux-inotify-watch-limit_en|VII-A-04 inotify: File Watcher Limit]].

![VII-E-06 Dropbox ignore flag: ① what a file carries, ② how Dropbox learns about the flag, ③ ignore compared with selective sync](dropbox_ignore_flag.svg)

## 1. Extended attributes

Besides its content, every file has some standard details, its **metadata**: name, size, owner, permissions and dates (diagram panel ①). Linux file systems such as ext4, btrfs and xfs can also store extra **name = value labels** on any file or folder. These labels are called extended attributes, or *xattrs*. Think of them as sticky notes on the outside of a folder.

- They're kept next to the content, not inside it. `cat` shows exactly the same content before and after you add one.
- Linux itself only stores the label and hands it back when asked. It has no idea what a label means. Only the programs that read it do.
- A label's name starts with a **namespace**, a prefix that says who it's for:

| Namespace | Who may use it | Example |
|---|---|---|
| `user.` | Any program, on files and folders it may write | `user.com.dropbox.ignored` |
| `security.` | Security modules | SELinux labels, file capabilities |
| `system.` | The kernel | POSIX ACLs (`system.posix_acl_access`) |
| `trusted.` | Root only | Internal use by system tools |

You can't put `user.` labels on symbolic links (you get `Operation not permitted`). On ext4, all the labels on one file together have to fit in one block, about 4 KB.

## 2. The attr package

```bash
sudo apt install attr
```

The package gives you three commands. They all read and write the same labels:

| Command | Purpose | Name you type |
|---|---|---|
| `attr` | The older tool, used in Dropbox's help pages | `com.dropbox.ignored` (it adds `user.` for you) |
| `getfattr` | Read labels | `user.com.dropbox.ignored` (full name) |
| `setfattr` | Set or remove labels | `user.com.dropbox.ignored` (full name) |

### 2.1 Reading the Dropbox command

Here is the command from Dropbox's help page, taken apart piece by piece:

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

`attr` works on **one** file or folder at a time. `setfattr` and `getfattr` accept several:

```bash
getfattr -d PATH                                 # all user. attributes
getfattr -m - -d PATH                            # attributes in every namespace
getfattr -n user.com.dropbox.ignored PATH1 PATH2
setfattr -n user.com.dropbox.ignored -v 1 PATH1 PATH2
setfattr -x user.com.dropbox.ignored PATH        # remove
```

Under the hood, all of them ask Linux to do the same thing, through the functions `setxattr()` and `getxattr()`. Python can call them too: `os.setxattr(PATH, "user.com.dropbox.ignored", b"1")`.

### 2.2 Try it on a scratch file

You can try this safely on an empty test file:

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

Use `1` as the value, because that's what Dropbox's documentation says. `attr -l` also lists `com.dropbox.attrs`, where Dropbox keeps its own notes about syncing. Leave that one alone.

A label on a folder covers everything inside it. To label every `node_modules` folder in Dropbox at once (`-prune` stops `find` from also visiting the ones nested inside):

```bash
find ~/Dropbox -type d -name node_modules -prune -exec attr -q -s com.dropbox.ignored -V 1 {} \;
```

A folder has to exist before you can label it. For a new project, create the folder and label it first, so nothing gets uploaded before the label is there:

```bash
mkdir node_modules && attr -s com.dropbox.ignored -V 1 node_modules && npm install
```

**(personal)** In `~/Dropbox/quartz`, the folders `node_modules` and `.quartz` (Quartz's plugin cache) are ignored. `public/` isn't. Quartz deletes it and makes it again on every build, so a label on it wouldn't last.

## 4. How Dropbox notices the flag

Dropbox picked the name `com.dropbox.ignored` itself. It's its web address written backwards (Dropbox owns dropbox.com), so no other program will use the same name by accident. Diagram panel ② shows the steps:

1. `attr -s` asks Linux to set the label, through `setxattr()`.
2. Linux stores the label with the folder's inode, the record that holds its details.
3. Dropbox keeps an eye on `~/Dropbox` through **inotify**, which tells it the moment anything changes. A new label shows up as an `IN_ATTRIB` event ("attributes changed").
4. Dropbox reads the folder's labels with `getxattr()` and finds `user.com.dropbox.ignored = "1"`.
5. Dropbox stops syncing the folder and deletes the copy in the cloud. For a big folder, `dropbox filestatus` shows `syncing` for a minute or two, then `ignored`.

Because Dropbox relies on extended attributes, its Linux app only works on file systems that have them, such as ext4.

Every other program watching the same files sees the same `IN_ATTRIB` events. **(personal)** On 2026-12-11, `npx quartz build --serve` kept restarting its build over and over. In serve mode, Quartz watches about 1,300 files, and 1,169 of them are inside `node_modules`. After each `npm install`, Dropbox wrote its own `com.dropbox.attrs` label on all 4,744 new files, about 65 files a second. Quartz took every new label as a code change and rebuilt. Ignoring `node_modules` stopped it, because Dropbox no longer touches those files.

## 5. Ignore or selective sync

The `dropbox` command also has **selective sync**. It's easy to confuse with ignoring, but it does the opposite (diagram panel ③):

| | Ignore (`attr` flag) | Selective sync (`dropbox exclude`) |
|---|---|---|
| This computer | **Keeps** the files | **Deletes** the local copy |
| Cloud and other computers | **Deleted** | **Keep** the files |
| Typical use | Things the computer can rebuild, such as downloaded libraries and build results: `node_modules`, `.quartz`, `.venv`, `target/` | Big folders this computer doesn't need |

```bash
dropbox exclude list
dropbox exclude add ~/Dropbox/BIG_FOLDER      # removes the local copy
dropbox exclude remove ~/Dropbox/BIG_FOLDER   # downloads it again
```

⚠️ Don't use `dropbox exclude add` on `node_modules`. It deletes the copy on this computer, which is the one you need.

## 6. Pitfalls

| Situation | What happens | What to do |
|---|---|---|
| The folder is deleted and made again (`npm ci`, `rm -rf`) | The new folder has no label and syncs again | Label it again. A plain `npm install` keeps the label |
| Copied with a plain `cp` | The copy has no labels | Use `cp -a` or `cp --preserve=xattr`. `mv` on the same disk keeps them |
| Moved to a FAT or exFAT disk (common on USB sticks) | These file systems can't store labels | Label it again after you move it back |
| Another computer syncs the same folder | The label only lives on this disk and doesn't sync | Label it on each computer. Otherwise that computer uploads its copy, and this one gets a `(Ignored Item Conflict)` copy |
| You ignore a folder that's already synced | Its copy is deleted from Dropbox and from your other computers | If that was a mistake, restore it from Dropbox's deleted files |

## 7. Other systems

macOS and Windows use the same idea, each with its own way of storing labels:

| System | Command |
|---|---|
| macOS | `xattr -w com.dropbox.ignored 1 PATH` |
| Windows (PowerShell) | `Set-Content -Path PATH -Stream com.dropbox.ignored -Value 1` (an NTFS alternate data stream) |

See [attr(1)](https://man7.org/linux/man-pages/man1/attr.1.html), [xattr(7)](https://man7.org/linux/man-pages/man7/xattr.7.html) and Dropbox's help article "How to set a Dropbox file or folder to be ignored".
