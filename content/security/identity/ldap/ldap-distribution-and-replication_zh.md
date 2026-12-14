---
title: "VI.G.09 LDAP 的分布与复制"
unlisted: true
permalink: ldap/ldap_distribution_and_replication_zh
---

[[ldap-distribution-and-replication_en|VI.G.09 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

一棵目录树可以分给多台服务器，再靠引用或链接连起来；每一部分又可以复制成多个副本。副本之间只是最终一致，所以写入路径要单独设计。本篇介绍命名上下文、引用与链接、AD 的分区与全局编录、两种复制模型和各家的实现，以及这些对应用意味着什么。

## 1. 命名上下文与后缀

X.500 的设想是全球一棵树、由许多服务器分段负责（见[[ldap-history_zh#2. X.500 与它留下的数据模型|VI.G.03 历史 §2]]），LDAP 保留了这个能力。

- 一台服务器负责的子树叫**命名上下文**，它的根就是**后缀**，比如 `dc=example,dc=com`。
- 子树还可以继续往下分：比如把 `ou=China` 这一段交给另一台服务器，上层服务器只留一个指向它的引用条目。
- 服务器在 RootDSE 里列出自己持有的命名上下文（见[[ldap-exploring-a-directory_zh#3. 读 RootDSE|VI.G.19 动手探索 §3]]）。

```mermaid
flowchart TB
  subgraph SA["服务器 A，后缀 dc=example,dc=com"]
    R["dc=example,dc=com"] --> P["ou=People"]
    R --> G["ou=Groups"]
    R --> CH["ou=China<br/>只留一个引用条目"]
  end
  subgraph SB["服务器 B，后缀 ou=China,dc=example,dc=com"]
    C2["ou=China,dc=example,dc=com"] --> X["ou=China 下面的条目"]
  end
  CH -. "指向" .-> C2
```

## 2. 引用与链接

客户端查到别人负责的部分时，有两种处理方式。

| 方式 | 过程 | 在哪里见到 |
|---|---|---|
| 引用（referral） | 服务器回一个 LDAP URL，让客户端自己去问 | LDAP 里最常见 |
| 链接（chaining） | 服务器替客户端去问，再把结果转回来，客户端察觉不到 | OpenLDAP 的 chain 叠加层；X.500 的 DSP 协议 |

**引用：客户端自己跑两趟。** 第 ② 步服务器 A 回的不是数据而是引用，第 ③ 步客户端再向服务器 B 搜索一次。

```mermaid
sequenceDiagram
  participant C as 客户端
  participant A as 服务器 A
  participant B as 服务器 B
  C->>A: ① 搜索
  A-->>C: ② 引用：去问 B
  C->>B: ③ 再搜索一次
  B-->>C: ④ 结果
```

**链接：服务器替客户端去问。** 第 ②、③ 步由服务器 A 去问服务器 B，第 ④ 步再把结果转回客户端。

```mermaid
sequenceDiagram
  participant C as 客户端
  participant A as 服务器 A
  participant B as 服务器 B
  C->>A: ① 搜索
  A->>B: ② 代为查询
  B-->>A: ③ 结果
  A-->>C: ④ 转回结果
```

相关细节：引用对应的结果码 10（`referral`）见[[ldap-operations-and-search_zh#5. 结果码|VI.G.14 操作与搜索 §5]]；把引用条目当普通条目修改的 ManageDsaIT 控制见[[ldap-protocol_zh#4. 控制与扩展操作|VI.G.06 协议 §4]]。

## 3. AD 的分区与全局编录

AD 是现实中的例子：每个域是一个分区，每台域控保存本域、配置和 schema 三个命名上下文，DNS 区域还可以放在应用分区里。

| 命名上下文 | 内容 | 保存在哪里 |
|---|---|---|
| 域 | 本域的用户、组和计算机 | 本域的每台域控 |
| 配置 | 整个林的结构，比如站点和服务 | 每台域控 |
| schema | 类和属性的定义（见 [[ldap-schema-and-oids_zh\|VI.G.07 Schema]]） | 每台域控 |
| 应用分区 | 可选，比如 DNS 区域 | 为它指定的域控 |

跨域搜索时：

- 在林的根部搜索，AD 会对其他域返回引用。
- 全局编录（端口 3268，TLS 用 3269，见[[ldap-protocol_zh#5. 端口|VI.G.06 协议 §5]]）保存了全林所有对象的部分属性，所以跨域搜索通常改用它。

```mermaid
flowchart LR
  APP["应用"] -- "① 从根部做子树搜索，端口 389" --> DC["域控"]
  DC -- "② 其他域的部分返回引用" --> APP
  APP -- "③ 搜索整个林，端口 3268" --> GC["全局编录<br/>保存每个对象的部分属性"]
```

应用这边怎样处理（关闭自动追踪引用，或者改用全局编录）见[[ldap-app-integration_zh#6. 连接与运维|VI.G.17 接入应用 §6]]。

## 4. 单主复制与多主复制

目录要让各地办公室、各个机房都能就近读，还要在某台服务器宕机时继续工作，所以几乎总是多副本部署，副本之间最终一致。

```mermaid
flowchart LR
  subgraph SM["单主复制"]
    M["主服务器<br/>可写"] -- 复制 --> R1["副本 1<br/>只读"]
    M -- 复制 --> R2["副本 2<br/>只读"]
  end
  subgraph MM["多主复制"]
    A["服务器 A"] <--> B["服务器 B"] <--> C["服务器 C"]
  end
```

| 模型 | 谁能写 | 写请求发到副本时 |
|---|---|---|
| 单主复制 | 只有主服务器 | 副本返回引用指向主服务器，或者替客户端转发 |
| 多主复制 | 每台都能写，相互复制 | 照常接受，但两边可能同时改了同一个属性 |

两边同时改了同一个属性，就要裁决：

| 服务器 | 谁的修改生效 |
|---|---|
| AD | 先比版本号，再比修改时间，最后比服务器的 GUID |
| 389 DS | 按变更序列号（CSN，里面带时间戳）取最新的一次 |

## 5. 各家怎样实现复制

| 服务器 | 机制 | 做法 |
|---|---|---|
| OpenLDAP | syncrepl（RFC 4533） | 副本定期拉取，或保持长连接接收推送；几台服务器互为提供方，就是多主 |
| 389 DS | 复制协议加变更日志 | 支持多主；FreeIPA 的多台服务器就靠它保持一致（见[[ldap-implementations_zh#4. FreeIPA 与完整的身份系统\|VI.G.04 实现 §4]]） |
| AD | 天生多主，用更新序列号（USN）跟踪变化 | 同一站点内，变更大约 15 秒后通知其他域控；站点之间按计划复制，默认每 180 分钟一次；密码修改会优先发给 PDC 模拟器 |

IETF 曾设立 LDUP 工作组，想统一复制协议，但没有形成被各家采用的标准，所以不同厂商的服务器之间不能直接互相复制。syncrepl 用到的控制见[[ldap-protocol_zh#4. 控制与扩展操作|VI.G.06 协议 §4]]。

## 6. 复制对应用的影响

刚写入的数据，马上去另一台副本读可能还读不到。改完密码立即登录、建完账号立即查询，都可能撞上复制延迟。下图里，第 ② 步的查询比第 ③ 步的复制先到副本。

```mermaid
sequenceDiagram
  participant App as 应用
  participant A as 服务器 A
  participant B as 服务器 B
  App->>A: ① 新建账号
  A-->>App: 成功
  App->>B: ② 查询新账号
  B-->>App: 还没有这个条目
  A->>B: ③ 复制稍后才到
```

需要写后即读时，读写都指向同一台服务器。其他连接设置见[[ldap-app-integration_zh#6. 连接与运维|VI.G.17 接入应用 §6]]。
