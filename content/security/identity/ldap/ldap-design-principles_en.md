---
title: "VI.G.05 LDAP Design: Four Models and Trade-offs"
permalink: ldap/ldap_design_principles_en
---

[[ldap-design-principles_zh|VI.G.05 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

LDAP was built for data that is read far more often than it is written, on servers spread over many places. Its design splits into four models: the information model says what the data looks like, the naming model where it lives, the functional model which operations exist, and the security model who may do what. This note summarizes each model and its trade-off, explains why a directory is not a database, and weighs what the design got right against what it left open. The protocol itself is a stream of binary messages; [[ldap-protocol_en#1. A bind request byte by byte|VI.G.06 Protocol §1]] shows the real bytes of a login request.

## 1. The four models

```mermaid
flowchart TD
  L["LDAP design"] --> I["Information model<br/>What does the data look like?"]
  L --> N["Naming model<br/>Where is it, what is it called?"]
  L --> FN["Functional model<br/>What can be done?"]
  L --> S["Security model<br/>Who may do it?"]
```

| Model | Question | What it defines | Trade-off | Details |
|---|---|---|---|---|
| Information | What does the data look like? | Entries are made of attributes, which can have several values. objectClass sets the attributes an entry must and may have. The schema uses OIDs to define each attribute's syntax and comparison rules. | The whole industry shares standard schemas such as inetOrgPerson, so data stays readable when you switch products; the price is that extensions must follow the OID rules. | [[ldap-data-model_en\|VI.G.13 Data Model]], [[ldap-schema-and-oids_en\|VI.G.07 Schema]] |
| Naming | Where is the data, and what is it called? | Entries form a tree (the DIT), and each one is located by its DN. A server is responsible for one or more subtrees, called naming contexts. | Hierarchical names make it easy to partition, replicate and delegate administration by subtree; the price is that renaming an entry or moving an OU changes DNs. | [[ldap-data-model_en#1. DN and RDN\|VI.G.13 Data Model §1]], [[ldap-distribution-and-replication_en\|VI.G.09 Distribution]] |
| Functional | What can be done? | Queries: Search, Compare. Updates: Add, Delete, Modify, ModifyDN. Authentication and session: Bind, Unbind, Abandon. Plus Extended operations that anyone can define. | Few, general-purpose operations that evolve through controls and extended operations; no joins and no transactions across entries. | [[ldap-operations-and-search_en\|VI.G.14 Operations]], [[ldap-protocol_en#4. Controls and extended operations\|VI.G.06 Protocol §4]] |
| Security | Who may do it? | Authentication: anonymous, simple bind, SASL. Encryption: TLS. Authorization: access control rules on the server. Plus password policy. | Authentication and encryption are standardized, but access control never was: every product writes its own. | [[ldap-security_en\|VI.G.10 Security]] |

## 2. A directory is not a database

Every design decision makes way for "many reads, few writes". A company's employee data changes only a few times a day but is read thousands of times: at every login, every address-book lookup, every permission check on every server. The directory is designed around this ratio: reads must be fast and must be replicable anywhere, while slower writes and looser consistency are acceptable.

This explains many of LDAP's "odd" features. There is no join, because references by DN are enough to express relationships, and keeping queries simple lets any replica answer them quickly. There are no transactions across entries, because they are hard to implement when several replicas accept writes. And the schema is shared across the industry, because the same directory is read by systems from many vendors.

| Aspect | Directory (LDAP) | Relational database |
|---|---|---|
| Shape of the data | A tree of entries; attributes can have several values | Tables and rows; columns usually hold one value |
| Read/write ratio | Optimized for many reads and few writes | Balanced |
| Relationships | References by DN (such as `member`), no join | Foreign keys and joins |
| Transactions | A change to one entry is atomic; transactions across entries practically don't exist (RFC 5805 is rarely implemented) | Full ACID transactions |
| Consistency | Many replicas, eventually consistent | Usually strongly consistent |
| Schema | Industry-wide standard schema, extensible | Designed by each application |
| Access | A standard protocol, interoperable across vendors | SQL dialects plus each vendor's drivers |
| Typical data | People, groups, devices, certificates | Orders, logs, business data |

What eventual consistency means for an application is in [[ldap-distribution-and-replication_en#6. What replication means for applications|VI.G.09 Distribution §6]]; which data does not belong in a directory is in [[ldap-use-cases_en#6. What not to put in LDAP|VI.G.21 Use Cases §6]].

## 3. What the design got right

These are the reasons it has lasted thirty years:

- **A standard protocol that works across vendors.** The same client can query AD, OpenLDAP and 389 DS.
- **Hierarchical naming.** A natural fit for partitioning by organization, for replication and for delegated administration.
- **Extensibility.** Controls, extended operations and the schema have kept the protocol free of major changes for nearly thirty years.
- **Optimized for reads.** It copes with thousands of machines querying at once, and replicas can be placed close to the users.

## 4. What it left open

These gaps are why SAML and OIDC had to step in:

- **No common standard for access control or replication.** Switching vendors means redoing permissions and replication ([[ldap-security_en#6. Authorization and access control|VI.G.10 Security §6]], [[ldap-distribution-and-replication_en#5. How the main servers replicate|VI.G.09 Distribution §5]]).
- **Not beginner-friendly.** The binary protocol, DN escaping and the filter syntax all have to be learned ([[ldap-data-model_en#5. Rules for working with DNs|VI.G.13 Data Model §5]], [[ldap-search-filters_en|VI.G.15 Search Filters]]).
- **No transactions.** Consistency across entries is up to the application.
- **Not made for direct use on the Internet.** Applications have to handle users' passwords, and there is no modern authorization or multi-factor authentication model. In the Web and SaaS era, SAML and OIDC therefore stand in front of it ([[ldap-identity-ecosystem_en|VI.G.22 LDAP in the Identity Ecosystem]]).
