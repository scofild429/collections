---
title: "VI.E.05 FreeIPA Client Enrollment: Rocky, Kubernetes Nodes and Ubuntu"
aliases:
  - IdM clients
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_client_enrollment_en
---

[[freeipa-client-enrollment_zh|VI.E.05 中文版]] · [[security/access/freeipa/index|VI.E.00 FreeIPA]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

Enrolment turns a Linux host into an IdM client: it gets a Kerberos identity, trusts the IdM CA, and resolves and authenticates IdM users through SSSD. This note enrols Rocky Linux 10 hosts, the Kubernetes nodes and a personal Ubuntu workstation, and covers automount and re-enrolment. Who may log in where is decided by the policies in [[freeipa-users-groups-and-policy_en|VI.E.06 Users, Groups and Access Policy]]; what happens inside SSSD at login is explained in [[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity: SSSD, NSS and PAM]].

## 1. What enrolment does

`ipa-client-install`:

- creates the **host entry** and its keytab `/etc/krb5.keytab` (`host/<fqdn>@IDM.EXAMPLE.COM`);
- writes `/etc/sssd/sssd.conf`, `/etc/krb5.conf`, `/etc/ipa/ca.crt`, `/etc/ipa/default.conf` and `/etc/openldap/ldap.conf`;
- adds the IdM root CA to the system trust store;
- configures NSS and PAM (authselect profile `sssd` on Rocky, `pam-auth-update` on Ubuntu);
- configures OpenSSH (GSSAPI, users' SSH keys from IdM, host keys published in IdM; see [[ssh-host-and-user-keys_en#8. SSH in a FreeIPA domain|VI.D.01 SSH in a FreeIPA domain]]);
- configures chrony, unless `-N`.

**Requirements:** a **static FQDN** host name; A and PTR records; the SRV records resolvable ([[freeipa-dns-records_en|VI.E.02 DNS Records]]); synchronised time; outbound access to the IdM ports ([[freeipa-server-installation_en#2.1 Ports|VI.E.03 ports]]).

Red Hat publishes the supported client matrix in the RHEL 10 *Installing Identity Management* manual. Other distributions such as Ubuntu work well but are not supported by Red Hat.

## 2. Rocky Linux clients

```bash
# Interactive, with DNS autodiscovery (prompts for an authorised user)
sudo dnf -y install ipa-client
sudo ipa-client-install --mkhomedir
```

Non-interactive, with a one-time password created on the server side:

```bash
# Admin workstation
kinit alice-adm
ipa host-add node01.idm.example.com --random          # prints "Random password: …"
# node01
sudo ipa-client-install --unattended --mkhomedir --password='ONE-TIME-PASSWORD'
# If autodiscovery cannot work (host outside the IdM DNS domain, no SRV records):
sudo ipa-client-install --unattended --mkhomedir --password='ONE-TIME-PASSWORD' \
  --domain=idm.example.com --server=ipa01.idm.example.com --realm=IDM.EXAMPLE.COM
```

`host-add` needs the A record to exist, otherwise add `--force`. The one-time password becomes invalid once the host is enrolled.

| Option | Purpose |
|---|---|
| `--principal=… --password=…` | Enrol with an authorised user's credentials instead of a one-time password |
| `--enable-dns-updates` | The client updates its own A/PTR records (GSS-TSIG; integrated DNS only) |
| `--mkhomedir` | Create home directories at first login (`oddjob-mkhomedir`) |
| `--server` | Pins the client to fixed servers and disables DNS discovery: avoid ([[freeipa-replicas-and-topology_en#5. How clients learn about a new server\|VI.E.04 why]]) |
| `--ntp-server`, `-N` | Time configuration |
| `--force-join` | Re-enrol over an existing host entry |
| `--keytab=/etc/krb5.keytab` | Re-enrol non-interactively with the existing host keytab |
| `--automount-location=default` | Configure automount at enrolment (otherwise `ipa-client-automount`, section 5) |

- Autodiscovery searches `_ldap._tcp` SRV records in the client's own domain and its parents; hosts outside the IdM DNS domain need `--domain`.
- Log: `/var/log/ipaclient-install.log`.
- The installer comments out, rather than removes, earlier settings in `/etc/openldap/ldap.conf` and `/etc/sssd/sssd.conf`; clean those up afterwards.

**Test:**

```bash
id admin                       # resolves through SSSD
getent passwd alice
kinit alice && klist
ssh alice@node01.idm.example.com
sudo sssctl domain-status idm.example.com
sudo sssctl user-checks alice  # what SSSD knows about alice and whether HBAC allows her
authselect current             # the 'sssd' profile must be selected
```

- On a client without IPv6, add `lookup_family_order = ipv4_only` to the `[domain/idm.example.com]` section of `/etc/sssd/sssd.conf`.
- Rocky 10's SSSD no longer supports enumeration: `getent passwd` without a name lists only local users. Look users up by name.

## 3. Kubernetes nodes

### 3.1 What it gives and what it does not

| Gives | Does not do |
|---|---|
| SSH logins to nodes with IdM accounts, controlled by HBAC and sudo rules | Make Pods IdM clients: containers do not see the host's SSSD |
| The IdM root CA in each node's trust store (for registries with IdM certificates, for example) | Authenticate users to the Kubernetes API (that is OIDC through Keycloak: [[identity-across-kubernetes-hpc-cephfs_en\|VI.I.03 identity across systems]]) |
| Consistent user and group names for numeric IDs on nodes (CephFS mounts, `hostPath`) | Change kubelet or the container runtime |

### 3.2 Kubespray and host names

Kubespray sets the OS host name to the inventory name (`override_system_hostname: true`) and runs kubelet with `--hostname-override` set to `kube_override_hostname` (default: the inventory name).

- Best: use FQDNs as inventory names (`k8s-w01.idm.example.com`).
- With short inventory names: set `override_system_hostname: false` before enrolling, so later Kubespray runs do not revert the FQDN host name. Because of `kube_override_hostname`, the Kubernetes node name does not change. Compare `kubectl get nodes` before and after.

### 3.3 IdM objects (once)

```bash
kinit alice-adm
ipa hostgroup-add k8s-nodes --desc="Kubernetes nodes"
ipa automember-add --type=hostgroup k8s-nodes
ipa automember-add-condition --type=hostgroup k8s-nodes --key=fqdn \
  --inclusive-regex='^k8s-[a-z0-9-]+\.idm\.example\.com$'

ipa group-add k8s-admins --desc="Kubernetes node administrators"
ipa group-add-member k8s-admins --users=bob

ipa hbacrule-add k8s_admins_login
ipa hbacrule-add-user k8s_admins_login --groups=k8s-admins
ipa hbacrule-add-host k8s_admins_login --hostgroups=k8s-nodes
ipa hbacrule-add-service k8s_admins_login --hbacsvcs=sshd --hbacsvcs=sudo --hbacsvcs=sudo-i

ipa sudorule-add k8s_admins_sudo --cmdcat=all --runasusercat=all --runasgroupcat=all
ipa sudorule-add-user k8s_admins_sudo --groups=k8s-admins
ipa sudorule-add-host k8s_admins_sudo --hostgroups=k8s-nodes
```

New nodes whose names match the regular expression join `k8s-nodes` automatically and inherit the rules.

### 3.4 Option A: Ansible, all nodes at once

On the controller: `ansible-galaxy collection install freeipa.ansible_freeipa` (or `sudo dnf install ansible-freeipa`).

```yaml
# inventory/idm-clients.yml
all:
  children:
    ipaclients:
      hosts:
        k8s-cp01.idm.example.com:
        k8s-w01.idm.example.com:
        k8s-w02.idm.example.com:
      vars:
        ipaclient_domain: idm.example.com
        ipaclient_realm: IDM.EXAMPLE.COM
        ipaclient_mkhomedir: true
        ipaclient_ntp_servers: [ntp1.example.com, ntp2.example.com]   # or ipaclient_no_ntp: true
        ipaadmin_principal: admin
        ipaadmin_password: "{{ vault_ipaadmin_password }}"
```

```yaml
# enroll-idm-clients.yml
- name: Enrol hosts into IdM
  hosts: ipaclients
  become: true
  vars_files:
    - vault/idm.yml            # ansible-vault encrypted: vault_ipaadmin_password
  roles:
    - role: freeipa.ansible_freeipa.ipaclient
      state: present
```

```bash
ansible-playbook -i inventory/idm-clients.yml enroll-idm-clients.yml --ask-vault-pass
ansible-playbook -i inventory/idm-clients.yml enroll-idm-clients.yml --ask-vault-pass \
  --limit k8s-w03.idm.example.com          # a new node later
```

There is deliberately no `ipaservers` group in this inventory: without it, the role discovers the servers through DNS, and the nodes keep SRV-based failover.

### 3.5 Option B: one node by hand

```bash
# On an admin host
kinit alice-adm
ipa host-add k8s-w01.idm.example.com --random          # prints "Random password: ..."

# On k8s-w01
sudo dnf -y install ipa-client
sudo ipa-client-install --unattended --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --password='ONE-TIME-PASSWORD' --mkhomedir \
  --ntp-server=ntp1.example.com --ntp-server=ntp2.example.com
```

### 3.6 Verify on a node

```bash
id bob                                         # uid=1NNNNNN(bob) ... k8s-admins (UID from the IdM range)
sudo sssctl domain-status idm.example.com      # online, servers discovered
ipa hostgroup-show k8s-nodes                   # node listed (automember)
ssh bob@k8s-w01.idm.example.com                # from bob's workstation; then: sudo -l
```

### 3.7 Pods that need IdM

Never enrol Pods as hosts, and never mount a host keytab into a Pod. Each need has its own mechanism:

| Need | How |
|---|---|
| Trust IdM TLS (LDAPS, HTTPS) | ConfigMap with the verified `ca.crt`: [[kubernetes-trust-freeipa-ca_en\|VI.F.01 Kubernetes: Trusting the FreeIPA CA]] |
| Resolve `*.idm.example.com`, reach the servers | CoreDNS forwarding and NetworkPolicy egress: [[kubernetes-trust-freeipa-ca_en#6. Network path from a Pod to FreeIPA\|VI.F.01 network path from a Pod]] |
| Look up users and check passwords (JupyterHub, Keycloak) | LDAPS with a system account: [[freeipa-ldap-and-kerberos_en#5. Application bind accounts\|VI.E.07 bind accounts]] |
| Run as the user's UID/GID | The spawner sets `runAsUser`/`runAsGroup` from IdM: [[identity-across-kubernetes-hpc-cephfs_en\|VI.I.03 identity across systems]] |

## 4. A personal Ubuntu workstation (Ubuntu 26.04 LTS)

### 4.1 Option A: enrol it

Ubuntu 26.04 ships `freeipa-client` 4.13 in `universe`; it pulls in SSSD, `krb5-user` and `oddjob-mkhomedir`.

```bash
sudo hostnamectl set-hostname ws01.idm.example.com     # static FQDN; enrolment breaks if DHCP renames the host
dig +short SRV _ldap._tcp.idm.example.com              # must list the IdM servers (institution LAN or VPN DNS)
sudo apt update && sudo apt install -y freeipa-client
sudo ipa-client-install --domain=idm.example.com --realm=IDM.EXAMPLE.COM --mkhomedir
#   User authorized to enroll computers: alice-adm
#   Password for alice-adm@IDM.EXAMPLE.COM: ...
```

On Ubuntu, `--mkhomedir` runs `pam-auth-update --enable mkhomedir`. If DNS comes from systemd-resolved, `resolvectl status` shows which link (LAN, VPN) answers for `idm.example.com`.

Allow yourself to log in to the workstation (there is no `allow_all` rule):

```bash
ipa hbacrule-add ws01_owner --servicecat=all
ipa hbacrule-add-user ws01_owner --users=alice
ipa hbacrule-add-host ws01_owner --hosts=ws01.idm.example.com
ipa hbactest --user=alice --host=ws01.idm.example.com --service=sshd
```

Check and use it:

```bash
id alice                                   # IdM UID from the 1000000 range
kinit alice-adm && klist                   # Kerberos ticket
ssh alice-adm@ipa01.idm.example.com        # no password prompt: Kerberos single sign-on
```

- If your **local** user name equals your IdM user name, the local account wins (`files` comes before `sss`). Either keep the local account and run `kinit alice@IDM.EXAMPLE.COM` when needed, or log in at the GDM screen as the IdM user ("Not listed?").
- After one online login, SSSD caches the credentials, so IdM logins also work off-network.
- The Firefox snap may ignore the system trust store; import the root CA in Firefox if the Web UI shows a warning.

### 4.2 Option B: no enrolment, only Kerberos and the Web UI

```bash
sudo apt install -y krb5-user
sudo tee /etc/krb5.conf >/dev/null <<'EOF'
[libdefaults]
    default_realm = IDM.EXAMPLE.COM
    dns_lookup_kdc = true
    rdns = false
[domain_realm]
    .idm.example.com = IDM.EXAMPLE.COM
    idm.example.com = IDM.EXAMPLE.COM
EOF
kinit alice@IDM.EXAMPLE.COM
ssh -o GSSAPIAuthentication=yes alice@node01.idm.example.com
```

The `tee` command replaces `/etc/krb5.conf`; skip this option if the file already configures other realms. For the Web UI, trust the IdM CA as described in [[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI.E.08 Certificate Authority §5]] (copy, compare the fingerprint, install).

## 5. Automount (NFS home directories)

```bash
ipa automountlocation-add default                 # usually exists already
ipa automountmap-add-indirect default auto.home --mount=/home
ipa automountkey-add default auto.home --key='*' --info='-fstype=nfs4,sec=krb5 nfs01.idm.example.com:/export/home/&'
sudo ipa-client-automount --location=default      # on each client (Rocky 10.2+: --domain= for another DNS domain)
```

## 6. Re-enrol, remove, rename

```bash
sudo ipa-client-install --uninstall                       # on the client
ipa host-del node01.idm.example.com --updatedns           # on an admin workstation
sudo ipa-client-install --keytab=/etc/krb5.keytab --unattended   # re-enrol with the existing keytab
```

**Renaming a client:** record its services, certificates and host groups (`ipa host-show`, `ipa service-find --man-by-hosts=…`), uninstall, rename, re-enrol, then re-create the services, certificates and memberships. With external DNS, update its A and PTR records too.

## 7. References

- [ipa-client-install(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/client/man/ipa-client-install.1) (FreeIPA 4.13); ansible-freeipa [ipaclient role variables](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaclient/README.md).
- Kubespray defaults: `override_system_hostname` in [roles/bootstrap_os](https://github.com/kubernetes-sigs/kubespray/blob/master/roles/bootstrap_os/defaults/main.yml), `kube_override_hostname` in [roles/kubespray_defaults](https://github.com/kubernetes-sigs/kubespray/blob/master/roles/kubespray_defaults/defaults/main/main.yml).
