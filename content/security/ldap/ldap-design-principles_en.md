---
title: "VI-G-05 LDAP Design"
permalink: ldap/ldap_design_principles_en
---

[[ldap-design-principles_zh|VI-G-05 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

LDAP was built for data that's read far more often than it's changed, kept on servers spread over many places. Its design has four parts (**models**): the information model says what the data looks like, the naming model where it lives, the functional model what you can do with it, and the security model who may do what.

This page sums up each model and what it gives up, explains why a directory isn't a database, and weighs what the design got right against what it left open. On the wire, LDAP is a stream of binary messages; [[ldap-protocol_en#1. A bind request byte by byte|VI-G-06 Protocol §1]] shows the real bytes of a login request.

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
| Information | What does the data look like? | Entries are made of attributes, which can have several values. objectClass sets which attributes an entry must and may have. The schema uses OIDs to define what kind of value each attribute holds and how values are compared. | The whole industry shares standard schemas such as inetOrgPerson, so your data still makes sense when you switch products; the price is that your own additions must follow the OID rules. | [[ldap-data-model_en\|VI-G-12 Data Model]], [[ldap-schema-and-oids_en\|VI-G-07 Schema]] |
| Naming | Where is the data, and what's it called? | Entries form a tree (the DIT), and each one is found by its DN. A server looks after one or more branches, called naming contexts. | Names built like a tree make it easy to split, copy and hand over the running of a branch; the price is that renaming an entry or moving a department (OU) changes DNs. | [[ldap-data-model_en#1. DN and RDN\|VI-G-12 Data Model §1]], [[ldap-distribution-and-replication_en\|VI-G-09 Distribution]] |
| Functional | What can you do? | Look things up: Search, Compare. Change things: Add, Delete, Modify, ModifyDN. Log in and out: Bind, Unbind, Abandon. Plus Extended operations that anyone can define. | A few general-purpose operations that grow through controls and extended operations; no joins and no all-or-nothing changes across several entries. | [[ldap-operations-and-search_en\|VI-G-13 Operations]], [[ldap-protocol_en#4. Controls and extended operations\|VI-G-06 Protocol §4]] |
| Security | Who may do it? | Logging in: anonymous, simple bind, SASL. Encryption: TLS. Permissions: access rules on the server. Plus password policy. | Logging in and encryption are standardized, but access rules never were: every product invents its own. | [[ldap-security_en\|VI-G-10 Security]] |

## 2. A directory is not a database

Every design choice makes room for "lots of reading, little writing". A company's employee data changes only a few times a day but is read thousands of times: at every login, every address-book lookup, every permission check on every server. The directory is built around that: reading must be fast and possible from copies anywhere, while slower writing, and copies that are briefly out of step, are fine.

That explains many of LDAP's "odd" features. There's no join, because pointing to other entries by DN is enough to show how things relate, and keeping queries simple lets any copy answer them quickly. There are no all-or-nothing changes across entries, because those are hard to build when several copies accept changes. And the schema is shared across the industry, because the same directory is read by systems from many makers.

| Aspect | Directory (LDAP) | Relational database |
|---|---|---|
| Shape of the data | A tree of entries; attributes can have several values | Tables and rows; columns usually hold one value |
| Reading vs. writing | Built for lots of reading and little writing | Balanced |
| How things relate | Pointers by DN (such as `member`), no join | Foreign keys and joins |
| All-or-nothing changes | A change to one entry is all-or-nothing; across entries this practically doesn't exist (RFC 5805 is rarely implemented) | Full ACID transactions |
| Being in step | Many copies that catch up with each other after a while (eventually consistent) | Usually always in step (strongly consistent) |
| Schema | One standard schema across the industry, which you can add to | Designed by each application |
| Access | A standard protocol that works across makers | SQL dialects plus each maker's drivers |
| Typical data | People, groups, devices, certificates | Orders, logs, business data |

What "catching up after a while" means for an application is in [[ldap-distribution-and-replication_en#6. What replication means for applications|VI-G-09 Distribution §6]]; which data doesn't belong in a directory is in [[ldap-use-cases_en#6. What not to put in LDAP|VI-G-20 Use Cases §6]].

## 3. What the design got right

These are the reasons it has lasted thirty years:

- **A standard protocol that works across makers.** The same program can query AD, OpenLDAP and 389 DS.
- **Names built like a tree.** A natural fit for splitting by organization, for making copies and for handing over the running of a branch.
- **Room to grow.** Controls, extended operations and the schema have meant no big changes to the protocol for nearly thirty years.
- **Built for reading.** It copes with thousands of machines asking at once, and copies can sit close to the users.

## 4. What it left open

These gaps are why SAML and OIDC had to step in:

- **No common standard for access rules or copying between servers.** Switching makers means redoing permissions and copying ([[ldap-security_en#6. Authorization and access control|VI-G-10 Security §6]], [[ldap-distribution-and-replication_en#5. How the main servers replicate|VI-G-09 Distribution §5]]).
- **Not friendly to beginners.** The binary protocol, DN escaping and the filter syntax all have to be learned ([[ldap-data-model_en#5. Rules for working with DNs|VI-G-12 Data Model §5]], [[ldap-search-filters_en|VI-G-14 Search Filters]]).
- **No all-or-nothing changes.** Keeping several entries in step is up to the application.
- **Not made to face the Internet directly.** Applications have to handle users' passwords, and there's no modern model for permissions or multi-factor login. So in the age of websites and online services, SAML and OIDC stand in front of it ([[ldap-identity-ecosystem_en|VI-G-21 LDAP in the Identity Ecosystem]]).
