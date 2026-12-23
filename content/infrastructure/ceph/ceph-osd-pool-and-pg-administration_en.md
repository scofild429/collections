---
title: "III-E-18 OSDs, Pools and PGs"
permalink: ceph/ceph_osd_pool_and_pg_administration_en
---

[[ceph-osd-pool-and-pg-administration_zh|III-E-18 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

This page is a command reference for managing where Ceph keeps its data. It covers the disks (OSDs), pools and erasure coding, placement groups with their checks (scrub) and repairs, and the placement map (CRUSH), the balancer and the "disk full" limits. It ends with step-by-step checklists (**runbooks**) for a failed disk and a full cluster.

It follows sections 05–08 and two of the four runbooks of the *Ceph administration* sheet. The ideas behind these commands are explained in [[ceph-data-placement_en|III-E-05 Data Placement]] and [[ceph-failure-and-recovery_en|III-E-06 Failure and Recovery]]. Commands marked **Destroys data** have a red bar on the sheet; read them twice before running them.

![III-E-15 Ceph administration sheet, page 1: sections 05–08 and the state tables](ceph_commands.svg)

## 1. OSD lifecycle and devices

Section 05. An OSD is one program looking after one disk. up/down = is it running? · in/out = is it used for storing data?

| Command | Effect |
|---|---|
| `ceph osd tree` | The layout of machines and OSDs, with up/down, in/out, weight and disk type for each OSD |
| `ceph osd df tree` | How full each OSD and machine is, and how many PGs it has. If the %USE is uneven, check the balancer |
| `ceph osd perf` | How long writes take on each disk; one much slower than the rest means a slow disk |
| `ceph orch device ls --wide --refresh` | Disks on every machine: free to use, or why not |
| `ceph orch daemon add osd H:/dev/sdX` | Create one OSD on a disk you've checked is empty. Double-check the machine and the path |
| `ceph orch apply osd --all-available-devices` | Turn every usable disk into an OSD, now and whenever a new one appears. To stop that, add `--unmanaged=true` |
| `ceph osd ok-to-stop N` | Asks: would stopping this OSD leave any PG unable to read or write? |
| `ceph osd out N` | Stop putting data on it; its PGs move away while it keeps running. Undo with `ceph osd in N` |
| `ceph osd safe-to-destroy N` | Asks: has all its data been safely copied elsewhere? |
| `ceph orch osd rm N --replace --zap` | **Destroys data:** empty the OSD and remove it. `--replace` keeps its number for the new disk; `--zap` wipes the old disk. Follow progress with `ceph orch osd rm status` |
| `ceph orch device zap H /dev/sdX --force` | **Destroys data:** wipe the disk's LVM and partition information so it can be used again |
| `ceph osd purge N --yes-i-really-mean-it` | **Destroys data:** remove it by hand from CRUSH, the login records and the OSD map |
| `ceph osd metadata N` | Machine, disk model and paths, network addresses, version. Just where it is: `ceph osd find N` |

## 2. Pools, erasure coding and quotas

Section 06. size = how many copies · min_size = how many copies must be available to keep reading and writing.

| Command | Effect |
|---|---|
| `ceph osd pool ls detail` | Pools with size, min_size, rule, pg_num, app tag |
| `ceph osd pool create POOL` | A pool with copies; the autoscaler picks pg_num |
| `ceph osd pool application enable POOL rbd` | Label what uses the pool: `rbd`, `cephfs` or `rgw`. Without it you get the warning POOL_APP_NOT_ENABLED |
| `ceph osd pool set POOL size 3` | How many copies. **Never use size 2 with min_size 1**: one failure could then lose data |
| `ceph osd pool set POOL min_size 2` | The fewest copies that still allow reading and writing |
| `ceph osd pool get POOL all` | All settings of one pool |
| `ceph osd erasure-code-profile set PROFILE k=4 m=2` | k data pieces + m parity pieces: survives losing m, using (k+m)/k times the space. Needs k+m machines |
| `ceph osd pool create POOL erasure PROFILE` | An erasure-coded pool; k and m can never be changed afterwards |
| `ceph osd pool set POOL allow_ec_overwrites true` | Needed before RBD or CephFS data can go in an erasure-coded pool |
| `ceph osd pool autoscale-status` | The autoscaler's view: current and ideal pg_num for each pool |
| `ceph osd pool set POOL bulk true` | This pool will get big: start with many PGs |
| `ceph osd pool set POOL compression_mode aggressive` | Compress this pool's data as it's written. Choose the method with `compression_algorithm` |
| `ceph osd pool set-quota POOL max_bytes 107374182400` | A hard limit of 100 GiB; 0 removes it. Writes fail once it's reached |
| `ceph osd pool stats POOL` | The pool's current read/write and repair speeds |
| `ceph osd pool delete POOL POOL --yes-i-really-really-mean-it` | **Destroys data:** delete the pool and ALL its data. Refused unless `mon_allow_pool_delete=true` |

## 3. Placement groups: state, scrub and repair

Section 07. The goal is every PG active+clean. The states are explained in [[ceph-failure-and-recovery_en#5. Cluster, OSD and PG states|III-E-06 cluster, OSD and PG states]].

| Command | Effect |
|---|---|
| `ceph pg stat` | One-line summary of PG states |
| `ceph pg ls STATE` | PGs in a given state, e.g. degraded, remapped, inconsistent. By pool: `ceph pg ls-by-pool POOL` |
| `ceph pg dump_stuck inactive` | PGs that are stuck; also try unclean, stale, undersized, degraded |
| `ceph pg map PGID` | Which OSDs should hold one PG (up set) and which actually do (acting set) |
| `ceph pg PGID query` | Every detail of agreeing and repairing. `recovery_state` says what it's waiting for |
| `ceph osd map POOL OBJ` | Follow an object name to its PG and its OSDs |
| `ceph pg ls-by-osd N` | The PGs stored on one OSD, with their states |
| `ceph osd blocked-by` | OSDs that others are waiting for |
| `ceph pg deep-scrub PGID` | Read every copy now and compare checksums. Normally happens by itself about once a week |
| `rados list-inconsistent-obj PGID --format=json-pretty` | After a check finds an error: which object and piece is bad, and why |
| `ceph pg repair PGID` | Rebuild the bad copy from a good one. Check the disk's health (SMART, dmesg) first |
| `ceph pg force-recovery PGID` | Move one PG to the front of the repair queue |
| `ceph pg PGID list_unfound` | Objects with no readable copy anywhere, and which OSDs were asked |
| `ceph pg PGID mark_unfound_lost revert` | **Destroys data:** give up on missing objects: go back to an older version (`revert`) or forget them (`delete`). Only as a last resort |

## 4. CRUSH, balancer and capacity

Section 08. CRUSH is the formula that decides which OSDs hold each PG, based on a map of the cluster. Limits: nearfull 85 % · backfillfull 90 % · full 95 %.

| Command | Effect |
|---|---|
| `ceph osd crush tree` | The layout (buckets): root, rack, machine, OSD, with weights |
| `ceph osd crush rule dump` | For each rule: the root, what copies must be kept apart by (failure domain) and the disk type |
| `ceph osd crush class ls` | The disk types in use: hdd, ssd, nvme |
| `ceph osd crush rule create-replicated RULE default host ssd` | A new rule: root `default`, one copy per machine (`host`), SSDs only |
| `ceph osd pool set POOL crush_rule RULE` | Switch a pool to another rule. Expect a lot of data to move |
| `ceph osd crush add-bucket RACK rack` | Create a rack in the layout. Put it in place with `ceph osd crush move RACK root=default` |
| `ceph osd crush move H rack=RACK` | Put a machine under a rack. Data moves to match |
| `ceph osd crush set-device-class nvme osd.N` | Change the disk type. First run `ceph osd crush rm-device-class osd.N` |
| `ceph osd crush reweight osd.N 3.64` | The OSD's lasting weight, normally its size in TiB |
| `ceph osd reweight N 0.9` | A temporary 0–1 setting to push data off an OSD that's too full. The balancer is the better tool |
| `ceph balancer status` | Is automatic balancing on, and in which mode (upmap)? Switch it on with `ceph balancer on` |
| `ceph osd getcrushmap -o crush.bin` | Save a backup of the CRUSH map. Turn it into readable text with `crushtool -d crush.bin -o crush.txt` |
| `ceph osd dump \| grep ratio` | The current nearfull, backfillfull and full limits |
| `ceph osd set-full-ratio 0.97` | Emergencies only: allow writes again so you can delete data or add disks. Set it back afterwards |

## 5. Runbook: replace a failed OSD disk

1. Run `ceph osd tree` to find the down OSD and its machine.
2. `ceph orch osd rm N --replace --zap`
3. Run `ceph orch osd rm status` until it's gone.
4. Swap the physical disk.
5. If an OSD rule (spec) matches the new disk, osd.N is recreated by itself; otherwise run `ceph orch daemon add osd H:/dev/sdX`.
6. Run `ceph -s` until every PG is active+clean.

## 6. Runbook: cluster is running full

1. `ceph df`, `ceph osd df tree`: what exactly is full?
2. `ceph balancer status`: even out OSDs that are fuller than the others.
3. Free up space: old snapshots, pools nobody uses, `rbd trash purge POOL`.
4. Add OSDs or machines; that's the only lasting fix.
5. Writes blocked? `ceph osd set-full-ratio 0.97` for the moment.
6. Never delete PG folders or OSD files by hand.
