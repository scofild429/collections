---
title: "VI.G.27 预配与同步：SCIM"
unlisted: true
permalink: ldap/ldap_provisioning_and_scim_zh
---

[[ldap-provisioning-and-scim_en|VI.G.27 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

账号应当从人事系统一路流到每一个 SaaS，让入职、调岗、离职在一处处理。本篇画出这条流程，解释 LDAP 和 SCIM 为什么方向相反，并给出 SCIM 请求的例子。

## 1. 从人事系统到每个 SaaS

```mermaid
flowchart LR
  HR["人事系统"] --> IGA["身份管理工具<br/>midPoint、SailPoint"]
  IGA --> DIR["目录<br/>AD、LDAP"]
  DIR --> IDP["IdP、云目录"]
  IDP -- "SCIM" --> SAAS["各个 SaaS"]
```

入职、调岗、离职最好由人事系统驱动：身份管理工具（开源的 midPoint，商业的 SailPoint 等）读取人事数据，在目录里建号、调整组、禁用账号。云和 SaaS 一侧，IdP 再通过 SCIM 把变化推出去，这样员工离职时，SaaS 里的账号也会被及时停用。新同事入职那天的例子见[[ldap-use-cases_zh#1. 一个员工的一天|VI.G.21 用途 §1]]。

## 2. 拉与推

LDAP 和 SCIM 的方向正好相反：LDAP 是使用方主动来“拉”数据；SCIM 是身份源主动把变化“推”给对方的 REST 接口。

```mermaid
flowchart LR
  subgraph PULL["LDAP：使用方拉"]
    APP["应用"] -- "需要数据时搜索" --> D1["目录"]
  end
  subgraph PUSH["SCIM：身份源推"]
    SRC["IdP 或身份源"] -- "有变化时调用 REST 接口" --> SAAS["SaaS"]
  end
```

| | LDAP | SCIM 2.0 |
|---|---|---|
| 谁发起 | 需要数据的应用 | 身份源 |
| 接口 | LDAP 协议 | REST 加 JSON（RFC 7643、RFC 7644） |
| 有人离职时 | 下次 Bind 失败，定时同步把本地用户停用（见[[ldap-app-integration_zh#5. 账号生命周期\|VI.G.17 接入应用 §5]]） | IdP 发 PATCH 请求，把 `active` 改成 false（见 §3） |

## 3. 一个 SCIM 请求

IdP 在 SaaS 里创建用户：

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

这里的张三就是[[ldap-sample-directory_zh|VI.G.11 示例目录]]里的那位员工。

员工离职时，IdP 再发一个 PATCH 请求，把 `active` 改成 false。SCIM 2.0 里这个请求是这样的，路径里是该用户的 SCIM ID：

```http
PATCH /scim/v2/Users/<id>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [{ "op": "replace", "path": "active", "value": false }]
}
```
