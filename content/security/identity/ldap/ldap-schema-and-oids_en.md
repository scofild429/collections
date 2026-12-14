---
title: "VI.G.07 LDAP Schema and OIDs"
permalink: ldap/ldap_schema_and_oids_en
---

[[ldap-schema-and-oids_zh|VI.G.07 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

The schema defines every attribute type and objectClass in a directory and gives each one a globally unique number, an OID. This note shows how to read a definition, where a server publishes its schema, what OID prefixes reveal, and how to extend the schema without causing trouble. How objectClasses shape an entry (MUST and MAY, inheritance, the three kinds) is in [[ldap-data-model_en#3. objectClass|VI.G.13 Data Model §3]].

## 1. Every element has an OID

The schema is the set of definitions of all attribute types and objectClasses: their names, OIDs, syntaxes, matching rules, and whether an attribute is single-valued. An OID is a globally unique identifier written as dotted numbers. Schema elements, controls and extended operations are all named by OIDs ([[ldap-protocol_en#4. Controls and extended operations|VI.G.06 Protocol §4]]).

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
| `SUP` | The superior it inherits from: `cn` from `name`, `person` from `top` |
| `STRUCTURAL` | The kind of objectClass ([[ldap-data-model_en#3. objectClass\|VI.G.13 Data Model §3]]) |
| `MUST`, `MAY` | Required and optional attributes, separated by `$` |

An attribute definition can also carry a syntax (`SYNTAX`, for example string, integer or DN), matching rules (`EQUALITY`, `ORDERING`, `SUBSTR`, which decide among other things whether comparisons are case-sensitive) and flags such as `SINGLE-VALUE`. `cn` inherits all of these from `name` through `SUP name`.

## 3. Where the server publishes its schema

Since LDAPv3, servers must publish their schema ([[ldap-history_en#4. LDAPv3 and its extension points|VI.G.03 History §4]]). The `subschemaSubentry` attribute of the RootDSE points to the schema entry, and that entry can be read directly. Reading the RootDSE is shown in [[ldap-exploring-a-directory_en#3. Read the RootDSE|VI.G.19 Exploring §3]]. On OpenLDAP the schema entry is usually `cn=Subschema`, and its definitions are operational attributes that must be requested by name:

```bash
ldapsearch -x -H ldaps://ldap.example.com -b "cn=Subschema" -s base \
  "(objectClass=subschema)" attributeTypes objectClasses
```

Use the value of `subschemaSubentry` from your own server as the base; AD keeps its schema entry elsewhere.

## 4. OID prefixes tell the history

| Prefix | Belongs to | Examples |
|---|---|---|
| `2.5.4`, `2.5.6` | X.500 attributes and object classes | cn, sn, person |
| `0.9.2342.19200300.100` | An early Internet directory pilot (COSINE) | uid, mail, dc |
| `2.16.840.1.113730` | Netscape | inetOrgPerson |
| `1.2.840.113556` | Microsoft | AD attributes, the paging control |
| `1.3.6.1.4.1.4203` | OpenLDAP | Who am I, syncrepl |
| `1.3.6.1.1` | LDAP extensions registered with the IETF | entryUUID |

## 5. Extending the schema

The right way to extend the schema:

- **Get your own number.** Apply to IANA for a free Private Enterprise Number (PEN) and put all custom OIDs under `1.3.6.1.4.1.<your number>`.
- **Leave the standard alone.** Do not change standard definitions; hang new attributes on your own auxiliary objectClass.
- **Prefix the names** with your company's name to avoid clashes with anyone else.
- **Keep replicas identical.** The schema must be the same on every replica. In AD a schema extension applies to the whole forest and cannot be removed once added, only deactivated.

A custom extension in OpenLDAP syntax:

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

32473 is the enterprise number that RFC 5612 reserves for documentation; in practice use the number you were assigned. Because `examplePerson` is auxiliary, it can be added to existing `inetOrgPerson` entries without touching their structural class.
