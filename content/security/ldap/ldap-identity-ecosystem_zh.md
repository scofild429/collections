---
title: "VI-G-21 身份生态"
unlisted: true
permalink: ldap/ldap_identity_ecosystem_zh
---

[[ldap-identity-ecosystem_en|VI-G-21 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

一家公司的登录系统用到好几种协议，各有各的分工。LDAP 存数据、核对密码；Kerberos 在公司网络里提供单点登录；RADIUS 管网络接入（VPN、Wi-Fi）；SAML 和 OIDC 负责登录网站和在线服务；SCIM 在别的系统里建账号。它们几乎都把目录当作“谁是谁”的最终答案。

这一篇画出通向目录的四条路径，列出每种协议的用途，并比较接入一个系统的几种方式。

## 1. 汇到目录的四条路径

四类目录的使用者走四条不同的路径，但每条路径的终点都是同一个目录：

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
| ① 浏览器和在线服务，经过身份提供方 | [[ldap-identity-providers_zh\|VI-G-22 身份提供方]]、[[ldap-provisioning-and-scim_zh\|VI-G-26 预配与同步]] |
| ② 内部应用，直接找目录 | [[ldap-app-integration_zh\|VI-G-16 接入应用]]、[[ldap-software-integration_zh\|VI-G-25 常见软件]] |
| ③ 操作系统，经过 Kerberos 和 SSSD | [[ldap-kerberos_zh\|VI-G-23 Kerberos]]、[[ldap-linux-integration_zh\|VI-G-24 Linux 接入 LDAP]] |
| ④ 网络设备，经过 RADIUS 服务器 | [[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI-G-20 用途 §4]] |

## 2. 各协议的分工

| 协议 | 解决什么问题 | 谁和谁通信 | 常见的实现 | 和 LDAP 的关系 |
|---|---|---|---|---|
| LDAP | 存放和读取目录数据，核对密码 | 应用和系统 ↔ 目录服务器 | AD、OpenLDAP、389 DS | 就是 LDAP 本身 |
| Kerberos | 网络里的单点登录：登录一次，拿到票据，访问每个服务都不用再输密码 | 你的电脑 ↔ 售票处（KDC）↔ 服务 | AD 域控制器、MIT Kerberos、FreeIPA | 账号数据存在目录里；AD 的域控制器同时提供两者 |
| RADIUS | 检查谁可以用网络：VPN、Wi-Fi、登录交换机 | 网络设备 ↔ RADIUS 服务器 | FreeRADIUS、微软 NPS | RADIUS 服务器再去问目录 |
| SAML 2.0 | 网站的单点登录，用签了名的 XML 凭证（断言）传递身份 | 浏览器 ↔ IdP ↔ 应用 | AD FS、Keycloak、Okta、Entra ID | IdP 从目录拿用户 |
| OIDC | 网站和手机 App 的登录，用 JSON 格式的 ID 令牌 | 浏览器或 App ↔ IdP ↔ 应用 | Keycloak、Entra ID、Okta、Dex | IdP 从目录拿用户 |
| OAuth 2.0 | 授权：让一个应用代表你使用别的服务（API）；它本身不回答“你是谁” | 应用 ↔ 授权服务器 ↔ API | Keycloak、Entra ID、Okta | 只是间接相关 |
| SCIM 2.0 | 在别的系统里自动建账号、改账号、停账号 | IdP 或人事系统 ↔ 在线服务的 REST API | Entra ID、Okta | 把目录里的人和组推给在线服务 |

简单地说：LDAP 在员工名册里查人；Kerberos、SAML 和 OIDC 发放通行证；RADIUS 把守网络的大门；SCIM 替你在别的系统里开账号。OAuth 2.0 和 OIDC 怎样一步步工作、发出哪些令牌、JWT 怎样检查，见[[oauth2-oidc-and-jwt_zh|VI-H-01 OAuth 2.0、OpenID Connect 与 JWT]]。

## 3. 怎样选接入方式

新的 Web 应用，只要能接身份提供方，就优先接入身份提供方。

| 方式 | 适合 | 好处 | 代价 |
|---|---|---|---|
| 应用直接连 LDAP | 内部工具、没有单点登录的地方、需要目录字段的应用 | 简单；中间没有别的组件 | 应用会看到用户的密码；每个应用都要单独设置；没有第二步登录（多因素） |
| 经过身份提供方（SAML、OIDC） | 网站应用、在线服务，任何需要单点登录和多因素登录的系统 | 应用看不到密码；大家共用一个登录页、多因素登录和审计记录 | 多一个组件要安装和运行 |
| 在操作系统这一层（SSSD、Kerberos） | 登录服务器和桌面电脑 | 离线时靠本地副本也能用，用户和组的 ID 号处处一致 | 设置很多；排查问题要懂 PAM 和 NSS |
| 在网络这一层（RADIUS） | VPN、Wi-Fi、网络设备 | 几乎每种网络设备都支持 | 老协议；哪些登录方式能用，取决于密码怎么存（见[[ldap-use-cases_zh#4. 经 RADIUS 的网络接入\|VI-G-20 用途 §4]]） |

具体到一个应用，怎样在公司单点登录、先搜索再绑定和比对密码之间选择，见[[ldap-app-integration_zh#1. 先选接入方式|VI-G-16 接入应用 §1]]。
