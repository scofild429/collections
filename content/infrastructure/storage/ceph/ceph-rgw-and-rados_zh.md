---
title: "III.E.13 Ceph RGW 与原始 RADOS"
unlisted: true
permalink: ceph/ceph_rgw_and_rados_zh
---

[[ceph-rgw-and-rados_en|III.E.13 English]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_zh|III.E.01 Ceph 总览]]

RGW（RADOS Gateway）通过 HTTP 提供 S3 和 Swift 对象存储。它的守护进程是位于 RADOS 池前面的无状态网关，它的用户是带访问密钥的 S3 用户，**不是** CephX 身份。本篇介绍部署网关，管理 S3 用户、密钥、配额和存储桶，多站点复制，以及操作原始对象的 `rados` 工具。对应 *Ceph administration* 速查表的第 13 节。

![III.E.15 Ceph administration 速查表第 13 节（英文）：RGW / S3 网关与原始 RADOS](ceph_commands.svg)

## 1. 什么是 RGW

- 位于 RADOS 池前面的**无状态 HTTP 网关**。RGW 守护进程使用 librados；外部 S3 客户端通过 HTTPS 与 RGW 通信，从不连接 MON。
- **存储桶和用户保存在某个 zone 的池中**（例如 `rgw.buckets.data` 这样的存储桶数据池）。
- **多站点：**realm，然后 zonegroup，然后 zone；zone 之间相互复制。
- **用户：**RGW 用户 + S3 密钥，只用于对象存储。它们是 Ceph 三套身份系统之一，与 CephX 和 dashboard 用户相互独立（[[ceph-overview_zh#1. 一个集群，三种前端|III.E.01 三种前端]]）。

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
| `ceph orch apply rgw NAME --placement="2" --port=8080` | 部署两个 S3 网关守护进程。前面放一个负载均衡器（ingress 服务） |
| `radosgw-admin user create --uid=USER --display-name="NAME"` | 新建 S3 用户；输出中包含它的访问密钥和私密密钥 |
| `radosgw-admin user info --uid=USER` | 密钥、caps、配额。输出要当作机密处理 |
| `radosgw-admin key create --uid=USER --gen-access-key --gen-secret` | 增加一对新的 S3 密钥，例如用于轮换。删除旧的：`key rm` |
| `radosgw-admin quota set --uid=USER --quota-scope=user --max-size=100G` | 用户配额。用 `quota enable` 加相同的 scope 来启用 |
| `radosgw-admin user suspend --uid=USER` | 阻止访问，保留数据。撤销：`user enable` |

## 3. 存储桶与垃圾回收

| 命令 | 效果 |
|---|---|
| `radosgw-admin bucket list` | 所有存储桶；`--uid=USER` 只列出某个属主的 |
| `radosgw-admin bucket stats --bucket=BUCKET` | 某个存储桶的属主、用量、对象数和索引分片 |
| `radosgw-admin bucket limit check` | 每个索引分片的对象数；标出过满的存储桶 |
| `radosgw-admin bucket rm --bucket=BUCKET --purge-objects` | **销毁数据：**删除存储桶及其中的所有对象 |
| `radosgw-admin gc list --include-all` | 已删除但仍在等待垃圾回收的 S3 数据（这就是空间回收较慢的原因） |

## 4. 多站点

| 命令 | 效果 |
|---|---|
| `radosgw-admin sync status` | 相对于对端 zone 的多站点复制状态 |
| `radosgw-admin period update --commit` | 把 realm、zonegroup 或 zone 的变更发布到所有网关 |

## 5. 原始 RADOS 对象

| 命令 | 效果 |
|---|---|
| `rados -p POOL ls` | 原始对象名，而不是文件。总量：`rados df` |
| `rados -p POOL put OBJ FILE` | 写入一个原始对象；`get` 读回。**只用于测试池，绝不要用于 RBD、CephFS 或 RGW 的池** |

RADOS 对象是所有前端的基础单位（[[ceph-data-placement_zh#2. 对象|III.E.05 对象]]）。用 `rados bench` 做原始写入基准测试见[[ceph-cluster-operations_zh#6. 监控、排障与基准测试|III.E.17 监控与基准测试]]。
