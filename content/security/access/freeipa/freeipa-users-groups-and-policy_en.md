---
title: "VI.E.06 FreeIPA Users, Groups and Access Policy"
aliases:
  - IdM access policy
  - HBAC
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_users_groups_and_policy_en
---

[[freeipa-users-groups-and-policy_zh|VI.E.06 中文版]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

This note manages the identities in IdM (users, groups, hosts) and the policies that decide what they may do: password policy, host-based access control (HBAC), sudo rules, delegated administration, two-factor authentication, ID views and ID ranges. Everything here is stored in LDAP and replicates to every server; enrolled clients receive it through SSSD ([[freeipa-client-enrollment_en|VI.E.05 Client Enrollment]]). The examples use the `ipa` CLI with a ticket (`kinit alice-adm`); the Web UI offers the same operations.

> [!tip] Several values for one option
> `ipa` does not split commas: `--users=alice,bob` means one user called "alice,bob". Repeat the option (`--users=alice --users=bob`) or use bash braces (`--users={alice,bob}`).

## 1. The objects and how a login is decided

| Object | What it is | Used by |
|---|---|---|
| User | Account with UID/GID, Kerberos principal `alice@IDM.EXAMPLE.COM`, optional SSH keys and OTP tokens | Everything |
| Group | POSIX (has a GID), non-POSIX (authorisation only) or external (holds AD SIDs) | File permissions, HBAC, sudo, applications |
| Host / host group | An enrolled machine; host groups collect them | HBAC, sudo, automount, CA ACLs |
| Service | A Kerberos principal of a service on a host (`HTTP/web01…`) | Keytabs, certificates |
| HBAC rule | Who may log in to which hosts through which PAM services | SSSD on each client |
| Sudo rule | Who may run which commands as whom on which hosts | SSSD + sudo on each client |
| Role | Delegated IdM administration rights | The IdM framework |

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

The full flow inside SSSD, NSS and PAM is in [[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity: SSSD, NSS and PAM]].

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

- **Stage users** (`cn=staged users`) can be created by an external provisioning system through LDAP and activated later.
- **Preserved users** keep their UID and history, so files they own stay attributable.
- Lockout counters are kept per server ([[freeipa-replicas-and-topology_en#1. What replicates and what does not|VI.E.04 replication]]).

## 3. Groups

```bash
ipa group-add hpc-users --desc="Cluster users"            # POSIX group (gets a GID)
ipa group-add web-admins --nonposix                       # no GID: application authorisation only
ipa group-add ad-hpc-users --external                     # holds AD SIDs (AD trust)
ipa group-add-member hpc-users --users=alice --users=bob --groups=hpc-staff
ipa group-add-member-manager hpc-users --users=carol      # carol may manage the membership
ipa group-show hpc-users
```

How membership is stored in LDAP (`member` and `memberOf`), nested groups and the kinds of group in general are in [[ldap-users-and-groups_en#2. Membership is a reference|VI.G.16 LDAP Users and Groups, sections 2 to 5]].

**Automatic membership** (automember) puts new entries into groups by attribute:

```bash
ipa automember-add --type=group hpc-users
ipa automember-add-condition --type=group hpc-users --key=mail --inclusive-regex='@example\.com$'
ipa automember-add --type=hostgroup compute
ipa automember-add-condition --type=hostgroup compute --key=fqdn --inclusive-regex='^node[0-9]+\.idm\.example\.com$'
ipa automember-rebuild --type=hostgroup --hosts=node01.idm.example.com   # apply to existing entries
```

The Kubernetes node host group uses exactly this ([[freeipa-client-enrollment_en#3.3 IdM objects (once)|VI.E.05 Client Enrollment §3.3]]).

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

- When a user is in several groups with policies, the **lowest priority number** wins.
- Extra checks (`--maxrepeat`, `--maxsequence`, `--dictcheck`, `--usercheck`) use libpwquality.
- An expiry date is computed when a password is set, so set the policy before creating users.
- The Expiring Password Notification tool (`ipa-client-epn` package, `ipa-epn.timer`) emails users before their passwords expire.
- The policy is enforced by LDAP and Kerberos together ([[freeipa-ldap-and-kerberos_en|VI.E.07 LDAP and Kerberos]]).

## 6. Host-based access control (HBAC)

HBAC decides **who may log in to which hosts through which services** (`sshd`, `login`, `sudo`, `su`, `gdm` …). SSSD evaluates the rules on the client, in the PAM *account* step.

Our domain was installed with `--no-hbac-allow`, so nobody may log in until a rule allows it; the `allow_admins` rule was created on day 1 ([[freeipa-server-installation_en#6. Day-1 settings|VI.E.03 Server Installation §6]]). A domain installed without that option has `allow_all`, which lets everyone in everywhere: replace it as in step 4.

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
- Keep `allow_systemd-user` enabled: it lets `systemd --user` sessions start.
- On a client, `sudo sssctl user-checks alice` shows SSSD's view, including the HBAC decision.

## 7. Sudo rules

Sudo rules are delivered to clients by SSSD.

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

- A sudo rule only takes effect if **HBAC also allows the `sudo` service** for that user and host.
- Validity windows: `ipa sudorule-mod slurm_ops --setattr sudonotafter=20271231235959Z`.

## 8. Delegating administration (RBAC)

The chain is *permission* (an LDAP ACI) → *privilege* (a set of permissions) → *role* (a set of privileges). Roles are assigned to users, groups, hosts, host groups, services or system accounts.

```bash
ipa role-find                                               # built-in roles: helpdesk, User Administrator, …
ipa role-add-member "User Administrator" --groups=hpc-support
ipa role-add-member "Enrollment Administrator" --users=provisioner   # may enrol hosts
ipa privilege-find
ipa permission-find --right=write --type=user
```

- Self-service rules (`ipa selfservice-*`) control which attributes users may edit on their own entries.
- Delegation rules (`ipa delegation-*`) let members of one group edit attributes of another.
- Membership of the `admins` group and of the `ipaservers` host group grants (near-)full control: keep both small.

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

- Listing several types (`--user-auth-type=password --user-auth-type=otp`) lets the user choose either.
- Require OTP for the `admins` group at least; keep the break-glass `admin` account's password offline.
- Rocky 10.2+ can offer a choice of mechanisms on the GDM login screen (Technology Preview).
- How Keycloak relates to IdM in the opposite direction (Keycloak federating users *from* IdM) is in [[sso-and-keycloak_en|VI.H.02 SSO and Keycloak]].

## 10. ID views

ID views override POSIX attributes (UID, GID, shell, home directory, login name) for specific hosts or host groups without changing the user entry. Useful for legacy systems with fixed UIDs.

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

- Our range is `1000000`–`1199999` ([[freeipa-overview-and-planning_en#5.1 Installer settings (ipa-server-install options)|VI.E.01 parameter sheet]]). It must not overlap local UIDs, other directories or existing file owners on shared storage.
- A server receives its share of the range (DNA range) when it first creates an entry. Before removing the only server with a DNA range, create a test user on another server.
- UIDs up to 2³²−2 are possible, but only after `ipa config-mod --addattr ipaconfigstring=SubID:Disable` and removing the subordinate-ID range: otherwise the upper half of the 32-bit space is reserved for subordinate IDs.
