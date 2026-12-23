---
title: "III-E-13 RGW 与 RADOS"
unlisted: true
permalink: ceph/ceph_rgw_and_rados_zh
---

[[ceph-rgw-and-rados_en|III-E-13 English]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_zh|III-E-01 Ceph 总览]]

**对象存储**（object storage）把文件作为一个个完整的对象放进“存储桶”（bucket），程序通过网络来取，就像 Amazon S3 那样。**RGW**（RADOS Gateway）让 Ceph 集群通过 HTTP 提供这种 S3（和 Swift）存储。RGW 程序只是网关，自己不保存任何数据：所有数据都放在 Ceph 的存储池（RADOS）里。它的用户是带访问密钥的 S3 用户，**不是** CephX 身份。

这一篇讲怎样部署网关；怎样管理 S3 用户、密钥、配额和存储桶；怎样在站点之间复制数据（多站点）；以及操作原始对象的 `rados` 工具。这一篇对应 *Ceph administration* 速查表的第 13 节。

![III-E-15 Ceph administration 速查表第 13 节（英文）：RGW / S3 网关与原始 RADOS](ceph_commands.svg)

## 1. 什么是 RGW

- RGW 是位于 RADOS 池前面、**自己不保存任何状态的网关**。RGW 程序使用 librados；集群外面的 S3 客户端通过 HTTPS 和 RGW 通信，从不连接监视器（MON）。
- **存储桶和用户保存在某个 zone 的池里**（比如 `rgw.buckets.data` 这样的数据池）。
- **多站点：**一个 realm 包含若干 zonegroup，zonegroup 又包含若干 zone；zone 之间互相复制数据。
- **用户：**RGW 用户 + S3 密钥，只用于对象存储。它们是 Ceph 三套身份系统之一，与 CephX 和 dashboard 用户相互独立（[[ceph-overview_zh#1. 一个集群，三种前端|III-E-01 三种前端]]）。

```mermaid
flowchart LR
    A["S3 / Swift 应用"] -->|HTTPS| LB["负载均衡器（ingress）"]
    LB --> G1["RGW 守护进程"]
    LB --> G2["RGW 守护进程"]
    G1 -->|librados| P["该 zone 的 RADOS 池"]
    G2 -->|librados| P
```

## 2. 网关、用户、密钥与配额

| 命令 | 效果 |
|---|---|
| `ceph orch apply rgw NAME --placement="2" --port=8080` | 启动两个 S3 网关。在它们前面放一个负载均衡器（ingress 服务） |
| `radosgw-admin user create --uid=USER --display-name="NAME"` | 新建 S3 用户；输出里有它的访问密钥和私密密钥 |
| `radosgw-admin user info --uid=USER` | 密钥、权限、配额。输出要当作机密 |
| `radosgw-admin key create --uid=USER --gen-access-key --gen-secret` | 加一对新的 S3 密钥，比如用来替换旧的。用 `key rm` 删掉旧的 |
| `radosgw-admin quota set --uid=USER --quota-scope=user --max-size=100G` | 给用户设一个空间上限。再用 `quota enable`（同样的 scope）打开它 |
| `radosgw-admin user suspend --uid=USER` | 禁止访问，但保留数据。用 `user enable` 撤销 |

## 3. 存储桶与垃圾回收

| 命令 | 效果 |
|---|---|
| `radosgw-admin bucket list` | 所有存储桶；`--uid=USER` 只列出某一个属主的 |
| `radosgw-admin bucket stats --bucket=BUCKET` | 一个存储桶的属主、用了多少空间、对象数和索引分片 |
| `radosgw-admin bucket limit check` | 每个索引分片里的对象数；对太满的存储桶发出警告 |
| `radosgw-admin bucket rm --bucket=BUCKET --purge-objects` | **销毁数据：**删除一个存储桶和里面的每个对象 |
| `radosgw-admin gc list --include-all` | 列出已删除、但还在等着清理（**垃圾回收**，garbage collection）的 S3 数据。因为要等清理，腾出的空间会晚一些才出现 |

## 4. 多站点

| 命令 | 效果 |
|---|---|
| `radosgw-admin sync status` | 和其他 zone 之间互相复制进行到哪一步了 |
| `radosgw-admin period update --commit` | 把 realm、zonegroup 或 zone 的改动发给每一个网关 |

## 5. 原始 RADOS 对象

| 命令 | 效果 |
|---|---|
| `rados -p POOL ls` | 原始对象的名字（不是文件）。看总量用 `rados df` |
| `rados -p POOL put OBJ FILE` | 写入一个原始对象；`get` 把它读回来。**只在测试池里用，绝不要用在 RBD、CephFS 或 RGW 的池里** |

RADOS 对象是 Ceph 所有存储类型的基本组成块（[[ceph-data-placement_zh#2. 对象|III-E-05 对象]]）。用 `rados bench` 做原始写入基准测试见[[ceph-cluster-operations_zh#6. 监控、排障与基准测试|III-E-17 监控与基准测试]]。
