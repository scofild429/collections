---
title: "VI.G.04 LDAP 的实现与部署形态"
unlisted: true
permalink: ldap/ldap_implementations_zh
---

[[ldap-implementations_en|VI.G.04 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

今天的目录产品大多能追溯到几个源头。本篇画出主要实现的家谱，介绍实践中最重要的两条线（微软 Active Directory 和开源服务器），说明 AD 和 FreeIPA 为什么不只是 LDAP，并列出目录服务的几种部署形态。LDAP 本身的来历见 [[ldap-history_zh|VI.G.03 LDAP 的历史]]。

## 1. 主要实现的家谱

```mermaid
flowchart LR
  UM["密歇根大学 slapd<br/>1993–1996"] --> OL["OpenLDAP<br/>1998 至今"]
  NS["Netscape Directory Server<br/>1996"] --> IP["iPlanet、Sun ONE"] --> SJ["Sun Java System DS"] --> DSEE["Oracle DSEE"]
  NSS["Netscape 目录服务器源码"] --> RH["Red Hat 收购<br/>2004"] --> FDS["Fedora Directory Server<br/>2005 开源"] --> DS389["389 Directory Server<br/>2009 改名"] --> RHDS["Red Hat Directory Server、FreeIPA"]
  ODS["Sun OpenDS，Java"] --> OUD["Oracle Unified Directory"]
  ODS -.->|"分支"| ODJ["OpenDJ<br/>ForgeRock，2010"] --> PDS["PingDS<br/>2023 合并后"]
  NDS["Novell NDS<br/>1993"] --> EDIR["eDirectory<br/>现属 OpenText"]
  EX["Exchange 的目录服务"] --> AD["Active Directory<br/>2000"] --> LDS["AD LDS、Entra Domain Services"]
  SMB["Samba"] --> S4["Samba 4 AD 域控<br/>2012"]
  classDef now fill:#0b1f4b,color:#ffffff,stroke:#0b1f4b
  class OL,DSEE,DS389,RHDS,OUD,PDS,EDIR,AD,LDS,S4 now
```

深色方框是今天仍在使用的产品。其他还有 IBM Security Directory Server（用 DB2 存储）、Oracle Internet Directory（用 Oracle 数据库存储）、Apache Directory Server（Java），以及面向小团队的轻量实现 lldap、glauth。

## 2. 微软 Active Directory

Active Directory 让 LDAP 进入几乎每一家公司。Windows 2000 带来了 Active Directory。它把 LDAP 目录、Kerberos 认证和 DNS 装进同一台域控，用来管理用户、电脑和组策略。随着 Windows 在企业里普及，AD 成了大多数公司事实上的目录，很多人第一次接触 LDAP，其实是在查 AD。

AD 的其他细节：域控作为 KDC 见 [[ldap-kerberos_zh#2. 一台服务器两个角色|VI.G.24 Kerberos §2]]，分区和全局编录见 [[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录|VI.G.09 分布 §3]]，和 OpenLDAP 的差异见 [[ldap-users-and-groups_zh#9. AD 与 OpenLDAP 对照|VI.G.16 用户与组 §9]]。

## 3. 开源的两条主线

开源世界有 OpenLDAP 和 389 DS 两条主线：

- **OpenLDAP。** 1998 年 Kurt Zeilenga 在密歇根大学代码的基础上创立 OpenLDAP 项目，如今由 Symas 的 Howard Chu 主导开发，2011 年推出的 LMDB 存储引擎让它的读性能非常突出（见[[ldap-storage-and-indexing_zh#1. 存储引擎|VI.G.08 存储 §1]]）。
- **389 Directory Server。** 另一条线来自 Netscape：Red Hat 收购后开源，成为 389 Directory Server，FreeIPA 就建立在它之上。

## 4. FreeIPA 与完整的身份系统

Red Hat 还推出了 FreeIPA：把 389 DS（LDAP）、MIT Kerberos、证书服务（Dogtag）和 DNS 组合在一起，给 Linux 世界提供类似 AD 的一站式身份管理，并能和 AD 建立信任关系。

```mermaid
flowchart LR
  subgraph IPA["FreeIPA 服务器"]
    F1["389 DS<br/>LDAP"]
    F2["MIT Kerberos"]
    F3["Dogtag<br/>证书服务"]
    F4["DNS"]
  end
  subgraph ADC["AD 域控"]
    A1["LDAP 目录"]
    A2["Kerberos"]
    A3["DNS"]
  end
  IPA <-->|"信任关系"| ADC
```

这条线说明了一件事：LDAP 擅长存“谁是谁”，但完整的身份系统还需要 Kerberos、证书、DNS 配合。AD 和 FreeIPA 都是这样的组合产品。Kerberos 和 LDAP 怎样配合见 [[ldap-kerberos_zh|VI.G.24 Kerberos 与 LDAP]]。一套真实的 FreeIPA 部署，包括它在 Rocky Linux 10 上的组件和安装时就定下的决策，见[[freeipa-overview-and-planning_zh|VI.E.01 Rocky Linux 10 上的 FreeIPA：总览与规划]]。

## 5. 部署形态

目录服务的几种部署形态：

| 形态 | 代表 | 适合 |
|---|---|---|
| 自建，以 Windows 为主 | Active Directory、Samba AD | 有大量 Windows 电脑、需要组策略的公司 |
| 自建，以 Linux 为主 | FreeIPA、389 DS、OpenLDAP | 服务器以 Linux 为主，或需要开源方案 |
| 云上托管 | Entra Domain Services、AWS Managed Microsoft AD、Google Cloud 的托管 AD | 把依赖 AD 或 LDAP 的老应用搬上云 |
| 目录即服务 | JumpCloud、Google Secure LDAP | 没有机房的小公司，也想给设备和应用提供 LDAP |
| 轻量实现 | lldap、glauth | 小团队、家庭实验室，只需要“用户加组”的认证 |
| 代理和虚拟目录 | OpenLDAP 的 back-ldap、back-meta，Radiant Logic | 把多个目录拼成一个视图，或在中间加缓存和改写 |
