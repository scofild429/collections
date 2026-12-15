---
title: "VI-G-26 SCIM 预配与同步"
unlisted: true
permalink: ldap/ldap_provisioning_and_scim_zh
---

[[ldap-provisioning-and-scim_en|VI-G-26 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

有人入职、调岗或离职时，这个人的账号应该在所有地方同时建好、改好或停掉：从人事系统开始，一直到公司用的每一个在线服务（SaaS）。这一篇画出这条流程，解释 LDAP 和 **SCIM** 为什么方向相反，并给出 SCIM 请求的例子。

## 1. 从人事系统到每个 SaaS

```mermaid
flowchart LR
  HR["人事系统"] --> IGA["身份管理工具<br/>midPoint、SailPoint"]
  IGA --> DIR["目录<br/>AD、LDAP"]
  DIR --> IDP["IdP、云目录"]
  IDP -- "SCIM" --> SAAS["各个 SaaS"]
```

入职、调岗和离职，最好由人事系统来推动。一个身份管理工具（比如开源的 midPoint，或商业的 SailPoint）读取人事数据，在目录里建账号、调整组、停用账号。在云这一边，登录服务（身份提供方，**IdP**）用 SCIM 把这些变化传下去，这样员工离职时，这名员工的在线账号也会很快被停掉。新同事入职那天的例子见[[ldap-use-cases_zh#1. 一个员工的一天|VI-G-20 用途 §1]]。

## 2. 拉与推

LDAP 和 SCIM 的方向正好相反。用 LDAP 时，应用自己过来 *拉* 数据，就像去看布告栏。SCIM 是一个网页接口（REST），身份源通过它把变化 *推* 给对方，就像寄一封信。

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
| 有人离职时 | 这个人下次登录时的检查（Bind）会失败，定时同步再把本地用户停掉（见[[ldap-app-integration_zh#5. 账号生命周期\|VI-G-16 接入应用 §5]]） | IdP 发 PATCH 请求，把 `active` 改成 false（见 §3） |

## 3. 一个 SCIM 请求

IdP 在一个 SaaS 应用里创建用户：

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

这里的张三（张是姓，三是名）就是[[ldap-sample-directory_zh|VI-G-11 示例目录]]里的那位员工。

员工离职时，IdP 再发一个 PATCH 请求，把 `active` 改成 false。SCIM 2.0 里这个请求是这样的，路径里是该用户的 SCIM ID：

```http
PATCH /scim/v2/Users/<id>
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [{ "op": "replace", "path": "active", "value": false }]
}
```
