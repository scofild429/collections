---
title: "VI.F.01 Kubernetes: Trusting the FreeIPA CA in Pods"
aliases:
  - Pods trusting FreeIPA
permalink: infra/ssh_freeipa_and_kubernetes/kubernetes_trust_freeipa_ca_en
---

[[kubernetes-trust-freeipa-ca_zh|VI.F.01 中文版]] · [[security/access/kubernetes-certificates/index|VI.F.00 Kubernetes certificates]] · [[identity-and-pki-overview_en|VI.A.01 Identity and PKI Overview]]

The most common requirement in our cluster: a Pod connects to FreeIPA outside Kubernetes (HTTPS API, LDAPS) and must verify its certificate. The Pod needs exactly one thing from FreeIPA: the **public CA certificate**, obtained over an authenticated channel ([[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI.E.08 bootstrap trust]]). This note distributes it through a ConfigMap, proves with a test Pod that it works, makes real applications use it, opens the network path, and rotates it later. A Kubernetes workload that needs its *own* IdM certificate is the reverse case: [[kubernetes-workload-certificates_en|VI.F.02 Kubernetes Workload Certificates]].

![VI.E.09 FreeIPA CA to Kubernetes workflow (A3). Phases 5–6 (distribute trust, Pod as TLS client) and bands C1–C4 (application settings, client checks, trust domains, failures by layer) are the subject of this note](freeipa_ca_kubernetes_workflow_a3.svg)

Examples: FreeIPA servers `ipa01/02/03.idm.example.com` (`192.168.1.50–52`), Kubernetes nodes on `192.168.1.0/24`, demo namespace `pki-demo`, verified CA file `./freeipa-ca.crt`.

## 1. What a Pod receives, and what it never receives

| A Pod receives | A Pod never receives |
|---|---|
| The public FreeIPA CA certificate (ConfigMap) | The CA private key, FreeIPA server keys |
| A setting that points its application at that file | Host keytabs; an IdM host enrolment |
| | `curl -k` or any other "verification off" switch |

```mermaid
flowchart LR
    subgraph VM[FreeIPA servers]
      CA[Dogtag CA signing key, protected]
      IPA[FreeIPA HTTPS / LDAPS]
      CAC[Public CA certificate]
      CA -->|signs leaf certificate| IPA
    end
    CAC -->|authenticated administrative copy| CM
    subgraph K8S[Kubernetes]
      CM[ConfigMap freeipa-ca] -->|read-only volume| POD[Pod: application trust setting]
    end
    POD -->|TLS connection| IPA
    IPA -->|leaf certificate + proof of key possession| POD
```

