---
title: "VI-G-04 LDAP 的实现"
unlisted: true
permalink: ldap/ldap_implementations_zh
---

[[ldap-implementations_en|VI-G-04 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

今天的目录产品大多能追溯到少数几个祖先。这一篇画出这棵家谱，介绍实际中最重要的两个分支（微软 Active Directory 和开源服务器），解释为什么 AD 和 FreeIPA 打包的不只是 LDAP，并列出运行目录的几种方式。LDAP 本身是怎么来的，见 [[ldap-history_zh|VI-G-03 LDAP 的历史]]。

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

深色方框是今天还在用的产品。不在这棵树上的还有：IBM Security Directory Server（数据存在 DB2 里）、Oracle Internet Directory（数据存在 Oracle 数据库里）、Apache Directory Server（用 Java 写的），以及给小团队用的轻量版 lldap 和 glauth。

## 2. 微软 Active Directory

Windows 2000 带来了 Active Directory，LDAP 也随之进入了几乎每一家公司。AD 把 LDAP 目录、Kerberos 登录和 DNS 放进同一台服务器（域控制器），用它们管理用户、电脑和组策略（Windows 机器的集中设置）。随着 Windows 在公司里普及，AD 成了大多数公司的标准目录；很多人第一次接触 LDAP，其实是在查 AD。

AD 的更多内容在别的笔记里：域控制器作为售票处（KDC），见 [[ldap-kerberos_zh#2. 一台服务器两个角色|VI-G-23 Kerberos §2]]，分区和全局编录见 [[ldap-distribution-and-replication_zh#3. AD 的分区与全局编录|VI-G-09 分布 §3]]，和 OpenLDAP 的差异见 [[ldap-users-and-groups_zh#9. AD 与 OpenLDAP 对照|VI-G-15 用户与组 §9]]。

## 3. 开源的两条主线

开源目录服务器主要有两个分支：

- **OpenLDAP。**1998 年，Kurt Zeilenga 用密歇根大学的代码创立了 OpenLDAP 项目。现在由 Symas 的 Howard Chu 主导开发。2011 年推出的 LMDB 存储引擎让读取非常快（见[[ldap-storage-and-indexing_zh#1. 存储引擎|VI-G-08 存储 §1]]）。
- **389 Directory Server。**另一个分支来自 Netscape：Red Hat 买下代码并把它开源，就成了 389 Directory Server。FreeIPA 就建在它上面。

## 4. FreeIPA 与完整的身份系统

Red Hat 还做了 FreeIPA。它把 389 DS（LDAP）、MIT Kerberos、一个证书服务（Dogtag）和 DNS 组合在一起，给 Linux 世界一套和 AD 很像的一站式身份系统，还能设置成信任 AD。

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

要点是：LDAP 擅长存储“谁是谁”，但一套完整的身份系统还需要 Kerberos、证书和 DNS。AD 和 FreeIPA 都是这样的组合包。Kerberos 和 LDAP 怎样配合，见 [[ldap-kerberos_zh|VI-G-23 Kerberos 与 LDAP]]。一套真实的 FreeIPA，包括它在 Rocky Linux 10 上的各个部分，以及装好后就改不了的那些选择，见[[freeipa-overview-and-planning_zh|VI-E-01 Rocky Linux 10 上的 FreeIPA：总览与规划]]。

## 5. 部署形态

| 方式 | 例子 | 适合 |
|---|---|---|
| 自己运行，以 Windows 为主 | Active Directory、Samba AD | 有很多 Windows 电脑、需要组策略的公司 |
| 自己运行，以 Linux 为主 | FreeIPA、389 DS、OpenLDAP | 服务器大多是 Linux，或者想用开源 |
| 在云上托管 | Entra Domain Services、AWS Managed Microsoft AD、Google Cloud 的托管 AD | 把依赖 AD 或 LDAP 的老应用搬上云 |
| 目录即服务 | JumpCloud、Google Secure LDAP | 没有机房、但仍想给设备和应用用 LDAP 的小公司 |
| 轻量版 | lldap、glauth | 只需要“用户加组”登录的小团队和家庭实验室 |
| 中间人和虚拟目录 | OpenLDAP 的 back-ldap 和 back-meta，Radiant Logic | 把几个目录显示成一个，或者在中间加缓存和改写 |
