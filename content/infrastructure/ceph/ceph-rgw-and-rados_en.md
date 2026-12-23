---
title: "III-E-13 RGW and RADOS"
permalink: ceph/ceph_rgw_and_rados_en
---

[[ceph-rgw-and-rados_zh|III-E-13 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

**Object storage** keeps files as whole objects in "buckets" that programs reach over the web, the way Amazon S3 works. **RGW** (the RADOS Gateway) gives a Ceph cluster that kind of S3 (and Swift) storage over HTTP. Its programs are simple gateways that remember nothing themselves: all data lives in Ceph's storage pools (RADOS). Its users are S3 users with access keys, **not** CephX identities.

This page covers setting up gateways, managing S3 users, keys, quotas and buckets, copying data between sites (multisite) and the `rados` tool for raw objects. It follows section 13 of the *Ceph administration* sheet.

![III-E-15 Ceph administration sheet, section 13: RGW / S3 gateway and raw RADOS](ceph_commands.svg)

## 1. What RGW is

- **Web gateways that keep no state of their own**, in front of RADOS pools. The RGW program uses librados; S3 clients outside the cluster talk HTTPS to RGW and never contact the monitors (MON).
- **Buckets and users are stored in the pools of a zone** (for example a data pool such as `rgw.buckets.data`).
- **Multisite:** a realm contains zonegroups, which contain zones; zones copy their data to each other.
- **Users:** RGW users with S3 keys, only for object storage. They are one of Ceph's three identity systems, separate from CephX and from dashboard users ([[ceph-overview_en#1. One cluster, three front ends|III-E-01 three front ends]]).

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
| `ceph orch apply rgw NAME --placement="2" --port=8080` | Start two S3 gateways. Put a load balancer (ingress service) in front of them |
| `radosgw-admin user create --uid=USER --display-name="NAME"` | New S3 user; the output shows its access key and secret key |
| `radosgw-admin user info --uid=USER` | Keys, permissions, quotas. Treat the output as secret |
| `radosgw-admin key create --uid=USER --gen-access-key --gen-secret` | Add a new S3 key pair, for example to replace an old one. Remove the old one with `key rm` |
| `radosgw-admin quota set --uid=USER --quota-scope=user --max-size=100G` | Set a space limit for a user. Switch it on with `quota enable` and the same scope |
| `radosgw-admin user suspend --uid=USER` | Block access but keep the data. Undo with `user enable` |

## 3. Buckets and garbage collection

| Command | Effect |
|---|---|
| `radosgw-admin bucket list` | All buckets; `--uid=USER` shows only one owner's |
| `radosgw-admin bucket stats --bucket=BUCKET` | One bucket's owner, space used, number of objects and index shards |
| `radosgw-admin bucket limit check` | Objects per index shard; warns about buckets that are too full |
| `radosgw-admin bucket rm --bucket=BUCKET --purge-objects` | **Destroys data:** deletes a bucket and every object in it |
| `radosgw-admin gc list --include-all` | Deleted S3 data still waiting to be cleaned up (**garbage collection**), which is why freed space shows up late |

## 4. Multisite

| Command | Effect |
|---|---|
| `radosgw-admin sync status` | How far copying to and from the other zones has got |
| `radosgw-admin period update --commit` | Send changes to the realm, zonegroup or zone to every gateway |

## 5. Raw RADOS objects

| Command | Effect |
|---|---|
| `rados -p POOL ls` | The names of raw objects (not files). Totals: `rados df` |
| `rados -p POOL put OBJ FILE` | Write a raw object; `get` reads one back. **Only in test pools, never in RBD, CephFS or RGW pools** |

RADOS objects are the basic pieces that all of Ceph's storage types are built from ([[ceph-data-placement_en#2. Objects|III-E-05 objects]]). Raw write benchmarks with `rados bench` are in [[ceph-cluster-operations_en#6. Monitoring, troubleshooting and benchmarks|III-E-17 monitoring and benchmarks]].
