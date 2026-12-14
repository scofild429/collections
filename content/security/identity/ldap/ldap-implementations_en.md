---
title: "VI.G.04 LDAP Implementations and Deployment Options"
permalink: ldap/ldap_implementations_en
---

[[ldap-implementations_zh|VI.G.04 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

Most of today's directory products trace back to a handful of sources. This note draws the family tree, describes the two lines that matter most in practice (Microsoft Active Directory and the open-source servers), explains why AD and FreeIPA bundle more than LDAP, and lists the ways a directory can be deployed. How LDAP itself came about is in [[ldap-history_en|VI.G.03 History of LDAP]].

## 1. The family tree

```mermaid
flowchart LR
  UM["University of Michigan slapd<br/>1993–1996"] --> OL["OpenLDAP<br/>1998 to today"]
  NS["Netscape Directory Server<br/>1996"] --> IP["iPlanet, Sun ONE"] --> SJ["Sun Java System DS"] --> DSEE["Oracle DSEE"]
  NSS["Netscape directory server<br/>source code"] --> RH["Red Hat acquisition<br/>2004"] --> FDS["Fedora Directory Server<br/>open-sourced 2005"] --> DS389["389 Directory Server<br/>renamed 2009"] --> RHDS["Red Hat Directory Server, FreeIPA"]
  ODS["Sun OpenDS, Java"] --> OUD["Oracle Unified Directory"]
  ODS -.->|"fork"| ODJ["OpenDJ<br/>ForgeRock, 2010"] --> PDS["PingDS<br/>after the 2023 merger"]
  NDS["Novell NDS<br/>1993"] --> EDIR["eDirectory<br/>now part of OpenText"]
  EX["Exchange directory service"] --> AD["Active Directory<br/>2000"] --> LDS["AD LDS, Entra Domain Services"]
  SMB["Samba"] --> S4["Samba 4 AD domain controller<br/>2012"]
  classDef now fill:#0b1f4b,color:#ffffff,stroke:#0b1f4b
  class OL,DSEE,DS389,RHDS,OUD,PDS,EDIR,AD,LDS,S4 now
```

Dark boxes are products still in use today. Others not in the tree: IBM Security Directory Server (stores its data in DB2), Oracle Internet Directory (stores its data in an Oracle database), Apache Directory Server (Java), and the lightweight lldap and glauth for small teams.

## 2. Microsoft Active Directory

Windows 2000 brought Active Directory, and with it LDAP reached almost every company. AD puts an LDAP directory, Kerberos authentication and DNS into the same domain controller and uses them to manage users, computers and Group Policy. As Windows spread through companies, AD became the de facto directory of most of them; many people's first contact with LDAP is in fact a query against AD.

More on AD elsewhere: the domain controller as KDC in [[ldap-kerberos_en#2. One server with two roles|VI.G.24 Kerberos §2]], partitions and the Global Catalog in [[ldap-distribution-and-replication_en#3. Active Directory partitions and the Global Catalog|VI.G.09 Distribution §3]], and the differences from OpenLDAP in [[ldap-users-and-groups_en#9. Active Directory and OpenLDAP compared|VI.G.16 Users and Groups §9]].

## 3. The open-source lines

Two main lines:

- **OpenLDAP.** In 1998 Kurt Zeilenga founded the OpenLDAP project on the University of Michigan code. Its development is now led by Howard Chu of Symas. The LMDB storage engine, introduced in 2011, gives it outstanding read performance ([[ldap-storage-and-indexing_en#1. Storage engines|VI.G.08 Storage §1]]).
- **389 Directory Server.** The other line comes from Netscape: Red Hat acquired the code and open-sourced it, and it became 389 Directory Server. FreeIPA is built on it.

## 4. FreeIPA and the full identity stack

Red Hat also created FreeIPA. It combines 389 DS (LDAP), MIT Kerberos, a certificate service (Dogtag) and DNS, giving the Linux world an AD-like, all-in-one identity management system, and it can establish a trust relationship with AD.

```mermaid
flowchart LR
  subgraph IPA["FreeIPA server"]
    F1["389 DS<br/>LDAP"]
    F2["MIT Kerberos"]
    F3["Dogtag<br/>certificates"]
    F4["DNS"]
  end
  subgraph ADC["AD domain controller"]
    A1["LDAP directory"]
    A2["Kerberos"]
    A3["DNS"]
  end
  IPA <-->|"trust"| ADC
```

The lesson from this line: LDAP is good at storing "who is who", but a complete identity system also needs Kerberos, certificates and DNS. AD and FreeIPA are both such combinations. How Kerberos and LDAP work together is in [[ldap-kerberos_en|VI.G.24 Kerberos and LDAP]]. A real FreeIPA deployment, with its components on Rocky Linux 10 and the decisions fixed at installation, is described in [[freeipa-overview-and-planning_en|VI.E.01 FreeIPA Overview and Planning]].

## 5. Deployment options

| Form | Examples | Suits |
|---|---|---|
| Self-hosted, Windows-centric | Active Directory, Samba AD | Companies with many Windows computers that need Group Policy |
| Self-hosted, Linux-centric | FreeIPA, 389 DS, OpenLDAP | Mostly Linux servers, or a need for open source |
| Managed in the cloud | Entra Domain Services, AWS Managed Microsoft AD, Google Cloud's managed AD | Moving older applications that depend on AD or LDAP to the cloud |
| Directory as a service | JumpCloud, Google Secure LDAP | Small companies without a server room that still want LDAP for devices and applications |
| Lightweight implementations | lldap, glauth | Small teams and home labs that only need "users plus groups" authentication |
| Proxies and virtual directories | OpenLDAP's back-ldap and back-meta, Radiant Logic | Combining several directories into one view, or adding caching and rewriting in between |
