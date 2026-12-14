---
title: "III.F.01 IPFS with Kubo"
permalink: notes/linux_handbook/ipfs_kubo_basics_en
---

[[ipfs-kubo-basics_zh|III.F.01 中文版]] · [[infrastructure/storage/ipfs/index|III.F.00 IPFS]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Running a local IPFS node with Kubo (the reference IPFS implementation, formerly go-ipfs), adding and reading content by its CID, and publishing a stable IPNS name. See [Kubo CLI](https://docs.ipfs.tech/reference/kubo/cli/).

## 1. Set up and start the node

Install Kubo, then:

```bash
ipfs init                                # once: create the local repository
ipfs config edit                         # optional: edit the config in $EDITOR
ipfs id                                  # your peer ID
ipfs daemon                              # keep running in its own terminal
```

Web UI while the daemon runs: `http://127.0.0.1:5001/webui`.

## 2. Add, read and publish content

In another terminal:

```bash
printf 'hello\n' > file.txt
cid=$(ipfs add -Q file.txt)              # -Q prints only the content ID (CID)
ipfs cat "$cid"

dir_cid=$(ipfs add -Qr ./public-directory)
ipfs name publish "/ipfs/$dir_cid"       # point your IPNS name at it
```

Publish only directories meant to be public.

## 3. CID versus IPNS name

```mermaid
flowchart LR
  N["IPNS name<br/>(stable, updatable)"] -->|"points to"| C2["CID of version 2"]
  N -.->|"used to point to"| C1["CID of version 1"]
  C1 --- F1["content v1"]
  C2 --- F2["content v2"]
```

| | CID | IPNS name |
|---|---|---|
| Derived from | The content | Your node's key |
| When the content changes | You get a new CID | Stays the same; republish it to point at the new CID |

## 4. Availability

Adding a file doesn't upload it anywhere — it stays available only while some node (yours or a pinning service) keeps serving it.
