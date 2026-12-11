---
title: "SSH, FreeIPA and Kubernetes"
---

# SSH, FreeIPA and Kubernetes

The building blocks from [[Infra/Cryptography_and_Certificates/index|Cryptography and Certificates]], applied to our machines on Rocky Linux 10. SSH trusts keys directly, without a CA. FreeIPA is our identity authority and certificate authority, and it also stores SSH keys and gives SSH a Kerberos login. Kubernetes uses FreeIPA's CA. Every note below links to its Chinese version at the top.

中文：从 [[Identity_and_PKI_Overview_ZH|身份与 PKI 总览]] 开始；每篇笔记顶部都有中文版链接。

The shared [[Identity_and_PKI_Overview_EN|Identity and PKI: Overview and Reading Guide]] covers this folder together with the other two: the mental model, the reading paths and the security rules that apply everywhere.

## SSH

Same primitives as the certificate notes, but SSH usually trusts keys one by one instead of through a CA.

1. [[SSH_Host_and_User_Keys_EN|SSH Host and User Keys]]: the two identities in every SSH login, plus SSH certificates and SSH in a FreeIPA domain.
2. [[SSH_Key_Mesh_for_Ansible_and_HPC_EN|SSH Key Mesh for Ansible and HPC]]: applies the previous note to an Ansible controller and a cluster.

## FreeIPA on Rocky Linux 10

The order you build and run the domain in. The CA note relies on [[PKI_and_X509_Certificates_EN|PKI and X.509]].

1. [[FreeIPA_Overview_and_Planning_EN|Overview and Planning]]: the components, the decisions you cannot undo later, and our deployment.
2. [[FreeIPA_Server_Installation_EN|Server Installation]]: builds the first server from that plan.
3. [[FreeIPA_DNS_Records_EN|DNS Records]]: the records clients need to find the server; installation depends on them.
4. [[FreeIPA_Replicas_and_Topology_EN|Replicas and Topology]]: more servers, for redundancy.
5. [[FreeIPA_Client_Enrollment_EN|Client Enrollment]]: hosts join the domain.
6. [[FreeIPA_Users_Groups_and_Policy_EN|Users, Groups and Policy]]: who exists and who may log in where.
7. [[FreeIPA_LDAP_and_Kerberos_EN|LDAP and Kerberos]]: the machinery behind steps 5–6 and every login.
8. [[FreeIPA_Certificate_Authority_EN|Certificate Authority]]: FreeIPA's built-in CA, which issues and renews certificates.
9. [[FreeIPA_Operations_EN|Operations]]: keeping it all running: backups, monitoring, updates, troubleshooting.

## Kubernetes and the FreeIPA CA

Two opposite directions, both building on the Certificate Authority note.

1. [[Kubernetes_Trust_FreeIPA_CA_EN|Trusting the FreeIPA CA in Pods]]: the Pod is the **client** and only needs the CA certificate.
2. [[Kubernetes_Workload_Certificates_EN|Workload Certificates]]: the Pod is the **server** and needs its own certificate from the CA.

Next: [[Infra/Web_and_Cross_System_Identity/index|Web and Cross-System Identity]], which logs people in with FreeIPA's users.
