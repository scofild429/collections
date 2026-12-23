---
title: "III-F-01 用 Kubo 使用 IPFS"
unlisted: true
permalink: notes/linux_handbook/ipfs_kubo_basics_zh
---

[[ipfs-kubo-basics_en|III-F-01 English]] · [[infrastructure/ipfs/index|III-F IPFS]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

**IPFS** 是一种分享文件的方式：你按文件 *里面装的是什么* 来要文件，而不是按它 *存在哪里*。每个文件都有一个根据内容算出来的 ID，叫 **CID**，所以同一个文件不管在哪里，ID 都一样。

这一篇讲怎样用 **Kubo**（IPFS 的主要程序，以前叫 go-ipfs）在你自己的电脑上运行 IPFS，按 CID 添加和读取文件，以及发布一个固定的 **IPNS 名称**，它可以指向新的版本。参见 [Kubo CLI](https://docs.ipfs.tech/reference/kubo/cli/)。

## 1. 设置并启动节点

安装 Kubo，然后：

```bash
ipfs init                                # 只需一次：创建本地仓库
ipfs config edit                         # 可选：用 $EDITOR 编辑配置
ipfs id                                  # 你的节点 ID
ipfs daemon                              # 在单独的终端中保持运行
```

守护进程（在后台运行的程序）运行时，有一个网页可以用：`http://127.0.0.1:5001/webui`。

## 2. 添加、读取和发布内容

在另一个终端里：

```bash
printf 'hello\n' > file.txt
cid=$(ipfs add -Q file.txt)              # -Q 只输出内容 ID（CID）
ipfs cat "$cid"

dir_cid=$(ipfs add -Qr ./public-directory)
ipfs name publish "/ipfs/$dir_cid"       # 让你的 IPNS 名称指向它
```

只发布你不介意任何人看到的文件夹。

## 3. CID 与 IPNS 名称

```mermaid
flowchart LR
  N["IPNS 名称<br/>（稳定、可更新）"] -->|"指向"| C2["版本 2 的 CID"]
  N -.->|"曾经指向"| C1["版本 1 的 CID"]
  C1 --- F1["内容 v1"]
  C2 --- F2["内容 v2"]
```

| | CID | IPNS 名称 |
|---|---|---|
| 由什么得出 | 内容本身 | 你节点的密钥 |
| 内容改变时 | 得到一个新的 CID | 名称不变；重新发布一次，就指向新的 CID |

## 4. 可用性

添加文件并不会把它上传到任何地方。只有当某台电脑一直在提供它时，别人才能拿到：可能是你自己的节点，也可能是你付钱让它保持在线的 **固定服务**（pinning service）。
