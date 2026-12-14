---
title: "III.E.17 Ceph Cluster Operations"
permalink: ceph/ceph_cluster_operations_en
---

[[ceph-cluster-operations_zh|III.E.17 中文版]] · [[infrastructure/storage/ceph/index|III.E.00 Ceph]] · [[ceph-overview_en|III.E.01 Ceph Overview]]

Day-to-day running of a cephadm-managed cluster: reading its health, the host-local `cephadm` tools, the monitors, managers and central configuration, hosts and orchestrated services, maintenance flags and upgrades, and monitoring and benchmarks, plus two runbooks. It follows sections 01–04, 15 and 16 and two of the four runbooks of the *Ceph administration* sheet. Each command is marked on the sheet: an orange bar = changes cluster state, a red one = destroys data (written **Destroys data** below). Placeholders are explained in [[ceph-overview_en#3. The three posters|III.E.01 the overview]]. Disks, pools, PGs and CRUSH have their own note: [[ceph-osd-pool-and-pg-administration_en|III.E.18 OSD, Pool and PG Administration]].

![III.E.15 Ceph administration sheet: control plane and sections 01–04 (page 1), 15–16 and runbooks (page 2)](ceph_commands.svg)

## 1. Health, status and first look

Section 01: read first, change later.

| Command | Effect |
|---|---|
| `ceph -s` | Start here: health, daemon counts, PG states, client and recovery I/O. Scripts: add `-f json` |
| `ceph health detail` | Every active health check with the daemons or PGs involved. Read it before changing anything |
| `ceph -w` | Follow the cluster log live. Ctrl+C stops watching |
| `ceph df detail` | Raw capacity plus per-pool STORED, USED and MAX AVAIL. MAX AVAIL already accounts for replication |
| `ceph versions` | Release run by each daemon type. Mixed versions are normal only mid-upgrade |
| `ceph progress` | Progress of recovery, rebalancing and PG-autoscaling events |
| `ceph log last 50` | Latest cluster-log lines. Channels: cluster, audit, cephadm |
| `ceph crash ls-new` | Daemon crashes nobody has acknowledged yet. `ceph crash info ID` shows the backtrace |
| `ceph crash archive-all` | Acknowledge all crashes; clears the RECENT_CRASH warning |
| `ceph health mute CODE 4h` | Silence one health code, e.g. OSD_NEARFULL, for a while. Unmutes itself if the problem grows |
| `ceph report > report.json` | Full diagnostic dump for support cases. Check for sensitive details before sharing |
| `ceph fsid` | Cluster UUID: in unit names, data paths and CSI configs |
| `ceph time-sync-status` | Clock offsets between monitors. MONs warn above 0.05 s |

What the health and PG states mean: [[ceph-failure-and-recovery_en#5. Cluster, OSD and PG states|III.E.06 cluster, OSD and PG states]].

## 2. cephadm on the host

Section 02: bootstrap and local tools; they act on this host only.

| Command | Effect |
|---|---|
| `sudo cephadm bootstrap --mon-ip IP` | Create a NEW cluster on the first host: MON, MGR, SSH key, dashboard. Never rerun it to add hosts |
| `sudo cephadm shell` | Container with the Ceph CLI, `ceph.conf` and the admin keyring. One-off: `cephadm shell -- ceph -s` |
| `sudo cephadm ls` | Daemons on this host: state, version, image |
| `sudo cephadm logs --name osd.N` | journald log of one local daemon. Add `-- -f` to follow it |
| `journalctl -u ceph-FSID@osd.N` | The same log straight from systemd; units are named `ceph-FSID@TYPE.ID` |
| `sudo systemctl restart ceph-FSID@osd.N` | Restart a local daemon when the orchestrator is down |
| `sudo cephadm enter --name osd.N` | Shell inside a running daemon's container, e.g. for `ceph daemon` admin-socket commands |
| `sudo cephadm ceph-volume lvm list` | Which LVs and physical disks back each OSD ID on this host |
| `sudo cephadm check-host` | Verify container engine, LVM, time sync and hostname prerequisites |
| `sudo cephadm install ceph-common` | Native `ceph`, `rbd` and `mount.ceph` tools on the host. First: `cephadm add-repo --release NAME` |
| `sudo cephadm adopt --style legacy --name mon.H` | Convert a package-installed (legacy) daemon into a cephadm container |
| `sudo cephadm rm-cluster --fsid FSID --force --zap-osds` | **Destroys data:** erase every daemon and ALL data of that cluster on this host. Irreversible |

## 3. MON, MGR and central configuration

Section 03. Quorum = a majority of MONs.

| Command | Effect |
|---|---|
| `ceph mon stat` | Monitors, leader and quorum in one line. Run 3 or 5 so a majority survives a failure |
| `ceph mon dump` | Monitor map: names, v1/v2 addresses, epoch. Election detail: `ceph quorum_status` |
| `ceph mon ok-to-stop H` | Would quorum survive stopping this monitor? MON IDs are host names under cephadm |
| `ceph mgr fail` | Fail over to a standby MGR. Often unsticks a hung orchestrator or dashboard |
| `ceph mgr module enable MODULE` | Turn on a manager module, e.g. `snap_schedule`. `ceph mgr module ls` lists them all |
| `ceph mgr services` | URLs published by modules: dashboard, Prometheus exporter |
| `ceph config dump` | Overrides stored in the central config database (not every effective value) |
| `ceph config get WHO OPTION` | Value for a scope: `global`, `osd`, `osd.3`, `client.rgw` … |
| `ceph config show osd.N` | What a running daemon really uses, with sources |
| `ceph config set WHO OPTION VALUE` | Persist an override; masks narrow it: `osd/class:ssd`, `osd/host:H`. Undo: `ceph config rm WHO OPTION` |
| `ceph config help OPTION` | Explain an option: type, default, runtime-changeable? |
| `ceph config log 10` | Change history; undo with `ceph config reset NUM` |
| `ceph tell osd.N config set OPTION VALUE` | Runtime-only change on one daemon; gone after its restart |

## 4. Hosts and orchestrated services

Section 04: declare a spec, and cephadm converges to it.

| Command | Effect |
|---|---|
| `ceph orch status` | Is the orchestrator backend (cephadm) available? Live activity: `ceph -W cephadm` |
| `ceph orch host ls` | Known hosts: address, labels, status |
| `ceph cephadm get-pub-key > ceph.pub` | Export the cluster SSH key. Then `ssh-copy-id -f -i ceph.pub root@H` |
| `ceph orch host add H IP` | Add a prepared host: SSH key, container engine, time sync |
| `ceph orch host label add H LABEL` | Labels drive placement. `_admin` also gets `ceph.conf` and the admin keyring |
| `ceph orch ls` | Services: desired placement vs. running daemons. `--export` prints every spec as YAML |
| `ceph orch ps --hostname H` | Individual daemons: status, version, memory. Or filter with `--daemon-type osd` |
| `ceph orch apply -i spec.yaml --dry-run` | Preview a service spec; drop `--dry-run` to apply it |
| `ceph orch apply mon --placement="H1,H2,H3"` | Declare where a service runs. Also a count (`"3"`) or `label:mon` |
| `ceph orch daemon restart osd.N` | One daemon. Service: `ceph orch restart SERVICE` |
| `ceph orch host maintenance enter H` | Stop all daemons on the host and set noout for it. Afterwards: `… maintenance exit H` |
| `ceph orch host drain H` | Evacuate every daemon; its OSDs are drained and removed. Then `ceph orch host rm H` |
| `ceph orch rm SERVICE` | Delete a service and its daemons (OSDs stay) |

## 5. Maintenance flags, recovery and upgrades

Section 15: set the flag, do the work, unset the flag.

| Command | Effect |
|---|---|
| `ceph osd set noout` | Down OSDs stay in: no rebalancing during short work. Undo: `ceph osd unset noout` |
| `ceph osd set-group noout H` | The same for just one host, OSD or CRUSH bucket. Undo: `ceph osd unset-group noout H` |
| `ceph osd set norebalance` | Pause data movement. Related: `nobackfill`, `norecover`. `pause` stops ALL client I/O |
| `ceph osd set noscrub` | Suspend scrubbing under heavy load or recovery. Deep scrubs: `nodeep-scrub` |
| `ceph osd dump \| grep flags` | Cluster-wide flags currently set (also in `ceph -s`) |
| `ceph config set osd osd_mclock_profile high_recovery_ops` | Favour recovery over client I/O. Default `balanced`; also `high_client_ops` |
| `ceph config set osd osd_scrub_begin_hour 22` | Scrub only at night, together with `osd_scrub_end_hour` |
| `ceph orch host ok-to-stop H` | Would stopping this host make any PG unavailable? |
| `ceph orch upgrade check --ceph-version VERSION` | Can the target image be pulled, and which daemons would change? |
| `ceph orch upgrade start --ceph-version VERSION` | Rolling upgrade in safe order: MGR, MON, OSD, MDS, RGW. Each daemon waits until it is safe to stop |
| `ceph orch upgrade status` | Target, progress and what is left. Detail: `ceph -W cephadm` |
| `ceph orch upgrade pause` | Hold it; continue with `resume`, abort with `stop` |
| `ceph orch ls --export > specs.yaml` | Back up all service specs. Keep with `ceph config dump` and the CRUSH map |

Why `noout` matters: [[ceph-failure-and-recovery_en#1. The timeline of a failure|III.E.06 the timeline of a failure]].

## 6. Monitoring, troubleshooting and benchmarks

Section 16: measure before you tune.

| Command | Effect |
|---|---|
| `ceph osd status` | Per OSD: host, space used, current I/O ops, state |
| `ceph device ls` | Drives, their daemons and life expectancy. SMART: `ceph device get-health-metrics DEVID` |
| `ceph tell osd.N dump_ops_in_flight` | Requests stuck inside an OSD right now: first stop for SLOW_OPS. Past ones: `dump_historic_ops` |
| `ceph tell osd.N config set debug_osd 10` | More verbose logging on one daemon. Set it back (default 1/5) when done |
| `ceph config set global log_to_file true` | cephadm logs to journald; this also writes files under `/var/log/ceph` |
| `ceph orch apply prometheus` | Monitoring stack; also grafana, alertmanager, node-exporter. Bootstrap deploys them |
| `ceph tell osd.N bench` | Write test straight to one OSD (1 GiB). Compare OSDs to spot a slow disk; adds load |
| `rados bench -p POOL 30 write --no-cleanup` | 30 s write benchmark. Reads next: `rados bench -p POOL 30 seq`. Test pools only |
| `rados -p POOL cleanup` | Remove the benchmark objects again |
| `rbd bench --io-type write POOL/IMG --io-total 1G` | Benchmark through librbd. It overwrites data: use a scratch image |
| `ceph tell osd.N compact` | Online RocksDB compaction; can help an OSD slowed down by mass deletes |
| `ceph-bluestore-tool fsck --path /var/lib/ceph/osd/ceph-N` | Offline check of a STOPPED OSD. Run it inside `cephadm shell --name osd.N` |

## 7. Runbook: patch or reboot one host

1. `ceph -s` must show HEALTH_OK before you start.
2. `ceph orch host ok-to-stop H`
3. `ceph orch host maintenance enter H`
4. Patch, reboot, then check time sync and network.
5. `ceph orch host maintenance exit H`
6. Wait for active+clean, then take the next host.

## 8. Runbook: upgrade Ceph with cephadm

1. `ceph -s` is HEALTH_OK; read the release notes.
2. `ceph orch upgrade check --ceph-version X.Y.Z`
3. `ceph orch upgrade start --ceph-version X.Y.Z`
4. Follow it with `ceph orch upgrade status`.
5. `ceph versions`: every daemon on the new release.
6. `ceph health detail`: deal with any new warnings.
