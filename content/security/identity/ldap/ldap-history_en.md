---
title: "VI.G.03 History of LDAP"
permalink: ldap/ldap_history_en
---

[[ldap-history_zh|VI.G.03 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

LDAP was born in 1993 as a "lightweight entrance" to the X.500 directory; later, stand-alone LDAP servers replaced X.500 itself. Over thirty years it became the common language of enterprise account systems, and in the cloud era it moved behind the scenes as the data source of identity platforms, the foundation of enterprise identity today. This note follows that path. The products that grew out of it are described in [[ldap-implementations_en|VI.G.04 Implementations]].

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
| RFC 2307, SSSD | §5 below, and [[ldap-linux-integration_en\|VI.G.25 Linux and LDAP]] for configuration |
| OpenLDAP, Active Directory, Red Hat and 389 DS, FreeIPA, Samba 4, Ping and ForgeRock | [[ldap-implementations_en\|VI.G.04 Implementations]] |
| LMDB | [[ldap-storage-and-indexing_en#1. Storage engines\|VI.G.08 Storage §1]] |
| OpenID Connect, SCIM 2.0, Entra ID | §6 below |

## 2. X.500 and the data model LDAP inherited

In 1988 the International Telecommunication Union (then called CCITT) published the X.500 series of standards, and ISO followed with matching standards. X.500 imagined an electronic telephone directory for the whole world, divided level by level into countries, organizations and departments. Each country and each company would run its own part, and together they would form one global tree.

The design was complete. A client (DUA) used the DAP protocol to reach a server (DSA); servers forwarded requests to each other with DSP and replicated data with DISP. The problem was that it all ran on the full seven-layer OSI protocol stack: complex to implement, too heavy for the PCs and workstations of the time, while the Internet was quickly settling on TCP/IP.

So around 1991 several "lightweight access" schemes appeared, such as DAS (RFC 1202) and the University of Michigan's DIXIE (RFC 1249). The client spoke a simple TCP protocol to a gateway, and the gateway spoke DAP. LDAP was the culmination of this idea.

Worth remembering: LDAP replaced the access protocol but kept the data model almost unchanged. DN, objectClass and abbreviations such as c, o, ou and cn are all X.500 heritage. Early DNs were written the X.500 way, as `cn=张三,o=Example,c=CN`; the domain-based form `dc=example,dc=com` (RFC 2247, 1998) became common only later.

| X.500 concept | Meaning | In LDAP |
|---|---|---|
| DIT, DN, RDN | One global tree; entries are located by hierarchical names | Kept as is |
| Attributes, objectClass | The data model of an entry | Kept as is, down to the OIDs |
| DSA | The server that stores the data | The LDAP server |
| DUA | The client that accesses the directory | The LDAP client |
| DAP | Client access protocol, running on the OSI stack | Replaced by LDAP, which runs directly on TCP/IP |
| DSP | Servers forward requests to each other (chaining) | LDAP mostly uses referrals and lets the client ask ([[ldap-distribution-and-replication_en#2. Referrals and chaining\|VI.G.09 Distribution §2]]) |
| DISP | Servers replicate data to each other | LDAP has no common replication standard; each vendor builds its own ([[ldap-distribution-and-replication_en#5. How the main servers replicate\|VI.G.09 Distribution §5]]) |
| `c=CN`, `o=Company` | Naming by country and organization | Later the `dc=` form, built from the domain name, became more common |

## 3. The birth of LDAP

In July 1993 Wengyik Yeong, Tim Howes and Steve Kille published RFC 1487, which defined LDAP. The first design was pragmatic: a client used LDAP over TCP to reach a gateway, and the gateway translated the request into DAP and passed it to the real X.500 server. Clients no longer had to implement the OSI stack.

Tim Howes's team at the University of Michigan then took the decisive step. If clients only speak LDAP anyway, why not let the server store and serve the data over LDAP itself? Their slapd stored its own data and no longer depended on an X.500 server behind it. From then on LDAP was not just an entrance to X.500 but a directory technology of its own.

In 1995 RFC 1777 replaced RFC 1487; this is what is usually called LDAPv2. In 1996 the University of Michigan released its last version, 3.3, and the core slapd developers joined Netscape to build a commercial directory server.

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

This shift decided what LDAP became: the data model comes from X.500, but the protocol and the implementations belong entirely to the Internet world. Today "an LDAP server" means exactly this kind of stand-alone directory server.

## 4. LDAPv3 and its extension points

RFC 2251, published in December 1997, defined LDAPv3. The most important change from v2 was the room it left for extensions: any operation can carry *controls*, new *extended operations* can be defined, authentication can plug in SASL, and servers must publish their schema and capabilities. Vendors can therefore add features without changing the protocol, which is exactly why LDAPv3 has lasted nearly thirty years.

In 2006 the IETF consolidated the LDAPv3 specification, until then scattered over more than a dozen documents, into RFC 4510–4519, fixing ambiguities and strengthening the security requirements. LDAPv2 had already been moved to "Historic" status by RFC 3494 in 2003 and is no longer recommended.

| Added in LDAPv3 | Purpose | Examples | Details |
|---|---|---|---|
| Controls | Add parameters to existing operations | Paging, sorting, proxied authorization | [[ldap-protocol_en#4. Controls and extended operations\|VI.G.06 Protocol §4]] |
| Extended operations | Define entirely new operations | StartTLS, password change, Who am I | [[ldap-protocol_en#4. Controls and extended operations\|VI.G.06 Protocol §4]] |
| SASL authentication | Plug in any authentication mechanism | Kerberos (GSSAPI), client certificates | [[ldap-security_en#2. Authentication and bind methods\|VI.G.10 Security §2]] |
| Referrals | Point a request to another server | Directories split across partitions or domains | [[ldap-distribution-and-replication_en#2. Referrals and chaining\|VI.G.09 Distribution §2]] |
| Published schema | Clients can read the server's schema | `subschemaSubentry` in the RootDSE | [[ldap-schema-and-oids_en#3. Where the server publishes its schema\|VI.G.07 Schema §3]] |
| UTF-8 | All strings are UTF-8 | Chinese names and department names | [[ldap-data-model_en#6. LDIF\|VI.G.13 Data Model §6]] |

## 5. Unix and Linux accounts from NIS to SSSD

Before LDAP, Unix servers shared accounts through NIS, which Sun introduced in 1985 (originally called Yellow Pages). NIS was simple to use, but its data was flat and its security weak. RFC 2307 (1998) defined objectClasses such as posixAccount and posixGroup that moved the information in `/etc/passwd` and `/etc/group` into LDAP. From then on Linux and Windows could share one directory.

The first Linux clients were two modules, nss_ldap and pam_ldap, which later evolved into nslcd. Around 2009 Red Hat introduced SSSD, which added caching, offline login and native AD support; it is the mainstream today. How to set it up is in [[ldap-linux-integration_en|VI.G.25 Linux and LDAP]]. FreeIPA, which Red Hat built in the same line, is described in [[ldap-implementations_en#4. FreeIPA and the full identity stack|VI.G.04 Implementations §4]].

## 6. LDAP in the cloud era

The Web and SaaS brought new needs: users log in to dozens of external services in the browser, and applications run outside the company network. LDAP is not suitable for direct exposure on the Internet, so a series of new standards appeared: SAML 2.0 (2005) for Web single sign-on, OAuth 2.0 (2012) for authorization, OpenID Connect (2014) adding an identity layer on top of OAuth, and SCIM 2.0 (2015) for creating and removing accounts across systems. How they divide the work with LDAP is in [[ldap-identity-ecosystem_en|VI.G.22 LDAP in the Identity Ecosystem]].

Microsoft's cloud directory Entra ID (called Azure AD before 2023) offers the Microsoft Graph API plus OIDC and SAML, not LDAP. Older applications that need LDAP can move to the cloud with managed services such as Entra Domain Services and AWS Managed Microsoft AD, or with directory-as-a-service offerings such as JumpCloud and Google Secure LDAP ([[ldap-implementations_en#5. Deployment options|VI.G.04 Implementations §5]]).

LDAP holds three positions today:

1. **The authoritative source inside the company.** People and groups are maintained in AD or LDAP, and other systems sync from there.
2. **The back end of identity providers.** Keycloak, Okta and Entra Connect read LDAP and speak SAML and OIDC to the outside ([[ldap-identity-providers_en|VI.G.23 Identity Providers]]).
3. **A direct dependency of infrastructure.** Linux servers, network devices, databases and many internal tools still speak LDAP directly.

So learning LDAP today means learning the foundation of enterprise identity.
