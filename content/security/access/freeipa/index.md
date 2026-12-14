---
title: "FreeIPA"
---

Set up FreeIPA on Rocky Linux 10. Plan the domain, install the first server, add replicas, enroll clients and set policies. The final notes cover the directory, Kerberos, the CA and ongoing operations.

## Build the domain

1. [[freeipa-overview-and-planning_en|Overview and Planning]] — the components, the decisions you cannot undo later, and our deployment.
2. [[freeipa-server-installation_en|Server Installation]] — builds the first server from that plan.
3. [[freeipa-dns-records_en|DNS Records]] — the records clients need to find the server; installation depends on them.
4. [[freeipa-replicas-and-topology_en|Replicas and Topology]] — more servers, for redundancy.
5. [[freeipa-client-enrollment_en|Client Enrollment]] — hosts join the domain.

## Run the domain

1. [[freeipa-users-groups-and-policy_en|Users, Groups and Policy]] — who exists and who may log in where.
2. [[freeipa-ldap-and-kerberos_en|LDAP and Kerberos]] — the machinery behind steps 5–6 and every login.
3. [[freeipa-certificate-authority_en|Certificate Authority]] — FreeIPA's built-in CA, which issues and renews certificates.
4. [[freeipa-operations_en|Operations]] — keeping it all running: backups, monitoring, updates, troubleshooting.

## Related

Use [[security/identity/ldap/index|LDAP]] for directory concepts and [[security/cryptography/pki/index|PKI]] for the CA. Continue with [[security/access/kubernetes-certificates/index|Kubernetes certificates]] after issuing a test certificate.
