---
title: "VI.G.22 LDAP 在身份生态中的位置"
unlisted: true
permalink: ldap/ldap_identity_ecosystem_zh
---

[[ldap-identity-ecosystem_en|VI.G.22 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

身份体系里的协议各有分工：LDAP 管数据和密码校验，Kerberos 管内网单点登录，RADIUS 管网络接入，SAML 和 OIDC 管 Web 与 SaaS 的联合登录，SCIM 管账号预配。它们几乎都把目录当作最终的数据来源。本篇画出汇到目录的四条路径，列出各协议的分工，并比较几种接入方式。

## 1. 汇到目录的四条路径

四类客户端经四条不同的路径，最后都汇到同一个目录：

```mermaid
flowchart TB
  W["① 浏览器与 SaaS<br/>Salesforce、Slack、云控制台、Kubernetes"] -- "SAML、OIDC" --> IDP["身份提供方<br/>Keycloak、Entra ID、Okta<br/>另用 SCIM 给 SaaS 建号"]
  A["② 内部应用<br/>GitLab、Jenkins、Grafana、数据库、你的应用"]
  O["③ 操作系统<br/>Windows 域登录，Linux 的 SSH 和 sudo"] -- "Kerberos、SSSD" --> DC["域控或 SSSD<br/>KDC 签发票据，SSSD 缓存账号"]
  N["④ 网络设备<br/>VPN 网关、无线控制器、交换机"] -- "RADIUS" --> RAD["RADIUS 服务器<br/>FreeRADIUS、微软 NPS"]
  IDP -- "LDAP" --> DIR[("目录：AD、OpenLDAP、389 DS、FreeIPA<br/>人、组、密码哈希、账号状态")]
  A -- "LDAP，直接连目录，没有中间组件" --> DIR
  DC -- "LDAP" --> DIR
  RAD -- "LDAP" --> DIR
```

| 路径 | 详见 |
|---|---|
| ① 浏览器与 SaaS，经身份提供方 | [[ldap-identity-providers_zh\|VI.G.23 身份提供方]]、[[ldap-provisioning-and-scim_zh\|VI.G.27 预配与同步]] |
| ② 内部应用，直接连目录 | [[ldap-app-integration_zh\|VI.G.17 接入应用]]、[[ldap-software-integration_zh\|VI.G.26 常见软件]] |
| ③ 操作系统，经 Kerberos 和 SSSD | [[ldap-kerberos_zh\|VI.G.24 Kerberos]]、[[ldap-linux-integration_zh\|VI.G.25 Linux 接入 LDAP]] |
| ④ 网络设备，经 RADIUS 服务器 | [[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI.G.21 用途 §4]] |

## 2. 各协议的分工

先分清各自解决什么问题：

| 协议 | 解决什么问题 | 谁和谁通信 | 典型实现 | 和 LDAP 的关系 |
|---|---|---|---|---|
| LDAP | 存取目录数据，校验密码 | 应用、系统 ↔ 目录服务器 | AD、OpenLDAP、389 DS | 就是它本身 |
| Kerberos | 内网单点登录：登录一次拿到票据，访问各个服务不再输密码 | 客户端 ↔ KDC ↔ 服务 | AD 域控、MIT Kerberos、FreeIPA | 账号数据存在目录里；AD 的域控同时提供两者 |
| RADIUS | 网络接入认证：VPN、Wi-Fi、交换机登录 | 网络设备 ↔ RADIUS 服务器 | FreeRADIUS、微软 NPS | RADIUS 服务器再去查目录 |
| SAML 2.0 | Web 单点登录，用 XML 断言传递身份 | 浏览器 ↔ IdP ↔ 应用 | AD FS、Keycloak、Okta、Entra ID | IdP 用目录做用户来源 |
| OIDC | Web 和移动端登录，用 JSON 格式的 ID Token | 浏览器或 App ↔ IdP ↔ 应用 | Keycloak、Entra ID、Okta、Dex | IdP 用目录做用户来源 |
| OAuth 2.0 | 授权：让应用代表用户调用 API，本身不回答“你是谁” | 客户端 ↔ 授权服务器 ↔ API | Keycloak、Entra ID、Okta | 间接相关 |
| SCIM 2.0 | 账号预配：在别的系统里自动建号、改号、停号 | IdP 或人事系统 ↔ SaaS 的 REST 接口 | Entra ID、Okta | 把目录里的人和组推给 SaaS |

一句话区分：LDAP 是查名册，Kerberos 和 SAML、OIDC 是发通行证，RADIUS 是网络门禁，SCIM 是替你去别处开户。OAuth 2.0 和 OIDC 怎样一步步工作、发出哪些令牌、JWT 怎样验证，见[[oauth2-oidc-and-jwt_zh|VI.H.01 OAuth 2.0、OpenID Connect 与 JWT]]。

## 3. 怎样选接入方式

新的 Web 应用优先接身份提供方。

| 方式 | 适合 | 好处 | 代价 |
|---|---|---|---|
| 应用直连 LDAP | 内部工具、没有 SSO 的环境、需要读取目录属性 | 简单，不需要中间组件 | 应用经手用户密码；每个应用都要单独配置；做不了多因素认证 |
| 经身份提供方（SAML、OIDC） | Web 应用、SaaS、需要单点登录和多因素认证 | 应用碰不到密码；统一的登录页、多因素认证和审计 | 多一个组件要部署和维护 |
| 操作系统层（SSSD、Kerberos） | 服务器和桌面登录 | 离线缓存，统一的 UID 和 GID | 配置项多，排错要懂 PAM 和 NSS |
| 网络层（RADIUS） | VPN、Wi-Fi、网络设备 | 几乎所有网络设备都支持 | 协议老旧；能用哪些认证方式，受密码存储格式限制（见[[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI.G.21 用途 §4]]） |

具体到一个应用，在公司 SSO、先搜索再绑定和比对密码之间怎么选，见[[ldap-app-integration_zh#1. 先选接入方式|VI.G.17 接入应用 §1]]。
