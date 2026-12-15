---
title: "VI-G-20 Directory Use Cases"
permalink: ldap/ldap_use_cases_en
---

[[ldap-use-cases_zh|VI-G-20 中文版]] · [[security/ldap/index|VI-G LDAP]] · [[ldap-overview_en|VI-G-01 LDAP Overview]]

A directory is easy to forget about, yet most "who are you, and what are you allowed to do?" questions in a company end up there. This page follows one made-up employee through a working day to show how often the directory gets read, then sorts its uses into groups, takes a closer look at the address book, network access and certificates, and lists what doesn't belong in LDAP. Linux accounts and sudo rules, another major use, have their own note: [[ldap-linux-integration_en|VI-G-24 Linux and LDAP]].

## 1. One employee's day

Follow Zhang San (张三) through a sample day and see who asks the directory something at each step, and what for.

| Time | Event | What happens behind it | Protocols | Read or written | More |
|---|---|---|---|---|---|
| 08:50 | Turns on the computer and logs in to Windows | The computer uses his company (domain) account to get a Kerberos ticket from the domain controller; after login it reads his groups and Group Policy over LDAP | Kerberos, LDAP | Reads `sAMAccountName`, `memberOf` and the Group Policy link `gPLink` | [[ldap-kerberos_en#1. Tickets instead of passwords\|VI-G-23 Kerberos §1]] |
| 08:55 | Joins the office Wi-Fi | The access point passes the 802.1X login check to a RADIUS server, which checks AD and puts him on the office network segment (VLAN) based on his groups | RADIUS, LDAP | Reads account status and groups | §4 |
| 09:05 | Looks up colleague Li Si (李四) in Outlook | The Global Address List (GAL) shows Li Si's department, phone and manager, all of which come from the directory | LDAP | Reads `displayName`, `mail`, `telephoneNumber`, `department`, `manager` | §3 |
| 09:30 | Logs in to a Linux server over SSH and restarts a service with sudo | SSSD on the server finds his user ID, home folder and SSH public key; the sudo rules are stored in the directory too | SSSD, LDAP | Reads `uidNumber`, `homeDirectory`, `sshPublicKey`, `sudoRole` | [[ldap-linux-integration_en\|VI-G-24 Linux and LDAP]] |
| 10:15 | Opens GitLab and Jenkins | Both connect to LDAP directly: they search for his DN, log in (bind) with the password he typed, then give access by group | LDAP | Reads `uid`, `mail` and groups | [[ldap-app-integration_en#2. The search-then-bind login flow\|VI-G-16 App Integration §2]] |
| 11:00 | Opens an online service (SaaS) the company pays for | The browser goes to the company's central login page (Keycloak or Entra ID). This login service (identity provider) checks him against the directory and hands out a signed note (SAML assertion or OIDC token) that carries his groups | SAML, OIDC, LDAP | Reads the account and groups, which become statements (claims) in the token | [[ldap-identity-providers_en#1. How an IdP uses LDAP\|VI-G-22 Identity Providers §1]] |
| 15:00 | A new colleague, Zhao Liu (赵六), starts | After HR creates the record, the identity management tool creates the account in the directory and adds groups; the account is copied to the cloud directory and pushed to each online service with SCIM | Sync, SCIM | Writes a new entry and group memberships | [[ldap-provisioning-and-scim_en#1. From HR to every SaaS\|VI-G-26 Provisioning §1]] |
| 17:30 | Works late from home over VPN | The VPN gateway checks the account through RADIUS or directly over LDAP, then decides by group which parts of the network he may reach | RADIUS, LDAP | Reads account status and groups | §4 |
| 18:00 | Changes his password on the self-service page | The new password is written to the directory, and every system that relies on the directory uses it straight away | LDAP | Writes `userPassword`, or `unicodePwd` in AD | [[ldap-security_en#5. Password storage and policy\|VI-G-10 Security §5]] |
| Last day | An administrator switches off the account | Windows, Wi-Fi, servers, GitLab and online services all close at once | | Writes `userAccountControl` in AD, or the lockout attribute in OpenLDAP | [[ldap-users-and-groups_en#8. Account status\|VI-G-15 Users and Groups §8]] |

The last row is the biggest win of a central directory: change it in one place, and the change applies everywhere.

## 2. Uses by category

A directory holds far more than people:

| Use | What the directory stores | Who reads it | Protocols |
|---|---|---|---|
| Checking who you are, in one place | Accounts, scrambled passwords (hashes), account status | Applications, operating systems, network devices | LDAP Bind, Kerberos, RADIUS |
| Deciding what you may do | Groups and who's in them | Applications, sudo, VPN, file shares | LDAP |
| Address book and org chart | Name, mail, phone, department, manager | Mail programs, company intranet pages, HR systems | LDAP, Exchange address book |
| Linux accounts and settings | User and group ID numbers, home folder, sudo rules, automount maps, SSH public keys | SSSD, sudo, autofs, sshd | LDAP |
| Windows domain | Computer accounts, Group Policy, service names (SPNs) | Windows computers and servers | LDAP, Kerberos |
| Mail systems | Mail addresses, aliases, where to deliver | Postfix, Dovecot, Exchange | LDAP |
| Network access | Accounts and groups, linked to network segments (VLANs) and access rules | RADIUS servers | RADIUS plus LDAP |
| Certificates | User certificates, CA certificates, lists of cancelled certificates (CRLs) | Mail encryption, certificate (PKI) tools | LDAP |
| Infrastructure settings | DNS zones stored in AD, printers, Samba shares | DNS, printing, Samba | LDAP |
| Behind a login platform | All users and groups | Keycloak, Entra Connect, the Okta agent | LDAP |

## 3. Address book and org chart

Outlook's Global Address List comes from AD, and programs such as Thunderbird and macOS Contacts can use an LDAP address book directly. Each person's `manager` attribute holds their manager's DN, and AD also fills in the opposite attribute, `directReports`, by itself, so you can draw an org chart straight from the directory.

```mermaid
flowchart LR
  E1["Employee entry<br/>manager: DN of the manager"] -- manager --> M["Manager entry"]
  E2["Another employee entry"] -- manager --> M
  M -. "directReports, kept by AD" .-> E1
  M -. "directReports" .-> E2
```

## 4. Network access through RADIUS

Switches, Wi-Fi controllers and VPN gateways only speak RADIUS. A RADIUS server, such as FreeRADIUS or Microsoft NPS, sits in the middle and asks the directory.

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

The login method has to suit the way passwords are stored:

| Method | What it needs | Works best with |
|---|---|---|
| PEAP-MSCHAPv2, common on Windows computers | The NT hash of the password | AD, through NPS or Samba's `ntlm_auth` |
| EAP-TTLS with PAP | The plain password inside the encrypted (TLS) tunnel; the RADIUS server logs in to LDAP with it | A pure OpenLDAP environment |

## 5. Certificates

The directory is also a place to publish certificates:

| Attribute | Holds |
|---|---|
| `userCertificate` | User certificates |
| `cACertificate` | CA certificates |
| `certificateRevocationList` | Lists of cancelled certificates |

AD Certificate Services publishes its CA certificates and cancellation lists to AD, and the address of that list inside a certificate is often an LDAP URL of the form `ldap:///CN=…`.

## 6. What not to put in LDAP

| Data | Why not | Where it belongs |
|---|---|---|
| Data that changes all the time: sessions, online status, counters, last access times | Every change is copied to every server, which is expensive ([[ldap-distribution-and-replication_en#4. Single-master and multi-master replication\|VI-G-09 Distribution §4]]) | |
| Business data and large files: orders, tickets, documents, full-size photos | | Databases and object storage |
| Data that needs all-or-nothing changes and complex queries: reports, statistics, combining tables | LDAP can't do any of these ([[ldap-design-principles_en#2. A directory is not a database\|VI-G-05 Design §2]]) | A database |
| Detailed permissions inside an application | The directory should hold broad groups such as "who is an administrator"; permissions on a particular project or record stay in the application | The application |
| Sign-up and login for huge numbers of internet users | LDAP shouldn't face the internet directly | A dedicated customer login platform |
| Secrets: API keys, certificates' private keys | | A password vault (secrets management system) |
