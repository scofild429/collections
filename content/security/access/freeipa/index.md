---
title: "VI.E.00 FreeIPA"
cssclasses: [reading-index]
---

Set up FreeIPA on Rocky Linux 10. Plan the domain, install the first server, add replicas, enroll clients and set policies. The final notes cover the directory, Kerberos, the CA and ongoing operations.

- **[[freeipa-overview-and-planning_en|VI.E.01 Overview and Planning]]** — Map the components of our deployment and identify which decisions become fixed at installation.
- **[[freeipa-dns-records_en|VI.E.02 DNS Records]]** — Prepare the records clients use to find the server. Installation depends on them.
- **[[freeipa-server-installation_en|VI.E.03 Server Installation]]** — Use the plan and DNS records to build the first server.
- **[[freeipa-replicas-and-topology_en|VI.E.04 Replicas and Topology]]** — Add replicas for redundancy and check how the servers connect.
- **[[freeipa-client-enrollment_en|VI.E.05 Client Enrollment]]** — Enroll a client host in the domain.
- **[[freeipa-users-groups-and-policy_en|VI.E.06 Users, Groups and Policy]]** — Manage users and groups, then determine who may log in to each host.
- **[[freeipa-ldap-and-kerberos_en|VI.E.07 LDAP and Kerberos]]** — Review [[security/identity/ldap/index|VI.G.00 LDAP]] for directory concepts. Follow a client through enrollment, policy checks and login.
- **[[freeipa-certificate-authority_en|VI.E.08 Certificate Authority]]** — Follow issuance and renewal through FreeIPA’s built-in CA. Review [[security/cryptography/pki/index|VI.A.00 PKI]] for the CA trust model.
- **[VI.E.09 FreeIPA CA and Kubernetes workflow (SVG)](freeipa_ca_kubernetes_workflow_a3.svg)** — Trace a test certificate from the issuer to a Pod. Continue with [[security/access/kubernetes-certificates/index|VI.F.00 Kubernetes certificates]] after issuing one.
- **[[freeipa-operations_en|VI.E.10 Operations]]** — Keep the domain running with backups, monitoring, updates and troubleshooting.
