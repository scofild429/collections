---
title: "VI-G-07 LDAP Schema and OIDs"
permalink: ldap/ldap_schema_and_oids_en
---

[[ldap-schema-and-oids_zh|VI-G-07 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

The **schema** is the directory's rulebook: it defines every kind of field (attribute type) and every kind of entry (objectClass), and gives each one a number that's unique worldwide, an **OID**. This page shows how to read a definition, where a server publishes its schema, what the start of an OID tells you, and how to add your own definitions without causing trouble. How objectClasses shape an entry (MUST and MAY, inheritance, the three kinds) is in [[ldap-data-model_en#3. objectClass|VI-G-12 Data Model §3]].

## 1. Every element has an OID

The schema is the set of definitions of all attribute types and objectClasses: their names, OIDs, what kind of value they hold, how values are compared, and whether an attribute can hold only one value. An OID is a worldwide-unique ID written as numbers with dots between them, a bit like a phone number with country and area codes. Schema parts, controls and extended operations are all named by OIDs ([[ldap-protocol_en#4. Controls and extended operations|VI-G-06 Protocol §4]]).

## 2. Reading a schema definition

These are the original definitions of the `cn` attribute and the `person` objectClass in RFC 4519:

```text
( 2.5.4.3 NAME ( 'cn' 'commonName' ) SUP name )

( 2.5.6.6 NAME 'person' SUP top STRUCTURAL
    MUST ( sn $ cn )
    MAY ( userPassword $ telephoneNumber $ seeAlso $ description ) )
```

| Part | Meaning |
|---|---|
| `2.5.4.3`, `2.5.6.6` | The OIDs of `cn` and `person` |
| `NAME` | The names; `cn` has two, `cn` and `commonName` |
| `SUP` | The parent it inherits from: `cn` from `name`, `person` from `top` |
| `STRUCTURAL` | The kind of objectClass ([[ldap-data-model_en#3. objectClass\|VI-G-12 Data Model §3]]) |
| `MUST`, `MAY` | Required and optional attributes, separated by `$` |

An attribute definition can also say what kind of value it holds (`SYNTAX`, for example text, whole number or DN), how values are compared (`EQUALITY`, `ORDERING`, `SUBSTR`, which decide among other things whether capital letters matter) and flags such as `SINGLE-VALUE`. `cn` inherits all of these from `name` through `SUP name`.

## 3. Where the server publishes its schema

Since LDAPv3, servers have to publish their schema ([[ldap-history_en#4. LDAPv3 and its extension points|VI-G-03 History §4]]). The `subschemaSubentry` attribute of the RootDSE (the server's "about me" entry) points to the schema entry, and you can read that entry directly. Reading the RootDSE is shown in [[ldap-exploring-a-directory_en#3. Read the RootDSE|VI-G-18 Exploring §3]]. On OpenLDAP the schema entry is usually `cn=Subschema`, and its definitions are hidden system attributes (operational attributes) that you have to ask for by name:

```bash
ldapsearch -x -H ldaps://ldap.example.com -b "cn=Subschema" -s base \
  "(objectClass=subschema)" attributeTypes objectClasses
```

Use the value of `subschemaSubentry` from your own server as the starting point (base); AD keeps its schema entry somewhere else.

## 4. OID prefixes tell the history

| Prefix | Belongs to | Examples |
|---|---|---|
| `2.5.4`, `2.5.6` | X.500 attributes and object classes | cn, sn, person |
| `0.9.2342.19200300.100` | An early Internet directory trial (COSINE) | uid, mail, dc |
| `2.16.840.1.113730` | Netscape | inetOrgPerson |
| `1.2.840.113556` | Microsoft | AD attributes, the paging control |
| `1.3.6.1.4.1.4203` | OpenLDAP | Who am I, syncrepl |
| `1.3.6.1.1` | LDAP extensions registered with the IETF | entryUUID |

## 5. Extending the schema

How to add to the schema properly:

- **Get your own number.** Ask IANA for a free Private Enterprise Number (PEN) and put all your own OIDs under `1.3.6.1.4.1.<your number>`.
- **Leave the standard alone.** Don't change standard definitions; attach new attributes to your own add-on (auxiliary) objectClass.
- **Start the names** with your company's name so they can't clash with anyone else's.
- **Keep every copy the same.** The schema must be identical on every replica. In AD a schema addition applies to the whole forest and can never be removed once added, only switched off.

Your own addition, written for OpenLDAP:

```text
attributetype ( 1.3.6.1.4.1.32473.1.1 NAME 'exampleCostCenter'
    DESC 'Cost center number'
    EQUALITY caseIgnoreMatch
    SYNTAX 1.3.6.1.4.1.1466.115.121.1.15 SINGLE-VALUE )

objectclass ( 1.3.6.1.4.1.32473.2.1 NAME 'examplePerson'
    DESC 'Company extension attributes' SUP top AUXILIARY
    MAY ( exampleCostCenter ) )
```

```mermaid
flowchart LR
  PEN["1.3.6.1.4.1.32473<br/>your enterprise number"] --> AT["….1<br/>attribute types"]
  PEN --> OC["….2<br/>object classes"]
  AT --> A1["….1.1<br/>exampleCostCenter"]
  OC --> O1["….2.1<br/>examplePerson, AUXILIARY"]
  O1 -.->|"MAY"| A1
```

32473 is the enterprise number that RFC 5612 sets aside for examples in documentation; in real life use the number you were given. Because `examplePerson` is an add-on (auxiliary) class, it can be added to existing `inetOrgPerson` entries without touching their main (structural) class.
