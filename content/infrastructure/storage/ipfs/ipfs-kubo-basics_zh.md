---
title: "III.F.01 用 Kubo 使用 IPFS"
unlisted: true
permalink: notes/linux_handbook/ipfs_kubo_basics_zh
---

[[ipfs-kubo-basics_en|III.F.01 English]] · [[infrastructure/storage/ipfs/index|III.F.00 IPFS]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

用 Kubo（IPFS 的参考实现，原名 go-ipfs）运行本地 IPFS 节点，按 CID 添加和读取内容，以及发布一个稳定的 IPNS 名称。参见 [Kubo CLI](https://docs.ipfs.tech/reference/kubo/cli/)。

## 1. 设置并启动节点

安装 Kubo，然后：

```bash
ipfs init                                # 只需一次：创建本地仓库
ipfs config edit                         # 可选：用 $EDITOR 编辑配置
ipfs id                                  # 你的节点 ID
ipfs daemon                              # 在单独的终端中保持运行
```

守护进程运行时的 Web 界面：`http://127.0.0.1:5001/webui`。

## 2. 添加、读取和发布内容

在另一个终端中：

```bash
printf 'hello\n' > file.txt
cid=$(ipfs add -Q file.txt)              # -Q 只输出内容 ID（CID）
ipfs cat "$cid"

dir_cid=$(ipfs add -Qr ./public-directory)
ipfs name publish "/ipfs/$dir_cid"       # 让你的 IPNS 名称指向它
```

只发布本来就打算公开的目录。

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
| 内容改变时 | 得到新的 CID | 名称不变；重新发布即可指向新的 CID |

## 4. 可用性

添加文件并不会把它上传到任何地方：只有当某个节点（你自己的或固定服务）持续提供它时，它才可以被访问。
