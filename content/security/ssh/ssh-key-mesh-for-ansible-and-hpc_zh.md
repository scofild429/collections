---
title: "VI-D-03 SSH 密钥网格"
unlisted: true
permalink: infra/ssh_freeipa_and_kubernetes/ssh_key_mesh_for_ansible_and_hpc_zh
---

[[ssh-key-mesh-for-ansible-and-hpc_en|VI-D-03 English]] · [[security/ssh/index|VI-D SSH]] · [[identity-and-pki-overview_zh|VI-A-01 身份与 PKI 总览]]

一个小型计算集群通常需要两种 SSH 信任。Ansible 控制机（运行配置脚本的那台机器）以管理员身份登录每个节点；一个共用的集群账户则从每个节点登录其他每个节点，MPI 和作业启动器这类程序需要这样。

这一篇规划这些密钥，统计最后有多少个密钥对，并演示怎样安全地建立初始信任。整个过程都不关闭“这真是那台服务器吗？”的检查（主机密钥检查）。最后给出一个测试过、可以放心反复运行（**幂等**，idempotent）的 Ansible playbook。

SSH 本身的机制（主机密钥、用户密钥、`known_hosts`、`authorized_keys`）见 [[ssh-host-and-user-keys_zh|VI-D-01 SSH：主机密钥、用户密钥与 SSH 证书]]；为单台机器手工设置密钥登录，见[[linux-ssh-client-and-server_zh#1. 密钥与免密登录|VI-D-02 SSH 客户端与服务器第 1 节]]。

在 FreeIPA 域里，这些大多已经就绪：已加入域的机器从 IdM 获取彼此的主机密钥，IdM 用户可以用 Kerberos 票据登录（见 [[ssh-host-and-user-keys_zh#8. FreeIPA 域中的 SSH|VI-D-01 FreeIPA 域中的 SSH]]）。下面的网状信任适用于不由 IdM 管理的集群或本地服务账户。

![VI-A-03 海报面板 ④（密钥架构）和面板 ⑤（Ansible 各阶段）（英文）](cryptography_ssh_workflow_a3.svg)

## 1. 三种相互独立的密钥角色

| 角色 | 私钥由谁持有 | 公钥安装在哪里 | 用途 |
|---|---|---|---|
| **C**：控制机管理员的用户密钥 | 控制机上的管理员账户（口令 + agent） | 每个节点上管理员账户的 `authorized_keys` | Ansible 和管理工作，控制机 → 节点 |
| **U1–U3**：每个节点的集群用户密钥 | 只在这个节点上的集群账户 | **其他**节点上集群账户的 `authorized_keys` | 节点 ↔ 节点 SSH（MPI、启动作业） |
| **H1–H3**：每个节点的主机密钥 | 这个节点上的 `sshd`（只有 root 能读） | 每台连接这个节点的机器的 `known_hosts`：控制机、其他节点、管理员的笔记本 | 证明每个节点的身份 |

控制机只有在运行 `sshd` 时（大多数 Linux 机器都运行）才需要自己的主机密钥；只有你想要更多彼此独立的身份时，才需要更多用户密钥。

## 2. 需要多少个密钥对？

```text
控制机：  管理员用户密钥对 C            （若运行 sshd，另有自己的主机密钥）
Node01：  集群用户密钥对 U1  +  主机密钥对 H1
Node02：  集群用户密钥对 U2  +  主机密钥对 H2
Node03：  集群用户密钥对 U3  +  主机密钥对 H3
```

| 前提 | 数量 |
|---|---|
| 最简模型（每个节点一个主机密钥，控制机不运行 sshd） | 1 + 3 + 3 = **7** |
| 实际的默认安装（`ssh-keygen -A` → 每个节点 RSA + ECDSA + Ed25519） | 1 + 3 + 3×3 = **13** |
| ……再加上控制机也运行 sshd | 13 + 3 = **16** |

建立信任时，每个节点只需分发**一种**主机密钥类型（下文用 Ed25519），前提是发起连接的一方优先使用这种类型。OpenSSH 的默认顺序把 Ed25519 排在第一（`ssh -G` 可以看到）。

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
| 控制机 | 只向外发起 SSH，不需要 | — | H1、H2、H3（在建立初始信任时安装） |
| Node01 | U2、U3（带 `from=`） | C | H2、H3 |
| Node02 | U1、U3 | C | H1、H3 |
| Node03 | U1、U2 | C | H1、H2 |

这里 U 和 H 都只指**公钥**。几个重要的细节：

- **每个别名都要有对应的条目。**`known_hosts` 按实际输入的名字匹配。如果作业会连 `node01`、`node01.cluster.local`、`10.0.0.11`，或者 `node01-ib` 这种高速网络的名字，它们全都要列出来：`node01,node01.cluster.local,10.0.0.11 ssh-ed25519 AAAA…`。
- **主机信任对整台机器生效，所以放在 `/etc/ssh/ssh_known_hosts`。**这样节点上的每个账户（集群用户、管理员、服务）都信任其他节点，不用修改任何人的个人文件。
- **连接自己**：有些作业启动器会 SSH 到自己的主机名。如果你的启动器也这样做，就把这个节点自己的 U 加进它自己的 `authorized_keys`，把它自己的 H 加进它自己的已知主机列表。
- 如果有意让管理员账户和集群账户使用同一个账户，它们的条目可以放在一起；把角色分开，能在某个密钥泄露时限制损失。

## 4. 阶段 0：建立初始信任

Ansible 的 `host_key_checking` **默认是开启的，而且必须一直保持开启**。在 playbook 能运行之前：

1. **控制机信任 H1–H3。**从一个**你信得过的来源**（安装或 cloud-init 日志、独立的管理控制台，或者你事先生成、亲手放到机器上的主机密钥）获取每个指纹（密钥的一段简短摘要），和 `ssh-keyscan … | ssh-keygen -lf -` 的结果比对，然后才把它加进控制机的 `known_hosts`。
2. **允许 C 登录每个节点的管理员账户**：在装机时放入公钥（kickstart、cloud-init 的 `ssh_authorized_keys`），或者运行一次 `ssh-copy-id`。这次运行用密码登录，而主机密钥已在第 1 步核对过。

从这以后，**每条 Ansible 连接的两端都证明了自己是谁**：节点证明了 H*i*，控制机证明了 C。所以*通过 Ansible* 读取 `/etc/ssh/ssh_host_ed25519_key.pub`，是收集主机密钥的一种**可信**办法，比让节点互相 `ssh-keyscan` 更安全（那样中间的任何人都能伪造密钥）。这就是下面阶段 B 通过 Ansible 收集身份的原因。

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

发布（B4）这一步**还不安装信任**。把“收集”“检查”“安装”分成不同的步骤，有问题的身份就会在 B3 或 B5 让运行停下来，而且是在任何节点信任它之前。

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

在三个模拟节点上测试过：阶段 A–C 都成功；之后又运行了四次，都报告 `changed=0`（没有需要修改的内容，所以可以放心重复运行）；一个**故意复制到两个节点上的主机密钥**在 B5 被发现；设置 `ANSIBLE_HOST_KEY_CHECKING=False` 时 D2 失败。node01 上最后得到的块：

```text
# BEGIN ANSIBLE MANAGED BLOCK: ssh mesh host keys
node02,10.0.0.12 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIGko9Lb5…
node03,10.0.0.13 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIPJcX01r…
# END ANSIBLE MANAGED BLOCK: ssh mesh host keys
```

## 7. 三个 Ansible 陷阱

下面每一条都曾让 playbook 的早期草稿出错：

1. **在 play 里设的 `vars:` 会覆盖清单和 `host_vars`。**放在 play 里的默认值，会悄悄忽略单台主机的设置。默认值应该放在 `group_vars/`（或角色的 `defaults/`）里。
2. **只要任务的*任何一个*标签被 `--skip-tags` 跳过，整个任务就会被跳过。**A2 保存了后面阶段需要的 `mesh_account`，所以给它打上 `always` 标签。
3. **`difference` 过滤器返回的结果顺序是随机的**（它要经过一个 Python `set`）。用它来构建 `mesh_peers`，每次运行都会以不同顺序重写 `known_hosts` 块，并报告 `changed`。`reject('equalto', …)` 能保持清单里的顺序。

## 8. UID/GID 与共享主目录

- 每个节点上**相同的用户和组 ID 号（UID/GID）**，对共享文件系统（NFS、Lustre、GPFS、CephFS）和区分作业的归属很重要。但它们**不**让任何人通过 SSH 登录。在 FreeIPA 域里，这些号码由 IdM 分配（[[freeipa-users-groups-and-policy_zh|VI-E-06 用户与组]]）。
- **如果主目录是共享的**（NFS `/home`），`~cluster/.ssh/` 对所有节点来说是**同一个**目录：
  - 如果每个节点都生成自己的密钥，它们就会争用同一个 `id_ed25519`，所以每个节点不可能有各自独立的用户密钥。B5 会因为用户密钥重复而失败，这正是你想要的警告。
  - 这时通常的设计是只生成一次、只生成**一个**集群用户密钥对，并把公钥放在共享的 `authorized_keys` 里。或者改用基于主机的登录（[[ssh-host-and-user-keys_zh#6. HPC 中常见的替代方案|VI-D-01 替代方案]]）。
  - 不管哪种设计，主机密钥都是每个节点各一份，因为 `/etc/ssh` 在本地；主机信任放在本地的 `/etc/ssh/ssh_known_hosts` 里。

## 9. 验证与排错

D1 才是真正的测试：集群用户带着 `BatchMode=yes` 和 `StrictHostKeyChecking=yes`，从每个节点登录其他每个节点，所以缺少任何密钥或别名都会马上失败，而不是停下来询问你。登录失败时，用 [[ssh-host-and-user-keys_zh#7. 故障排查|VI-D-01 SSH 故障排查]]里的现象表；网状信任最常见的问题是：受管的 `known_hosts` 块里少了某个别名、`from=` 写的网络和实际使用的网络不一致，以及集群用户主目录的权限不对。

## 10. 小结

```text
初始信任  控制机信任 H1–H3（指纹经带外核实）；C 已在各节点授权
收集      通过已认证的 Ansible 连接读取 Hi 和 Ui；校验；发布
检查      每个节点都已上报；没有重复密钥（克隆镜像、共享主目录）
安装      对等节点的主机密钥 → /etc/ssh/ssh_known_hosts；对等节点的用户密钥 → 带 from= 的 authorized_keys
验证      从每个节点到每个对等节点，使用 BatchMode + 严格主机密钥检查
```
