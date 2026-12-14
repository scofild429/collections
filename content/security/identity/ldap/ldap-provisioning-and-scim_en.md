---
title: "VI.G.27 Provisioning and Sync with SCIM"
permalink: ldap/ldap_provisioning_and_scim_en
---

[[ldap-provisioning-and-scim_zh|VI.G.27 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

Accounts should flow from the HR system all the way to every SaaS application, so that joiners, movers and leavers are handled in one place. This note shows that flow, explains why LDAP and SCIM work in opposite directions, and gives example SCIM requests.

## 1. From HR to every SaaS

```mermaid
flowchart LR
  HR["HR system"] --> IGA["Identity management tool<br/>midPoint, SailPoint"]
  IGA --> DIR["Directory<br/>AD, LDAP"]
  DIR --> IDP["IdP, cloud directory"]
  IDP -- "SCIM" --> SAAS["Each SaaS application"]
```

Joining, changing roles and leaving are best driven by the HR system. An identity management tool, such as the open-source midPoint or the commercial SailPoint, reads the HR data and creates accounts, adjusts groups and disables accounts in the directory. On the cloud and SaaS side, the IdP pushes those changes onward with SCIM, so when an employee leaves, their SaaS accounts are disabled promptly as well. A sample day with a new joiner is in [[ldap-use-cases_en#1. One employee's day|VI.G.21 Use Cases §1]].

## 2. Pull versus push

LDAP and SCIM work in opposite directions. With LDAP, the consumer comes and *pulls* the data. SCIM is a REST interface through which the identity source *pushes* changes to the other side.

```mermaid
flowchart LR
  subgraph PULL["LDAP: the consumer pulls"]
    APP["Application"] -- "search when it needs data" --> D1["Directory"]
  end
  subgraph PUSH["SCIM: the source pushes"]
    SRC["IdP or identity source"] -- "REST calls when something changes" --> SAAS["SaaS application"]
  end
```

| | LDAP | SCIM 2.0 |
|---|---|---|
| Who starts | The application that needs the data | The identity source |
| Interface | The LDAP protocol | REST with JSON (RFC 7643, RFC 7644) |
| When someone leaves | The next Bind fails, and a scheduled sync deactivates the local user ([[ldap-app-integration_en#5. Account lifecycle\|VI.G.17 App Integration §5]]) | The IdP sends a PATCH that sets `active` to false (§3) |

## 3. A SCIM request

The IdP creates a user in a SaaS application:

```http
POST /scim/v2/Users
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "userName": "zhangsan@example.com",
  "name": { "familyName": "张", "givenName": "三" },
  "emails": [{ "value": "zhangsan@example.com", "primary": true }],
  "active": true
}
```

张 and 三 are the surname and given name of Zhang San, the employee in the [[ldap-sample-directory_en|VI.G.11 example directory]].

When the employee leaves, the IdP sends a PATCH request that sets `active` to false. In SCIM 2.0 such a request looks like this, with the user's SCIM ID in the path:

```http
PATCH /scim/v2/Users/<id>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [{ "op": "replace", "path": "active", "value": false }]
}
```
