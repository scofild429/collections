---
title: "III-E-17 Cluster Operations"
permalink: ceph/ceph_cluster_operations_en
---

[[ceph-cluster-operations_zh|III-E-17 中文版]] · [[infrastructure/ceph/index|III-E Ceph]] · [[ceph-overview_en|III-E-01 Ceph Overview]]

This page is a command reference for looking after a Ceph cluster from day to day, where the cluster is installed and managed with **cephadm** (Ceph's own installer, which runs each service in a container). It covers checking the cluster's health, the `cephadm` tools on each machine, the monitors, managers and central settings, the machines and the services spread over them, maintenance switches and upgrades, and monitoring and speed tests. It ends with two step-by-step checklists (**runbooks**).

It follows sections 01–04, 15 and 16 and two of the four runbooks of the *Ceph administration* sheet. On the sheet, an orange bar means a command changes the cluster, and a red one means it destroys data (written **Destroys data** below). Placeholders are explained in [[ceph-overview_en#3. The three posters|III-E-01 the overview]]. Disks, pools, PGs and CRUSH have their own note: [[ceph-osd-pool-and-pg-administration_en|III-E-18 OSD, Pool and PG Administration]].

![III-E-15 Ceph administration sheet: control plane and sections 01–04 (page 1), 15–16 and runbooks (page 2)](ceph_commands.svg)

## 1. Health, status and first look

Section 01: look first, change things later.

| Command | Effect |
|---|---|
| `ceph -s` | Start here: health, how many services are running, PG states, reads/writes and repair traffic. For scripts, add `-f json` |
| `ceph health detail` | Every current health warning, with the services or PGs involved. Read it before changing anything |
| `ceph -w` | Watch the cluster log as it happens. Ctrl+C stops watching |
| `ceph df detail` | Total space, plus STORED, USED and MAX AVAIL for each pool. MAX AVAIL already allows for the copies |
| `ceph versions` | Which version each kind of service runs. Mixed versions are only normal during an upgrade |
| `ceph progress` | Progress of repairs, rebalancing and PG autoscaling |
| `ceph log last 50` | The latest cluster log lines. Channels: cluster, audit, cephadm |
| `ceph crash ls-new` | Service crashes nobody has looked at yet. `ceph crash info ID` shows where it crashed (the backtrace) |
| `ceph crash archive-all` | Mark all crashes as seen; clears the RECENT_CRASH warning |
| `ceph health mute CODE 4h` | Silence one health warning, for example OSD_NEARFULL, for a while. It comes back by itself if the problem gets worse |
| `ceph report > report.json` | A full diagnostic dump for support requests. Check it for sensitive details before sharing |
| `ceph fsid` | The cluster's unique ID: it appears in service names, data paths and CSI settings |
| `ceph time-sync-status` | How far apart the monitors' clocks are. Monitors warn above 0.05 s |

What the health and PG states mean: [[ceph-failure-and-recovery_en#5. Cluster, OSD and PG states|III-E-06 cluster, OSD and PG states]].

## 2. cephadm on the host

Section 02: setting up the first machine (bootstrap) and local tools; these act on this machine only.

| Command | Effect |
|---|---|
| `sudo cephadm bootstrap --mon-ip IP` | Create a NEW cluster on the first machine: monitor, manager, SSH key, dashboard. Never run it again to add machines |
| `sudo cephadm shell` | A container with the `ceph` command, `ceph.conf` and the admin keyring. For one command: `cephadm shell -- ceph -s` |
| `sudo cephadm ls` | Services on this machine: state, version, container image |
| `sudo cephadm logs --name osd.N` | The system log (journald) of one local service. Add `-- -f` to keep following it |
| `journalctl -u ceph-FSID@osd.N` | The same log straight from systemd; services are named `ceph-FSID@TYPE.ID` |
| `sudo systemctl restart ceph-FSID@osd.N` | Restart a local service when the orchestrator isn't working |
| `sudo cephadm enter --name osd.N` | Open a shell inside a running service's container, for example to use `ceph daemon` admin-socket commands |
| `sudo cephadm ceph-volume lvm list` | Which logical volumes and physical disks sit behind each OSD on this machine |
| `sudo cephadm check-host` | Check what the machine needs: container engine, LVM, time sync, hostname |
| `sudo cephadm install ceph-common` | Install the `ceph`, `rbd` and `mount.ceph` tools directly on the machine. First run `cephadm add-repo --release NAME` |
| `sudo cephadm adopt --style legacy --name mon.H` | Move a service that was installed the old way (from packages) into a cephadm container |
| `sudo cephadm rm-cluster --fsid FSID --force --zap-osds` | **Destroys data:** wipe every service and ALL data of that cluster on this machine. There's no undo |

## 3. MON, MGR and central configuration

Section 03. The monitors must form a **quorum**, which means more than half of them agree. The managers (MGR) run add-on modules, and the central settings database holds the configuration for every service.

| Command | Effect |
|---|---|
| `ceph mon stat` | Monitors, which one leads, and the quorum, in one line. Run 3 or 5 monitors so a majority survives one failing |
| `ceph mon dump` | The monitor map: names, v1/v2 addresses, version number (epoch). Election details: `ceph quorum_status` |
| `ceph mon ok-to-stop H` | Would the quorum survive stopping this monitor? With cephadm, monitors are named after their machines |
| `ceph mgr fail` | Hand over to a spare manager. Often unsticks a frozen orchestrator or dashboard |
| `ceph mgr module enable MODULE` | Switch on a manager module, for example `snap_schedule`. `ceph mgr module ls` lists them all |
| `ceph mgr services` | Web addresses the modules offer: dashboard, Prometheus exporter |
| `ceph config dump` | Settings changed from the default in the central database (not every value in use) |
| `ceph config get WHO OPTION` | The value for a scope: `global`, `osd`, `osd.3`, `client.rgw` … |
| `ceph config show osd.N` | What a running service actually uses, and where each value comes from |
| `ceph config set WHO OPTION VALUE` | Save a setting for good; masks narrow it down: `osd/class:ssd`, `osd/host:H`. Undo with `ceph config rm WHO OPTION` |
| `ceph config help OPTION` | Explains a setting: type, default, and whether it can change while running |
| `ceph config log 10` | History of changes; undo one with `ceph config reset NUM` |
| `ceph tell osd.N config set OPTION VALUE` | A temporary change on one running service; gone when it restarts |

## 4. Hosts and orchestrated services

Section 04: you describe what you want (a **spec**: which services, on which machines), and cephadm keeps adjusting the cluster until it matches.

| Command | Effect |
|---|---|
| `ceph orch status` | Is the orchestrator (cephadm) working? Watch what it's doing with `ceph -W cephadm` |
| `ceph orch host ls` | Machines it knows about: address, labels, status |
| `ceph cephadm get-pub-key > ceph.pub` | Save the cluster's SSH key to a file. Then `ssh-copy-id -f -i ceph.pub root@H` |
| `ceph orch host add H IP` | Add a machine that's been prepared: SSH key, container engine, time sync |
| `ceph orch host label add H LABEL` | Labels decide what runs where. `_admin` also gets `ceph.conf` and the admin keyring |
| `ceph orch ls` | Services: where they should run vs. what's actually running. `--export` prints every spec as YAML |
| `ceph orch ps --hostname H` | Single services: status, version, memory. Or filter with `--daemon-type osd` |
| `ceph orch apply -i spec.yaml --dry-run` | Preview a spec; leave out `--dry-run` to apply it |
| `ceph orch apply mon --placement="H1,H2,H3"` | Say where a service runs. Also works with a count (`"3"`) or `label:mon` |
| `ceph orch daemon restart osd.N` | Restart one service instance. A whole service: `ceph orch restart SERVICE` |
| `ceph orch host maintenance enter H` | Stop everything on the machine and set noout for it. Afterwards: `… maintenance exit H` |
| `ceph orch host drain H` | Move everything off the machine; its OSDs are emptied and removed. Then `ceph orch host rm H` |
| `ceph orch rm SERVICE` | Delete a service and its running copies (OSDs aren't touched) |

## 5. Maintenance flags, recovery and upgrades

Section 15: switch the flag on, do the work, switch it off again.

| Command | Effect |
|---|---|
| `ceph osd set noout` | Stopped OSDs aren't taken out, so no data gets moved during short work. Undo with `ceph osd unset noout` |
| `ceph osd set-group noout H` | The same for just one machine, OSD or CRUSH bucket. Undo with `ceph osd unset-group noout H` |
| `ceph osd set norebalance` | Pause data moving around. Related: `nobackfill`, `norecover`. `pause` stops ALL reading and writing |
| `ceph osd set noscrub` | Pause the regular checks (scrubbing) during heavy load or repairs. Deep checks: `nodeep-scrub` |
| `ceph osd dump \| grep flags` | Flags currently set for the whole cluster (also shown in `ceph -s`) |
| `ceph config set osd osd_mclock_profile high_recovery_ops` | Give repairs priority over normal traffic. Default `balanced`; there's also `high_client_ops` |
| `ceph config set osd osd_scrub_begin_hour 22` | Only scrub at night, together with `osd_scrub_end_hour` |
| `ceph orch host ok-to-stop H` | Would stopping this machine make any PG unavailable? |
| `ceph orch upgrade check --ceph-version VERSION` | Can the new image be downloaded, and which services would change? |
| `ceph orch upgrade start --ceph-version VERSION` | Upgrade one service at a time, in a safe order: MGR, MON, OSD, MDS, RGW. Each waits until it's safe to stop |
| `ceph orch upgrade status` | Target version, progress and what's left. More detail: `ceph -W cephadm` |
| `ceph orch upgrade pause` | Pause it; carry on with `resume`, cancel with `stop` |
| `ceph orch ls --export > specs.yaml` | Back up all service specs. Keep it with `ceph config dump` and the CRUSH map |

Why `noout` matters: [[ceph-failure-and-recovery_en#1. The timeline of a failure|III-E-06 the timeline of a failure]].

## 6. Monitoring, troubleshooting and benchmarks

Section 16: measure before you change settings.

| Command | Effect |
|---|---|
| `ceph osd status` | For each OSD: machine, space used, current operations, state |
| `ceph device ls` | Disks, the services using them and how long they're expected to last. Disk health (SMART): `ceph device get-health-metrics DEVID` |
| `ceph tell osd.N dump_ops_in_flight` | Requests stuck inside an OSD right now: the first place to look for SLOW_OPS. Earlier ones: `dump_historic_ops` |
| `ceph tell osd.N config set debug_osd 10` | More detailed logging on one service. Set it back (default 1/5) afterwards |
| `ceph config set global log_to_file true` | cephadm logs to journald; this also writes log files under `/var/log/ceph` |
| `ceph orch apply prometheus` | The monitoring tools; also grafana, alertmanager, node-exporter. Bootstrap installs them |
| `ceph tell osd.N bench` | Write test straight to one OSD (1 GiB). Compare OSDs to find a slow disk; it adds load |
| `rados bench -p POOL 30 write --no-cleanup` | 30-second write speed test. Then test reads with `rados bench -p POOL 30 seq`. Only on test pools |
| `rados -p POOL cleanup` | Remove the test objects afterwards |
| `rbd bench --io-type write POOL/IMG --io-total 1G` | Speed test through librbd. It overwrites data, so use a throwaway image |
| `ceph tell osd.N compact` | Tidy up the OSD's internal database (RocksDB) while it runs; can help an OSD slowed down by deleting lots of data |
| `ceph-bluestore-tool fsck --path /var/lib/ceph/osd/ceph-N` | Check a STOPPED OSD. Run it inside `cephadm shell --name osd.N` |

## 7. Runbook: patch or reboot one host

1. `ceph -s` must show HEALTH_OK before you start.
2. `ceph orch host ok-to-stop H`
3. `ceph orch host maintenance enter H`
4. Install the updates, reboot, then check the clock sync and network.
5. `ceph orch host maintenance exit H`
6. Wait until every PG is active+clean, then move on to the next machine.

## 8. Runbook: upgrade Ceph with cephadm

1. Make sure `ceph -s` shows HEALTH_OK, and read the release notes.
2. `ceph orch upgrade check --ceph-version X.Y.Z`
3. `ceph orch upgrade start --ceph-version X.Y.Z`
4. Follow it with `ceph orch upgrade status`.
5. `ceph versions`: every service should now be on the new version.
6. `ceph health detail`: deal with any new warnings.
