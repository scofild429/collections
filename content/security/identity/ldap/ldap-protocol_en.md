---
title: "VI.G.06 The LDAP Protocol: Messages, BER and Extensions"
permalink: ldap/ldap_protocol_en
---

[[ldap-protocol_zh|VI.G.06 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

On the wire, LDAP is a sequence of numbered binary messages, and one connection can carry several requests at the same time. This note decodes a real bind request, shows how message IDs let requests interleave, explains connection state, StartTLS and the notice of disconnection, lists the common controls and extended operations, and gives the ports. The operations themselves are described in [[ldap-operations-and-search_en|VI.G.14 Operations and Search]].

## 1. A bind request byte by byte

LDAP messages are defined in ASN.1 and encoded with BER, both inherited from X.500 ([[ldap-history_en#2. X.500 and the data model LDAP inherited|VI.G.03 History §2]]). Every BER field has three parts: type, length, value. Here is a complete simple bind request, 46 bytes; the type and length bytes of each field are in bold, and the level shows the nesting.

| Bytes | Level | Meaning |
|---|---|---|
| **30 2c** | 0 | LDAPMessage: a SEQUENCE, followed by 44 more bytes |
| **02 01** 01 | 1 | messageID = 1. The client numbers every request, and the response carries the same number |
| **60 27** | 1 | BindRequest: [APPLICATION 0], followed by 39 more bytes |
| **02 01** 03 | 2 | version = 3 |
| **04 1a** 63 6e 3d 61 64 6d 69 6e 2c 64 63 3d 65 78 61 6d 70 6c 65 2c 64 63 3d 63 6f 6d | 2 | name: a 26-byte string, `cn=admin,dc=example,dc=com` |
| **80 06** 73 65 63 72 65 74 | 2 | simple authentication: [0], 6 bytes, which is the password `secret` itself. **Without TLS, anyone on the network can read it.** |

```mermaid
flowchart LR
  M["LDAPMessage<br/>30 2c"] --> ID["messageID = 1<br/>02 01 01"]
  M --> B["BindRequest<br/>60 27"]
  B --> V["version = 3<br/>02 01 03"]
  B --> NM["name<br/>04 1a, 26 bytes"]
  B --> PW["simple password<br/>80 06, 6 bytes"]
  style PW fill:#cc0e57,color:#ffffff,stroke:#cc0e57
```

The server replies with `30 0c 02 01 01 61 07 0a 01 00 04 00 04 00`: messageID 1, BindResponse, resultCode 0, which means success. Field by field:

| Bytes | Meaning |
|---|---|
| **30 0c** | LDAPMessage, 12 more bytes |
| **02 01** 01 | messageID = 1, matching the request |
| **61 07** | BindResponse: [APPLICATION 1], 7 more bytes |
| **0a 01** 00 | resultCode = 0, success |
| **04 00** | matchedDN: empty |
| **04 00** | diagnosticMessage: empty |

The meaning of other result codes is in [[ldap-operations-and-search_en#5. Result codes|VI.G.14 Operations and Search §5]]; protecting the password with TLS is covered in [[ldap-security_en#4. Encryption in transit|VI.G.10 Security §4]].

## 2. Numbered messages on one connection

Because every message carries a messageID, the client does not have to wait for one request to finish before sending the next; the server's responses are matched back by the same number. The result of a Search is a series of messages: one SearchResultEntry for each matching entry, and finally one SearchResultDone that carries the result code.

Two searches interleaved on one connection:

```mermaid
sequenceDiagram
  participant C as Client
  participant S as Server
  C->>S: msg 2, SearchRequest ou=People (uid=zhang*)
  C->>S: msg 3, SearchRequest ou=Groups (member=…)
  S-->>C: msg 3, SearchResultEntry cn=developers
  S-->>C: msg 2, SearchResultEntry uid=zhangsan
  S-->>C: msg 3, SearchResultDone success
  S-->>C: msg 2, SearchResultDone success
```

| Direction | ID | Message |
|---|---|---|
| Client → server | 2 | SearchRequest: `ou=People`, `(uid=zhang*)` |
| Client → server | 3 | SearchRequest: `ou=Groups`, `(member=…)` |
| Server → client | 3 | SearchResultEntry: `cn=developers` |
| Server → client | 2 | SearchResultEntry: `uid=zhangsan` |
| Server → client | 3 | SearchResultDone: success |
| Server → client | 2 | SearchResultDone: success |

## 3. Connection state, StartTLS and disconnects

- **Connections are stateful.** After a successful Bind, every later operation on that connection runs as that identity; another Bind switches to a different identity. This matters for connection pools ([[ldap-app-integration_en#6. Connections and operations|VI.G.17 App Integration §6]]).
- **StartTLS** upgrades a cleartext connection to an encrypted one.
- **Notice of disconnection.** When a server has to close a connection abnormally, it first sends a notice of disconnection.

## 4. Controls and extended operations

Extensions use two mechanisms, both identified by OIDs. A server lists the ones it supports in the RootDSE attributes `supportedControl` and `supportedExtension` (how to read it: [[ldap-exploring-a-directory_en#3. Read the RootDSE|VI.G.19 Exploring §3]]).

- **Controls** are attached to an existing operation and carry a "criticality" flag. A server that does not recognize a critical control must reject the whole operation; a non-critical control it does not recognize may be ignored.
- **Extended operations** define entirely new requests and responses, for example StartTLS and Who am I.

Common controls and extended operations:

| Name | OID | Purpose |
|---|---|---|
| Paging (RFC 2696) | `1.2.840.113556.1.4.319` | Fetch large result sets in batches |
| Server-side sorting (RFC 2891) | `1.2.840.113556.1.4.473` | Have the server sort before returning |
| ManageDsaIT (RFC 3296) | `2.16.840.1.113730.3.4.2` | Modify referral entries like ordinary entries |
| Proxied authorization (RFC 4370) | `2.16.840.1.113730.3.4.18` | Perform an operation as another user |
| Content synchronization (RFC 4533) | `1.3.6.1.4.1.4203.1.9.1.1` | OpenLDAP's syncrepl replication |
| StartTLS, extended operation | `1.3.6.1.4.1.1466.20037` | Upgrade to an encrypted connection |
| Password Modify, extended operation (RFC 3062) | `1.3.6.1.4.1.4203.1.11.1` | Change a password |
| Who am I, extended operation (RFC 4532) | `1.3.6.1.4.1.4203.1.11.3` | Ask for the current identity |

The prefix of an OID reveals where it came from; the prefixes are listed in [[ldap-schema-and-oids_en#4. OID prefixes tell the history|VI.G.07 Schema §4]]. The paging control sits under Microsoft's number because its specification was written mainly by Microsoft engineers.

## 5. Ports

| Port | Use |
|---|---|
| 389 | LDAP. Cleartext by default; can be upgraded to an encrypted connection with StartTLS |
| 636 | LDAPS: TLS from the moment the connection is opened |
| 3268, 3269 | AD only: the Global Catalog, which searches the whole forest at once; 3268 is cleartext, 3269 uses TLS ([[ldap-distribution-and-replication_en#3. Active Directory partitions and the Global Catalog\|VI.G.09 Distribution §3]]) |

Choosing between LDAPS and StartTLS, and validating certificates, is covered in [[ldap-security_en#4. Encryption in transit|VI.G.10 Security §4]].