Mounting a file is not trusting it: the application must be told to use `/etc/freeipa-ca/ca.crt` (section 4). What the client then checks on every connection is in [[tls-handshake-and-verification_en#3. What the client checks on every connection|VI.B.01 TLS §3]].

## 2. Put the CA certificate into a ConfigMap

On the admin workstation, with the right Kubernetes context and the verified `freeipa-ca.crt`:

```bash
kubectl config current-context
kubectl create namespace pki-demo --dry-run=client -o yaml | kubectl apply -f -
kubectl label namespace pki-demo pod-security.kubernetes.io/enforce=restricted --overwrite
kubectl -n pki-demo create configmap freeipa-ca \
  --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -
# The stored copy must have the fingerprint verified at bootstrap
kubectl -n pki-demo get configmap freeipa-ca -o jsonpath='{.data.ca\.crt}' | \
  openssl x509 -noout -fingerprint -sha256
```

| Argument | Purpose |
|---|---|
| `--from-file=ca.crt=./freeipa-ca.crt` | Key name `ca.crt` inside the ConfigMap (it becomes the file name in the Pod), then `=`, then the local file |
| `--dry-run=client -o yaml \| kubectl apply -f -` | Renders the object locally and applies it: the same command creates it now and updates it during rotation |
| `pod-security.kubernetes.io/enforce=restricted` | Pod Security Admission rejects Pods that do not meet the restricted profile; the test Pod below complies |
| `jsonpath='{.data.ca\.crt}'` | Reads the stored key back; the dot in the key name must be escaped |

- The certificate is public, so a ConfigMap is fine. What must be protected is **write access** (RBAC): anyone who can edit the ConfigMap can make Pods trust an attacker's CA.
- ConfigMaps are per namespace. Repeat the step for each namespace that needs trust, or let cert-manager's **trust-manager** publish one verified bundle (a `Bundle` resource) into selected namespaces.

## 3. Prove it with a test Pod

`ca-test-pod.yaml` (the curl image tag is an example; use an approved image pinned by digest in production):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ca-test
  namespace: pki-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: curl
      image: curlimages/curl:8.12.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        runAsUser: 100        # numeric UID required: the image's USER is the name "curl_user"
        runAsGroup: 101
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests: { cpu: 10m, memory: 16Mi }
        limits: { memory: 64Mi }
      volumeMounts:
        - name: freeipa-ca
          mountPath: /etc/freeipa-ca
          readOnly: true
  volumes:
    - name: freeipa-ca
      configMap:
        name: freeipa-ca
        items:
          - key: ca.crt
            path: ca.crt
```

```bash
kubectl apply -f ca-test-pod.yaml
kubectl -n pki-demo wait --for=condition=Ready pod/ca-test --timeout=120s
kubectl -n pki-demo exec ca-test -- ls -lL /etc/freeipa-ca
```

- **Why `runAsUser`:** with `runAsNonRoot: true` alone, kubelet checks the image's `USER`. `curlimages/curl` declares it by name (`curl_user`, UID 100), kubelet cannot prove a name is non-root, and the Pod fails with `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user`. Any non-zero numeric UID works, because the CA file is world-readable.
- `ls -lL` follows the `..data` symlinks that ConfigMap volumes use. Use a normal directory mount, **not `subPath`**, so later updates reach the Pod.

**Before and after.** First with the image's default trust:

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 https://ipa01.idm.example.com/ipa/ui/ -o /dev/null
```

The private IdM root is not in the image, so this fails with curl exit code 60: OpenSSL error 20 (`unable to get local issuer certificate`) when the server sends only its leaf, or 19 (`self-signed certificate in certificate chain`) when it also sends the root. If it already succeeds, find out why (the image already trusts the root, or the endpoint uses another certificate). A DNS failure or timeout is not a certificate failure (section 6).

Then with the FreeIPA CA:

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 --cacert /etc/freeipa-ca/ca.crt \
  https://ipa01.idm.example.com/ipa/ui/ -o /dev/null
```

Verification succeeds and the HTTP server answers. Seeing **both** the failure without the CA and the success with it proves that the CA file, and nothing else, made the difference. Never "fix" the first result with `-k`.

## 4. Make the application use the CA

| Application | Trust setting | Replaces or adds to the default roots? |
|---|---|---|
| curl | `--cacert /etc/freeipa-ca/ca.crt`, env `CURL_CA_BUNDLE` | Replaces |
| Python Requests | `verify="/etc/freeipa-ca/ca.crt"`, env `REQUESTS_CA_BUNDLE` | Replaces the certifi roots |
| Python `ssl` | `create_default_context()` + `load_verify_locations(cafile=…)` | **Adds** (with `cafile=` in `create_default_context` it replaces) |
| OpenSSL-based programs, Go on Linux | env `SSL_CERT_FILE=<bundle>` (Go also reads `SSL_CERT_DIR`) | Replaces: point it at a combined bundle |
| Node.js | env `NODE_EXTRA_CA_CERTS=/etc/freeipa-ca/ca.crt` | **Adds** |
| Keycloak (24+) | `KC_TRUSTSTORE_PATHS=/etc/freeipa-ca/ca.crt` | **Adds** to the JVM default truststore |
| OpenLDAP client | `TLS_CACERT /etc/freeipa-ca/ca.crt` + `TLS_REQCERT demand` (env `LDAPTLS_CACERT`, `LDAPTLS_REQCERT`) | Replaces |
| SSSD with the plain `ldap` provider (not enrolled) | `ldap_tls_cacert = /etc/freeipa-ca/ca.crt`, `ldap_tls_reqcert = demand` | Replaces |
| Generic Java application | PKCS#12 truststore built with `keytool`, `-Djavax.net.ssl.trustStore=…` | Replaces, unless built from a copy of `cacerts` |

If a process needs public HTTPS **and** FreeIPA, keep its public roots and add the IdM CA, or scope the CA file to the FreeIPA connection only. Never overwrite the whole system bundle with the single IdM CA.

**Java:** start from a copy of the JDK's `cacerts`, so public roots stay available. The password comes from an environment variable, not the command line:

```bash
cp "$JAVA_HOME/lib/security/cacerts" ./truststore.p12
keytool -importcert -noprompt -alias freeipa-ca \
  -file ./freeipa-ca.crt -keystore ./truststore.p12 \
  -storetype PKCS12 -storepass:env TRUSTSTORE_PASS
# JVM options: -Djavax.net.ssl.trustStore=/path/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
```

The default `cacerts` password is the publicly known `changeit`; if you keep it, the truststore is protected only by file permissions and by who can write its ConfigMap or Secret.

**Python, additive:**

```python
import ssl
import urllib.request

context = ssl.create_default_context()
context.load_verify_locations(cafile="/etc/freeipa-ca/ca.crt")
with urllib.request.urlopen("https://ipa01.idm.example.com/ipa/ui/", context=context, timeout=10) as r:
    print(r.status)
```

**Combined bundle with an init container**, for settings that replace the defaults. Use the **same base image** as the application, so the system bundle path is right (`/etc/ssl/certs/ca-certificates.crt` on Debian, Ubuntu and Alpine; `/etc/pki/tls/certs/ca-bundle.crt` on RHEL, UBI and Rocky):

```yaml
initContainers:
  - name: build-trust-bundle
    image: registry.example.com/my-app:1.0      # same base image as the app
    command: ["/bin/sh", "-c"]
    args:
      - cat /etc/ssl/certs/ca-certificates.crt /etc/freeipa-ca/ca.crt > /trust/ca-bundle.crt
    volumeMounts:
      - { name: freeipa-ca, mountPath: /etc/freeipa-ca, readOnly: true }
      - { name: trust, mountPath: /trust }
containers:
  - name: app
    image: registry.example.com/my-app:1.0
    env:
      - { name: SSL_CERT_FILE, value: /trust/ca-bundle.crt }
      - { name: REQUESTS_CA_BUNDLE, value: /trust/ca-bundle.crt }
    volumeMounts:
      - { name: trust, mountPath: /trust, readOnly: true }
volumes:
  - name: freeipa-ca
    configMap: { name: freeipa-ca }
  - name: trust
    emptyDir: {}
```

The bundle is built once at Pod start: after a CA change, restart the workload. The alternative is a managed image that adds the CA to its normal trust store. Updating a node's trust store does **not** change any container image or running application.

## 5. Applications that talk to FreeIPA

TLS only authenticates the **server** and protects the channel; who the user is and what they may do is decided separately.

- **LDAP clients:** `ldaps://ipa01.idm.example.com:636`, or `ldap://…:389` with **mandatory** StartTLS; never a fallback to plaintext binds. Bind with a dedicated system account whose password lives in a Secret, never in the CA ConfigMap. Settings and an `s_client`/`ldapsearch` test: [[freeipa-ldap-and-kerberos_en#5. Application bind accounts|VI.E.07 LDAP §5]].
- **Keycloak** with LDAP federation to FreeIPA: mount the ConfigMap and set the truststore (merge into the real Deployment or Helm values). The federation settings themselves are in [[sso-and-keycloak_en|VI.H.02 SSO and Keycloak]].

```yaml
containers:
  - name: keycloak
    env:
      - name: KC_TRUSTSTORE_PATHS
        value: /etc/freeipa-ca/ca.crt
    volumeMounts:
      - { name: freeipa-ca, mountPath: /etc/freeipa-ca, readOnly: true }
volumes:
  - name: freeipa-ca
    configMap: { name: freeipa-ca }
```

  Keycloak always checks host names strictly on LDAP TLS connections; the `tls-hostname-verifier` option covers outgoing HTTPS and SMTP only and must never be `ANY`.

- **JupyterHub with OIDC** must trust the CA of the **OIDC issuer it talks to** (Keycloak's HTTPS certificate), which is not necessarily the IdM CA. If that issuer uses a private CA, give the Hub a combined bundle (section 4).
- **JupyterHub directly against FreeIPA LDAP** (`ldapauthenticator` 2.x): switch certificate validation on explicitly, because the underlying `ldap3` library defaults to `validate=ssl.CERT_NONE`:

```python
# jupyterhub_config.py fragment (ldapauthenticator >= 2.0)
import ssl
c.JupyterHub.authenticator_class = "ldapauthenticator.LDAPAuthenticator"
c.LDAPAuthenticator.server_address = "ipa01.idm.example.com"
c.LDAPAuthenticator.tls_strategy = "on_connect"   # LDAPS 636; "before_bind" = StartTLS on 389
c.LDAPAuthenticator.tls_kwargs = {
    "ca_certs_file": "/etc/freeipa-ca/ca.crt",
    "validate": ssl.CERT_REQUIRED,
}
c.LDAPAuthenticator.bind_dn_template = [
    "uid={username},cn=users,cn=accounts,dc=idm,dc=example,dc=com",
]
```

  Never use `tls_strategy = "insecure"`. The deprecated 1.x option `use_ssl` maps to `"on_connect"`.

- **SSSD, Slurm, Linux identities:** identity comes from enrolled **hosts**; never enrol short-lived Pods or copy host keytabs into user Pods, and remember that a host's NSS/SSSD configuration does not become the configuration of its containers ([[freeipa-client-enrollment_en#3.7 Pods that need IdM|VI.E.05 Pods that need IdM]]). UID/GID alignment for Jupyter, Slurm and CephFS is in [[identity-across-kubernetes-hpc-cephfs_en|VI.I.03 Identity across Kubernetes, HPC and CephFS]].

## 6. Network path from a Pod to FreeIPA

The Pod must resolve the FreeIPA FQDN, reach the servers, and be allowed out by NetworkPolicy. DNS resolution does not create certificate trust, and correct trust cannot fix routing.

| Endpoint | Port | Needed for |
|---|---|---|
| `https://ipa01.idm.example.com` | 443/tcp | Web UI, JSON-RPC API |
| `ldaps://ipa01.idm.example.com` | 636/tcp | LDAP over TLS |
| `ldap://ipa01.idm.example.com` + `-ZZ` | 389/tcp | LDAP with mandatory StartTLS |
| `http://ipa-ca.idm.example.com` | 80/tcp | OCSP/CRL, only if the client checks revocation |
| Kerberos | 88, 464 | Not TLS; rarely needed in Pods |

**DNS.** If the nodes' upstream resolvers do not already serve `idm.example.com`, forward that zone explicitly. With Kubespray: `coredns_external_zones`, or `nodelocaldns_external_zones` when NodeLocal DNSCache is enabled. Check from inside the cluster:

```bash
kubectl -n pki-demo exec ca-test -- nslookup ipa01.idm.example.com
```

**NetworkPolicy.** With default-deny egress, allow DNS and only the FreeIPA ports the workload needs. Kubespray's CoreDNS Pods carry `k8s-app: kube-dns`; NodeLocal DNSCache listens on a link-local address such as `169.254.25.10` and needs an `ipBlock` rule instead.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-freeipa-egress
  namespace: pki-demo
spec:
  podSelector: {}                 # all Pods in the namespace
  policyTypes: ["Egress"]
  egress:
    - to:
        - ipBlock: { cidr: 192.168.1.50/32 }    # ipa01
        - ipBlock: { cidr: 192.168.1.51/32 }    # ipa02
        - ipBlock: { cidr: 192.168.1.52/32 }    # ipa03
      ports:
        - { protocol: TCP, port: 443 }   # HTTPS / JSON-RPC
        - { protocol: TCP, port: 636 }   # LDAPS
        - { protocol: TCP, port: 389 }   # LDAP + StartTLS
        - { protocol: TCP, port: 80 }    # OCSP/CRL via ipa-ca, only if clients check revocation
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - { protocol: UDP, port: 53 }
        - { protocol: TCP, port: 53 }
```

Once any egress policy selects a Pod, all egress the policies do not list is denied: add the workload's other destinations too.

**FreeIPA firewall.** Pod traffic usually leaves the cluster source-NATed to the node IP (CNI-dependent), so the FreeIPA servers must admit the **node** network, which our `idm` firewall zone does ([[freeipa-server-installation_en#2.2 Open the ports to known networks only (on every IdM server)|VI.E.03 firewall]]).

## 7. Keep the trust domains separate

The cluster already has its own PKI for the API server and infrastructure. It is **not** the FreeIPA CA, and Kubernetes advises against using the `kube-root-ca.crt` bundle for arbitrary workload endpoints.

```mermaid
flowchart TD
    subgraph IPA[Identity PKI]
        IC[FreeIPA CA] --> IS[FreeIPA HTTPS / LDAP leaf certificates]
        IC --> WS[Optional application certificates]
    end
    subgraph KP[Kubernetes infrastructure PKI]
        KC[Kubernetes cluster CA] --> API[API server certificate]
        KC --> CC[Kubernetes client certificates]
    end
    subgraph O[Other identity systems]
        OIDC[OIDC issuer signing keys] --> JWT[Signed identity tokens]
        KRB[Kerberos KDC keys] --> KT[Kerberos tickets]
        CEPH[CephX credentials] --> STORAGE[Ceph authorization]
    end
    POD[Application Pod] -->|FreeIPA CA trust for HTTPS / LDAPS| IS
    POD -->|kube-root-ca.crt + service-account token| API
```

| Object or system | Purpose | Typical location |
|---|---|---|
| FreeIPA CA trust | Verify FreeIPA and other IdM-issued TLS endpoints | `/etc/ipa/ca.crt`; the `freeipa-ca` ConfigMap in Pods |
| Kubernetes cluster CA trust | Verify the Kubernetes API (and some infrastructure endpoints) | kubeconfig CA data; `kube-root-ca.crt` in Pods, for the API only |
| Service-account signing keys | Issue and verify service-account JWTs | Control plane; distinct from the TLS CA keys |
| Service-account token | Authenticate a workload to the Kubernetes API | Projected volume (`/var/run/secrets/kubernetes.io/serviceaccount/`) when automount is on |
| OIDC signing keys (JWKS) | Verify OIDC/JWT signatures | The identity provider's JWKS endpoint; separate from TLS trust ([[oauth2-oidc-and-jwt_en\|VI.H.01 JWT]]) |
| Kerberos keytab | Authenticate a Kerberos principal | Protected host or service file |
| CephX key | Authenticate and authorise Ceph clients | Protected keyring or CSI Secret |

- Keep the Kubernetes PKI created by Kubespray as it is; never replace its CA with the FreeIPA CA to make LDAP or HTTPS work. etcd may have yet another CA.
- Browser-facing ingress can use the organisation's public or corporate chain while internal FreeIPA connections use the IdM CA.

## 8. Rotating the CA bundle

When the IdM CA certificate changes ([[freeipa-certificate-authority_en#11. The CA certificate's own life cycle|VI.E.08 CA life cycle]]), distribute the verified new bundle to every namespace **before** any server presents a leaf from the new CA. For a planned rotation, put **both** old and new CA certificates in `ca.crt` during the overlap, and remove the old one only after every server presents a leaf from the new CA.

```bash
kubectl -n pki-demo create configmap freeipa-ca \
  --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -

# The projected file inside a running Pod must show the new fingerprint(s)
kubectl -n pki-demo exec ca-test -- cat /etc/freeipa-ca/ca.crt | openssl x509 -noout -fingerprint -sha256

# Restart consumers that cache trust or built a combined bundle at start-up
kubectl -n pki-demo rollout restart deployment/my-app
kubectl -n pki-demo rollout status deployment/my-app
```

- ConfigMap volume updates reach running Pods after a short delay, but **`subPath` mounts never do**.
- Applications that cached their trust store, Java truststores and init-container bundles need a restart; images that embed the CA need a rebuild.
- Verify both the file content and real TLS connections afterwards.

## 9. Troubleshooting

Read failures from the bottom layer up (DNS → network → trust → name → time → authentication), as described in [[tls-handshake-and-verification_en#6. Reading failures by layer|VI.B.01 TLS §6]]. Kubernetes adds these:

| Symptom | Likely layer | First action |
|---|---|---|
| `Could not resolve host` inside the Pod | DNS | `nslookup` in the Pod; CoreDNS forwarding for `idm.example.com` (section 6) |
| Connection refused or timeout | Network | NetworkPolicy egress, FreeIPA firewall admits the node network, routing |
| curl exit 60, OpenSSL error 20 or 19 | Trust | Is the CA file mounted **and used** by the application? (section 4) |
| Go `x509: certificate signed by unknown authority`; Java `PKIX path building failed` | Application trust store | Configure that runtime's trust (section 4) |
| OpenSSL error 62 hostname mismatch | Certificate identity | Use the FQDN; inspect the issued SAN |
| TLS succeeds but HTTP 401/403 or LDAP bind fails | Authentication / authorisation | Check the application's credentials and permissions, not TLS |
| Host verifies TLS but the Pod does not | Container-specific trust | The node's trust store is not the image's; check the mounted CA and the setting |
| ConfigMap updated, old behaviour continues | Projection / cache | `subPath` mount? Wait for the update, then restart the workload |
| Pod `CreateContainerConfigError: … image has non-numeric user` | Pod security context | Set a numeric `runAsUser` (section 3) |
| Kubernetes API works, FreeIPA does not | Separate trust domains | Supply the FreeIPA CA, not `kube-root-ca.crt` (section 7) |

**Order of work for a new namespace or application:**

- [ ] Bootstrap and verify `freeipa-ca.crt` ([[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI.E.08 CA §5]]).
- [ ] Create the ConfigMap; compare its fingerprint; restrict write access.
- [ ] Check DNS and NetworkPolicy from a test Pod.
- [ ] Test with and without the CA; keep verification enabled.
- [ ] Configure the real application's trust setting; then test its authentication separately.
- [ ] Record which namespaces and images carry the CA, for the next rotation.

Remove only the demonstration resources when done:

```bash
kubectl -n pki-demo delete pod ca-test --ignore-not-found
# Keep the ConfigMap if other workloads use it. If the namespace is only a demo:
# kubectl delete namespace pki-demo
```

## 10. References

- Kubernetes: [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/), [Configure a Pod to use a ConfigMap](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/), [Manage TLS certificates in a cluster](https://kubernetes.io/docs/tasks/tls/managing-tls-in-a-cluster/), [Managing service accounts](https://kubernetes.io/docs/reference/access-authn-authz/service-accounts-admin/).
- cert-manager [trust-manager](https://cert-manager.io/docs/trust/trust-manager/) for distributing bundles to many namespaces.
- Keycloak: [Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore). Python Requests: [SSL certificate verification](https://requests.readthedocs.io/en/latest/user/advanced/). JupyterHub [ldapauthenticator](https://github.com/jupyterhub/ldapauthenticator).
- OpenSSL [s_client](https://docs.openssl.org/master/man1/openssl-s_client/) and [verify](https://docs.openssl.org/master/man1/openssl-verify/); IETF [RFC 9525](https://www.rfc-editor.org/rfc/rfc9525) (service identity in TLS).
