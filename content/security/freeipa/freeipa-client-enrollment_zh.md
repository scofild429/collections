---
title: "VI-E-05 客户端注册"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/freeipa_client_enrollment_zh
---

[[freeipa-client-enrollment_en|VI-E-05 English]] · [[security/freeipa/index|VI-E FreeIPA]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

**注册**（enrolment）就是让一台 Linux 机器加入 IdM 域，很像一台笔记本加入公司网络。加入以后，这台机器有了自己的 Kerberos 身份，信任 IdM CA，并且能通过 SSSD 查找 IdM 用户、让他们登录。

这一篇讲怎样注册 Rocky Linux 10 机器、Kubernetes 节点和一台个人 Ubuntu 工作站，还讲自动挂载和重新注册。谁可以登录到哪里，由[[freeipa-users-groups-and-policy_zh|VI-E-06 用户、组与访问策略]]里的规则决定；登录时 SSSD 内部发生了什么，见 [[linux-identity-sssd-nss-pam_zh|VI-I-01 Linux 身份：SSSD、NSS 与 PAM]]。

## 1. 注册做了什么

`ipa-client-install`：

- 创建**主机条目**和它的 keytab `/etc/krb5.keytab`（`host/<fqdn>@IDM.EXAMPLE.COM`），也就是这台机器自己的密码文件；
- 写入 `/etc/sssd/sssd.conf`、`/etc/krb5.conf`、`/etc/ipa/ca.crt`、`/etc/ipa/default.conf` 和 `/etc/openldap/ldap.conf`；
- 把 IdM 根 CA 加进系统的信任名单；
- 设置 NSS 和 PAM（Rocky 上是 authselect 的 `sssd` 配置文件，Ubuntu 上是 `pam-auth-update`）；
- 设置 OpenSSH（GSSAPI、从 IdM 取用户的 SSH 密钥、把主机密钥发布到 IdM；见 [[ssh-host-and-user-keys_zh#8. FreeIPA 域中的 SSH|VI-D-01 FreeIPA 域中的 SSH]]）；
- 设置 chrony（时间同步），除非你加了 `-N`。

**你需要：**一个**固定的完整主机名（FQDN）**；A 和 PTR 记录；这台机器能查到的 SRV 记录（[[freeipa-dns-records_zh|VI-E-02 DNS 记录]]）；时钟同步；这台机器能连到 IdM 的端口（[[freeipa-server-installation_zh#2.1 端口|VI-E-03 端口]]）。

Red Hat 在 RHEL 10 的 *Installing Identity Management* 手册里列出它支持哪些客户端系统。Ubuntu 等其他系统也能正常使用，但 Red Hat 不提供支持。

## 2. Rocky Linux 客户端

```bash
# 交互式，DNS 自动发现（会提示输入有权限的用户）
sudo dnf -y install ipa-client
sudo ipa-client-install --mkhomedir
```

如果不想手动输入任何东西，可以改用在服务器上生成的一次性密码：

```bash
# 管理工作站
kinit alice-adm
ipa host-add node01.idm.example.com --random          # 打印 "Random password: …"
# node01
sudo ipa-client-install --unattended --mkhomedir --password='ONE-TIME-PASSWORD'
# 自动发现无法工作时（主机不在 IdM DNS 域内、没有 SRV 记录）：
sudo ipa-client-install --unattended --mkhomedir --password='ONE-TIME-PASSWORD' \
  --domain=idm.example.com --server=ipa01.idm.example.com --realm=IDM.EXAMPLE.COM
```

`host-add` 要求 A 记录已经存在，否则加 `--force`。机器注册成功后，一次性密码就失效了。

| 选项 | 用途 |
|---|---|
| `--principal=… --password=…` | 用一个有权限的用户的名字和密码注册，而不是用一次性密码 |
| `--enable-dns-updates` | 客户端自己更新 A/PTR 记录（GSS-TSIG；只适用于集成 DNS） |
| `--mkhomedir` | 第一次登录时创建主目录（`oddjob-mkhomedir`） |
| `--server` | 把客户端绑在固定的服务器上，并关掉通过 DNS 找服务器。不要用它，原因见 [[freeipa-replicas-and-topology_zh#5. 客户端如何得知新服务器\|VI-E-04 副本与拓扑 §5]] |
| `--ntp-server`、`-N` | 时间设置 |
| `--force-join` | 覆盖已有的主机条目，重新注册 |
| `--keytab=/etc/krb5.keytab` | 用已有的主机 keytab 重新注册，不用手动输入任何东西 |
| `--automount-location=default` | 注册时顺便设置自动挂载（否则用 `ipa-client-automount`，见第 5 节） |

- 自动发现服务器的方法，是在客户端自己的域和它的各级上级域里查找 `_ldap._tcp` SRV 记录；不在 IdM DNS 域里的机器需要加 `--domain`。
- 日志：`/var/log/ipaclient-install.log`。
- 安装程序会把 `/etc/openldap/ldap.conf` 和 `/etc/sssd/sssd.conf` 里原有的设置注释掉，而不是删掉；之后记得清理。

**测试：**

```bash
id admin                       # 通过 SSSD 解析
getent passwd alice
kinit alice && klist
ssh alice@node01.idm.example.com
sudo sssctl domain-status idm.example.com
sudo sssctl user-checks alice  # SSSD 对 alice 的了解，以及 HBAC 是否允许她
authselect current             # 必须选中 'sssd' 配置文件
```

- 在没有 IPv6 的客户端上，往 `/etc/sssd/sssd.conf` 的 `[domain/idm.example.com]` 段里加上 `lookup_family_order = ipv4_only`。
- Rocky 10 的 SSSD 不能再列出所有用户了：不带名字的 `getent passwd` 只显示本地用户。按名字查用户。

## 3. Kubernetes 节点

### 3.1 能带来什么，不能做什么

| 能带来 | 不能做 |
|---|---|
| 用 IdM 账户 SSH 登录节点，由 HBAC 和 sudo 规则控制 | 把 Pod 变成 IdM 客户端：容器看不到这台机器的 SSSD |
| 每个节点的信任名单里都有 IdM 根 CA（比如给使用 IdM 证书的镜像仓库用） | 让用户登录 Kubernetes API（这要用经由 Keycloak 的 OIDC，见 [[identity-across-kubernetes-hpc-cephfs_zh\|VI-I-03 跨系统身份]]） |
| 每个节点上，同一个 ID 号对应同样的用户名和组名（CephFS 挂载、`hostPath`） | 改动 kubelet 或容器运行时 |

### 3.2 Kubespray 与主机名

Kubespray 把操作系统的主机名设成清单里的名字（`override_system_hostname: true`），并让 kubelet 带着 `--hostname-override` 运行，值为 `kube_override_hostname`（默认是清单里的名字）。

- 最好在清单里用完整名字（FQDN），比如 `k8s-w01.idm.example.com`。
- 清单里用短名字时：注册前设置 `override_system_hostname: false`，这样以后再跑 Kubespray 不会把完整主机名改回去。因为有 `kube_override_hostname`，Kubernetes 的节点名不会变。注册前后各运行一次 `kubectl get nodes`，对比一下。

### 3.3 IdM 对象（只需一次）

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

名字符合这个模式的新节点会自动加入 `k8s-nodes`，并适用它的规则。

### 3.4 方式 A：用 Ansible 一次注册所有节点

在控制机上：`ansible-galaxy collection install freeipa.ansible_freeipa`（或 `sudo dnf install ansible-freeipa`）。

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
        ipaclient_ntp_servers: [ntp1.example.com, ntp2.example.com]   # 或 ipaclient_no_ntp: true
        ipaadmin_principal: admin
        ipaadmin_password: "{{ vault_ipaadmin_password }}"
```

```yaml
# enroll-idm-clients.yml
- name: Enrol hosts into IdM
  hosts: ipaclients
  become: true
  vars_files:
    - vault/idm.yml            # ansible-vault 加密：vault_ipaadmin_password
  roles:
    - role: freeipa.ansible_freeipa.ipaclient
      state: present
```

```bash
ansible-playbook -i inventory/idm-clients.yml enroll-idm-clients.yml --ask-vault-pass
ansible-playbook -i inventory/idm-clients.yml enroll-idm-clients.yml --ask-vault-pass \
  --limit k8s-w03.idm.example.com          # 之后加入的新节点
```

这个清单里故意没有 `ipaservers` 组：没有它，角色就通过 DNS 找服务器，某台服务器坏了时，节点仍能借助 SRV 记录换到另一台。

### 3.5 方式 B：手工注册单个节点

```bash
# 在管理主机上
kinit alice-adm
ipa host-add k8s-w01.idm.example.com --random          # 打印 "Random password: ..."

# 在 k8s-w01 上
sudo dnf -y install ipa-client
sudo ipa-client-install --unattended --domain=idm.example.com --realm=IDM.EXAMPLE.COM \
  --password='ONE-TIME-PASSWORD' --mkhomedir \
  --ntp-server=ntp1.example.com --ntp-server=ntp2.example.com
```

### 3.6 在节点上验证

```bash
id bob                                         # uid=1NNNNNN(bob) ... k8s-admins（UID 来自 IdM 范围）
sudo sssctl domain-status idm.example.com      # 在线，已发现服务器
ipa hostgroup-show k8s-nodes                   # 节点已列出（automember）
ssh bob@k8s-w01.idm.example.com                # 从 bob 的工作站登录；然后：sudo -l
```

### 3.7 需要 IdM 的 Pod

绝不要把 Pod 当成机器注册，也绝不要把机器的 keytab 放进 Pod。每种需求都有自己的办法：

| 需求 | 怎么做 |
|---|---|
| 信任 IdM 的 TLS（LDAPS、HTTPS） | 用 ConfigMap 提供检查过的 `ca.crt`：[[kubernetes-trust-freeipa-ca_zh\|VI-F-01 Kubernetes：信任 FreeIPA CA]] |
| 查得到 `*.idm.example.com`，连得上服务器 | CoreDNS 转发和 NetworkPolicy 出站规则：[[kubernetes-trust-freeipa-ca_zh#6. 从 Pod 到 FreeIPA 的网络路径\|VI-F-01 从 Pod 出发的网络路径]] |
| 查用户、检查密码（JupyterHub、Keycloak） | 用一个系统账户走 LDAPS：[[freeipa-ldap-and-kerberos_zh#5. 应用绑定账户\|VI-E-07 绑定账户]] |
| 以用户的 UID/GID 运行 | 由 spawner 按 IdM 里的信息设置 `runAsUser`/`runAsGroup`：[[identity-across-kubernetes-hpc-cephfs_zh\|VI-I-03 跨系统身份]] |

## 4. 个人 Ubuntu 工作站（Ubuntu 26.04 LTS）

### 4.1 方式 A：注册它

Ubuntu 26.04 在 `universe` 中提供 `freeipa-client` 4.13；它会带上 SSSD、`krb5-user` 和 `oddjob-mkhomedir`。

```bash
sudo hostnamectl set-hostname ws01.idm.example.com     # 静态 FQDN；如果 DHCP 改了主机名，注册就会失效
dig +short SRV _ldap._tcp.idm.example.com              # 必须列出 IdM 服务器（机构局域网或 VPN 的 DNS）
sudo apt update && sudo apt install -y freeipa-client
sudo ipa-client-install --domain=idm.example.com --realm=IDM.EXAMPLE.COM --mkhomedir
#   User authorized to enroll computers: alice-adm
#   Password for alice-adm@IDM.EXAMPLE.COM: ...
```

在 Ubuntu 上，`--mkhomedir` 会运行 `pam-auth-update --enable mkhomedir`。如果 DNS 来自 systemd-resolved，`resolvectl status` 会显示是哪个连接（局域网、VPN）在回答 `idm.example.com`。

允许你自己登录这台工作站（这里没有 `allow_all` 规则）：

```bash
ipa hbacrule-add ws01_owner --servicecat=all
ipa hbacrule-add-user ws01_owner --users=alice
ipa hbacrule-add-host ws01_owner --hosts=ws01.idm.example.com
ipa hbactest --user=alice --host=ws01.idm.example.com --service=sshd
```

检查一下，然后开始使用：

```bash
id alice                                   # 来自 1000000 范围的 IdM UID
kinit alice-adm && klist                   # Kerberos 票据
ssh alice-adm@ipa01.idm.example.com        # 不提示密码：Kerberos 单点登录
```

- 如果你的**本地**用户名和 IdM 用户名一样，本地账户优先（`files` 排在 `sss` 前面）。要么继续用本地账户，需要时运行 `kinit alice@IDM.EXAMPLE.COM`；要么在 GDM 登录界面以 IdM 用户登录（“未列出？”）。
- 联网时登录过一次后，SSSD 会留一份你的登录信息，所以离开网络也能用 IdM 账户登录。
- snap 版的 Firefox 可能不理会系统的信任名单；如果 IdM 网页显示警告，就在 Firefox 里导入根 CA。

### 4.2 方式 B：不注册，只用 Kerberos 和 Web UI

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

`tee` 命令会替换掉 `/etc/krb5.conf`；如果这个文件已经设置了别的领域（realm），就别用这个办法。要用网页，按[[freeipa-certificate-authority_zh#5. 建立对 IdM CA 的初始信任|VI-E-08 证书颁发机构第 5 节]]信任 IdM CA（复制、比对指纹、安装）。

## 5. Automount（NFS 主目录）

```bash
ipa automountlocation-add default                 # 通常已经存在
ipa automountmap-add-indirect default auto.home --mount=/home
ipa automountkey-add default auto.home --key='*' --info='-fstype=nfs4,sec=krb5 nfs01.idm.example.com:/export/home/&'
sudo ipa-client-automount --location=default      # 在每台客户端上（Rocky 10.2+：其他 DNS 域用 --domain=）
```

## 6. 重新注册、移除、重命名

```bash
sudo ipa-client-install --uninstall                       # 在客户端上
ipa host-del node01.idm.example.com --updatedns           # 在管理工作站上
sudo ipa-client-install --keytab=/etc/krb5.keytab --unattended   # 用已有 keytab 重新注册
```

**给客户端改名：**先记下它的服务、证书和主机组（`ipa host-show`、`ipa service-find --man-by-hosts=…`），卸载，改名，重新注册，再把服务、证书和成员关系重新建起来。用外部 DNS 时，还要更新它的 A 和 PTR 记录。

## 7. 参考资料

- [ipa-client-install(1)](https://github.com/freeipa/freeipa/blob/ipa-4-13/client/man/ipa-client-install.1)（FreeIPA 4.13）；ansible-freeipa [ipaclient 角色变量](https://github.com/freeipa/ansible-freeipa/blob/master/roles/ipaclient/README.md)。
- Kubespray 默认值：[roles/bootstrap_os](https://github.com/kubernetes-sigs/kubespray/blob/master/roles/bootstrap_os/defaults/main.yml) 中的 `override_system_hostname`，[roles/kubespray_defaults](https://github.com/kubernetes-sigs/kubespray/blob/master/roles/kubespray_defaults/defaults/main/main.yml) 中的 `kube_override_hostname`。
