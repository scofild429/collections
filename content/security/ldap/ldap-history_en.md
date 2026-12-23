---
title: "VI-G-03 History of LDAP"
permalink: ldap/ldap_history_en
---

[[ldap-history_zh|VI-G-03 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

LDAP started in 1993 as a "lightweight front door" to the older X.500 directory; later, LDAP servers that stood on their own replaced X.500 itself. Over thirty years it became the shared language of company account systems, and in the cloud era it moved behind the scenes as the data source for login platforms. It's still the base that company logins are built on. This page follows that path. The products that grew out of it are described in [[ldap-implementations_en|VI-G-04 Implementations]].

## 1. Five eras at a glance

```mermaid
timeline
    title Five eras of LDAP
    section X.500 era 1988–1992
        1988 : X.500 first edition published
        1991 : DAS and DIXIE try lightweight access
    section LDAP is born 1993–1996
        1993 : RFC 1487 defines LDAP
        1995 : RFC 1777, known as LDAPv2
        1996 : University of Michigan team joins Netscape
    section LDAPv3 and commercial products 1997–2005
        1997 : RFC 2251 defines LDAPv3
        1998 : OpenLDAP founded : RFC 2307 brings Unix accounts into LDAP
        2000 : Windows 2000 brings Active Directory
        2004 : Red Hat buys the Netscape directory server
    section Maturity and wide adoption 2006–2013
        2006 : RFC 4510–4519 revise LDAPv3
        2009 : 389 DS renamed : FreeIPA and SSSD take shape
        2011 : OpenLDAP introduces LMDB
        2012 : Samba 4 can act as an AD domain controller
    section Cloud and federated identity 2014 to today
        2014 : OpenID Connect published
        2015 : SCIM 2.0 published
        2023 : Azure AD renamed Entra ID : Ping and ForgeRock merge
```

Where each event is explained:

| Events | Explained in |
|---|---|
| X.500, DAS and DIXIE | §2 below |
| RFC 1487, RFC 1777, the move to Netscape | §3 below |
| LDAPv3 and its 2006 revision | §4 below |
| RFC 2307, SSSD | §5 below, and [[ldap-linux-integration_en\|VI-G-24 Linux and LDAP]] for configuration |
| OpenLDAP, Active Directory, Red Hat and 389 DS, FreeIPA, Samba 4, Ping and ForgeRock | [[ldap-implementations_en\|VI-G-04 Implementations]] |
| LMDB | [[ldap-storage-and-indexing_en#1. Storage engines\|VI-G-08 Storage §1]] |
| OpenID Connect, SCIM 2.0, Entra ID | §6 below |

## 2. X.500 and the data model LDAP inherited

In 1988 the International Telecommunication Union (then called CCITT) published the X.500 standards, and ISO followed with matching ones. X.500 imagined an electronic phone book for the whole world, divided step by step into countries, organizations and departments. Each country and each company would run its own part, and together they would form one worldwide tree.

The design was complete. A program (DUA) used the DAP protocol to reach a server (DSA); servers passed requests to each other with DSP and copied data with DISP. The problem was that it all ran on the full seven-layer OSI networking stack: hard to build, too heavy for the PCs and workstations of the time, while the Internet was quickly settling on TCP/IP.

So around 1991 several "lightweight access" schemes appeared, such as DAS (RFC 1202) and the University of Michigan's DIXIE (RFC 1249). The program spoke a simple TCP protocol to a go-between (a gateway), and the gateway spoke DAP. LDAP was where this idea ended up.

Worth remembering: LDAP replaced the way you talk to the directory but kept the way data is organized almost unchanged. DN, objectClass and short forms such as c, o, ou and cn all come from X.500. Early DNs were written the X.500 way, as `cn=张三,o=Example,c=CN`; the form based on domain names, `dc=example,dc=com` (RFC 2247, 1998), only became common later.

| X.500 concept | Meaning | In LDAP |
|---|---|---|
| DIT, DN, RDN | One worldwide tree; entries are found by names built like a tree | Kept as is |
| Attributes, objectClass | How an entry's data is organized | Kept as is, down to the OIDs |
| DSA | The server that stores the data | The LDAP server |
| DUA | The program that uses the directory | The LDAP client |
| DAP | How programs talk to the directory, running on the OSI stack | Replaced by LDAP, which runs straight on TCP/IP |
| DSP | Servers pass requests on to each other (chaining) | LDAP mostly uses referrals and lets the program ask ([[ldap-distribution-and-replication_en#2. Referrals and chaining\|VI-G-09 Distribution §2]]) |
| DISP | Servers copy data to each other | LDAP has no common standard for copying; each maker builds its own ([[ldap-distribution-and-replication_en#5. How the main servers replicate\|VI-G-09 Distribution §5]]) |
| `c=CN`, `o=Company` | Naming by country and organization | Later the `dc=` form, built from the domain name, became more common |

## 3. The birth of LDAP

In July 1993 Wengyik Yeong, Tim Howes and Steve Kille published RFC 1487, which defined LDAP. The first design was practical: a program used LDAP over TCP to reach a gateway, and the gateway translated the request into DAP and passed it to the real X.500 server. Programs no longer had to build the whole OSI stack.

Tim Howes's team at the University of Michigan then took the step that changed everything. If programs only speak LDAP anyway, why not let the server store the data and serve it over LDAP itself? Their slapd kept its own data and no longer needed an X.500 server behind it. From then on LDAP wasn't just a front door to X.500 but a directory technology in its own right.

In 1995 RFC 1777 replaced RFC 1487; this is what's usually called LDAPv2. In 1996 the University of Michigan released its last version, 3.3, and the main slapd developers joined Netscape to build a commercial directory server.

```mermaid
flowchart TB
  subgraph S1["Step 1: a gateway"]
    direction LR
    C1["Client"] -->|"LDAP / TCP"| G["ldapd gateway"] -->|"DAP / OSI"| X["X.500 server"]
  end
  subgraph S2["Step 2: a stand-alone server"]
    direction LR
    C2["Client"] -->|"LDAP / TCP"| SL["slapd<br/>stores its own data"]
  end
  S1 ~~~ S2
```

This shift decided what LDAP became: the way data is organized comes from X.500, but the protocol and the software belong entirely to the Internet world. Today "an LDAP server" means exactly this kind of stand-alone directory server.

## 4. LDAPv3 and its extension points

RFC 2251, published in December 1997, defined LDAPv3. The biggest change from v2 was the room it left for add-ons: any operation can carry *controls*, new *extended operations* can be defined, logins can plug in SASL, and servers must publish their schema and what they can do. So makers can add features without changing the protocol, which is exactly why LDAPv3 has lasted nearly thirty years.

In 2006 the IETF gathered the LDAPv3 standard, until then spread over more than a dozen documents, into RFC 4510–4519, clearing up unclear parts and tightening the security rules. LDAPv2 had already been retired to "Historic" status by RFC 3494 in 2003 and is no longer recommended.

| Added in LDAPv3 | Purpose | Examples | Details |
|---|---|---|---|
| Controls | Add options to existing operations | Paging, sorting, acting on someone else's behalf | [[ldap-protocol_en#4. Controls and extended operations\|VI-G-06 Protocol §4]] |
| Extended operations | Define completely new operations | StartTLS, password change, Who am I | [[ldap-protocol_en#4. Controls and extended operations\|VI-G-06 Protocol §4]] |
| SASL login | Plug in any login method | Kerberos (GSSAPI), certificates on the user's side | [[ldap-security_en#2. Authentication and bind methods\|VI-G-10 Security §2]] |
| Referrals | Point a request to another server | Directories split across sections or domains | [[ldap-distribution-and-replication_en#2. Referrals and chaining\|VI-G-09 Distribution §2]] |
| Published schema | Programs can read the server's schema | `subschemaSubentry` in the RootDSE | [[ldap-schema-and-oids_en#3. Where the server publishes its schema\|VI-G-07 Schema §3]] |
| UTF-8 | All strings are UTF-8 | Chinese names and department names | [[ldap-data-model_en#6. LDIF\|VI-G-12 Data Model §6]] |

## 5. Unix and Linux accounts from NIS to SSSD

Before LDAP, Unix servers shared accounts through NIS, which Sun introduced in 1985 (first called Yellow Pages). NIS was simple to use, but its data was a flat list and its security weak. RFC 2307 (1998) defined objectClasses such as posixAccount and posixGroup that moved the information in `/etc/passwd` and `/etc/group` into LDAP. From then on Linux and Windows could share one directory.

The first Linux add-ons were two modules, nss_ldap and pam_ldap, which later grew into nslcd. Around 2009 Red Hat introduced SSSD, which added a local copy (caching), logging in while offline and built-in AD support; it's what most people use today. How to set it up is in [[ldap-linux-integration_en|VI-G-24 Linux and LDAP]]. FreeIPA, which Red Hat built in the same line, is described in [[ldap-implementations_en#4. FreeIPA and the full identity stack|VI-G-04 Implementations §4]].

## 6. LDAP in the cloud era

Websites and online services (SaaS) brought new needs: people log in to dozens of outside services in the browser, and applications run outside the company network. LDAP isn't safe to put straight on the Internet, so a series of new standards appeared. SAML 2.0 (2005) handles single sign-on on the web, and OAuth 2.0 (2012) handles giving permission. OpenID Connect (2014) adds "who are you" on top of OAuth. SCIM 2.0 (2015) creates and removes accounts across systems. How they divide the work with LDAP is in [[ldap-identity-ecosystem_en|VI-G-21 LDAP in the Identity Ecosystem]].

Microsoft's cloud directory Entra ID (called Azure AD before 2023) offers the Microsoft Graph API plus OIDC and SAML, not LDAP. Older applications that need LDAP can move to the cloud with services run for you, such as Entra Domain Services and AWS Managed Microsoft AD, or with directory-as-a-service offerings such as JumpCloud and Google Secure LDAP ([[ldap-implementations_en#5. Deployment options|VI-G-04 Implementations §5]]).

LDAP holds three positions today:

1. **The master list inside the company.** People and groups are kept in AD or LDAP, and other systems copy from there.
2. **Behind central login services.** Keycloak, Okta and Entra Connect read LDAP and speak SAML and OIDC to the outside world ([[ldap-identity-providers_en|VI-G-22 Identity Providers]]).
3. **Something the basic infrastructure relies on directly.** Linux servers, network devices, databases and many internal tools still speak LDAP directly.

So learning LDAP today means learning what company logins are built on.
