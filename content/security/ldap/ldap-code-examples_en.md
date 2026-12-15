---
title: "VI-G-17 LDAP Login Code"
permalink: ldap/ldap_code_examples_en
---

[[ldap-code-examples_zh|VI-G-17 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

The same login logic written in three programming languages: look up the user with the application's own account (the **service account**), check the user's password by logging in as them (a **bind**), then look up their groups. Each program follows the login flow in [[ldap-app-integration_en#2. The search-then-bind login flow|VI-G-16 App Integration §2]] and fits the OpenLDAP-style [[ldap-sample-directory_en|VI-G-11 example directory]]. For Active Directory (AD), use `sAMAccountName` instead of `uid` and `objectGUID` instead of `entryUUID`; you can then read the groups straight from `memberOf`.

Where each step of the login flow happens in the code:

| Step | Python | Java (Spring Security) | Go |
|---|---|---|---|
| ① Reject an empty password | `if not username or not password` | Done inside the authentication manager | `if username == "" \|\| password == ""` |
| ② Bind as the service account | `service_conn()` | `contextSource()` | `conn.Bind(svcDN, svcPW)` |
| ③ Find exactly one user | `svc.search(USER_BASE, …)` with `escape_filter_chars` | `setUserSearchFilter`, which escapes `{0}` | `conn.Search(…)` with `ldap.EscapeFilter` |
| ④ Bind as the user | `user_conn.bind()` on a new connection | Done by `LdapBindAuthenticationManagerFactory` | `conn.Bind(e.DN, password)`, then a bind back to the service account |
| ⑤ Look up the groups | `svc.search(GROUP_BASE, …)` | `DefaultLdapAuthoritiesPopulator` with `(member={0})` | `conn.Search(…)` under `groupBase` |
| ⑥ Map groups to roles | `ROLE_MAP` | `setGroupRoleAttribute("cn")` | Returns the group names to the caller |

## 1. Python with ldap3

```python
# pip install ldap3
import os
import ssl

from ldap3 import Connection, Server, SUBTREE, Tls
from ldap3.utils.conv import escape_filter_chars

# ldap3 does not verify the server certificate by default: turn it on explicitly and point it at the company CA
TLS = Tls(validate=ssl.CERT_REQUIRED, ca_certs_file="/etc/ssl/corp-ca.pem")
SERVER = Server("ldaps://ldap.example.com:636", use_ssl=True, tls=TLS, connect_timeout=5)

SVC_DN = "cn=svc-myapp,ou=Services,dc=example,dc=com"
SVC_PW = os.environ["LDAP_BIND_PASSWORD"]
USER_BASE = "ou=People,dc=example,dc=com"
GROUP_BASE = "ou=Groups,dc=example,dc=com"
ROLE_MAP = {  # group DN (lowercase) → application role
    "cn=app-admins,ou=groups,dc=example,dc=com": "admin",
    "cn=developers,ou=groups,dc=example,dc=com": "editor",
}


def service_conn():
    # binds when a with block starts and unbinds when it ends
    return Connection(SERVER, SVC_DN, SVC_PW, receive_timeout=10)


def login(username, password):
    if not username or not password:  # empty password = unauthenticated bind: stop it here
        return None

    with service_conn() as svc:
        svc.search(USER_BASE,
                   f"(&(objectClass=inetOrgPerson)(uid={escape_filter_chars(username)}))",
                   search_scope=SUBTREE, size_limit=2,
                   attributes=["entryUUID", "cn", "mail"])
        if len(svc.entries) != 1:  # 0 entries: no such user; several: a configuration problem
            return None
        user = svc.entries[0]

    user_conn = Connection(SERVER, user.entry_dn, password, receive_timeout=10)
    try:
        if not user_conn.bind():  # the reason for a failure is in user_conn.result; write it to the log only
            return None
    finally:
        user_conn.unbind()

    with service_conn() as svc:
        svc.search(GROUP_BASE,
                   f"(&(objectClass=groupOfNames)(member={escape_filter_chars(user.entry_dn)}))",
                   attributes=["cn"])
        group_dns = {e.entry_dn.lower() for e in svc.entries}

    return {
        "id": user.entryUUID.value,  # primary key of the local user table
        "dn": user.entry_dn,
        "name": user.cn.value,
        "mail": user.mail.value,
        "roles": sorted({role for dn, role in ROLE_MAP.items() if dn in group_dns}),
    }
```

The user search asks for at most two entries (`size_limit=2`): that's enough to tell "exactly one" from "more than one".

## 2. Java with Spring Security

```java
// Dependencies: spring-boot-starter-security, spring-security-ldap
// ldaps with the company CA: import the CA into the JVM trust store, or name a trust store with -Djavax.net.ssl.trustStore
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
        cs.setUserDn("cn=svc-myapp,ou=Services,dc=example,dc=com"); // service account
        cs.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        return cs;
    }

    @Bean
    LdapAuthoritiesPopulator authorities(BaseLdapPathContextSource cs) {
        var p = new DefaultLdapAuthoritiesPopulator(cs, "ou=Groups");
        p.setGroupSearchFilter("(member={0})"); // {0} is the user DN, {1} the user name
        p.setGroupRoleAttribute("cn");          // cn=app-admins becomes ROLE_APP-ADMINS
        return p;
    }

    @Bean
    AuthenticationManager authenticationManager(BaseLdapPathContextSource cs,
                                                LdapAuthoritiesPopulator authorities) {
        var factory = new LdapBindAuthenticationManagerFactory(cs);
        factory.setUserSearchBase("ou=People");
        factory.setUserSearchFilter("(&(objectClass=inetOrgPerson)(uid={0}))"); // the parameter is escaped automatically
        factory.setLdapAuthoritiesPopulator(authorities);
        return factory.createAuthenticationManager(); // rejects empty passwords internally
    }
}

// For AD you can use ActiveDirectoryLdapAuthenticationProvider instead:
//   new ActiveDirectoryLdapAuthenticationProvider("corp.example.com", "ldaps://dc01.corp.example.com")
// It binds with the UPN and turns the groups in memberOf into authorities.
```

## 3. Go with go-ldap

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

var ErrInvalid = errors.New("invalid username or password")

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
		return nil, errors.New("invalid CA certificate")
	}
	conn, err := ldap.DialURL(ldapURL, ldap.DialWithTLSConfig(&tls.Config{RootCAs: pool}))
	if err != nil {
		return nil, err
	}
	conn.SetTimeout(10 * time.Second)
	return conn, nil
}

func Login(username, password string) (*User, error) {
	if username == "" || password == "" { // empty password = unauthenticated bind: stop it here
		return nil, ErrInvalid
	}
	conn, err := dial()
	if err != nil {
		return nil, err
	}
	defer conn.Close()

	svcPW := os.Getenv("LDAP_BIND_PASSWORD")
	if err := conn.Bind(svcDN, svcPW); err != nil {
		return nil, fmt.Errorf("service account bind failed: %w", err)
	}
	res, err := conn.Search(ldap.NewSearchRequest(
		userBase, ldap.ScopeWholeSubtree, ldap.NeverDerefAliases, 2, 10, false,
		fmt.Sprintf("(&(objectClass=inetOrgPerson)(uid=%s))", ldap.EscapeFilter(username)),
		[]string{"entryUUID", "cn", "mail"}, nil))
	if err != nil && !ldap.IsErrorWithCode(err, ldap.LDAPResultSizeLimitExceeded) {
		return nil, err
	}
	if res == nil || len(res.Entries) != 1 { // 0 entries: no such user; several: a configuration problem
		return nil, ErrInvalid
	}
	e := res.Entries[0]

	if err := conn.Bind(e.DN, password); err != nil { // the user's own password
		if ldap.IsErrorWithCode(err, ldap.LDAPResultInvalidCredentials) {
			return nil, ErrInvalid
		}
		return nil, err
	}
	if err := conn.Bind(svcDN, svcPW); err != nil { // switch back to the service account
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

## 4. Other languages and testing

| Language | Library |
|---|---|
| Node.js | ldapts |
| .NET | System.DirectoryServices.Protocols |
| PHP | The built-in ldap extension |
| Rust | The ldap3 crate |

For automated tests:

- **Java:** use the in-memory directory server that comes with the UnboundID LDAP SDK. Spring Boot's built-in test LDAP is based on it.
- **Other languages:** start an OpenLDAP container with Testcontainers and load LDIF files as test data ([[ldap-data-model_en#6. LDIF|VI-G-12 Data Model §6]]).
