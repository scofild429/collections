---
title: "VI-G-17 LDAP 登录代码"
unlisted: true
permalink: ldap/ldap_code_examples_zh
---

[[ldap-code-examples_en|VI-G-17 English]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_zh|VI-G-01 LDAP 总览]]

同一套登录逻辑，用三种编程语言写：用应用自己的账号（**服务账号**，service account）查到用户，以这个用户的身份登录来检查密码（**bind**），再查他们所在的组。每段程序都按[[ldap-app-integration_zh#2. 先搜索再绑定的登录流程|VI-G-16 接入应用 §2]]的登录流程来写，适用于 OpenLDAP 风格的[[ldap-sample-directory_zh|VI-G-11 示例目录]]。用 Active Directory（AD）时，把 `uid` 换成 `sAMAccountName`，`entryUUID` 换成 `objectGUID`；这样就可以直接从 `memberOf` 读出组。

登录流程的每一步在代码里的位置：

| 步骤 | Python | Java（Spring Security） | Go |
|---|---|---|---|
| ① 拒绝空密码 | `if not username or not password` | 在认证管理器里面完成 | `if username == "" \|\| password == ""` |
| ② 用服务账号 Bind | `service_conn()` | `contextSource()` | `conn.Bind(svcDN, svcPW)` |
| ③ 找到恰好一个用户 | `svc.search(USER_BASE, …)`，配合 `escape_filter_chars` | `setUserSearchFilter`，`{0}` 会自动转义 | `conn.Search(…)`，配合 `ldap.EscapeFilter` |
| ④ 以用户身份 Bind | 在新连接上 `user_conn.bind()` | 由 `LdapBindAuthenticationManagerFactory` 完成 | `conn.Bind(e.DN, password)`，之后换回服务账号 |
| ⑤ 查组 | `svc.search(GROUP_BASE, …)` | `DefaultLdapAuthoritiesPopulator`，过滤器 `(member={0})` | 在 `groupBase` 下 `conn.Search(…)` |
| ⑥ 把组对应成角色 | `ROLE_MAP` | `setGroupRoleAttribute("cn")` | 把组名交还给调用它的程序 |

## 1. Python 与 ldap3

```python
# pip install ldap3
import os
import ssl

from ldap3 import Connection, Server, SUBTREE, Tls
from ldap3.utils.conv import escape_filter_chars

# ldap3 默认不校验服务器证书，必须显式打开，并指定公司 CA
TLS = Tls(validate=ssl.CERT_REQUIRED, ca_certs_file="/etc/ssl/corp-ca.pem")
SERVER = Server("ldaps://ldap.example.com:636", use_ssl=True, tls=TLS, connect_timeout=5)

SVC_DN = "cn=svc-myapp,ou=Services,dc=example,dc=com"
SVC_PW = os.environ["LDAP_BIND_PASSWORD"]
USER_BASE = "ou=People,dc=example,dc=com"
GROUP_BASE = "ou=Groups,dc=example,dc=com"
ROLE_MAP = {  # 组 DN（小写）→ 应用角色
    "cn=app-admins,ou=groups,dc=example,dc=com": "admin",
    "cn=developers,ou=groups,dc=example,dc=com": "editor",
}


def service_conn():
    # 在 with 块里自动 Bind，离开时自动 Unbind
    return Connection(SERVER, SVC_DN, SVC_PW, receive_timeout=10)


def login(username, password):
    if not username or not password:  # 空密码 = 未认证绑定，先拦住
        return None

    with service_conn() as svc:
        svc.search(USER_BASE,
                   f"(&(objectClass=inetOrgPerson)(uid={escape_filter_chars(username)}))",
                   search_scope=SUBTREE, size_limit=2,
                   attributes=["entryUUID", "cn", "mail"])
        if len(svc.entries) != 1:  # 0 条：查无此人；多条：配置有问题
            return None
        user = svc.entries[0]

    user_conn = Connection(SERVER, user.entry_dn, password, receive_timeout=10)
    try:
        if not user_conn.bind():  # 失败原因在 user_conn.result 里，只写日志
            return None
    finally:
        user_conn.unbind()

    with service_conn() as svc:
        svc.search(GROUP_BASE,
                   f"(&(objectClass=groupOfNames)(member={escape_filter_chars(user.entry_dn)}))",
                   attributes=["cn"])
        group_dns = {e.entry_dn.lower() for e in svc.entries}

    return {
        "id": user.entryUUID.value,  # 本地用户表用它做主键
        "dn": user.entry_dn,
        "name": user.cn.value,
        "mail": user.mail.value,
        "roles": sorted({role for dn, role in ROLE_MAP.items() if dn in group_dns}),
    }
```

查用户时最多取两条（`size_limit=2`），这就足以区分“恰好一条”和“不止一条”。

## 2. Java 与 Spring Security

```java
// 依赖：spring-boot-starter-security、spring-security-ldap
// ldaps 用公司 CA：把 CA 导入 JVM 信任库，或用 -Djavax.net.ssl.trustStore 指定
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.security.ldap.DefaultSpringSecurityContextSource;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.ldap.userdetails.LdapAuthoritiesPopulator;

@Configuration
public class LdapSecurityConfig {

    @Bean
    DefaultSpringSecurityContextSource contextSource() {
        var cs = new DefaultSpringSecurityContextSource(
                "ldaps://ldap.example.com:636/dc=example,dc=com");
        cs.setUserDn("cn=svc-myapp,ou=Services,dc=example,dc=com"); // 服务账号
        cs.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        return cs;
    }

    @Bean
    LdapAuthoritiesPopulator authorities(BaseLdapPathContextSource cs) {
        var p = new DefaultLdapAuthoritiesPopulator(cs, "ou=Groups");
        p.setGroupSearchFilter("(member={0})"); // {0} 是用户 DN，{1} 是用户名
        p.setGroupRoleAttribute("cn");          // cn=app-admins 变成 ROLE_APP-ADMINS
        return p;
    }

    @Bean
    AuthenticationManager authenticationManager(BaseLdapPathContextSource cs,
                                                LdapAuthoritiesPopulator authorities) {
        var factory = new LdapBindAuthenticationManagerFactory(cs);
        factory.setUserSearchBase("ou=People");
        factory.setUserSearchFilter("(&(objectClass=inetOrgPerson)(uid={0}))"); // 参数自动转义
        factory.setLdapAuthoritiesPopulator(authorities);
        return factory.createAuthenticationManager(); // 内部会拒绝空密码
    }
}

// AD 可以改用 ActiveDirectoryLdapAuthenticationProvider：
//   new ActiveDirectoryLdapAuthenticationProvider("corp.example.com", "ldaps://dc01.corp.example.com")
// 它用 UPN 绑定，并把 memberOf 里的组转成权限。
```

## 3. Go 与 go-ldap

```go
// go get github.com/go-ldap/ldap/v3
package auth

import (
	"crypto/tls"
	"crypto/x509"
	"errors"
	"fmt"
	"os"
	"time"

	"github.com/go-ldap/ldap/v3"
)

const (
	ldapURL   = "ldaps://ldap.example.com:636"
	svcDN     = "cn=svc-myapp,ou=Services,dc=example,dc=com"
	userBase  = "ou=People,dc=example,dc=com"
	groupBase = "ou=Groups,dc=example,dc=com"
)

var ErrInvalid = errors.New("用户名或密码错误")

type User struct {
	ID, DN, Name, Mail string
	Groups             []string
}

func dial() (*ldap.Conn, error) {
	pem, err := os.ReadFile("/etc/ssl/corp-ca.pem")
	if err != nil {
		return nil, err
	}
	pool := x509.NewCertPool()
	if !pool.AppendCertsFromPEM(pem) {
		return nil, errors.New("CA 证书无效")
	}
	conn, err := ldap.DialURL(ldapURL, ldap.DialWithTLSConfig(&tls.Config{RootCAs: pool}))
	if err != nil {
		return nil, err
	}
	conn.SetTimeout(10 * time.Second)
	return conn, nil
}

func Login(username, password string) (*User, error) {
	if username == "" || password == "" { // 空密码 = 未认证绑定，先拦住
		return nil, ErrInvalid
	}
	conn, err := dial()
	if err != nil {
		return nil, err
	}
	defer conn.Close()

	svcPW := os.Getenv("LDAP_BIND_PASSWORD")
	if err := conn.Bind(svcDN, svcPW); err != nil {
		return nil, fmt.Errorf("服务账号绑定失败: %w", err)
	}
	res, err := conn.Search(ldap.NewSearchRequest(
		userBase, ldap.ScopeWholeSubtree, ldap.NeverDerefAliases, 2, 10, false,
		fmt.Sprintf("(&(objectClass=inetOrgPerson)(uid=%s))", ldap.EscapeFilter(username)),
		[]string{"entryUUID", "cn", "mail"}, nil))
	if err != nil && !ldap.IsErrorWithCode(err, ldap.LDAPResultSizeLimitExceeded) {
		return nil, err
	}
	if res == nil || len(res.Entries) != 1 { // 0 条：查无此人；多条：配置有问题
		return nil, ErrInvalid
	}
	e := res.Entries[0]

	if err := conn.Bind(e.DN, password); err != nil { // 用户自己的密码
		if ldap.IsErrorWithCode(err, ldap.LDAPResultInvalidCredentials) {
			return nil, ErrInvalid
		}
		return nil, err
	}
	if err := conn.Bind(svcDN, svcPW); err != nil { // 换回服务账号
		return nil, err
	}
	gr, err := conn.Search(ldap.NewSearchRequest(
		groupBase, ldap.ScopeWholeSubtree, ldap.NeverDerefAliases, 0, 10, false,
		fmt.Sprintf("(&(objectClass=groupOfNames)(member=%s))", ldap.EscapeFilter(e.DN)),
		[]string{"cn"}, nil))
	if err != nil {
		return nil, err
	}
	u := &User{ID: e.GetAttributeValue("entryUUID"), DN: e.DN,
		Name: e.GetAttributeValue("cn"), Mail: e.GetAttributeValue("mail")}
	for _, g := range gr.Entries {
		u.Groups = append(u.Groups, g.GetAttributeValue("cn"))
	}
	return u, nil
}
```

## 4. 其他语言与自动化测试

| 语言 | 库 |
|---|---|
| Node.js | ldapts |
| .NET | System.DirectoryServices.Protocols |
| PHP | 自带的 ldap 扩展 |
| Rust | ldap3 crate |

写自动化测试时：

- **Java：**用 UnboundID LDAP SDK 自带的内存目录服务器。Spring Boot 内置的测试 LDAP 就是基于它的。
- **其他语言：**用 Testcontainers 启动一个 OpenLDAP 容器，再导入 LDIF 文件作为测试数据（见[[ldap-data-model_zh#6. LDIF|VI-G-12 数据模型 §6]]）。
