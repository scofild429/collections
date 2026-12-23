---
title: "III-E-06 Failure Recovery"
permalink: ceph/ceph_failure_and_recovery_en
---

[[ceph-failure-and-recovery_zh|III-E-06 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

Ceph keeps several copies of your data on different machines. When a disk or a whole machine dies, Ceph keeps reading and writing from the copies that are left, and quietly makes new copies elsewhere. All repair work happens one **placement group** (PG, a bucket of objects) at a time.

This page explains what happens over time after a failure, how many copies a PG needs to keep working, why one failed machine only affects its own PGs, what each kind of event repairs and what the cluster, OSD and PG states mean. It follows panels ④ and ⑥ of the *Ceph at a glance* poster and the state tables of the *Ceph administration* sheet. The placement concepts (PG, CRUSH, size, min_size) are in [[ceph-data-placement_en|III-E-05 Data Placement]].

![III-E-02 Ceph at a glance, panel ④: one host down, only its PGs are affected](ceph_structure.svg)

## 1. The timeline of a failure

Panel ⑥ (page 2 of `ceph_structure.pdf`):

```mermaid
flowchart LR
    A["OSD / host goes down"] --> B["PGs degraded: I/O continues"] --> C["after 10 min: marked out"] --> D["backfill: copies rebuilt elsewhere"]
```

The 10 minutes come from `mon_osd_down_out_interval` (600 s). A stopped disk (OSD) is still counted *in* for that long, so a quick reboot doesn't set off a full rebuild. Behind the scenes, the remaining copies compare notes (**peering**), agree on the latest version, then copy what's missing (recovery or backfill).

## 2. Copies left and PG state

For a pool with size 3 and min_size 2:

| Copies left | PG state | Effect |
|---:|---|---|
| 3 | active+clean | normal |
| 2 | active+degraded | Reading and writing work; the missing copy is rebuilt |
| 1 | inactive | Reading and writing in this PG stop until a copy returns |
| 0 | down / incomplete | Nothing in this PG can be reached. The data is lost only if none of its OSDs can be brought back |

## 3. One host down: only its PGs are affected

Panel ④: three copies (size 3), never two on the same machine (failure domain = host), and machine B (osd.3, osd.4) fails. Of the five PGs drawn, PG 2.0a, 2.0c and 5.1d had a copy on machine B and become **degraded · I/O OK**; PG 2.0b and 5.1c had none there and stay **active+clean**.

Each PG has at most one copy per machine, so losing machine B leaves 2 of 3 copies. Those PGs run **active+degraded** and users don't notice. All the others aren't affected at all. After about 10 minutes, the lost copies are rebuilt on machines A, C or D.

## 4. What gets repaired or moved

| Event | What gets repaired / moved |
|---|---|
| A regular check (scrub) or read finds an error | just that one object |
| A disk (OSD) is down for a short while | only the objects that changed in the meantime (recovery) |
| A disk is out or dead | all its PGs, rebuilt on other disks; only real data is copied |
| A disk is added, or the placement rules change | whole PGs move (backfill = rebalancing) |

## 5. Cluster, OSD and PG states

From the *Ceph administration* sheet, page 1:

| Cluster and OSD | Meaning |
|---|---|
| `HEALTH_WARN` | something is degraded or at risk, but reading and writing still work |
| `HEALTH_ERR` | data can't be reached or is in danger: act now |
| up / down | the OSD program is running and reachable, or not |
| in / out | the OSD is used for storing data, or not |
| nearfull / full | a warning at 85 % full; at 95 % every write is blocked |
| noout | a switch: stopped OSDs stay "in", so nothing gets moved |

| PG healthy or moving | Meaning |
|---|---|
| active | the PG handles reads and writes |
| clean | every copy exists and is on the right OSD |
| peering | the OSDs are agreeing on what the PG holds; reads and writes wait briefly |
| degraded | some copies are missing; reading and writing carry on |
| undersized | fewer copies than the pool asks for |
| remapped | the PG isn't where the placement rules (CRUSH) want it yet; data is moving |

| PG recovering or damaged | Meaning |
|---|---|
| backfilling | copying the whole PG to a new or returning OSD |
| recovering | bringing an out-of-date copy up to date with recent writes |
| backfill_toofull | the target OSD is too full: add disks or free up space |
| inconsistent | a check found copies that don't match: repair it |
| stale | no OSD reports on the PG; the ones holding it may be down |
| incomplete / down | OSDs it needs are missing: bring them back |

The goal is for every PG to be **active+clean**. The commands that list, query and repair PGs are in [[ceph-osd-pool-and-pg-administration_en#3. Placement groups: state, scrub and repair|III-E-18 PG administration]].

## 6. Design rules

- **Before maintenance:** `ceph osd set noout`, so a reboot doesn't trigger a rebuild ([[ceph-cluster-operations_en#5. Maintenance flags, recovery and upgrades|III-E-17 maintenance flags]]).
- Have **more machines than copies** (at least 4 for size 3, more than k+m for erasure coding), so a failed machine's copies have somewhere to go.
- **Pool** settings decide *what* to protect. **OSD and cluster** settings decide *how fast* to repair.
- Many OSDs rebuild at the same time, so it's much faster than rebuilding a RAID array.
