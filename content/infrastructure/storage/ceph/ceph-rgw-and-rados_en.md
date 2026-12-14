---
title: "III.E.13 Ceph RGW and Raw RADOS"
permalink: ceph/ceph_rgw_and_rados_en
---

[[ceph-rgw-and-rados_zh|III.E.13 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

RGW (the RADOS Gateway) offers S3 and Swift object storage over HTTP. Its daemons are stateless gateways in front of RADOS pools, and its users are S3 users with access keys, **not** CephX identities. This note covers deploying gateways, managing S3 users, keys, quotas and buckets, multisite replication, and the `rados` tool for raw objects. It follows section 13 of the *Ceph administration* sheet.

![III.E.15 Ceph administration sheet, section 13: RGW / S3 gateway and raw RADOS](ceph_commands.svg)

## 1. What RGW is

- **Stateless HTTP gateways** in front of RADOS pools. The RGW daemon uses librados; external S3 clients talk HTTPS to RGW and never contact the MON.
- **Buckets and users live in the pools of a zone** (for example a bucket data pool such as `rgw.buckets.data`).
- **Multisite:** realm, then zonegroup, then zone; zones replicate to each other.
- **Users:** RGW users + S3 keys, for object storage only. They are one of Ceph's three identity systems, separate from CephX and from dashboard users ([[ceph-overview_en#1. One cluster, three front ends|III.E.01 three front ends]]).

```mermaid
flowchart LR
    A["S3 / Swift application"] -->|HTTPS| LB["load balancer (ingress)"]
    LB --> G1["RGW daemon"]
    LB --> G2["RGW daemon"]
    G1 -->|librados| P["RADOS pools of the zone"]
    G2 -->|librados| P
```

## 2. Gateways, users, keys and quotas

| Command | Effect |
|---|---|
| `ceph orch apply rgw NAME --placement="2" --port=8080` | Deploy two S3 gateway daemons. Front them with a load balancer (ingress service) |
| `radosgw-admin user create --uid=USER --display-name="NAME"` | New S3 user; the output holds its access and secret key |
| `radosgw-admin user info --uid=USER` | Keys, caps, quotas. Treat the output as secret |
| `radosgw-admin key create --uid=USER --gen-access-key --gen-secret` | Add a fresh S3 key pair, e.g. for rotation. Remove the old one: `key rm` |
| `radosgw-admin quota set --uid=USER --quota-scope=user --max-size=100G` | User quota. Switch it on with `quota enable` and the same scope |
| `radosgw-admin user suspend --uid=USER` | Block access, keep the data. Undo: `user enable` |

## 3. Buckets and garbage collection

| Command | Effect |
|---|---|
| `radosgw-admin bucket list` | All buckets; `--uid=USER` limits it to one owner |
| `radosgw-admin bucket stats --bucket=BUCKET` | Owner, usage, object count and index shards of one bucket |
| `radosgw-admin bucket limit check` | Objects per index shard; flags over-full buckets |
| `radosgw-admin bucket rm --bucket=BUCKET --purge-objects` | **Destroys data:** delete a bucket together with every object in it |
| `radosgw-admin gc list --include-all` | Deleted S3 data still waiting for garbage collection (why space returns late) |

## 4. Multisite

| Command | Effect |
|---|---|
| `radosgw-admin sync status` | Multisite replication state against the peer zones |
| `radosgw-admin period update --commit` | Publish realm, zonegroup or zone changes to all gateways |

## 5. Raw RADOS objects

| Command | Effect |
|---|---|
| `rados -p POOL ls` | Raw object names, not files. Totals: `rados df` |
| `rados -p POOL put OBJ FILE` | Write a raw object; `get` reads one back. **Test pools only, never RBD, CephFS or RGW pools** |

RADOS objects are the unit every front end is built on ([[ceph-data-placement_en#2. Objects|III.E.05 objects]]). Raw write benchmarks with `rados bench` are in [[ceph-cluster-operations_en#6. Monitoring, troubleshooting and benchmarks|III.E.17 monitoring and benchmarks]].
