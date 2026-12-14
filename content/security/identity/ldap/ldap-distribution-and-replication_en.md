---
title: "VI.G.09 LDAP Distribution and Replication"
permalink: ldap/ldap_distribution_and_replication_en
---

[[ldap-distribution-and-replication_zh|VI.G.09 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

One directory tree can be split across several servers, and each part can be copied to several replicas. The split parts are joined up again with referrals or chaining. The copies are only eventually consistent, so the write path needs its own design. This note covers naming contexts, referrals and chaining, how Active Directory (AD) does both, the two replication models and how the main servers implement them, and what all this means for an application.

## 1. Naming contexts and suffixes

X.500 imagined a single worldwide tree, with many servers each responsible for one section of it ([[ldap-history_en#2. X.500 and the data model LDAP inherited|VI.G.03 History §2]]). LDAP kept this ability.

- The subtree that one server is responsible for is a **naming context**, and its root is the **suffix**, for example `dc=example,dc=com`.
- A subtree can be divided further. The section `ou=China` can be handed to another server, and the upper server then keeps only a referral entry that points to it.
- A server lists the naming contexts it holds in its RootDSE ([[ldap-exploring-a-directory_en#3. Read the RootDSE|VI.G.19 Exploring §3]]).

```mermaid
flowchart TB
  subgraph SA["Server A, suffix dc=example,dc=com"]
    R["dc=example,dc=com"] --> P["ou=People"]
    R --> G["ou=Groups"]
    R --> CH["ou=China<br/>only a referral entry"]
  end
  subgraph SB["Server B, suffix ou=China,dc=example,dc=com"]
    C2["ou=China,dc=example,dc=com"] --> X["entries below ou=China"]
  end
  CH -. "points to" .-> C2
```

## 2. Referrals and chaining

When a client asks about a section that another server holds, there are two ways to handle it.

| Approach | What happens | Where you meet it |
|---|---|---|
| Referral | The server replies with an LDAP URL, and the client asks the other server itself | The usual way in LDAP |
| Chaining | The server asks the other server on the client's behalf and passes the result back; the client does not notice | OpenLDAP's chain overlay; X.500's DSP protocol |

**Referral: the client makes two trips.** In step ② server A answers with a referral instead of data, and in step ③ the client repeats the search against server B.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Server A
  participant B as Server B
  C->>A: ① Search
  A-->>C: ② Referral: ask B
  C->>B: ③ Search again
  B-->>C: ④ Result
```

**Chaining: the server asks for the client.** In steps ② and ③ server A queries server B itself, and in step ④ it passes the result back.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Server A
  participant B as Server B
  C->>A: ① Search
  A->>B: ② Query on the client's behalf
  B-->>A: ③ Result
  A-->>C: ④ Result passed back
```

Related details: the `referral` result code (10) is in [[ldap-operations-and-search_en#5. Result codes|VI.G.14 Operations and Search §5]], and the ManageDsaIT control, which lets you edit a referral entry like an ordinary entry, is in [[ldap-protocol_en#4. Controls and extended operations|VI.G.06 Protocol §4]].

## 3. Active Directory partitions and the Global Catalog

AD is the real-world example of a distributed directory. Each domain is a partition, and every domain controller holds three naming contexts: its own domain, the configuration and the schema. DNS zones can also be stored in application partitions.

| Naming context | What it holds | Where it is kept |
|---|---|---|
| Domain | The users, groups and computers of one domain | Every domain controller of that domain |
| Configuration | The layout of the whole forest, such as sites and services | Every domain controller |
| Schema | The class and attribute definitions ([[ldap-schema-and-oids_en\|VI.G.07 Schema]]) | Every domain controller |
| Application partition | Optional, for example DNS zones | The domain controllers chosen for it |

Searching across domains:

- A search from the root of the forest gets referrals for the other domains.
- The Global Catalog (port 3268, or 3269 with TLS; see [[ldap-protocol_en#5. Ports|VI.G.06 Protocol §5]]) keeps some of the attributes of every object in the whole forest, so cross-domain searches usually go to it instead.

```mermaid
flowchart LR
  APP["Application"] -- "① subtree search from the root, port 389" --> DC["Domain controller"]
  DC -- "② other domains come back as referrals" --> APP
  APP -- "③ search the whole forest, port 3268" --> GC["Global Catalog<br/>some attributes of every object"]
```

How an application should handle this (turn off automatic referral chasing, or use the Global Catalog) is in [[ldap-app-integration_en#6. Connections and operations|VI.G.17 App Integration §6]].

## 4. Single-master and multi-master replication

A directory should let every office and data center read from a nearby server, and it should keep working when one server goes down. So it is almost always deployed as several replicas, which are eventually consistent with each other.

```mermaid
flowchart LR
  subgraph SM["Single-master"]
    M["Master<br/>writable"] -- replicates --> R1["Replica 1<br/>read-only"]
    M -- replicates --> R2["Replica 2<br/>read-only"]
  end
  subgraph MM["Multi-master"]
    A["Server A"] <--> B["Server B"] <--> C["Server C"]
  end
```

| Model | Who can write | What happens to a write sent to a replica |
|---|---|---|
| Single-master | Only the master | The replica returns a referral to the master, or forwards the write on the client's behalf |
| Multi-master | Every server, and the servers replicate to each other | It is accepted, but two servers may change the same attribute at the same time |

When two servers change the same attribute at the same time, the conflict has to be settled:

| Server | Which change wins |
|---|---|
| Active Directory | Compares the version number first, then the modification time, and finally the server GUID |
| 389 DS | The latest change by change sequence number (CSN), which contains a timestamp |

## 5. How the main servers replicate

| Server | Mechanism | How it works |
|---|---|---|
| OpenLDAP | syncrepl (RFC 4533) | A replica pulls changes periodically, or keeps a long-lived connection open and receives pushed changes. Several servers acting as providers for each other form a multi-master setup. |
| 389 DS | A replication protocol plus a changelog | Supports multi-master. The servers of a FreeIPA deployment stay consistent this way ([[ldap-implementations_en#4. FreeIPA and the full identity stack\|VI.G.04 Implementations §4]]). |
| Active Directory | Multi-master by design, with changes tracked by update sequence numbers (USN) | Within a site, a change is announced to the other domain controllers after about 15 seconds. Between sites, replication runs on a schedule, every 180 minutes by default. Password changes are sent to the PDC emulator first. |

The IETF once set up the LDUP working group to standardize a replication protocol, but it produced no standard that the vendors adopted. Servers from different vendors therefore cannot replicate with each other directly. The control that syncrepl uses is listed in [[ldap-protocol_en#4. Controls and extended operations|VI.G.06 Protocol §4]].

## 6. What replication means for applications

Data that was just written may not yet be readable on another replica. Changing a password and logging in straight away, or creating an account and querying it straight away, can both run into replication delay. In the example below, step ② reaches a replica before the change in step ③ does.

```mermaid
sequenceDiagram
  participant App as Application
  participant A as Server A
  participant B as Server B
  App->>A: ① Create the account
  A-->>App: Success
  App->>B: ② Search for the new account
  B-->>App: No such entry yet
  A->>B: ③ Replication arrives later
```

When an application must read what it has just written, it should send both the writes and the reads to the same server. The other connection settings are in [[ldap-app-integration_en#6. Connections and operations|VI.G.17 App Integration §6]].
