---
title: "VI-E-10 FreeIPA Operations"
aliases:
  - IdM operations
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_operations_en
---

[[freeipa-operations_zh|VI-E-10 中文版]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

This page is the everyday running of the IdM servers of `idm.example.com` once they're installed: starting and stopping the services, reaching the web page, backing up and restoring, keeping an eye on things, applying updates, automating with Ansible, and fixing problems. Certificate jobs (renewal, `ipa-cert-fix`, watching expiry dates) are in [[freeipa-certificate-authority_en|VI-E-08 Certificate Authority]]; adding and removing servers is in [[freeipa-replicas-and-topology_en|VI-E-04 Replicas and Topology]].

## 1. Services: start, stop, status

Control the whole server through the `ipa` systemd unit, which starts and stops the parts in the right order and runs any waiting settings upgrades. Use `ipactl` to **look at** it.

```bash
sudo systemctl restart ipa          # whole server, correct order (also: start / stop)
sudo ipactl status                  # per-component state
```

```text
Directory Service: RUNNING
krb5kdc Service: RUNNING
kadmin Service: RUNNING
named Service: RUNNING            (integrated DNS only)
httpd Service: RUNNING
ipa-custodia Service: RUNNING
pki-tomcatd Service: RUNNING      (CA servers only)
smb Service / winbind Service     (AD trust only)
ipa-otpd Service: RUNNING
ipa-dnskeysyncd Service: RUNNING  (integrated DNS only)
```

Only restart a single part after changing its settings by hand:

```bash
sudo systemctl restart dirsrv@IDM-EXAMPLE-COM.service
sudo systemctl restart pki-tomcatd@pki-tomcat.service
sudo systemctl restart sssd.service       # SSSD does not re-read sssd.conf on its own
```

- After changes that affect ID ranges, reboot the server.
- Emergency switches: `ipactl start --ignore-service-failures` (start whatever can start, for example LDAP while the CA is broken) and `ipactl restart --force`.

## 2. The CLI and the Web UI

### 2.1 The `ipa` command

```bash
ipa help topics              # list of topics (user, group, cert, dns, hbac, …)
ipa help user                # commands in a topic
ipa user-add --help          # options of one command
ipa user-find --all --raw    # every attribute, with its LDAP name
ipa -v user-show alice       # -v / -vv: which server answered, and the RPC calls
ipa --force-server=ipa02.idm.example.com user-find   # talk to one specific server
```

By default, searches return at most 100 entries and stop after 2 seconds:

```bash
ipa config-show | grep -i 'search'
ipa config-mod --searchrecordslimit=500 --searchtimelimit=5     # global
ipa user-find --sizelimit=2000 --timelimit=30                   # one query
```

Each user's errors from the `ipa` command go to `~/.ipa/log/cli.log`.

### 2.2 Reaching the Web UI

**URL:** `https://ipa01.idm.example.com/ipa/ui/` (or `ipa02`, `ipa03`: every server shows the same data).

| What you need | Check |
|---|---|
| The name can be looked up | `dig +short ipa01.idm.example.com` |
| Port 443 can be reached (your network is in the `idm` firewall zone) | `curl -sS -o /dev/null -w '%{http_code}\n' https://ipa01.idm.example.com/ipa/ui/` returns `200` |
| The browser trusts the IdM root CA | Joined machines trust it everywhere; Firefox may need you to import it (below) |
| You use the server's **full name (FQDN) on port 443** | Not the IP address, not a nickname, not another port |

The full-name rule exists because the server sends other host names on to its full name, the API refuses requests whose `Referer` header doesn't start with `https://<server FQDN>/ipa` (a guard against forged requests, CSRF), and the TLS certificate only names the full name.

**Log in:**

- **Password form:** `alice-adm` (or `admin`) with the password, plus the one-time code if two-factor is on. Regular users see their own page (password, SSH keys, one-time-code tokens).
- **Kerberos single sign-on:** `kinit alice-adm`, then in Firefox set `about:config` → `network.negotiate-auth.trusted-uris` = `.idm.example.com`; Chrome/Chromium: start with `--auth-server-allowlist="*.idm.example.com"`. If the snap sandbox gets in the way, use the password form.
- **Import the root CA into Firefox:** after checking the fingerprint ([[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI-E-08 bootstrap trust]]), Settings → Privacy & Security → Certificates → View Certificates → Authorities → Import, and tick "Trust this CA to identify websites".

**From outside the server network**, use a SOCKS proxy through the bastion (the gateway machine), so the browser still talks to the real full name on port 443:

```bash
ssh -D 1080 -N you@bastion.example.com
# Firefox: Settings -> Network Settings -> Manual proxy: SOCKS host 127.0.0.1, port 1080,
#          SOCKS v5, and tick "Proxy DNS when using SOCKS v5"
```

A port forward such as `ssh -L 8443:ipa01.idm.example.com:443` does **not** work: the API refuses the `https://…:8443` Referer.

## 3. Backup

### 3.1 Strategy

| Layer | Protects against | Our setting |
|---|---|---|
| Three servers, all with the CA (copies of each other) | Losing one server | First line of defence: a lost server is **replaced with a new replica**, never restored |
| `ipa-backup --data --online` | A bad change copied everywhere (deleted users, broken rules) | `ipa03`, nightly 02:30, encrypted |
| `ipa-backup` (full) | Losing every CA server | `ipa03`, Sundays 01:00, encrypted; stops IdM on `ipa03` for a few minutes while clients switch to other servers |
| Copy kept somewhere else | Losing `ipa03` or its storage | `rsync` to `backup01`; 14 days kept locally |
| Proxmox backup of `ipa03` (stop mode) | Losing everything | Weekly |
| Restore test | Backups that were never tested | Every three months, on a separate network |

**Losing everything**, with every CA server gone and no snapshot or backup, can't be recovered from. A snapshot of a replica without the CA can't rebuild the CA.

### 3.2 `ipa-backup`

| Type | Command | Services | Contents |
|---|---|---|---|
| Full, offline | `sudo ipa-backup` | Stopped during the backup | All IdM settings files, keytabs, Custodia keys, `/root/cacert.p12` (the root CA key) + LDAP data |
| Data, offline | `sudo ipa-backup --data` | Stopped | LDAP data + the record of changes for copying (changelog) |
| Data, online | `sudo ipa-backup --data --online` | Running | Same as above |
| + logs | `--logs` | | Adds the IdM log files |
| Encrypted | `--gpg` | | `ipa-full.tar.gpg` (key in root's keyring or `$GNUPGHOME`) |

- Backups are written to `/var/lib/ipa/backup/ipa-full-YYYY-MM-DD-HH-MM-SS/` (or `ipa-data-…`), in GMT. Log: `/var/log/ipabackup.log`.
- A backup only restores on a machine with the **same host name, IP address and FreeIPA version**: take a new full backup after every IdM package update.
- `ipa-backup` refuses to run on a server that's missing a role used in the domain (CA, DNS, KRA), because that backup couldn't restore the whole domain. Each of our three servers has every role; add the KRA to the backup machine if you install it.
- A **full** backup is as sensitive as the CA itself: always encrypt it and limit who can get to it.
- A **hidden replica** with every role, kept just for backups, is a good backup machine, because stopping its services affects no client ([[freeipa-replicas-and-topology_en#4.1 Replica variants|VI-E-04 hidden replica]]).
- If `/tmp` is too small: `TMPDIR=/srv/ipa-backup-tmp ipa-backup` as root. Uninstalling IdM doesn't delete backups.

### 3.3 One-time setup on ipa03: the encryption key

`ipa-backup` locks backups with it without needing the passphrase; a restore needs both the key and the passphrase.

```bash
sudo -i
export GNUPGHOME=/root/ipa-backup-gnupg GPG_TTY=$(tty)
install -d -m 0700 "$GNUPGHOME"
gpg --quick-generate-key "IdM backup <root@ipa03.idm.example.com>" default default never   # set a passphrase
gpg --list-secret-keys
gpg --armor --export-secret-keys > /root/idm-backup-secret-key.asc
exit
```

Store `/root/idm-backup-secret-key.asc` with the passphrase (password manager or offline media: [[freeipa-overview-and-planning_en#5.2 Management accounts and passwords|VI-E-01 parameter sheet]] row 6), then remove it from the server: `sudo shred -u /root/idm-backup-secret-key.asc`.

### 3.4 Keep a copy on another server

Create a root SSH key on `ipa03` (`sudo ssh-keygen -t ed25519`), allow it on `backup01` for a user with limited rights, then install the copy script:

```bash
sudo tee /usr/local/sbin/ipa-backup-offsite >/dev/null <<'EOF'
#!/bin/bash
# Copy IdM backups to the backup server and keep 14 days locally.
set -euo pipefail
rsync -a /var/lib/ipa/backup/ "ipabackup@backup01.example.com:/srv/backup/idm/$(hostname -s)/"
find /var/lib/ipa/backup -mindepth 1 -maxdepth 1 -type d -name 'ipa-*' -mtime +14 -exec rm -rf {} +
EOF
sudo chmod 0700 /usr/local/sbin/ipa-backup-offsite
```

### 3.5 Run the backups on a schedule

These systemd units make a data backup every night and a full backup every Sunday:

```ini
# /etc/systemd/system/ipa-backup-data.service
[Unit]
Description=IdM online data backup (encrypted)
After=ipa.service

[Service]
Type=oneshot
Environment=GNUPGHOME=/root/ipa-backup-gnupg
ExecStart=/usr/sbin/ipa-backup --data --online --gpg
ExecStartPost=/usr/local/sbin/ipa-backup-offsite
```

```ini
# /etc/systemd/system/ipa-backup-full.service
[Unit]
Description=IdM full backup (encrypted; stops IdM on this server for a few minutes)
After=ipa.service

[Service]
Type=oneshot
Environment=GNUPGHOME=/root/ipa-backup-gnupg
ExecStart=/usr/sbin/ipa-backup --gpg
ExecStartPost=/usr/local/sbin/ipa-backup-offsite
```

```ini
# /etc/systemd/system/ipa-backup-data.timer
[Unit]
Description=Nightly IdM data backup

[Timer]
OnCalendar=*-*-* 02:30:00
Persistent=true

[Install]
WantedBy=timers.target
```

```ini
# /etc/systemd/system/ipa-backup-full.timer
[Unit]
Description=Weekly IdM full backup

[Timer]
OnCalendar=Sun *-*-* 01:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ipa-backup-data.timer ipa-backup-full.timer
sudo systemctl start ipa-backup-full.service        # first full backup now
sudo ls -l /var/lib/ipa/backup/                     # ipa-full-YYYY-MM-DD-HH-MM-SS (GMT)
sudo tail /var/log/ipabackup.log
systemctl list-timers 'ipa-*'
```

Before a risky change, back up by hand: `sudo -i`, then `GNUPGHOME=/root/ipa-backup-gnupg ipa-backup --gpg`.

### 3.6 Proxmox image of the VM

Back up the `ipa03` VM weekly in stop mode (`vzdump VMID --mode stop --storage STORAGE`). Only use that image when everything is lost, or refresh it from a healthy server: an old copy started up among running servers can push old data back in.

## 4. Restore and disaster recovery

| Situation | Response |
|---|---|
| One server lost or broken | **Don't** restore. From a healthy server, `ipa server-del HOST`; reinstall it as a new replica; publish DNS again ([[freeipa-replicas-and-topology_en\|VI-E-04 Replicas]]) |
| The CA renewal server lost | Make another CA server the renewal server and CRL publisher ([[freeipa-certificate-authority_en#4. The CA renewal server and the CRL publisher\|VI-E-08 CA §4]]), `ipa server-del`, install a replacement CA replica |
| Several servers lost | If the renewal server survived, replace the others in any order; otherwise make a surviving CA server the renewal server first |
| A bad change copied everywhere | Data restore on `ipa03`, then refresh the other servers from it |
| Every server (or every CA server) lost | Rebuild `ipa03` (same name, IP and package versions), full restore, then install new replicas from it |

```bash
# On ipa03 (a rebuilt host: Rocky 10, same name and IP, ipa-server packages at the version recorded in
# /var/lib/ipa/backup/BACKUP/header, backup key imported with: gpg --import idm-backup-secret-key.asc)
sudo -i
export GNUPGHOME=/root/ipa-backup-gnupg GPG_TTY=$(tty)
ipa-restore --data ipa-data-2026-12-06-02-30-00     # "bad change": data only
# ipa-restore ipa-full-2026-12-06-01-00-00          # "total loss": everything
#   prompts for the Directory Manager password and the GPG passphrase
```

- Backups must be under `/var/lib/ipa/backup/` (or another path given in full), never under `/tmp` or `/var/tmp` (Directory Server uses its own private `/tmp`).
- `ipa-restore` **switches off copying on every server it can reach**. The restored server is now the only copy you trust: refresh the others **from it**, working outward through the links (neighbours first).

```bash
# On ipa02, then on ipa01: as root, with root's own admin ticket
sudo -i
kinit admin
ipa-replica-manage re-initialize --from=ipa03.idm.example.com      # domain data
ipa-csreplica-manage re-initialize --from=ipa03.idm.example.com    # CA data (CA servers)
exit
# Afterwards on every server and client
sudo sss_cache -E
```

- A server that was down during the restore, or was installed after the backup was taken, must be **reinstalled**, not refreshed: it could push back the very changes you undid.
- **Clients during recovery** follow the DNS SRV records automatically. Fix any server names that were written in by hand (`--server` joins, `/etc/hosts`), then clear old cached data with `sudo sss_cache -E`.

## 5. Monitoring, health checks and logs

### 5.1 IdM Healthcheck

```bash
sudo ipa-healthcheck --failures-only --output-type human   # everything that is not SUCCESS
sudo ipa-healthcheck --list-sources
sudo ipa-healthcheck --source ipahealthcheck.ipa.certs --output-type human
sudo ipa-healthcheck --source ipahealthcheck.ds.replication --output-type human
sudo systemctl enable --now ipa-healthcheck.timer          # daily at 04:00, JSON results
sudo ls /var/log/ipa/healthcheck/
```

It needs no Kerberos ticket. It checks services, copying between servers, certificate dates and tracking, CA settings, DNS records, AD trust, file permissions and disk space. Results are SUCCESS, WARNING, ERROR or CRITICAL; `[]` (JSON) means all healthy. On Rocky 10 it also warns 28 days before HTTP, LDAP and PKINIT certificates that you supplied run out.

### 5.2 What to watch

| Signal | Command / source | Alert when |
|---|---|---|
| Service state | `ipactl status`, systemd | Any component not running |
| Certificate tracking | `getcert list` | Any status other than `MONITORING`; expiry < 30 days ([[freeipa-certificate-authority_en#14. Monitoring expiry\|VI-E-08 CA §14]]) |
| Copying between servers | Healthcheck (`ds.replication`), `ipa-replica-manage list -v`, `dsconf … replication monitor` | Link errors; delays getting longer |
| Links between servers | `ipa topologysuffix-verify domain` and `ca` | Servers cut off |
| CA roles | `ipa config-show`, `ipa-crlgen-manage status` | No renewal server; not exactly one CRL publisher |
| Disk | `/var/lib/dirsrv`, `/var/lib/ipa/backup`, `/var/log` | Under ~20 % free |
| Time | `chronyc tracking` | Clock off by close to minutes |
| Backups | `systemctl list-timers 'ipa-*'`, `/var/log/ipabackup.log` | Missing or failed runs |

### 5.3 Log files

| Log | Location |
|---|---|
| Server / replica / client install | `/var/log/ipaserver-install.log`, `/var/log/ipareplica-install.log`, `/var/log/ipaclient-install.log` |
| Upgrades | `/var/log/ipaupgrade.log` |
| Directory Server | `/var/log/dirsrv/slapd-IDM-EXAMPLE-COM/{access,errors,audit}` ([[freeipa-ldap-and-kerberos_en#9. Logs, auditing and the 389-ds tools\|VI-E-07 LDAP §9]]) |
| Kerberos | `/var/log/krb5kdc.log`, `/var/log/kadmind.log` |
| Web page / API | `/var/log/httpd/error_log`, `/var/log/httpd/access_log` |
| CA (Dogtag) | `/var/log/pki/pki-tomcat/ca/` (`debug.*`, `transactions`, `system`); ACME in `/var/log/pki/pki-tomcat/acme/` |
| CA installation | `/var/log/pki/pki-ca-spawn.*.log` |
| DNS (built-in) | `journalctl -u named` |
| SSSD (clients and servers) | `/var/log/sssd/` (raise with `sudo sssctl debug-level 6`) |
| Custodia | `/var/log/ipa-custodia.audit.log` |
| Backups | `/var/log/ipabackup.log` |
| CLI errors per user | `~/.ipa/log/cli.log` |
| Healthcheck | `/var/log/ipa/healthcheck/` |

## 6. Updates

```bash
sudo dnf upgrade --refresh          # whole system (recommended)
# or only the IdM packages (skips other security fixes):
sudo dnf upgrade 'ipa-*' '389-ds-*'
sudo ipactl status && sudo ipa-healthcheck --failures-only --output-type human
```

- Schema and settings upgrades run automatically (`ipa-server-upgrade`, log in `/var/log/ipaupgrade.log`).
- Update servers **one at a time** and wait **at least 10 minutes** between servers, so changes made by the upgrade are copied around before the next server changes data. Then take a new full backup (section 3.2).
- Red Hat only supports IdM updates from the previous minor release (for example 10.2 → 10.3). Keep servers up to date; if one has fallen further behind, step through the release in between (Rocky keeps old minor releases under `dl.rockylinux.org/vault/rocky/`) or replace it with a fresh replica.
- **Going back to an older IdM version isn't supported.** Take a snapshot or backup first.
- IdM servers can't be upgraded in place to a new major release. You move to a future major release **by adding replicas**: add replicas on the new release, move the CA renewal and CRL roles to one of them, point anything with a written-in server name at the new servers, then remove the old servers ([[freeipa-replicas-and-topology_en#7. Remove or replace a server|VI-E-04 replace a server]]).
- To copy IdM data between separate setups (for example test → live), use `ipa-migrate` (`man ipa-migrate`).
- Ways Rocky 10 differs from older guides (LMDB, no NIS, no listing of all users, DH-only PKINIT, RSNv3) are listed in [[freeipa-overview-and-planning_en#2. What Rocky Linux 10 ships|VI-E-01 Overview §2]].

## 7. Automating with Ansible

The `ansible-freeipa` collection installs servers, replicas and clients, and manages everyday settings as code.

```bash
# On the Ansible controller
sudo dnf install ansible-core ansible-freeipa      # or: ansible-galaxy collection install freeipa.ansible_freeipa
ls /usr/share/ansible/collections/ansible_collections/freeipa/ansible_freeipa/
ls /usr/share/doc/ansible-freeipa/playbooks/        # install-server.yml, install-replica.yml, …
```

Use full names (`freeipa.ansible_freeipa.ipaserver`, `freeipa.ansible_freeipa.ipauser`, …): on Rocky 10 the package only installs the collection.

`inventory/idm.yml` (the server variables are those of [[freeipa-overview-and-planning_en#5.3 The same values as Ansible variables|VI-E-01 Overview §5.3]], in `group_vars/ipaserver.yml`):

```yaml
all:
  children:
    ipaserver:
      hosts:
        ipa01.idm.example.com:
    ipareplicas:
      hosts:
        ipa02.idm.example.com:
        ipa03.idm.example.com:
      vars:
        ipareplica_setup_ca: true
        ipareplica_firewalld_zone: idm        # the source zone must already exist
    ipa:
      children:
        ipaserver:
        ipareplicas:
      vars:
        ipaserver_domain: idm.example.com
        ipaserver_realm: IDM.EXAMPLE.COM
        ipaserver_firewalld_zone: idm
```

`install-idm.yml` (passwords from the vault file):

```yaml
---
- name: IdM first server
  hosts: ipaserver
  become: true
  vars_files: [vault/idm.yml]       # ipaadmin_password, ipadm_password (ansible-vault encrypted)
  roles:
    - role: freeipa.ansible_freeipa.ipaserver
      state: present

- name: IdM replicas
  hosts: ipareplicas
  become: true
  serial: 1                         # one replica at a time
  vars_files: [vault/idm.yml]
  roles:
    - role: freeipa.ansible_freeipa.ipareplica
      state: present
```

```bash
ansible-vault create vault/idm.yml
ansible-playbook -i inventory/idm.yml install-idm.yml --ask-vault-pass
```

- Unlike `ipa-server-install`, the `ipaserver` role opens the firewall services itself (in `ipaserver_firewalld_zone`).
- With separate DNS, the playbook doesn't publish the SRV/TXT/`ipa-ca` records: run `ipa dns-update-system-records --dry-run` afterwards and publish them ([[freeipa-dns-records_en|VI-E-02 DNS Records]]).
- Clients are joined with the `ipaclient` role: [[freeipa-client-enrollment_en#3.4 Option A: Ansible, all nodes at once|VI-E-05 Client Enrollment §3.4]].
- Modules such as `ipauser`, `ipagroup`, `ipahbacrule`, `ipasudorule`, `ipadnsrecord` and `ipacert` manage everyday settings; Rocky 10.3 adds a read-only `query` state for `ipauser` and `ipagroup`. The `ipabackup` role creates, copies and restores backups.

## 8. Troubleshooting

| Symptom | Likely cause | Check / fix |
|---|---|---|
| Installer: host name resolves to `127.x` or another IP | `/etc/hosts` or DNS wrong | [[freeipa-server-installation_en#1.2 Base OS checklist\|VI-E-03 Base OS checklist]] |
| Installer: CLDAP or Directory Server won't start | IPv6 switched off in the kernel | Remove `ipv6.disable=1`; `sysctl net.ipv6.conf.all.disable_ipv6=0` |
| Installer warns about umask; replica install later fails | umask ≠ 0022 | `umask 0022`, reinstall |
| Installer fails at the CA step | FUTURE crypto policy, fapolicyd blocking Java, `*_proxy` variables, not enough RAM | `update-crypto-policies --set DEFAULT`; fapolicyd rules; unset proxies and clean up ([[freeipa-server-installation_en#8.3 Integrated CA signed by an external CA\|VI-E-03 pkispawn cleanup]]) |
| `IPA server is already configured` | Leftovers from a failed try | `ipa-server-install --uninstall`; reinstall the OS if it keeps failing |
| `Clock skew too great` | Clocks drifted apart | `chronyc tracking`; can the time server be reached? |
| Replica install: port check fails | Firewall between servers | `ipa-replica-conncheck` output; open the ports both ways |
| Replica install fails after DNS edits | A PTR record exists for `ipa-ca` | Delete it |
| Client can't find the domain | SRV records missing, client outside the domain, or different DNS servers | `dig SRV _ldap._tcp.idm.example.com`; `--domain=`; `resolvectl status` |
| User is found but can't log in | No HBAC rule allows it | `ipa hbactest …`; `sudo sssctl user-checks alice`; `/var/log/sssd/sssd_idm.example.com.log` |
| `sudo` rules ignored | HBAC doesn't include the `sudo` service, or old cached data | Add `sudo`/`sudo-i` to an HBAC rule; `sudo sss_cache -E` |
| A change is missing on another server | Copying between servers | `ipa-healthcheck --source ipahealthcheck.ds.replication`; `ipa-replica-manage list -v`; Directory Server `errors` log |
| IdM won't start after being off a long time; certificate errors | System certificates have run out | `ipa-cert-fix` ([[freeipa-certificate-authority_en#13. Recovering from expired certificates\|VI-E-08 CA §13]]) |
| `getcert list` shows `CA_UNREACHABLE` / `NEED_CA` | CA down, or tracking added without `-c IPA` | Check `pki-tomcatd`; add tracking again with `-c IPA` |
| Clients don't trust a new CA certificate | `ipa-certupdate` wasn't run | Run it on servers, then clients; update the applications' trusted lists |
| Web page: Referer error or redirect | Not using the server's full name on port 443 | Section 2.2 |
| Browser certificate warning | The browser doesn't trust the root CA | Import it (section 2.2) |
| `ipa: ERROR: … Insufficient access` | Missing role or privilege, or the wrong ticket | `klist`; `ipa user-show alice --all \| grep -i role`; [[freeipa-users-groups-and-policy_en#8. Delegating administration (RBAC)\|VI-E-06 RBAC]] |
| "no such entry" for `--users=a,b` | Comma-separated values | Repeat the option |
| Applications fail after limiting anonymous access | They relied on anonymous logins | System accounts; SSSD `ldap_read_rootdse` ([[freeipa-ldap-and-kerberos_en#7. Restricting anonymous access\|VI-E-07 LDAP §7]]) |
| Lost Directory Manager password | – | [[freeipa-ldap-and-kerberos_en#6. The Directory Manager\|VI-E-07 LDAP §6]] (`pwdhash` + `dse.ldif` on each server) |

**Switches for finding problems:** `ipa -vv COMMAND`, `ipa-client-install -d`, `KRB5_TRACE=/dev/stderr kinit alice`, `sudo sssctl debug-level 9` (reproduce, then read `/var/log/sssd/`), `sudo sss_cache -E`.

## 9. Command cheat sheet

| Task | Command |
|---|---|
| Server status / restart | `sudo ipactl status` / `sudo systemctl restart ipa` |
| Health | `sudo ipa-healthcheck --failures-only --output-type human` |
| Tickets | `kinit alice-adm` · `klist` · `kdestroy -A` |
| Server roles | `ipa server-role-find --status=enabled` |
| CA renewal server / CRL publisher | `ipa config-show \| grep 'CA renewal'` · `sudo ipa-crlgen-manage status` |
| Certificates tracked by certmonger | `sudo getcert list` |
| Request a service certificate | `sudo ipa-getcert request -K HTTP/host -k key -f crt -D host` |
| Sign a CSR | `ipa cert-request x.csr --principal=HTTP/host --certificate-out=x.crt` |
| Revoke | `ipa cert-revoke SERIAL --revocation-reason=N` |
| After a CA certificate change | `sudo ipa-certupdate` (servers first, then clients) |
| Expired system certificates | `sudo ipa-cert-fix` |
| Records for the separate DNS | `ipa dns-update-system-records --dry-run` |
| Topology | `ipa topologysegment-find domain\|ca` · `ipa topologysuffix-verify domain` |
| Users / groups / hosts | `ipa user-*` · `ipa group-*` · `ipa host-*` · `ipa hostgroup-*` |
| Will this login be allowed? | `ipa hbactest --user=USER --host=FQDN --service=sshd` |
| Client-side cache and checks | `sudo sss_cache -E` · `sudo sssctl user-checks USER` |
| LDAP search | `ldapsearch -Y GSSAPI -H ldaps://ipa01.idm.example.com -b dc=idm,dc=example,dc=com '(uid=alice)'` |
| Application login account | `ipa sysaccount-add NAME --random` |
| Replica | `sudo ipa-replica-install --setup-ca` |
| Remove a server | `ipa server-del HOST`, then `sudo ipa-server-install --uninstall` on it |
| Client | `sudo ipa-client-install --mkhomedir` / `--uninstall` |
| Backup now | `sudo -i`, then `GNUPGHOME=/root/ipa-backup-gnupg ipa-backup --gpg` |
| Restore | `ipa-restore [--data] BACKUP` |
| Minor update | `sudo dnf upgrade --refresh`, one server at a time, 10+ minutes apart; then a new full backup |

## 10. References

- Red Hat Enterprise Linux 10 documentation, Identity Management (*Preparing for* and *Performing disaster recovery*, *Using IdM Healthcheck*, *Accessing Identity Management services*): [docs.redhat.com, RHEL 10](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10).
- FreeIPA 4.13 man pages: [ipa-backup(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-backup.1), [ipa-restore(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/install/tools/man/ipa-restore.1); on a server also `ipa-healthcheck(8)`, `ipa-replica-manage(1)`, `ipa-csreplica-manage(1)`.
- ansible-freeipa: [repository](https://github.com/freeipa/ansible-freeipa), role variables for [ipaserver](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaserver/README.md) and [ipaclient](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaclient/README.md).
