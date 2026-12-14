---
title: "Kubernetes certificates"
---

Kubernetes and the FreeIPA CA work together in two TLS scenarios. A client Pod trusts the CA to verify a peer. A server Pod presents its own certificate and needs a renewal plan.

1. [[kubernetes-trust-freeipa-ca_en|Trusting the FreeIPA CA in Pods]] — the Pod is the **client** and only needs the CA certificate.
2. [[kubernetes-workload-certificates_en|Workload Certificates]] — the Pod is the **server** and needs its own certificate from the CA.

## Related

Start with [[freeipa-certificate-authority_en|the issuing CA]]. Review [[k8s-configmaps-secrets-and-downward-api_en|ConfigMaps and Secrets]] for delivering files to a Pod.
