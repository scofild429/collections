---
title: "VI-E-06 Users and Access"
aliases:
  - IdM access policy
  - HBAC
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_users_groups_and_policy_en
---

[[freeipa-users-groups-and-policy_zh|VI-E-06 中文版]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

This page is about managing the accounts in IdM (users, groups, machines) and the rules that decide what they may do: password rules, which machines each person may log in to (host-based access control, **HBAC**), sudo rules, handing out admin rights, two-factor login, ID views and ID ranges.

Everything here is stored in LDAP and copied to every server; machines that joined the domain get it through SSSD ([[freeipa-client-enrollment_en|VI-E-05 Client Enrollment]]). The examples use the `ipa` command with a ticket (`kinit alice-adm`); the web page can do the same things.

> [!tip] Several values for one option
> `ipa` doesn't split on commas: `--users=alice,bob` means one user called "alice,bob". Repeat the option (`--users=alice --users=bob`) or use bash braces (`--users={alice,bob}`).

## 1. The objects and how a login is decided

| Object | What it is | Used by |
|---|---|---|
| User | An account with UID/GID, Kerberos name `alice@IDM.EXAMPLE.COM`, optional SSH keys and one-time-code (OTP) tokens | Everything |
| Group | POSIX (has a GID), non-POSIX (only for permissions) or external (holds AD SIDs) | File permissions, HBAC, sudo, applications |
| Host / host group | A machine that joined the domain; host groups collect them | HBAC, sudo, automount, CA ACLs |
| Service | The Kerberos name of a service on a machine (`HTTP/web01…`) | Keytabs, certificates |
| HBAC rule | Who may log in to which machines through which PAM services | SSSD on each client |
| Sudo rule | Who may run which commands as whom on which machines | SSSD + sudo on each client |
| Role | IdM admin rights handed to someone | IdM itself |

```mermaid
flowchart LR
    A["ssh alice@node01"] --> B{"PAM auth:<br/>password or Kerberos<br/>(SSSD → KDC)"}
    B -- wrong --> X["denied"]
    B -- ok --> C{"PAM account:<br/>HBAC rule for alice,<br/>node01, sshd?"}
    C -- no rule --> X
    C -- allowed --> D["session: UID/GID from IdM,<br/>home directory created"]
    D --> E{"sudo …:<br/>HBAC allows 'sudo'<br/>AND a sudo rule matches?"}
    E -- yes --> F["command runs as root"]
    E -- no --> G["sudo refused"]
```

The full flow inside SSSD, NSS and PAM is in [[linux-identity-sssd-nss-pam_en|VI-I-01 Linux Identity: SSSD, NSS and PAM]].

## 2. Users

```bash
ipa user-add alice --first=Alice --last=Smith --email=alice@example.com --shell=/bin/bash --password
ipa user-mod alice --sshpubkey="$(cat ~/.ssh/id_ed25519.pub)"   # served to clients by SSSD
ipa passwd alice                      # admin reset: alice must change it at next login
ipa user-disable alice                # lock (ipa user-enable to unlock)
ipa user-unlock alice                 # clear a password-failure lockout
ipa user-del alice --preserve         # keep the entry in "deleted users" (restore: ipa user-undel)
ipa stageuser-add bob --first=Bob --last=Jones && ipa stageuser-activate bob   # provisioning flow
ipa user-find --in-groups=hpc-users --all
```

- **Stage users** (`cn=staged users`) can be created by an outside account system through LDAP and switched on later, like a new hire's account waiting for their first day.
- **Preserved users** keep their UID and history, so you can still tell whose files are whose.
- Lockout counters are kept on each server separately ([[freeipa-replicas-and-topology_en#1. What replicates and what does not|VI-E-04 replication]]).

## 3. Groups

```bash
ipa group-add hpc-users --desc="Cluster users"            # POSIX group (gets a GID)
ipa group-add web-admins --nonposix                       # no GID: application authorisation only
ipa group-add ad-hpc-users --external                     # holds AD SIDs (AD trust)
ipa group-add-member hpc-users --users=alice --users=bob --groups=hpc-staff
ipa group-add-member-manager hpc-users --users=carol      # carol may manage the membership
ipa group-show hpc-users
```

How membership is stored in LDAP (`member` and `memberOf`), groups inside groups and the kinds of group in general are in [[ldap-users-and-groups_en#2. Membership is a reference|VI-G-15 LDAP Users and Groups, sections 2 to 5]].

**Automatic membership** (automember) puts new entries into groups based on their attributes:

```bash
ipa automember-add --type=group hpc-users
ipa automember-add-condition --type=group hpc-users --key=mail --inclusive-regex='@example\.com$'
ipa automember-add --type=hostgroup compute
ipa automember-add-condition --type=hostgroup compute --key=fqdn --inclusive-regex='^node[0-9]+\.idm\.example\.com$'
ipa automember-rebuild --type=hostgroup --hosts=node01.idm.example.com   # apply to existing entries
```

The Kubernetes node host group uses exactly this ([[freeipa-client-enrollment_en#3.3 IdM objects (once)|VI-E-05 Client Enrollment §3.3]]).

## 4. Hosts and host groups

```bash
ipa host-add node02.idm.example.com --ip-address=192.168.1.72   # creates A/PTR only with integrated DNS
ipa host-add node03.idm.example.com --random                    # one-time enrolment password
ipa hostgroup-add compute --desc="Compute nodes"
ipa hostgroup-add-member compute --hosts=node01.idm.example.com --hosts=node02.idm.example.com
ipa host-del node03.idm.example.com --updatedns
```

## 5. Password policy

```bash
ipa pwpolicy-show                         # global policy
ipa pwpolicy-mod --minlength=12 --minclasses=3 --history=5 --maxlife=365 \
                 --maxfail=6 --failinterval=60 --lockouttime=600
ipa pwpolicy-add admins --priority=1 --minlength=16 --maxlife=180     # stricter policy for a group
ipa pwpolicy-find
```

- When a user is in several groups with rules, the **lowest priority number** wins.
- Extra checks (`--maxrepeat`, `--maxsequence`, `--dictcheck`, `--usercheck`) use libpwquality.
- The expiry date is worked out when a password is set, so set the rules before creating users.
- The Expiring Password Notification tool (`ipa-client-epn` package, `ipa-epn.timer`) emails users before their passwords run out.
- LDAP and Kerberos enforce the rules together ([[freeipa-ldap-and-kerberos_en|VI-E-07 LDAP and Kerberos]]).

## 6. Host-based access control (HBAC)

HBAC decides **who may log in to which machines through which services** (`sshd`, `login`, `sudo`, `su`, `gdm` …). Think of it as the guest list for each machine. SSSD checks the rules on the client, in PAM's *account* step.

Our domain was installed with `--no-hbac-allow`, so nobody can log in until a rule allows it; the `allow_admins` rule was created on day 1 ([[freeipa-server-installation_en#6. Day-1 settings|VI-E-03 Server Installation §6]]). A domain installed without that option has `allow_all`, which lets everyone in everywhere: replace it as in step 4.

```bash
# 1. Admins everywhere (day-1 rule)
ipa hbacrule-add allow_admins --hostcat=all --servicecat=all
ipa hbacrule-add-user allow_admins --groups=admins

# 2. Cluster users on compute nodes through SSH only
ipa hbacrule-add hpc_users_compute
ipa hbacrule-add-user hpc_users_compute --groups=hpc-users
ipa hbacrule-add-host hpc_users_compute --hostgroups=compute
ipa hbacrule-add-service hpc_users_compute --hbacsvcs=sshd

# 3. Test before relying on it
ipa hbactest --user=alice --host=node01.idm.example.com --service=sshd --rules=hpc_users_compute
ipa hbactest --user=alice-adm --host=ipa01.idm.example.com --service=sshd --rules=allow_admins

# 4. Only on a domain that has allow_all (keep a root session open on a server meanwhile)
ipa hbacrule-disable allow_all
```

- Custom services: `ipa hbacsvc-add myapp`, `ipa hbacsvcgroup-add …`.
- Keep `allow_systemd-user` switched on: it lets `systemd --user` sessions start.
- On a client, `sudo sssctl user-checks alice` shows what SSSD sees, including the HBAC decision.

## 7. Sudo rules

SSSD delivers sudo rules to the clients.

```bash
ipa sudocmd-add /usr/bin/systemctl
ipa sudorule-add slurm_ops
ipa sudorule-add-allow-command slurm_ops --sudocmds=/usr/bin/systemctl
ipa sudorule-add-host slurm_ops --hostgroups=compute
ipa sudorule-add-user slurm_ops --groups=hpc-ops

ipa sudorule-add admins_all --hostcat=all --cmdcat=all --runasusercat=all --runasgroupcat=all
ipa sudorule-add-user admins_all --groups=admins

# On a client, as the user
sudo -l
```

- A sudo rule only works if **HBAC also allows the `sudo` service** for that user and machine.
- Rules with an end date: `ipa sudorule-mod slurm_ops --setattr sudonotafter=20271231235959Z`.

## 8. Delegating administration (RBAC)

The chain is *permission* (an LDAP access rule, ACI) → *privilege* (a bundle of permissions) → *role* (a bundle of privileges). Roles are given to users, groups, machines, host groups, services or system accounts. It's like a job title that comes with a set of keys.

```bash
ipa role-find                                               # built-in roles: helpdesk, User Administrator, …
ipa role-add-member "User Administrator" --groups=hpc-support
ipa role-add-member "Enrollment Administrator" --users=provisioner   # may enrol hosts
ipa privilege-find
ipa permission-find --right=write --type=user
```

- Self-service rules (`ipa selfservice-*`) control which of their own details users may change.
- Delegation rules (`ipa delegation-*`) let members of one group change details of another.
- Being in the `admins` group or the `ipaservers` host group gives (almost) full control: keep both small.

## 9. Two-factor, passkeys and external identity providers

```bash
# OTP (TOTP/HOTP). A user with only "otp" must use password+OTP everywhere.
ipa otptoken-add --type=totp --owner=alice              # shows a QR code / URI
ipa user-mod alice --user-auth-type=otp
ipa config-mod --user-auth-type=otp                     # global default (careful)
ipa config-mod --addattr ipaconfigstring=EnforceLDAPOTP # also require OTP for LDAP simple binds

# FIDO2 passkeys (the client needs fido2-tools; kinit uses FAST armoring)
ipa user-mod alice --user-auth-type=passkey
ipa user-add-passkey alice --register                   # on a machine with the key inserted

# Authenticate against an external OAuth2 IdP (e.g. Keycloak) through device authorisation
ipa idp-add keycloak --provider=keycloak --org=main --base-url=keycloak.example.com:8443 \
  --client-id=ipa-device-flow --secret
ipa user-mod alice --user-auth-type=idp --idp=keycloak --idp-user-id=alice@example.com
```

- Listing several types (`--user-auth-type=password --user-auth-type=otp`) lets the user pick either.
- At least require one-time codes for the `admins` group; keep the password of the emergency `admin` account offline.
- Rocky 10.2+ can offer a choice of login methods on the GDM login screen (Technology Preview).
- How Keycloak and IdM work the other way round (Keycloak pulling users *from* IdM) is in [[sso-and-keycloak_en|VI-H-02 SSO and Keycloak]].

## 10. ID views

ID views replace POSIX details (UID, GID, shell, home folder, login name) on specific machines or host groups without changing the user entry. Handy for old systems with fixed UIDs.

```bash
ipa idview-add legacy-nfs
ipa idoverrideuser-add legacy-nfs alice --uid=5001 --homedir=/export/home/alice
ipa idview-apply legacy-nfs --hostgroups=legacy
# On the affected clients:
sudo sss_cache -E && sudo systemctl restart sssd
```

## 11. ID ranges and subordinate IDs

```bash
ipa idrange-find                     # the local range created at installation (and trust ranges)
ipa-replica-manage dnarange-show     # which server allocates which part of the range (on a server)
sudo ipa-idrange-fix                 # finds users/groups outside every range and proposes fixes
ipa subid-generate --owner=alice     # subordinate UIDs/GIDs for rootless Podman
```

- Our range is `1000000`–`1199999` ([[freeipa-overview-and-planning_en#5.1 Installer settings (ipa-server-install options)|VI-E-01 parameter sheet]]). It must not overlap local UIDs, other directories or the owners of existing files on shared storage.
- A server gets its share of the range (DNA range) when it first creates an entry. Before removing the only server with a DNA range, create a test user on another server.
- UIDs up to 2³²−2 are possible, but only after `ipa config-mod --addattr ipaconfigstring=SubID:Disable` and removing the subordinate-ID range: otherwise the upper half of the 32-bit space is kept for subordinate IDs.
