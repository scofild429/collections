---
title: "III.E.06 Ceph Failure and Recovery"
permalink: ceph/ceph_failure_and_recovery_en
---

[[ceph-failure-and-recovery_zh|III.E.06 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

When a disk or a host fails, Ceph keeps serving I/O from the remaining copies and rebuilds the missing ones elsewhere. All repair work is done per placement group, at the RADOS level. This note explains the timeline of a failure, how many copies a PG needs, why one failed host affects only its own PGs, what each kind of event repairs, and what the cluster, OSD and PG states mean. It follows panels ④ and ⑥ of the *Ceph at a glance* poster and the state tables of the *Ceph administration* sheet. The placement concepts (PG, CRUSH, size, min_size) are in [[ceph-data-placement_en|III.E.05 Data Placement]].

![III.E.02 Ceph at a glance, panel ④: one host down, only its PGs are affected](ceph_structure.svg)

## 1. The timeline of a failure

Panel ⑥ (page 2 of `ceph_structure.pdf`):

```mermaid
flowchart LR
    A["OSD / host goes down"] --> B["PGs degraded: I/O continues"] --> C["after 10 min: marked out"] --> D["backfill: copies rebuilt elsewhere"]
```

The 10 minutes are `mon_osd_down_out_interval` (600 s): a down OSD stays *in* the data placement for that long, so a quick reboot does not trigger a full rebuild. Behind the scenes: PG peering → authoritative history → recovery / backfill.

## 2. Copies left and PG state

For a pool with size 3 and min_size 2:

| Copies left | PG state | Effect |
|---:|---|---|
| 3 | active+clean | normal |
| 2 | active+degraded | I/O works, copy rebuilt |
| 1 | inactive | I/O to this PG blocks |
| 0 | down / incomplete | data in this PG lost |

## 3. One host down: only its PGs are affected

Panel ④: size 3, failure domain = host, and host B (osd.3, osd.4) fails. Of the five PGs drawn, PG 2.0a, 2.0c and 5.1d had a copy on host B and become **degraded · I/O OK**; PG 2.0b and 5.1c had none and stay **active+clean**.

Each PG keeps at most one copy per host, so host B down leaves 2 of 3 copies: those PGs run **active+degraded** and clients keep working. All others are untouched. After about 10 minutes the lost copies are rebuilt on hosts A, C or D.

## 4. What gets repaired or moved

| Event | What gets repaired / moved |
|---|---|
| Scrub / read error | just that one object |
| OSD down briefly | only objects changed meanwhile (recovery) |
| OSD out / dead | its PGs, on other OSDs: real data only |
| OSD added, CRUSH change | whole PGs move (backfill = rebalance) |

## 5. Cluster, OSD and PG states

From the *Ceph administration* sheet, page 1:

| Cluster and OSD | Meaning |
|---|---|
| `HEALTH_WARN` | degraded or at risk, but I/O still works |
| `HEALTH_ERR` | data is unavailable or in danger: act now |
| up / down | the OSD daemon is running and reachable, or not |
| in / out | the OSD takes part in data placement, or not |
| nearfull / full | 85 % of an OSD warns; 95 % blocks every write |
| noout | flag: down OSDs stay in; nothing rebalances |

| PG healthy or moving | Meaning |
|---|---|
| active | the PG serves client I/O |
| clean | all replicas exist and sit on the right OSDs |
| peering | OSDs agree on PG contents; I/O waits briefly |
| degraded | some replicas are missing; I/O continues |
| undersized | fewer replicas than the pool size |
| remapped | acting set ≠ CRUSH target; data is moving |

| PG recovering or damaged | Meaning |
|---|---|
| backfilling | copying the whole PG to a new or returned OSD |
| recovering | replaying recent writes to a stale replica |
| backfill_toofull | target OSD is too full: add or free space |
| inconsistent | scrub found replicas that differ: repair |
| stale | no OSD reports the PG; its holders may be down |
| incomplete / down | needed OSDs are missing: bring them back |

The goal is every PG **active+clean**. The commands that list, query and repair PGs are in [[ceph-osd-pool-and-pg-administration_en#3. Placement groups: state, scrub and repair|III.E.18 PG administration]].

## 6. Design rules

- **Maintenance:** `ceph osd set noout` → no rebuild during a reboot ([[ceph-cluster-operations_en#5. Maintenance flags, recovery and upgrades|III.E.17 maintenance flags]]).
- Have **more hosts than size** (≥ 4 for size 3, > k+m for EC), so a failed host's copies have somewhere to go.
- **Pool** settings = *what* to protect. **OSD / cluster** settings = *how fast* to repair.
- Many OSDs rebuild in parallel → much faster than a RAID rebuild.
