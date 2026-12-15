---
title: "VI-G-26 SCIM Provisioning"
permalink: ldap/ldap_provisioning_and_scim_en
---

[[ldap-provisioning-and-scim_zh|VI-G-26 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

When someone joins, changes jobs or leaves, their accounts should be created, changed or switched off everywhere at once, starting from the HR system and reaching every online service (SaaS) the company uses. This page shows that flow, explains why LDAP and **SCIM** work in opposite directions, and gives example SCIM requests.

## 1. From HR to every SaaS

```mermaid
flowchart LR
  HR["HR system"] --> IGA["Identity management tool<br/>midPoint, SailPoint"]
  IGA --> DIR["Directory<br/>AD, LDAP"]
  DIR --> IDP["IdP, cloud directory"]
  IDP -- "SCIM" --> SAAS["Each SaaS application"]
```

Joining, changing roles and leaving work best when the HR system drives them. An identity management tool, such as the open-source midPoint or the commercial SailPoint, reads the HR data and creates accounts, adjusts groups and switches off accounts in the directory. On the cloud side, the login service (the identity provider, **IdP**) passes those changes on with SCIM, so when an employee leaves, their online accounts are switched off quickly too. A sample day with a new joiner is in [[ldap-use-cases_en#1. One employee's day|VI-G-20 Use Cases §1]].

## 2. Pull versus push

LDAP and SCIM work in opposite directions. With LDAP, the application comes and *pulls* the data, like checking a noticeboard. SCIM is a web interface (REST) through which the identity source *pushes* changes to the other side, like sending a letter.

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
| Who starts it | The application that needs the data | The identity source |
| Interface | The LDAP protocol | REST with JSON (RFC 7643, RFC 7644) |
| When someone leaves | Their next login check (Bind) fails, and a scheduled sync switches off the local user ([[ldap-app-integration_en#5. Account lifecycle\|VI-G-16 App Integration §5]]) | The IdP sends a PATCH that sets `active` to false (§3) |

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

张 and 三 are the surname and given name of Zhang San, the employee in the [[ldap-sample-directory_en|VI-G-11 example directory]].

When the employee leaves, the IdP sends a PATCH request that sets `active` to false. In SCIM 2.0 such a request looks like this, with the user's SCIM ID in the path:

```http
PATCH /scim/v2/Users/<id>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [{ "op": "replace", "path": "active", "value": false }]
}
```
