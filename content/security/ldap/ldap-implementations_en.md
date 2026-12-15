---
title: "VI-G-04 LDAP Implementations"
permalink: ldap/ldap_implementations_en
---

[[ldap-implementations_zh|VI-G-04 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

Most of today's directory products go back to a handful of ancestors. This page draws the family tree, describes the two branches that matter most in practice (Microsoft Active Directory and the open-source servers), explains why AD and FreeIPA bundle more than just LDAP, and lists the ways you can run a directory. How LDAP itself came about is in [[ldap-history_en|VI-G-03 History of LDAP]].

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

Dark boxes are products still in use today. Others not in the tree: IBM Security Directory Server (keeps its data in DB2), Oracle Internet Directory (keeps its data in an Oracle database), Apache Directory Server (written in Java), and the lightweight lldap and glauth for small teams.

## 2. Microsoft Active Directory

Windows 2000 brought Active Directory, and with it LDAP reached almost every company. AD puts an LDAP directory, Kerberos logins and DNS into the same server (the domain controller) and uses them to manage users, computers and Group Policy (central settings for Windows machines). As Windows spread through companies, AD became the standard directory for most of them; many people's first contact with LDAP is actually a query against AD.

More on AD elsewhere: the domain controller as ticket office (KDC) in [[ldap-kerberos_en#2. One server with two roles|VI-G-23 Kerberos §2]], partitions and the Global Catalog in [[ldap-distribution-and-replication_en#3. Active Directory partitions and the Global Catalog|VI-G-09 Distribution §3]], and the differences from OpenLDAP in [[ldap-users-and-groups_en#9. Active Directory and OpenLDAP compared|VI-G-15 Users and Groups §9]].

## 3. The open-source lines

Two main lines:

- **OpenLDAP.** In 1998 Kurt Zeilenga started the OpenLDAP project from the University of Michigan code. Howard Chu of Symas now leads its development. The LMDB storage engine, introduced in 2011, makes reading very fast ([[ldap-storage-and-indexing_en#1. Storage engines|VI-G-08 Storage §1]]).
- **389 Directory Server.** The other branch comes from Netscape: Red Hat bought the code and made it open source, and it became 389 Directory Server. FreeIPA is built on it.

## 4. FreeIPA and the full identity stack

Red Hat also created FreeIPA. It combines 389 DS (LDAP), MIT Kerberos, a certificate service (Dogtag) and DNS, giving the Linux world an all-in-one identity system much like AD, and it can be set up to trust AD.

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

The lesson here: LDAP is good at storing "who is who", but a complete identity system also needs Kerberos, certificates and DNS. AD and FreeIPA are both bundles like that. How Kerberos and LDAP work together is in [[ldap-kerberos_en|VI-G-23 Kerberos and LDAP]]. A real FreeIPA setup, with its parts on Rocky Linux 10 and the choices you can't change after installing, is described in [[freeipa-overview-and-planning_en|VI-E-01 FreeIPA Overview and Planning]].

## 5. Deployment options

| Form | Examples | Suits |
|---|---|---|
| Run it yourself, mainly Windows | Active Directory, Samba AD | Companies with many Windows computers that need Group Policy |
| Run it yourself, mainly Linux | FreeIPA, 389 DS, OpenLDAP | Mostly Linux servers, or a wish for open source |
| Run for you in the cloud | Entra Domain Services, AWS Managed Microsoft AD, Google Cloud's managed AD | Moving older applications that rely on AD or LDAP to the cloud |
| Directory as a service | JumpCloud, Google Secure LDAP | Small companies with no server room that still want LDAP for devices and applications |
| Lightweight versions | lldap, glauth | Small teams and home labs that only need "users plus groups" logins |
| Go-betweens and virtual directories | OpenLDAP's back-ldap and back-meta, Radiant Logic | Showing several directories as one, or adding caching and rewriting in between |
