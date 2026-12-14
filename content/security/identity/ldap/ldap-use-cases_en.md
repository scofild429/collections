---
title: "VI.G.21 What Directories Are Used For"
permalink: ldap/ldap_use_cases_en
---

[[ldap-use-cases_zh|VI.G.21 中文版]] · [[security/identity/ldap/index|VI.G.00 LDAP]] · [[ldap-overview_en|VI.G.01 LDAP Overview]]

A directory is easy to overlook, yet most questions of "who are you, and what may you do" in a company end up there. This note follows one fictitious employee through a working day to show how often the directory is read, then sorts its uses by category, looks closer at the address book, network access and certificates, and lists what does not belong in LDAP. Linux accounts and sudo rules, another major use, have their own note: [[ldap-linux-integration_en|VI.G.25 Linux and LDAP]].

## 1. One employee's day

Follow Zhang San (张三) through a sample day and see who queries the directory at each step, and for what.

| Time | Event | What happens behind it | Protocols | Read or written | More |
|---|---|---|---|---|---|
| 08:50 | Turns on the computer and logs in to Windows | The computer uses the domain account to get a Kerberos ticket from the domain controller; after login it reads his groups and Group Policy over LDAP | Kerberos, LDAP | Reads `sAMAccountName`, `memberOf` and the Group Policy link `gPLink` | [[ldap-kerberos_en#1. Tickets instead of passwords\|VI.G.24 Kerberos §1]] |
| 08:55 | Joins the office Wi-Fi | The access point hands 802.1X authentication to a RADIUS server, which checks AD and places him in the office VLAN according to his groups | RADIUS, LDAP | Reads account status and groups | §4 |
| 09:05 | Looks up colleague Li Si (李四) in Outlook | The Global Address List (GAL) shows Li Si's department, phone and manager, all of which come from the directory | LDAP | Reads `displayName`, `mail`, `telephoneNumber`, `department`, `manager` | §3 |
| 09:30 | Logs in to a Linux server over SSH and restarts a service with sudo | SSSD on the server finds his UID, home directory and SSH public key; the sudo rules are stored in the directory too | SSSD, LDAP | Reads `uidNumber`, `homeDirectory`, `sshPublicKey`, `sudoRole` | [[ldap-linux-integration_en\|VI.G.25 Linux and LDAP]] |
| 10:15 | Opens GitLab and Jenkins | Both connect to LDAP directly: they search for his DN, bind with the password he typed, then grant access by group | LDAP | Reads `uid`, `mail` and groups | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI.G.17 App Integration §2]] |
| 11:00 | Opens a SaaS application the company subscribes to | The browser goes to the company's central login page (Keycloak or Entra ID). The identity provider checks him against the directory and issues a SAML assertion or OIDC token, which carries his groups | SAML, OIDC, LDAP | Reads the account and groups, which become claims in the token | [[ldap-identity-providers_en#1. How an IdP uses LDAP\|VI.G.23 Identity Providers §1]] |
| 15:00 | A new colleague, Zhao Liu (赵六), starts | After HR creates the record, the identity management tool creates the account in the directory and adds groups; the account is synced to the cloud directory and pushed to each SaaS with SCIM | Sync, SCIM | Writes a new entry and group memberships | [[ldap-provisioning-and-scim_en#1. From HR to every SaaS\|VI.G.27 Provisioning §1]] |
| 17:30 | Works late from home over VPN | The VPN gateway checks the account through RADIUS or directly over LDAP, then decides by group which network segments he may reach | RADIUS, LDAP | Reads account status and groups | §4 |
| 18:00 | Changes his password in the self-service portal | The new password is written to the directory, and every system that relies on the directory uses it immediately | LDAP | Writes `userPassword`, or `unicodePwd` in AD | [[ldap-security_en#5. Password storage and policy\|VI.G.10 Security §5]] |
| Last day | An administrator disables the account | Windows, Wi-Fi, servers, GitLab and SaaS all close at once | | Writes `userAccountControl` in AD, or the lockout attribute in OpenLDAP | [[ldap-users-and-groups_en#8. Account status\|VI.G.16 Users and Groups §8]] |

The last row is the greatest value of a central directory: change one place, and the change takes effect everywhere.

## 2. Uses by category

A directory holds far more than people:

| Use | What the directory stores | Who reads it | Protocols |
|---|---|---|---|
| Central authentication | Accounts, password hashes, account status | Applications, operating systems, network devices | LDAP Bind, Kerberos, RADIUS |
| Authorization | Groups and memberships | Applications, sudo, VPN, file shares | LDAP |
| Address book and org chart | Name, mail, phone, department, manager | Mail clients, intranet portals, HR systems | LDAP, Exchange address book |
| Linux accounts and settings | UID and GID, home directory, sudo rules, automount maps, SSH public keys | SSSD, sudo, autofs, sshd | LDAP |
| Windows domain | Computer accounts, Group Policy, service principal names (SPN) | Windows clients and servers | LDAP, Kerberos |
| Mail systems | Mail addresses, aliases, delivery targets | Postfix, Dovecot, Exchange | LDAP |
| Network access | Accounts and groups, mapped to VLANs and access policies | RADIUS servers | RADIUS plus LDAP |
| Certificates | User certificates, CA certificates, certificate revocation lists (CRL) | Mail encryption, PKI clients | LDAP |
| Infrastructure settings | AD-integrated DNS zones, printers, Samba shares | DNS, printing, Samba | LDAP |
| Back end of an identity platform | All users and groups | Keycloak, Entra Connect, the Okta agent | LDAP |

## 3. Address book and org chart

Outlook's Global Address List comes from AD, and clients such as Thunderbird and macOS Contacts can be configured with an LDAP address book directly. Each person's `manager` attribute holds the DN of their manager, and AD also maintains the reverse attribute `directReports` automatically, so an organization chart can be drawn straight from the directory.

```mermaid
flowchart LR
  E1["Employee entry<br/>manager: DN of the manager"] -- manager --> M["Manager entry"]
  E2["Another employee entry"] -- manager --> M
  M -. "directReports, kept by AD" .-> E1
  M -. "directReports" .-> E2
```

## 4. Network access through RADIUS

Switches, wireless controllers and VPN gateways speak only RADIUS. A RADIUS server, such as FreeRADIUS or Microsoft NPS, sits in the middle and queries the directory.

```mermaid
sequenceDiagram
  participant U as Laptop
  participant D as Access point or VPN gateway
  participant R as RADIUS server
  participant L as Directory
  U->>D: ① Connect with user name and password
  D->>R: ② RADIUS request
  R->>L: ③ Check the account and read its groups
  L-->>R: Account status and groups
  R-->>D: ④ Accept, with the VLAN for those groups
```

The authentication method has to suit the way passwords are stored:

| Method | What it needs | Works best with |
|---|---|---|
| PEAP-MSCHAPv2, common on Windows clients | The NT hash of the password | AD, through NPS or Samba's `ntlm_auth` |
| EAP-TTLS with PAP | The plain password inside the TLS tunnel; the RADIUS server binds to LDAP with it | A pure OpenLDAP environment |

## 5. Certificates

The directory is also a place to publish certificates:

| Attribute | Holds |
|---|---|
| `userCertificate` | User certificates |
| `cACertificate` | CA certificates |
| `certificateRevocationList` | Revocation lists |

AD Certificate Services publishes its CA certificates and revocation lists to AD, and the revocation list address inside a certificate is often an LDAP URL of the form `ldap:///CN=…`.

## 6. What not to put in LDAP

| Data | Why not | Where it belongs |
|---|---|---|
| Data that changes all the time: sessions, online status, counters, last access times | Every write is replicated to every replica, which is expensive ([[ldap-distribution-and-replication_en#4. Single-master and multi-master replication\|VI.G.09 Distribution §4]]) | |
| Business data and large files: orders, tickets, documents, full-size photos | | Databases and object storage |
| Data that needs transactions and complex queries: reports, statistics, joins across tables | LDAP can do none of these ([[ldap-design-principles_en#2. A directory is not a database\|VI.G.05 Design §2]]) | A database |
| Fine-grained permissions inside an application | The directory should hold coarse groups such as "who is an administrator"; permissions on a particular project or record stay in the application | The application |
| Sign-up and login for large numbers of internet users | LDAP should not be exposed directly to the internet | A dedicated customer identity platform |
| Secrets: API keys, private keys of certificates | | A secrets management system |
