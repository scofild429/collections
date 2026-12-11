---
title: "Web and Cross-System Identity"
---

# Web and Cross-System Identity

How one person's identity, held in FreeIPA ([[Infra/SSH_FreeIPA_and_Kubernetes/index|SSH, FreeIPA and Kubernetes]]), reaches web applications, Linux, Kubernetes, Slurm and CephFS. The token signatures and TLS underneath are explained in [[Infra/Cryptography_and_Certificates/index|Cryptography and Certificates]]. Every note below links to its Chinese version at the top.

中文：从 [[Identity_and_PKI_Overview_ZH|身份与 PKI 总览]] 开始；每篇笔记顶部都有中文版链接。

The shared [[Identity_and_PKI_Overview_EN|Identity and PKI: Overview and Reading Guide]] covers this folder together with the other two: the mental model, the reading paths and the security rules that apply everywhere.

The identity reaches people through two paths, the web (Keycloak) and Linux (SSSD). The last note joins both paths.

1. [[OAuth2_OIDC_and_JWT_EN|OAuth 2.0, OIDC and JWT]]: the protocols behind web login.
2. [[SSO_and_Keycloak_EN|SSO and Keycloak]]: the server that implements those protocols, with FreeIPA as its user directory.
3. [[Linux_Identity_SSSD_NSS_PAM_EN|Linux Identity: SSSD, NSS and PAM]]: the Linux counterpart, the client side of FreeIPA.
4. [[Identity_Across_Kubernetes_HPC_CephFS_EN|Identity Across Kubernetes, HPC and CephFS]]: how both paths become one UID/GID across Kubernetes, Slurm and CephFS.
