---
title: "VI-G-09 LDAP 的分布与复制"
unlisted: true
permalink: ldap/ldap_distribution_and_replication_zh
---

[[ldap-distribution-and-replication_en|VI-G-09 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

一棵目录树可以分到几台服务器上，每一部分又可以复制到另外几台服务器上（**副本**，replica）。分开的部分再用 **引用**（referral，“去问那台服务器”）或 **链接**（chaining，服务器替你去问）连起来。副本之间要过一小会儿才能同步，所以改数据时要多考虑一步。

这一篇讲命名上下文、引用和链接、Active Directory（AD）怎样同时用到分布和复制、复制数据的两种方式以及主要服务器的实现，还有这些对应用意味着什么。

## 1. 命名上下文与后缀

X.500 设想的是全世界一棵树，由许多服务器各自管理其中一部分（见[[ldap-history_zh#2. X.500 与它留下的数据模型|VI-G-03 历史 §2]]）。LDAP 保留了这个能力。

- 一台服务器管理的那个分支叫**命名上下文**（naming context），它的顶端叫**后缀**（suffix），比如 `dc=example,dc=com`。
- 一个分支还可以再往下分。可以把 `ou=China` 这一段交给另一台服务器，上面那台服务器就只留一个指向它的引用条目。
- 服务器在 RootDSE 里列出自己持有的命名上下文（见[[ldap-exploring-a-directory_zh#3. 读 RootDSE|VI-G-18 动手探索 §3]]）。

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

一个程序查询的数据由另一台服务器管理时，有两种处理办法。

| 办法 | 发生什么 | 在哪里会碰到 |
|---|---|---|
| 引用（referral） | 服务器回一个 LDAP 地址（URL），程序自己去问另一台服务器 | LDAP 里通常的做法 |
| 链接（chaining） | 服务器替程序去问另一台服务器，再把答案转回来；程序察觉不到 | OpenLDAP 的 chain overlay；X.500 的 DSP 协议 |

**引用：程序自己查两次。**就像前台说“那是隔壁办公室的事”。第 ② 步服务器 A 回的是一个引用而不是数据，第 ③ 步程序再对服务器 B 搜一次。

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

**链接：服务器替你去问。**这次前台打电话给隔壁，再把答案告诉你。第 ②、③ 步由服务器 A 自己去问服务器 B，第 ④ 步再把答案转回来。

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

相关细节：`referral` 结果码（10）见[[ldap-operations-and-search_zh#5. 结果码|VI-G-13 操作与搜索 §5]]；ManageDsaIT 控制能让你像改普通条目一样改一个引用条目，见[[ldap-protocol_zh#4. 控制与扩展操作|VI-G-06 协议 §4]]。

## 3. AD 的分区与全局编录

AD 是目录分布在许多服务器上的常见例子。每个域是单独的一部分（**分区**，partition），每台域控制器都持有三个命名上下文：它自己的域、配置和 schema。DNS 区域也可以存在应用分区里。

| 命名上下文 | 存放什么 | 存在哪里 |
|---|---|---|
| 域 | 一个域的用户、组和计算机 | 这个域的每台域控制器 |
| 配置 | 整个林（一组域）的布局，比如站点和服务 | 每台域控制器 |
| schema | 类和属性的定义（[[ldap-schema-and-oids_zh\|VI-G-07 Schema]]） | 每台域控制器 |
| 应用分区 | 可选，比如 DNS 区域 | 为它选定的域控制器 |

跨域搜索时：

- 从林的顶端搜索，其他域会得到引用。
- 全局编录（Global Catalog，端口 3268，加 TLS 用 3269；见[[ldap-protocol_zh#5. 端口|VI-G-06 协议 §5]]）保存整个林里每个对象的一部分属性，像一份合并的索引，所以跨域搜索通常改为查询它。

```mermaid
flowchart LR
  APP["应用"] -- "① 从根部做子树搜索，端口 389" --> DC["域控"]
  DC -- "② 其他域的部分返回引用" --> APP
  APP -- "③ 搜索整个林，端口 3268" --> GC["全局编录<br/>保存每个对象的部分属性"]
```

应用该怎样处理（关掉自动跟随引用，或者改用全局编录）见[[ldap-app-integration_zh#6. 连接与运维|VI-G-16 接入应用 §6]]。

## 4. 单主复制与多主复制

目录应该让每个办公室、每个机房都能从附近的服务器读，而且一台服务器坏了还能接着工作。所以它几乎总是设成好几个副本，副本之间过一小会儿就能同步（它们是**最终一致**的，eventually consistent）。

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

| 模型 | 谁能写 | 写请求发到副本时会怎样 |
|---|---|---|
| 单主（single-master） | 只有主服务器 | 副本让程序去找主服务器，或者替它把改动转过去 |
| 多主（multi-master） | 每台服务器都能写，并互相复制改动 | 会被接受，但两台服务器可能同时改了同一个属性 |

两台服务器同时改了同一个属性时，必须有规则决定哪次改动生效：

| 服务器 | 哪次改动生效 |
|---|---|
| Active Directory | 先比版本号，再比改动时间，最后比服务器的 ID（GUID） |
| 389 DS | 按变更序列号（CSN，里面带时间戳）取最新的一次 |

## 5. 各家怎样实现复制

| 服务器 | 机制 | 怎样工作 |
|---|---|---|
| OpenLDAP | syncrepl（RFC 4533） | 副本每隔一段时间取一次改动，或者保持连接、改动一发生就收到。几台服务器互相提供改动，就成了多主。 |
| 389 DS | 一个复制协议加一份变更日志 | 支持多主。FreeIPA 的几台服务器就是这样保持一致的（[[ldap-implementations_zh#4. FreeIPA 与完整的身份系统\|VI-G-04 实现 §4]]） |
| Active Directory | 设计上就是多主，用更新序列号（USN）跟踪改动 | 同一站点内，改动大约 15 秒后通知其他域控制器。站点之间按计划复制，默认每 180 分钟一次。密码修改先发给 PDC 模拟器。 |

IETF 曾经成立 LDUP 工作组，想统一目录复制数据的方式，但它的成果没有被厂商采用。所以不同厂商的服务器之间不能直接互相复制。syncrepl 用到的控制列在[[ldap-protocol_zh#4. 控制与扩展操作|VI-G-06 协议 §4]]。

## 6. 复制对应用的影响

你刚写进去的数据，在另一个副本上可能还读不到。改完密码马上登录，或者建好账号马上查，都可能遇到这个延迟。下面的例子里，第 ② 步比第 ③ 步的改动先到达副本。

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

如果应用必须读到它刚写入的数据，就应该把写和读都发给同一台服务器。其他连接设置见[[ldap-app-integration_zh#6. 连接与运维|VI-G-16 接入应用 §6]]。
