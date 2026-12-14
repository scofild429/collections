---
title: "VI-F Kubernetes certificates"
cssclasses: [reading-index]
---

Kubernetes and the FreeIPA CA work together in two TLS scenarios. A client Pod trusts the CA to verify a peer. A server Pod presents its own certificate and needs a renewal plan.

- **[[kubernetes-trust-freeipa-ca_en|VI-F-01 CA Trust in Pods]]** — Start with [[freeipa-certificate-authority_en|VI-E-08 the issuing CA]]. A **client** Pod needs only the CA certificate to verify a peer.
- **[[kubernetes-workload-certificates_en|VI-F-02 Pod Certificates]]** — Give a **server** Pod its own certificate from the CA and plan for renewal. Review [[k8s-configmaps-secrets-and-downward-api_en|III-C-12 ConfigMaps and Secrets]] for delivering files to a Pod.
