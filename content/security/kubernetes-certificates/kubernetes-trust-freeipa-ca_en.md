---
title: "VI-F-01 CA Trust in Pods"
aliases:
  - Pods trusting FreeIPA
permalink: infra/ssh_freeipa_and_kubernetes/kubernetes_trust_freeipa_ca_en
---

[[kubernetes-trust-freeipa-ca_zh|VI-F-01 中文版]] · [[security/kubernetes-certificates/index|VI-F Kubernetes certificates]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

The most common need in our cluster: a Pod (a running app container) connects to FreeIPA outside Kubernetes (HTTPS API, LDAPS) and has to check FreeIPA's certificate. The Pod needs exactly one thing from FreeIPA: the **public CA certificate**, fetched through a channel you can trust ([[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI-E-08 bootstrap trust]]).

This page hands it out through a ConfigMap, proves with a test Pod that it works, makes real applications use it, opens the network path, and replaces it later. A Kubernetes app that needs its *own* IdM certificate is the opposite case: [[kubernetes-workload-certificates_en|VI-F-02 Kubernetes Workload Certificates]].

![VI-E-09 FreeIPA CA to Kubernetes workflow (A3). Phases 5–6 (distribute trust, Pod as TLS client) and bands C1–C4 (application settings, client checks, trust domains, failures by layer) are the subject of this note](freeipa_ca_kubernetes_workflow_a3.svg)

Examples: FreeIPA servers `ipa01/02/03.idm.example.com` (`192.168.1.50–52`), Kubernetes nodes on `192.168.1.0/24`, demo namespace `pki-demo`, checked CA file `./freeipa-ca.crt`.

## 1. What a Pod receives, and what it never receives

| A Pod receives | A Pod never receives |
|---|---|
| The public FreeIPA CA certificate (ConfigMap) | The CA private key, FreeIPA server keys |
| A setting that points its application at that file | Machine keytabs; joining IdM as a machine |
| | `curl -k` or any other "checking off" switch |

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

Putting a file in the Pod isn't the same as trusting it: the application has to be told to use `/etc/freeipa-ca/ca.crt` (section 4). What the client then checks on every connection is in [[tls-handshake-and-verification_en#3. What the client checks on every connection|VI-B-01 TLS §3]].

## 2. Put the CA certificate into a ConfigMap

On the admin workstation, with the right Kubernetes context and the checked `freeipa-ca.crt`:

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
| `--dry-run=client -o yaml \| kubectl apply -f -` | Builds the object locally and applies it: the same command creates it now and updates it when you replace the CA |
| `pod-security.kubernetes.io/enforce=restricted` | Pod Security Admission turns away Pods that don't meet the restricted profile; the test Pod below meets it |
| `jsonpath='{.data.ca\.crt}'` | Reads the stored key back; the dot in the key name must be escaped |

- The certificate is public, so a ConfigMap is fine. What needs protecting is **who can change it** (RBAC): anyone who can edit the ConfigMap can make Pods trust an attacker's CA.
- ConfigMaps belong to one namespace. Repeat the step for each namespace that needs trust, or let cert-manager's **trust-manager** publish one checked bundle (a `Bundle` resource) into chosen namespaces.

## 3. Prove it with a test Pod

`ca-test-pod.yaml` (the curl image tag is an example; in real use, pick an approved image fixed to an exact digest):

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

- **Why `runAsUser`:** with only `runAsNonRoot: true`, kubelet checks the image's `USER`. `curlimages/curl` gives it as a name (`curl_user`, UID 100), kubelet can't prove a name isn't root, and the Pod fails with `CreateContainerConfigError: container has runAsNonRoot and image has non-numeric user`. Any non-zero UID number works, because everyone can read the CA file.
- `ls -lL` follows the `..data` shortcuts (symlinks) that ConfigMap volumes use. Mount it as a normal folder, **not with `subPath`**, so later updates reach the Pod.

**Before and after.** First with the image's default trust:

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 https://ipa01.idm.example.com/ipa/ui/ -o /dev/null
```

The private IdM root isn't in the image, so this fails with curl exit code 60: OpenSSL error 20 (`unable to get local issuer certificate`) when the server only sends its own certificate, or 19 (`self-signed certificate in certificate chain`) when it also sends the root. If it already works, find out why (the image already trusts the root, or the server uses another certificate). A DNS failure or timeout isn't a certificate failure (section 6).

Then with the FreeIPA CA:

```bash
kubectl -n pki-demo exec ca-test -- \
  curl -v --connect-timeout 5 --max-time 15 --cacert /etc/freeipa-ca/ca.crt \
  https://ipa01.idm.example.com/ipa/ui/ -o /dev/null
```

The check passes and the HTTP server answers. Seeing **both** the failure without the CA and the success with it proves that the CA file, and nothing else, made the difference. Never "fix" the first result with `-k`.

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
| SSSD with the plain `ldap` provider (not joined) | `ldap_tls_cacert = /etc/freeipa-ca/ca.crt`, `ldap_tls_reqcert = demand` | Replaces |
| Generic Java application | PKCS#12 truststore built with `keytool`, `-Djavax.net.ssl.trustStore=…` | Replaces, unless built from a copy of `cacerts` |

If a program needs public HTTPS **and** FreeIPA, keep its public roots and add the IdM CA, or use the CA file only for the FreeIPA connection. Never overwrite the whole system bundle with just the IdM CA.

### 4.1 Java

Start from a copy of the JDK's `cacerts`, so public roots stay available. The password comes from an environment variable, not the command line:

```bash
cp "$JAVA_HOME/lib/security/cacerts" ./truststore.p12
keytool -importcert -noprompt -alias freeipa-ca \
  -file ./freeipa-ca.crt -keystore ./truststore.p12 \
  -storetype PKCS12 -storepass:env TRUSTSTORE_PASS
# JVM options: -Djavax.net.ssl.trustStore=/path/truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
```

The default `cacerts` password is the well-known `changeit`; if you keep it, the truststore is only protected by file permissions and by who can change its ConfigMap or Secret.

### 4.2 Python: add to the defaults

```python
import ssl
import urllib.request

context = ssl.create_default_context()
context.load_verify_locations(cafile="/etc/freeipa-ca/ca.crt")
with urllib.request.urlopen("https://ipa01.idm.example.com/ipa/ui/", context=context, timeout=10) as r:
    print(r.status)
```

### 4.3 A combined bundle from an init container

Some settings replace the default roots. For those, let an **init container** (a helper that runs before the app starts) build one bundle with both. Use the **same base image** as the application, so the system bundle path is right (`/etc/ssl/certs/ca-certificates.crt` on Debian, Ubuntu and Alpine; `/etc/pki/tls/certs/ca-bundle.crt` on RHEL, UBI and Rocky):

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

The bundle is built once when the Pod starts: after a CA change, restart the app. The other option is a managed image that adds the CA to its normal trusted list. Updating a node's trusted list does **not** change any container image or running application.

## 5. Applications that talk to FreeIPA

TLS only proves the **server** is genuine and protects the connection; who the user is and what they may do is decided separately.

- **LDAP clients:** `ldaps://ipa01.idm.example.com:636`, or `ldap://…:389` with StartTLS **required**; never fall back to unencrypted logins. Log in with a system account of its own whose password lives in a Secret, never in the CA ConfigMap. Settings and an `s_client`/`ldapsearch` test: [[freeipa-ldap-and-kerberos_en#5. Application bind accounts|VI-E-07 LDAP §5]].
- **Keycloak** reading users from FreeIPA's LDAP: mount the ConfigMap and set the truststore (merge into the real Deployment or Helm values). The LDAP connection settings themselves are in [[sso-and-keycloak_en|VI-H-02 SSO and Keycloak]].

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

  Keycloak always checks host names strictly on LDAP TLS connections; the `tls-hostname-verifier` option only covers outgoing HTTPS and SMTP and must never be `ANY`.

- **JupyterHub with OIDC** must trust the CA of the **OIDC issuer it talks to** (Keycloak's HTTPS certificate), which isn't necessarily the IdM CA. If that issuer uses a private CA, give the Hub a combined bundle (section 4).
- **JupyterHub straight against FreeIPA LDAP** (`ldapauthenticator` 2.x): switch certificate checking on yourself, because the `ldap3` library underneath defaults to `validate=ssl.CERT_NONE`:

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

  Never use `tls_strategy = "insecure"`. The outdated 1.x option `use_ssl` means the same as `"on_connect"`.

- **SSSD, Slurm, Linux accounts:** accounts come from joined **machines**; never join short-lived Pods or copy machine keytabs into user Pods, and remember that a machine's NSS/SSSD settings don't carry over into its containers ([[freeipa-client-enrollment_en#3.7 Pods that need IdM|VI-E-05 Pods that need IdM]]). Matching UID/GID numbers across Jupyter, Slurm and CephFS is in [[identity-across-kubernetes-hpc-cephfs_en|VI-I-03 Identity across Kubernetes, HPC and CephFS]].

## 6. Network path from a Pod to FreeIPA

The Pod must be able to look up FreeIPA's full name, reach the servers, and be let out by NetworkPolicy. A DNS lookup doesn't create certificate trust, and the right trust can't fix routing.

| Endpoint | Port | Needed for |
|---|---|---|
| `https://ipa01.idm.example.com` | 443/tcp | Web page, JSON-RPC API |
| `ldaps://ipa01.idm.example.com` | 636/tcp | LDAP over TLS |
| `ldap://ipa01.idm.example.com` + `-ZZ` | 389/tcp | LDAP with StartTLS required |
| `http://ipa-ca.idm.example.com` | 80/tcp | OCSP/CRL, only if the client checks for cancelled certificates |
| Kerberos | 88, 464 | Not TLS; rarely needed in Pods |

### 6.1 DNS

If the nodes' DNS servers don't already know `idm.example.com`, forward that zone yourself. With Kubespray: `coredns_external_zones`, or `nodelocaldns_external_zones` when NodeLocal DNSCache is on. Check from inside the cluster:

```bash
kubectl -n pki-demo exec ca-test -- nslookup ipa01.idm.example.com
```

### 6.2 NetworkPolicy

If outgoing traffic is blocked by default, allow DNS and only the FreeIPA ports the app needs. Kubespray's CoreDNS Pods carry `k8s-app: kube-dns`; NodeLocal DNSCache listens on a link-local address such as `169.254.25.10` and needs an `ipBlock` rule instead.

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

Once any outgoing-traffic policy picks a Pod, everything the policies don't list is blocked: add the app's other destinations too.

### 6.3 The FreeIPA firewall

Pod traffic usually leaves the cluster with the node's IP as its sender address (this depends on the CNI), so the FreeIPA servers must let in the **node** network, which our `idm` firewall zone does ([[freeipa-server-installation_en#2.2 Open the ports to known networks only (on every IdM server)|VI-E-03 firewall]]).

## 7. Keep the trust domains separate

The cluster already has its own PKI for the API server and its own parts. It's **not** the FreeIPA CA, and Kubernetes advises against using the `kube-root-ca.crt` bundle for any other app connections.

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
| FreeIPA CA trust | Check FreeIPA and other TLS servers with IdM certificates | `/etc/ipa/ca.crt`; the `freeipa-ca` ConfigMap in Pods |
| Kubernetes cluster CA trust | Check the Kubernetes API (and some of the cluster's own parts) | kubeconfig CA data; `kube-root-ca.crt` in Pods, for the API only |
| Service-account signing keys | Issue and check service-account JWTs | Control plane; separate from the TLS CA keys |
| Service-account token | Prove an app's identity to the Kubernetes API | Projected volume (`/var/run/secrets/kubernetes.io/serviceaccount/`) when automount is on |
| OIDC signing keys (JWKS) | Check OIDC/JWT signatures | The login provider's JWKS address; separate from TLS trust ([[oauth2-oidc-and-jwt_en\|VI-H-01 JWT]]) |
| Kerberos keytab | Prove a Kerberos principal's identity | Protected machine or service file |
| CephX key | Prove who Ceph clients are and what they may do | Protected keyring or CSI Secret |

- Leave the Kubernetes PKI that Kubespray created as it is; never replace its CA with the FreeIPA CA to make LDAP or HTTPS work. etcd may have yet another CA.
- The ingress that browsers see can use the organisation's public or company chain while internal FreeIPA connections use the IdM CA.

## 8. Rotating the CA bundle

When the IdM CA certificate changes ([[freeipa-certificate-authority_en#11. The CA certificate's own life cycle|VI-E-08 CA life cycle]]), hand out the checked new bundle to every namespace **before** any server shows a certificate from the new CA. For a planned change, put **both** old and new CA certificates in `ca.crt` while they overlap, and only remove the old one after every server shows a certificate from the new CA.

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

- ConfigMap volume updates reach running Pods after a short delay, but **`subPath` mounts never get them**.
- Applications that keep their trusted list in memory, Java truststores and init-container bundles need a restart; images with the CA built in need rebuilding.
- Check both the file content and real TLS connections afterwards.

## 9. Troubleshooting

Read failures from the bottom layer up (DNS → network → trust → name → time → login), as described in [[tls-handshake-and-verification_en#6. Reading failures by layer|VI-B-01 TLS §6]]. Kubernetes adds these:

| Symptom | Likely layer | First action |
|---|---|---|
| `Could not resolve host` inside the Pod | DNS | `nslookup` in the Pod; CoreDNS forwarding for `idm.example.com` (section 6) |
| Connection refused or timeout | Network | NetworkPolicy outgoing rules, FreeIPA firewall lets in the node network, routing |
| curl exit 60, OpenSSL error 20 or 19 | Trust | Is the CA file mounted **and used** by the application? (section 4) |
| Go `x509: certificate signed by unknown authority`; Java `PKIX path building failed` | The application's trusted list | Set up that language's trust (section 4) |
| OpenSSL error 62 hostname mismatch | The name in the certificate | Use the full name; look at the issued SAN |
| TLS works but HTTP 401/403 or LDAP login fails | Login / permissions | Check the application's password and permissions, not TLS |
| The machine passes the TLS check but the Pod doesn't | Trust inside the container | The node's trusted list isn't the image's; check the mounted CA and the setting |
| ConfigMap updated, old behaviour carries on | Mounting / cached copy | `subPath` mount? Wait for the update, then restart the app |
| Pod `CreateContainerConfigError: … image has non-numeric user` | Pod security context | Set a numeric `runAsUser` (section 3) |
| Kubernetes API works, FreeIPA doesn't | Separate trust worlds | Give it the FreeIPA CA, not `kube-root-ca.crt` (section 7) |

### 9.1 Checklist for a new namespace or application

- [ ] Bootstrap and verify `freeipa-ca.crt` ([[freeipa-certificate-authority_en#5. Bootstrap trust in the IdM CA|VI-E-08 CA §5]]).
- [ ] Create the ConfigMap; compare its fingerprint; limit who can change it.
- [ ] Check DNS and NetworkPolicy from a test Pod.
- [ ] Test with and without the CA; keep checking switched on.
- [ ] Set up the real application's trust setting; then test its login separately.
- [ ] Write down which namespaces and images carry the CA, for the next CA change.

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
