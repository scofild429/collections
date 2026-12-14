---
title: "III.E.18 Ceph OSD, Pool and PG Administration"
permalink: ceph/ceph_osd_pool_and_pg_administration_en
---

[[ceph-osd-pool-and-pg-administration_zh|III.E.18 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

The commands that manage where data lives: OSDs and their disks, pools and erasure coding, placement groups with scrub and repair, and the CRUSH map, balancer and capacity thresholds, plus the runbooks for a failed disk and a full cluster. It follows sections 05–08 and two of the four runbooks of the *Ceph administration* sheet. The concepts behind these commands are in [[ceph-data-placement_en|III.E.05 Data Placement]] and [[ceph-failure-and-recovery_en|III.E.06 Failure and Recovery]]; commands marked **Destroys data** carry a red bar on the sheet.

![III.E.15 Ceph administration sheet, page 1: sections 05–08 and the state tables](ceph_commands.svg)

## 1. OSD lifecycle and devices

Section 05. up/down = running · in/out = holds data.

| Command | Effect |
|---|---|
| `ceph osd tree` | CRUSH hierarchy with up/down, in/out, weight and device class per OSD |
| `ceph osd df tree` | Utilisation, variance and PG count per OSD and host. Uneven %USE: check the balancer |
| `ceph osd perf` | Commit/apply latency; an outlier means a slow disk |
| `ceph orch device ls --wide --refresh` | Disks on all hosts: available, or why rejected |
| `ceph orch daemon add osd H:/dev/sdX` | Create one OSD on a verified, empty disk. Double-check host and path |
| `ceph orch apply osd --all-available-devices` | Turn every eligible disk into an OSD, now and whenever one appears. Stop it: add `--unmanaged=true` |
| `ceph osd ok-to-stop N` | Would stopping this OSD leave any PG unable to serve I/O? |
| `ceph osd out N` | Stop placing data on it; PGs migrate away while it keeps running. Reverse: `ceph osd in N` |
| `ceph osd safe-to-destroy N` | Is all its data safely recovered elsewhere? |
| `ceph orch osd rm N --replace --zap` | **Destroys data:** drain and remove. `--replace` keeps the ID for the new disk; `--zap` wipes the old one. Watch: `ceph orch osd rm status` |
| `ceph orch device zap H /dev/sdX --force` | **Destroys data:** wipe LVM and partition data so the disk can be reused |
| `ceph osd purge N --yes-i-really-mean-it` | **Destroys data:** manual removal from CRUSH, auth and the OSD map |
| `ceph osd metadata N` | Host, device model and paths, network addresses, version. Location only: `ceph osd find N` |

## 2. Pools, erasure coding and quotas

Section 06. size = copies · min_size = copies needed for I/O.

| Command | Effect |
|---|---|
| `ceph osd pool ls detail` | Pools with size, min_size, rule, pg_num, app tag |
| `ceph osd pool create POOL` | Replicated pool; the autoscaler picks pg_num |
| `ceph osd pool application enable POOL rbd` | Tag what uses the pool: `rbd`, `cephfs` or `rgw`. Otherwise: POOL_APP_NOT_ENABLED |
| `ceph osd pool set POOL size 3` | Number of replicas. **Never run size 2 with min_size 1** |
| `ceph osd pool set POOL min_size 2` | Fewest replicas that still accept I/O |
| `ceph osd pool get POOL all` | All settings of one pool |
| `ceph osd erasure-code-profile set PROFILE k=4 m=2` | k data + m coding chunks: survives m failures at (k+m)/k space cost. Needs k+m hosts |
| `ceph osd pool create POOL erasure PROFILE` | Erasure-coded pool; k and m are fixed for good |
| `ceph osd pool set POOL allow_ec_overwrites true` | Required before RBD or CephFS data can live on an EC pool |
| `ceph osd pool autoscale-status` | Autoscaler view: current and ideal pg_num per pool |
| `ceph osd pool set POOL bulk true` | Pool will grow large: start with many PGs |
| `ceph osd pool set POOL compression_mode aggressive` | Inline BlueStore compression for this pool. Algorithm: `compression_algorithm` |
| `ceph osd pool set-quota POOL max_bytes 107374182400` | Hard cap of 100 GiB; 0 removes it. Writes fail once it is reached |
| `ceph osd pool stats POOL` | Client I/O and recovery rates of a pool right now |
| `ceph osd pool delete POOL POOL --yes-i-really-really-mean-it` | **Destroys data:** destroy the pool and ALL its data. Blocked unless `mon_allow_pool_delete=true` |

## 3. Placement groups: state, scrub and repair

Section 07. Goal: every PG active+clean. The states are explained in [[ceph-failure-and-recovery_en#5. Cluster, OSD and PG states|III.E.06 cluster, OSD and PG states]].

| Command | Effect |
|---|---|
| `ceph pg stat` | One-line summary of PG states |
| `ceph pg ls STATE` | PGs in a given state, e.g. degraded, remapped, inconsistent. By pool: `ceph pg ls-by-pool POOL` |
| `ceph pg dump_stuck inactive` | Stuck PGs; also: unclean, stale, undersized, degraded |
| `ceph pg map PGID` | Up set and acting set of OSDs for one PG |
| `ceph pg PGID query` | Full peering and recovery detail. `recovery_state` says what it is waiting for |
| `ceph osd map POOL OBJ` | Trace an object name to its PG and its OSDs |
| `ceph pg ls-by-osd N` | PGs stored on one OSD, with their states |
| `ceph osd blocked-by` | OSDs that others wait for to finish peering |
| `ceph pg deep-scrub PGID` | Read and checksum every replica now. Normally runs by itself about weekly |
| `rados list-inconsistent-obj PGID --format=json-pretty` | After a scrub error: which object and shard is bad, and why |
| `ceph pg repair PGID` | Rebuild the bad copy from an authoritative one. Check the disk (SMART, dmesg) first |
| `ceph pg force-recovery PGID` | Move one PG to the front of the recovery queue |
| `ceph pg PGID list_unfound` | Objects with no readable copy, and the OSDs probed |
| `ceph pg PGID mark_unfound_lost revert` | **Destroys data:** give up on unfound objects: roll back (`revert`) or forget (`delete`). Last resort |

## 4. CRUSH, balancer and capacity

Section 08. Thresholds: nearfull 85 % · backfillfull 90 % · full 95 %.

| Command | Effect |
|---|---|
| `ceph osd crush tree` | Buckets: root, rack, host, OSD, with weights |
| `ceph osd crush rule dump` | Per rule: root, failure domain, device class |
| `ceph osd crush class ls` | Device classes in use: hdd, ssd, nvme |
| `ceph osd crush rule create-replicated RULE default host ssd` | New rule: root `default`, failure domain `host`, SSD class only |
| `ceph osd pool set POOL crush_rule RULE` | Move a pool to another rule. Expect a large data migration |
| `ceph osd crush add-bucket RACK rack` | Create a rack bucket. Place it: `ceph osd crush move RACK root=default` |
| `ceph osd crush move H rack=RACK` | Put a host under a rack. Data moves to match |
| `ceph osd crush set-device-class nvme osd.N` | Change the device class. First: `ceph osd crush rm-device-class osd.N` |
| `ceph osd crush reweight osd.N 3.64` | Permanent CRUSH weight, normally the size in TiB |
| `ceph osd reweight N 0.9` | Temporary 0–1 override to push data off an overfull OSD. The balancer is the better tool |
| `ceph balancer status` | Is automatic balancing on, and in which mode (upmap)? Enable: `ceph balancer on` |
| `ceph osd getcrushmap -o crush.bin` | Binary CRUSH map backup. Decompile: `crushtool -d crush.bin -o crush.txt` |
| `ceph osd dump \| grep ratio` | Current nearfull, backfillfull and full thresholds |
| `ceph osd set-full-ratio 0.97` | Emergency only: regain writes so you can delete data or add capacity. Set it back afterwards |

## 5. Runbook: replace a failed OSD disk

1. `ceph osd tree` to find the down OSD and its host.
2. `ceph orch osd rm N --replace --zap`
3. `ceph orch osd rm status` until it has gone.
4. Swap the physical disk.
5. A matching OSD spec recreates osd.N; otherwise `ceph orch daemon add osd H:/dev/sdX`.
6. `ceph -s` until every PG is active+clean.

## 6. Runbook: cluster is running full

1. `ceph df`, `ceph osd df tree`: what is full?
2. `ceph balancer status`: even out lopsided OSDs.
3. Free space: old snapshots, unused pools, `rbd trash purge POOL`.
4. Add OSDs or hosts; it is the only lasting fix.
5. Blocked? `ceph osd set-full-ratio 0.97` for now.
6. Never delete PG directories or OSD files by hand.
