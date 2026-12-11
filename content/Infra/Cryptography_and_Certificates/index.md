---
title: "Cryptography and Certificates"
---

# Cryptography and Certificates

The foundation for the other two folders. [[Infra/SSH_FreeIPA_and_Kubernetes/index|SSH, FreeIPA and Kubernetes]] puts these building blocks to work in our infrastructure, and [[Infra/Web_and_Cross_System_Identity/index|Web and Cross-System Identity]] uses signatures and TLS to log people in. Every note below links to its Chinese version at the top.

中文：从 [[Identity_and_PKI_Overview_ZH|身份与 PKI 总览]] 开始；每篇笔记顶部都有中文版链接。

Start with [[Identity_and_PKI_Overview_EN|Identity and PKI: Overview and Reading Guide]]. It covers all three folders: the mental model, the reading paths and the security rules that apply everywhere.

Then read in order. Each note builds on the one before it:

1. [[Cryptography_Fundamentals_EN|Cryptography Fundamentals]]: encryption, hashes, MACs and signatures, the building blocks.
2. [[PKI_and_X509_Certificates_EN|PKI and X.509 Certificates]]: how a CA's signature binds a public key to a name.
3. [[TLS_Handshake_and_Verification_EN|TLS Handshake and Verification]]: certificates used live, where a client checks the server on every connection.
4. [[SMIME_Email_Encryption_EN|S/MIME Email Encryption]]: a side branch, the same certificates used to sign and encrypt stored e-mail.

Next: [[Infra/SSH_FreeIPA_and_Kubernetes/index|SSH, FreeIPA and Kubernetes]].
