---
title: "VI.G.20 LDAP 上线检查清单"
unlisted: true
permalink: ldap/ldap_go_live_checklist_zh
---

[[ldap-go-live-checklist_en|VI.G.20 English]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_zh|VI.G.01 LDAP 总览]]

LDAP 集成上线前，逐条核对这些坑。它们分成三类：认证、目录数据和运维。每一行写明会出什么问题、怎样避免，并链接到详细说明所在的章节。三张表的编号连续，评审时可以直接说“第几条”。

## 1. 认证相关

| # | 坑 | 会出什么问题 | 怎么做 | 细节 |
|---|---|---|---|---|
| 1 | 空密码能登录 | 未认证绑定被服务器当成成功 | Bind 之前拒绝空密码 | [[ldap-security_zh#3. 空密码陷阱\|VI.G.10 安全 §3]] |
| 2 | 过滤器注入 | 用户名不转义，通配符和括号会改写查询 | 用库的转义函数，并要求结果恰好 1 条 | [[ldap-search-filters_zh#4. 过滤器注入\|VI.G.15 搜索过滤器 §4]] |
| 3 | 明文传密码 | 在 389 端口上直接简单绑定，密码明文过网 | 用 LDAPS 或 StartTLS | [[ldap-security_zh#4. 传输加密\|VI.G.10 安全 §4]] |
| 4 | 不校验证书 | 等于没加密，中间人可以冒充 LDAP 服务器收集密码。Python ldap3 默认就不校验 | 显式打开证书校验 | [[ldap-security_zh#4. 传输加密\|VI.G.10 安全 §4]] |
| 5 | 错误提示太细 | 分开提示“用户不存在”和“密码错误”，等于公开谁在公司 | 对外统一提示，细节写日志，日志里不能有密码 | [[ldap-operations-and-search_zh#6. AD 的错误细节\|VI.G.14 操作与搜索 §6]] |

## 2. 目录数据相关

| # | 坑 | 会出什么问题 | 怎么做 | 细节 |
|---|---|---|---|---|
| 6 | 拿 DN 或用户名当主键 | 改名、调部门后变成“新用户”，或者和别人的历史数据串在一起 | 用 `entryUUID` 或 `objectGUID` | [[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI.G.16 用户与组 §7]] |
| 7 | 只查直接组 | 公司在用嵌套组时，权限会算少 | 先确认，再决定要不要递归 | [[ldap-users-and-groups_zh#5. 嵌套组\|VI.G.16 用户与组 §5]] |
| 8 | 忘了 AD 的主要组 | Domain Users 不出现在 `memberOf` 里，按它授权会落空 | 不要拿 Domain Users 做授权 | [[ldap-users-and-groups_zh#6. AD 的主要组陷阱\|VI.G.16 用户与组 §6]] |
| 9 | 结果不全 | 超过 500 或 1000 条会被截断 | 全量读取用分页 | [[ldap-operations-and-search_zh#4. 返回上限与分页\|VI.G.14 操作与搜索 §4]] |
| 10 | 用字符串比较 DN | 大小写、空格、转义写法不同，就被判成两个人 | 先规范化，或者改比永久 ID | [[ldap-data-model_zh#5. DN 的几条规矩\|VI.G.13 数据模型 §5]] |
| 11 | 当成单值处理 | `mail`、`memberOf` 等都可能有多个值 | 把每个属性都按列表处理 | [[ldap-data-model_zh#2. 属性\|VI.G.13 数据模型 §2]] |
| 12 | 特殊格式 | 不是纯文本的值被读错（见下表） | 逐种格式显式解码 | 见下表 |

第 12 条说的特殊格式：

| 格式 | 出现在哪里 | 细节 |
|---|---|---|
| 二进制 | `objectGUID`、`objectSid` | [[ldap-users-and-groups_zh#7. 用户的永久 ID\|VI.G.16 用户与组 §7]] |
| GeneralizedTime，如 `20261209083000.0Z` | AD 的两种时间格式之一 | |
| 从 1601 年起算的 100 纳秒计数 | AD 的另一种时间格式，如 `pwdLastSet`、`accountExpires` | [[ldap-users-and-groups_zh#8. 账号状态\|VI.G.16 用户与组 §8]] |
| Base64 | LDIF 里的非 ASCII 值 | [[ldap-data-model_zh#6. LDIF\|VI.G.13 数据模型 §6]] |

## 3. 运维相关

| # | 坑 | 会出什么问题 | 怎么做 | 细节 |
|---|---|---|---|---|
| 13 | 不设超时 | LDAP 一卡，登录接口跟着全部挂住 | 设置连接超时和操作超时 | [[ldap-app-integration_zh#6. 连接与运维\|VI.G.17 接入应用 §6]] |
| 14 | 登录接口不限流 | 被人撞库时，真实员工的账号被锁住 | 按 IP 和用户名限流 | [[ldap-app-integration_zh#6. 连接与运维\|VI.G.17 接入应用 §6]] |
| 15 | 离职员工的会话还活着 | 账号禁用后，已有的会话仍然有效 | 会话有效期加定时同步 | [[ldap-app-integration_zh#5. 账号生命周期\|VI.G.17 接入应用 §5]] |
| 16 | 拿个人账号当服务账号 | 人一走，应用就登录不了 | 申请专用账号，约定密码轮换流程 | [[ldap-app-integration_zh#2. 先搜索再绑定的登录流程\|VI.G.17 接入应用 §2]] |
