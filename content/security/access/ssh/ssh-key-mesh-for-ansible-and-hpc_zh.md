---
title: "VI.D.03 面向 Ansible 与 HPC 集群的 SSH 密钥网格"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/ssh_key_mesh_for_ansible_and_hpc_zh
---

[[ssh-key-mesh-for-ansible-and-hpc_en|VI.D.03 English]] · [[security/access/ssh/index|VI.D.00 SSH]] · [[identity-and-pki-overview_zh|VI.A.01 身份与 PKI 总览]]

小型集群通常需要两类 SSH 信任：Ansible 控制机以管理员身份登录每个节点，集群账户则从每个节点登录其他每个节点（MPI、作业启动器）。本篇设计这种密钥架构，统计密钥对数量，说明如何在不关闭主机密钥检查的前提下建立初始信任，并给出一个经过测试、幂等的 Ansible playbook。SSH 的机制本身（主机密钥、用户密钥、`known_hosts`、`authorized_keys`）见 [[ssh-host-and-user-keys_zh|VI.D.01 SSH：主机密钥、用户密钥与 SSH 证书]]；为单台机器手工设置密钥登录，见[[linux-ssh-client-and-server_zh#1. 密钥与免密登录|VI.D.02 SSH 客户端与服务器第 1 节]]。

在 FreeIPA 域中，这些大多是现成的：已注册主机从 IdM 获取彼此的主机密钥，IdM 用户可以用 Kerberos 票据登录（见 [[ssh-host-and-user-keys_zh#8. FreeIPA 域中的 SSH|VI.D.01 FreeIPA 域中的 SSH]]）。下面的网格适用于不受 IdM 管理的集群或本地服务账户。

![VI.A.03 海报面板 ⑦（密钥架构）和面板 ⑧（Ansible 各阶段）（英文）](cryptography_ssh_workflow_a3.svg)

## 1. 三种相互独立的密钥角色

| 角色 | 私钥持有者 | 公钥安装位置 | 用途 |
|---|---|---|---|
| **C**：控制机管理员用户密钥 | 控制机上的管理员账户（口令 + agent） | 每个节点上管理员账户的 `authorized_keys` | Ansible 与管理，控制机 → 节点 |
| **U1–U3**：每个节点的集群用户密钥 | 仅该节点上的集群账户 | **其他**节点上集群账户的 `authorized_keys` | 节点 ↔ 节点 SSH（MPI、作业启动） |
| **H1–H3**：每个节点的主机密钥 | 该节点上的 `sshd`（仅 root） | 所有连接该节点的客户端的 `known_hosts`：控制机、其他节点、管理员笔记本 | 证明每个节点的服务器身份 |

控制机只有在运行 `sshd` 时（大多数 Linux 机器都运行）才需要自己的主机密钥；只有需要额外的独立身份时才需要更多用户密钥。

## 2. 需要多少个密钥对？

```text
控制机：  管理员用户密钥对 C            （若运行 sshd，另有自己的主机密钥）
Node01：  集群用户密钥对 U1  +  主机密钥对 H1
Node02：  集群用户密钥对 U2  +  主机密钥对 H2
Node03：  集群用户密钥对 U3  +  主机密钥对 H3
```

| 前提 | 数量 |
|---|---|
| 最简模型（每节点一个主机密钥，控制机不运行 sshd） | 1 + 3 + 3 = **7** |
| 实际默认安装（`ssh-keygen -A` → 每节点 RSA + ECDSA + Ed25519） | 1 + 3 + 3×3 = **13** |
| ……且控制机也运行 sshd | 13 + 3 = **16** |

只要客户端优先使用某一种主机密钥类型，建立信任时每个节点只需分发**一种**（下文用 Ed25519）。OpenSSH 默认的主机密钥算法顺序把 Ed25519 排在第一位（`ssh -G` 可以看到）。

```text
              控制机 (C)
           ┌──────┼──────┐   管理员登录：C → Node01、Node02、Node03
           ▼      ▼      ▼
        Node01 ◄──────► Node02
           ▲  ╲        ╱  ▲
           │   ╲      ╱   │   对等网格：每个节点 ↔ 其他每个节点（6 条有向连接）
           │    ▼    ▼    │
           └──► Node03 ◄──┘
```

## 3. 谁信任什么

| 机器 | 集群用户的 `authorized_keys` | 管理员用户的 `authorized_keys` | 受信任的主机密钥（`/etc/ssh/ssh_known_hosts`） |
|---|---|---|---|
| 控制机 | 发起 SSH 不需要 | — | H1、H2、H3（在建立初始信任时安装） |
| Node01 | U2、U3（带 `from=`） | C | H2、H3 |
| Node02 | U1、U3 | C | H1、H3 |
| Node03 | U1、U2 | C | H1、H2 |

U 和 H 都只指**公钥**。需要注意的细节：

- **每个别名都需要条目。** `known_hosts` 按实际输入的名字匹配。如果作业会连接 `node01`、`node01.cluster.local`、`10.0.0.11` 或 `node01-ib` 这样的互连网络名，它们都必须出现：`node01,node01.cluster.local,10.0.0.11 ssh-ed25519 AAAA…`。
- **主机信任是整机范围的，所以放在 `/etc/ssh/ssh_known_hosts`。** 这样节点上的每个账户（集群用户、管理员、服务）都信任对等节点，无需编辑任何人的个人文件。
- **连接自身**：有些启动器会 SSH 到本机主机名。若如此，把本节点自己的 U 加入自己的 `authorized_keys`，把自己的 H 加入自己的已知主机列表。
- 如果有意让管理员账户和集群账户为同一个，它们的条目可以共存；但角色分离能在某个密钥泄露时限制损害。

## 4. 阶段 0：建立初始信任

Ansible 的 `host_key_checking` **默认开启，必须保持开启**。在 playbook 能运行之前：

1. **控制机信任 H1–H3。** 从**权威渠道**（部署或 cloud-init 日志、带外控制台，或你预先生成并注入的主机密钥）获取每个指纹，与 `ssh-keyscan … | ssh-keygen -lf -` 的结果比对，然后才加入控制机的 `known_hosts`。
2. **C 已在每个节点的管理员账户中授权**：在部署时注入（kickstart、cloud-init 的 `ssh_authorized_keys`），或通过一次 `ssh-copy-id`（用密码登录，且主机密钥已在第 1 步核实）。

此后**每个 Ansible 连接都是双向认证的**：节点证明了 H*i*，控制机证明了 C。因此*通过 Ansible* 读取 `/etc/ssh/ssh_host_ed25519_key.pub` 是收集主机密钥的**已认证**方式，比让节点互相 `ssh-keyscan`（未认证）更安全。这就是下面的阶段 B 通过 Ansible 收集身份的原因。

## 5. 阶段 A–D：先收集身份，再安装信任

```text
阶段 0  建立初始信任（第 4 节）：控制机信任 H1–H3；C 已在各节点授权。

阶段 A  准备账户和密钥
  A1/A2  在每个节点上用固定的 GID/UID 创建集群组和用户；生成 Ui（绝不覆盖）
  A3     确保主机密钥 Hi 存在（仅在缺失时运行 ssh-keygen -A）

阶段 B  收集并校验身份
  B1/B2  通过已认证的 Ansible 连接读取 Hi.pub 和 Ui.pub
  B3     校验：密钥类型正确，只含公钥材料
  B4     发布 ssh_mesh_identity = {host, aliases, host_key, user_key}
  B5     全集群检查：每个节点都已上报；没有重复的主机密钥或用户密钥（克隆镜像、共享主目录）

阶段 C  应用信任（使用对等节点的 ssh_mesh_identity）
  C1     /etc/ssh/ssh_known_hosts：受管块，包含每个对等节点的别名 + Hj
  C2     集群用户的 authorized_keys：每个对等节点的 Uj，带 from="集群网络"
         （保留其他条目：非独占）

阶段 D  验证
  D1     以集群用户身份：ssh -o BatchMode=yes -o StrictHostKeyChecking=yes peer true
  D2     控制机上的 host_key_checking 仍处于开启状态
         （控制机 → 节点的管理员登录已由 Ansible 能够连接这一事实证明）
```

发布（B4）**并不安装信任**。把发现、校验和配置分开，意味着有问题的身份会在 B3 或 B5 就让运行停下来，在任何节点信任它之前。

## 6. 参考 playbook

目录结构：

```text
inventory.ini
group_vars/cluster.yml
ssh_mesh.yml
```

`inventory.ini`：

```ini
[cluster]
node01 ansible_host=10.0.0.11
node02 ansible_host=10.0.0.12
node03 ansible_host=10.0.0.13

[cluster:vars]
ansible_user=admin
```

`group_vars/cluster.yml`：

```yaml
---
# SSH 网格的默认值；如需按主机覆盖，放在 host_vars/ 中。
mesh_user: cluster
mesh_uid: 2001
mesh_gid: 2001
mesh_key_file: .ssh/id_ed25519                   # 相对于用户主目录
mesh_host_key_file: /etc/ssh/ssh_host_ed25519_key.pub
mesh_known_hosts_file: /etc/ssh/ssh_known_hosts  # 系统级主机信任
mesh_authorized_keys_file: ""                    # "" = 用户的 ~/.ssh/authorized_keys
mesh_source_network: 10.0.0.0/24                 # 允许对等登录的来源网络
mesh_aliases: "{{ [inventory_hostname, ansible_host | default(inventory_hostname)] | unique }}"
mesh_peers: "{{ groups['cluster'] | reject('equalto', inventory_hostname) | list }}"   # 保持清单顺序（幂等）
```

`ssh_mesh.yml`：

```yaml
---
# SSH 网格四个阶段（A–D）的参考实现。
# 前提（建立初始信任，在本 playbook 之外完成）：控制机已能用密钥 C 以管理员
# 身份登录每个节点，且控制机的 known_hosts 中已有经带外核实的 H1–H3。
# Ansible 保持 host_key_checking 开启（默认值），因此绝不会连接未经核实的节点。
- name: SSH mesh between cluster nodes
  hosts: cluster
  become: true
  # 变量：group_vars/cluster.yml
  tasks:
    # ---------------- 阶段 A：准备账户和密钥 ----------------
    - name: "A1 | Cluster group with a fixed GID"
      ansible.builtin.group:
        name: "{{ mesh_user }}"
        gid: "{{ mesh_gid }}"
      tags: [phase_a]

    - name: "A2 | Cluster user with a fixed UID and its own Ed25519 key pair (Ui)"
      ansible.builtin.user:
        name: "{{ mesh_user }}"
        uid: "{{ mesh_uid }}"
        group: "{{ mesh_user }}"
        generate_ssh_key: true          # 绝不覆盖已有密钥
        ssh_key_type: ed25519
        ssh_key_file: "{{ mesh_key_file }}"
        ssh_key_comment: "{{ mesh_user }}@{{ inventory_hostname }}"
      register: mesh_account
      tags: [phase_a, always]           # 后续阶段需要 mesh_account

    - name: "A3 | Server host keys (Hi) exist"
      ansible.builtin.command: ssh-keygen -A
      args:
        creates: "{{ mesh_host_key_file | regex_replace('\\.pub$', '') }}"
      tags: [phase_a]

    # ---------------- 阶段 B：收集并校验身份 ----------------
    - name: "B1 | Read the host public key over the authenticated admin connection"
      ansible.builtin.slurp:
        src: "{{ mesh_host_key_file }}"
      register: mesh_host_pub_raw
      tags: [phase_b, phase_c]

    - name: "B2 | Read the cluster-user public key"
      ansible.builtin.slurp:
        src: "{{ mesh_account.ssh_key_file }}.pub"
      register: mesh_user_pub_raw
      tags: [phase_b, phase_c]

    - name: "B3 | Validate both keys: Ed25519, public-key format only"
      ansible.builtin.assert:
        that:
          - (mesh_host_pub_raw.content | b64decode).split() | length >= 2
          - (mesh_host_pub_raw.content | b64decode).split()[0] == 'ssh-ed25519'
          - (mesh_user_pub_raw.content | b64decode).split()[0] == 'ssh-ed25519'
          - "'PRIVATE KEY' not in (mesh_host_pub_raw.content | b64decode)"
          - "'PRIVATE KEY' not in (mesh_user_pub_raw.content | b64decode)"
        fail_msg: "Unexpected key material on {{ inventory_hostname }}"
        quiet: true
      tags: [phase_b, phase_c]

    - name: "B4 | Publish this node's identity as ssh_mesh_identity"
      ansible.builtin.set_fact:
        ssh_mesh_identity:
          host: "{{ inventory_hostname }}"
          aliases: "{{ mesh_aliases }}"
          host_key: "{{ ((mesh_host_pub_raw.content | b64decode).split())[0:2] | join(' ') }}"
          user_key: "{{ (mesh_user_pub_raw.content | b64decode) | trim }}"
      tags: [phase_b, phase_c]

    - name: "B5 | Every node published an identity and no two nodes share a host key"
      ansible.builtin.assert:
        that:
          - groups['cluster'] | map('extract', hostvars, 'ssh_mesh_identity') | select('defined') | list | length == groups['cluster'] | length
          - groups['cluster'] | map('extract', hostvars, ['ssh_mesh_identity', 'host_key']) | unique | length == groups['cluster'] | length
          - groups['cluster'] | map('extract', hostvars, ['ssh_mesh_identity', 'user_key']) | unique | length == groups['cluster'] | length
        fail_msg: "Missing identity or duplicated key (cloned image?). Regenerate before continuing."
        quiet: true
      run_once: true
      tags: [phase_b, phase_c]

    # ---------------- 阶段 C：应用信任 ----------------
    - name: "C1 | Trust peer host keys system-wide (managed block; other lines preserved)"
      ansible.builtin.blockinfile:
        path: "{{ mesh_known_hosts_file }}"
        create: true
        mode: "0644"
        marker: "# {mark} ANSIBLE MANAGED BLOCK: ssh mesh host keys"
        block: |
          {% for peer in mesh_peers %}
          {{ hostvars[peer].ssh_mesh_identity.aliases | join(',') }} {{ hostvars[peer].ssh_mesh_identity.host_key }}
          {% endfor %}
      tags: [phase_c]

    - name: "C2 | Authorize peer cluster-user keys, restricted to the cluster network"
      ansible.posix.authorized_key:
        user: "{{ mesh_user }}"
        path: "{{ mesh_authorized_keys_file or omit }}"
        key: "{{ hostvars[item].ssh_mesh_identity.user_key }}"
        key_options: 'from="{{ mesh_source_network }}",no-agent-forwarding,no-X11-forwarding'
        state: present                 # 非独占：保留其他已授权条目
      loop: "{{ mesh_peers }}"
      tags: [phase_c]

    # ---------------- 阶段 D：验证 ----------------
    - name: "D1 | Node-to-node login works non-interactively with strict host-key checking"
      ansible.builtin.command: >-
        ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes
        -i {{ mesh_account.ssh_key_file }} {{ item }} true
      become_user: "{{ mesh_user }}"
      loop: "{{ mesh_peers }}"
      changed_when: false
      tags: [phase_d]

    - name: "D2 | Host-key checking is still enabled on the controller"
      ansible.builtin.assert:
        that:
          - lookup('ansible.builtin.config', 'HOST_KEY_CHECKING') | bool
        fail_msg: "host_key_checking was disabled; re-enable it instead of bypassing trust"
        quiet: true
      run_once: true
      delegate_to: localhost
      become: false
      tags: [phase_d]
```

```bash
ansible-playbook -i inventory.ini ssh_mesh.yml --check --diff   # 预览
ansible-playbook -i inventory.ini ssh_mesh.yml                  # 执行 A–D
ansible-playbook -i inventory.ini ssh_mesh.yml --tags phase_c   # 只重新应用信任（B 也会运行：它带有 phase_c 标签）
```

在三个模拟节点上的测试结果：阶段 A–C 成功，之后又运行四次均为 `changed=0`（幂等），故意制造的**重复主机密钥**在 B5 被拦下，设置 `ANSIBLE_HOST_KEY_CHECKING=False` 时 D2 失败。node01 上生成的受管块：

```text
# BEGIN ANSIBLE MANAGED BLOCK: ssh mesh host keys
node02,10.0.0.12 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGko9Lb5…
node03,10.0.0.13 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPJcX01r…
# END ANSIBLE MANAGED BLOCK: ssh mesh host keys
```

## 7. 三个 Ansible 陷阱

以下每一条都曾让 playbook 的早期版本出错：

1. **play 级别的 `vars:` 会覆盖清单和 `host_vars`。** 放在 play 中的默认值会悄悄忽略按主机的覆盖。默认值应放在 `group_vars/`（或角色的 `defaults/`）中。
2. **`--skip-tags` 只要任务的*任一*标签被跳过就跳过该任务。** A2 注册了后续阶段需要的 `mesh_account`，所以给它加上 `always` 标签。
3. **`difference` 过滤器返回的结果顺序是随机的**（它经过 Python `set`）。用它构建 `mesh_peers` 时，每次运行都会以不同顺序重写 `known_hosts` 块并报告 `changed`。`reject('equalto', …)` 能保持清单顺序。

## 8. UID/GID 与共享主目录

- **每个节点上一致的 UID/GID** 对共享文件系统（NFS、Lustre、GPFS、CephFS）和作业身份很重要，但它**不**授权 SSH 登录。在 FreeIPA 域中，这些编号由 IdM 分配（见[[freeipa-users-groups-and-policy_zh|VI.E.06 用户与组]]）。
- **如果主目录是共享的**（NFS `/home`），`~cluster/.ssh/` 对所有节点而言是**同一个**目录：
  - 每节点生成密钥会争抢同一个 `id_ed25519`，因此不可能有相互独立的每节点用户密钥。B5 会因用户密钥重复而失败，这正是预期的警告。
  - 这种情况下通常的设计是只生成**一个**集群用户密钥对，其公钥放在共享的 `authorized_keys` 中。也可以改用基于主机的认证（见[[ssh-host-and-user-keys_zh#6. HPC 中常见的替代方案|VI.D.01 替代方案]]）。
  - 无论哪种设计，主机密钥都按节点区分，因为 `/etc/ssh` 是本地的；主机信任放在本地的 `/etc/ssh/ssh_known_hosts` 中。

## 9. 验证与排错

D1 才是真正的测试：集群用户以 `BatchMode=yes` 和 `StrictHostKeyChecking=yes` 从每个节点登录每个对等节点，任何缺失的密钥或别名都会立即失败，而不是弹出询问。登录失败时，参照 [[ssh-host-and-user-keys_zh#7. 故障排查|VI.D.01 SSH 故障排查]]中的现象表；网格中最常见的问题是受管 `known_hosts` 块中缺少别名、`from=` 网络与实际使用的接口不符，以及集群用户主目录权限不对。

## 10. 小结

```text
初始信任  控制机信任 H1–H3（指纹经带外核实）；C 已在各节点授权
收集      通过已认证的 Ansible 连接读取 Hi 和 Ui；校验；发布
检查      每个节点都已上报；没有重复密钥（克隆镜像、共享主目录）
安装      对等节点的主机密钥 → /etc/ssh/ssh_known_hosts；对等节点的用户密钥 → 带 from= 的 authorized_keys
验证      从每个节点到每个对等节点，使用 BatchMode + 严格主机密钥检查
```
