---
title: "VI-F-02 Pod Certificates"
aliases:
  - Kubernetes Workload Certificates
  - Ingress certificate from FreeIPA
permalink: infra/ssh_freeipa_and_kubernetes/kubernetes_workload_certificates_en
---

[[kubernetes-workload-certificates_zh|VI-F-02 中文版]] · [[security/kubernetes-certificates/index|VI-F Kubernetes certificates]] · [[identity-and-pki-overview_en|VI-A-01 Identity and PKI Overview]]

[[kubernetes-trust-freeipa-ca_en|VI-F-01 Trusting the FreeIPA CA]] covers a Pod that connects *to* FreeIPA as a TLS **client**. This page flips the roles: a service running *in* Kubernetes is the TLS **server**, the one showing the padlock, and needs its own certificate issued by the IdM CA. This is optional; Pods don't need it to reach FreeIPA.

![VI-E-09 FreeIPA CA to Kubernetes workflow (A3). Phase 8 (the workload gets its own certificate) and the lifecycle loop on the right of band B are the subject of this note](freeipa_ca_kubernetes_workflow_a3.svg)

Example: application `app.idm.example.com`, served by an Ingress controller (the cluster's front door for web traffic) at `192.168.1.80`, backed by Service `my-app` (port 80) in namespace `pki-demo`; the checked CA file is `./freeipa-ca.crt`.

## 1. The picture

```mermaid
flowchart LR
    W[Secured requester: key + CSR] -->|CSR: public key and DNS name| F[FreeIPA CA]
    F -->|signed leaf certificate| W
    W -->|leaf + workload private key| S[Kubernetes TLS Secret app-tls]
    S --> T[Ingress / Gateway or a TLS-enabled Pod]
    C[Client that trusts the FreeIPA CA] -->|HTTPS to app.idm.example.com| T
```

| Step | Where | What | Protect |
|---|---|---|---|
| 1. Key + CSR | Locked-down admin machine (or where it'll be used) | `openssl req` | The private key never leaves; only the CSR travels |
| 2. Allow the name | IdM | `ipa host-add`, `ipa service-add` | Needs the DNS record first |
| 3. Issue | IdM | `ipa cert-request` | The SAN must match the principal |
| 4. Check | Admin machine | `openssl verify`, comparing key fingerprints | |
| 5. Store | Kubernetes | `kubectl create secret tls` | Who may read Secrets (RBAC), encryption on disk |
| 6. Serve | Kubernetes | Ingress `tls.secretName` or Gateway `certificateRefs` | |

The certificate names the **service name** that stays the same (`app.idm.example.com`), which points to the ingress address, never a Pod IP that comes and goes. Doing steps 1–5 by hand is fine for learning and for a few certificates; for anything that repeats, automate them (section 6).

## 2. Key and CSR

On a locked-down admin machine; keep the key there until it's imported into Kubernetes. Better still, make it where it'll be used, or let a controller do it (section 6).

```bash
umask 077
openssl req -new -newkey rsa:3072 -noenc \
  -keyout app.key -out app.csr \
  -subj '/CN=app.idm.example.com' \
  -addext 'subjectAltName=DNS:app.idm.example.com'
openssl req -in app.csr -noout -verify -text
```

| Argument | Purpose |
|---|---|
| `umask 077` | New files (the key) can only be read by their owner |
| `req -new -newkey rsa:3072` | New CSR and, in the same step, a new 3072-bit RSA key |
| `-noenc` | Don't lock the key with a password (a server starting by itself needs that); the older spelling `-nodes` still works |
| `-keyout` / `-out` | Private key file / CSR file |
| `-subj '/CN=…'` | Subject. IdM keeps the CN and adds its subject base: the issued subject is `CN=app.idm.example.com,O=IDM.EXAMPLE.COM` |
| `-addext 'subjectAltName=DNS:…'` | The SAN you're asking for; clients match the host name against the SAN |
| `req -verify -text` | Checks the CSR's own signature (proof you hold the key) and prints it |

The key isn't locked, so its file permissions and where it's kept are its only protection. Never commit it to Git, and never send it to the CA. What a CSR is: [[pki-and-x509-certificates_en|VI-A-04 PKI and X.509]].

## 3. Authorise the name and issue

The ingress name must exist in DNS first (an A record pointing at `192.168.1.80`, published as in [[freeipa-dns-records_en#3. Host records: A and PTR|VI-E-02 DNS records]]). Then, with an IdM ticket, register the host name and service once and request the certificate. This is the CSR route of [[freeipa-certificate-authority_en#6.2 From a CSR|VI-E-08 CA §6.2]], applied to an ingress name:

```bash
kinit alice-adm
ipa host-add app.idm.example.com --desc="Kubernetes ingress name (not an enrolled host)"
ipa service-add HTTP/app.idm.example.com
ipa cert-request app.csr \
  --principal=HTTP/app.idm.example.com \
  --profile-id=caIPAserviceCert \
  --certificate-out=app.crt
```

| Argument | Purpose |
|---|---|
| `host-add FQDN` | Creates the host identity. With separate DNS, IdM checks for an A/AAAA record; only use `--force` if you're publishing DNS later on purpose |
| `service-add HTTP/FQDN` | The service principal the certificate is issued to |
| `cert-request CSR_FILE` | Sends in the CSR file |
| `--principal` | Every DNS SAN in the CSR must belong to this principal's host (or a host it manages) |
| `--profile-id=caIPAserviceCert` | The default TLS server profile, spelled out; allowed by the CA ACL `hosts_services_caIPAserviceCert` |
| `--certificate-out` | Writes the issued PEM certificate |

- The host and service entries **allow the name**; they don't turn the ingress controller or a Pod into a joined IdM machine.
- For an entry that already exists, use `ipa host-show` / `ipa service-show` instead of adding it again.
- If the CA refuses, check the principal, the host entry, the profile and the CA ACL ([[freeipa-certificate-authority_en#7. Certificate profiles and CA ACLs|VI-E-08 profiles and CA ACLs]]); never loosen the rules to force it through.
- For certificates you'll issue again and again, use a role with just those rights rather than an admin account (section 6.1).

**Check** where the key is kept, both the trust and the name:

```bash
openssl x509 -in app.crt -noout -subject -issuer -dates -ext subjectAltName
openssl verify -purpose sslserver -verify_hostname app.idm.example.com \
  -CAfile ./freeipa-ca.crt app.crt
# These two public-key hashes must match:
openssl pkey -in app.key -pubout -outform DER | openssl dgst -sha256
openssl x509 -in app.crt -pubkey -noout | openssl pkey -pubin -outform DER | openssl dgst -sha256
```

- `-purpose sslserver` needs the serverAuth extended key usage.
- `-verify_hostname` checks the SAN; a wrong name gives `error 62 … hostname mismatch`.
- Matching fingerprints prove that `app.crt` belongs with `app.key`.
- Check the **issued** certificate for the SAN, not just the CSR. Our IdM CA is a root that signs itself, so the server chain is just the server certificate; with a sub-CA, serve the server certificate followed by its intermediate.

## 4. Store it as a TLS Secret

```bash
kubectl -n pki-demo create secret tls app-tls --cert=app.crt --key=app.key
# Renewal later: the same arguments, rendered and applied, update the existing Secret
kubectl -n pki-demo create secret tls app-tls --cert=app.crt --key=app.key \
  --dry-run=client -o yaml | kubectl apply -f -
shred -u app.key      # once the Secret is confirmed, remove the workstation copy
```

- The Secret has type `kubernetes.io/tls` with keys `tls.crt` and `tls.key`. For a chain, `tls.crt` holds the server certificate first, then the intermediates. It never holds a CA private key.
- **Base64 isn't encryption**, just a different way of writing the same bytes. Switch on encryption on disk for Secrets where needed, protect etcd backups, and limit who can `get` Secrets in the namespace.

## 5. Serve it

### 5.1 Ingress

Replace `nginx` with your controller's class (`kubectl get ingressclass`). The community **Ingress NGINX** controller was retired in March 2026 and gets no more security fixes: use a controller that's still looked after, or the Gateway API (5.2). The `Ingress` API itself stays stable.

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-app
  namespace: pki-demo
spec:
  ingressClassName: nginx
  tls:
    - hosts: ["app.idm.example.com"]
      secretName: app-tls
  rules:
    - host: app.idm.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: my-app
                port:
                  number: 80
```

```bash
kubectl apply -f app-ingress.yaml
kubectl -n pki-demo get ingress my-app              # ADDRESS shows the ingress IP
curl --cacert ./freeipa-ca.crt https://app.idm.example.com/
# Before DNS is published, pin the name to the ingress IP (name checks still apply):
curl --cacert ./freeipa-ca.crt \
  --resolve app.idm.example.com:443:192.168.1.80 https://app.idm.example.com/
```

### 5.2 Gateway API

Needs a Gateway API implementation installed; replace the class name.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: app-gw
  namespace: pki-demo
spec:
  gatewayClassName: example-gateway-class
  listeners:
    - name: https
      protocol: HTTPS
      port: 443
      hostname: app.idm.example.com
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: app-tls
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: my-app
  namespace: pki-demo
spec:
  parentRefs:
    - name: app-gw
      sectionName: https
  hostnames: ["app.idm.example.com"]
  rules:
    - backendRefs:
        - name: my-app
          port: 80
```

Both examples **end TLS at the front door** and pass unencrypted HTTP on to the backend; set up backend TLS separately if the inner step must be encrypted too.

### 5.3 A Pod that serves TLS itself

Mount `app-tls` as a read-only Secret volume into the one app that needs the key, and point the application's HTTPS listener at `tls.crt` and `tls.key`. If you tighten the file permissions (for example `defaultMode: 0440`), set the Pod's `fsGroup` so the non-root process can still read the key. The Secret on its own doesn't start a TLS server.

## 6. Automating issuance and renewal

A certificate issued from a CSR is **not tracked by anything**: IdM's certmonger only renews what it was asked to track. Pick one of these before the first certificate runs out.

| Option | Who holds the key | Renewal | Fits when |
|---|---|---|---|
| certops machine + certmonger | A joined VM; then copied into the Secret | certmonger + a script run after saving | A handful of names, no ACME |
| FreeIPA ACME + cert-manager | cert-manager, inside the cluster | cert-manager, automatic | Many names, HTTP-01 or DNS-01 can be reached |
| By hand (sections 2–4) | Admin machine | Calendar + `checkend` alarm (section 7) | Learning, one-offs |

Never import the IdM root signing key into a cert-manager `CA` issuer to save effort: it would put the key for your whole realm into a Kubernetes Secret.

### 6.1 A certops host with certmonger

Give one joined machine the right to manage just the services it renews, then let certmonger request and renew using that machine's own keytab:

```bash
ipa service-add-host HTTP/app.idm.example.com --hosts=certops.idm.example.com
# On certops, as root:
ipa-getcert request -K HTTP/app.idm.example.com -D app.idm.example.com \
  -k /etc/pki/tls/private/app.key -f /etc/pki/tls/certs/app.crt \
  -C "/usr/local/sbin/push-app-tls"      # your script: kubectl apply the Secret
```

The `ipa-getcert` options are explained in [[freeipa-certificate-authority_en#6.1 A service on an enrolled host (certmonger)|VI-E-08 CA §6.1]]. The script run after saving needs a kubeconfig with very narrow rights: it may only update that one Secret.

### 6.2 FreeIPA ACME and cert-manager

Enable ACME on IdM ([[freeipa-certificate-authority_en#9. ACME|VI-E-08 CA §9]]) and check the directory from the admin machine:

```bash
curl --cacert ./freeipa-ca.crt https://ipa-ca.idm.example.com/acme/directory
```

Then a `ClusterIssuer`:

```yaml
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: freeipa-acme
spec:
  acme:
    server: https://ipa-ca.idm.example.com/acme/directory
    caBundle: <base64 -w0 of the verified freeipa-ca.crt>   # trust for the ACME endpoint itself
    privateKeySecretRef:
      name: freeipa-acme-account-key                        # ACME account key, made by cert-manager
    solvers:
      - http01:
          ingress:
            ingressClassName: nginx                         # your controller's class
```

and a `Certificate` that makes cert-manager create and renew the `app-tls` Secret (an annotated Ingress works as well):

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: app
  namespace: pki-demo
spec:
  secretName: app-tls
  dnsNames: ["app.idm.example.com"]
  issuerRef:
    kind: ClusterIssuer
    name: freeipa-acme
```

- ACME proves you control the **DNS name** through a test (the challenge), not a Kerberos identity; the host and service entries of section 3 aren't used. Decide who may reach the ACME service and which names it should issue for.
- With HTTP-01, the IdM CA servers must be able to reach `http://app.idm.example.com/.well-known/acme-challenge/…` on the ingress. If they can't, use DNS-01 with a zone you can update.
- ACME certificates last 90 days; cert-manager renews them well before they run out.

## 7. Renewal, revocation and monitoring

| Event | Action | Pod CA trust changes? |
|---|---|---|
| App certificate close to running out | Issue again (or let certmonger/cert-manager do it), `kubectl apply` the Secret, reload the server | No |
| App key leaked | Cancel the certificate, new key and certificate, investigate | No |
| IdM CA certificate renewed or replaced | Follow [[freeipa-certificate-authority_en#11. The CA certificate's own life cycle\|VI-E-08 CA life cycle]] | Yes, in every trust copy ([[kubernetes-trust-freeipa-ca_en#8. Rotating the CA bundle\|VI-F-01 rotation]]) |

```bash
# Alarm at 30 days for a leaf you track yourself
openssl x509 -in app.crt -noout -checkend 2592000 || echo "app.crt expires within 30 days"
# Or read it from the cluster
kubectl -n pki-demo get secret app-tls -o jsonpath='{.data.tls\.crt}' | base64 -d | \
  openssl x509 -noout -enddate -serial
# Revoke (serial from the line above or from ipa cert-find)
ipa cert-find --subject=app.idm.example.com
ipa cert-revoke 0x1F4A9C3D --revocation-reason=1     # 1 = keyCompromise, 4 = superseded
```

Cancellation reason codes and how cancellation is published: [[freeipa-certificate-authority_en#6.3 Find, export, revoke|VI-E-08 CA §6.3]]. Most ingress controllers pick up a changed Secret by themselves; a Pod that reads `tls.crt` at start-up needs `kubectl rollout restart`.

## 8. Troubleshooting

| Symptom | Likely cause | First action |
|---|---|---|
| `ipa host-add`: no A/AAAA record | DNS has to come before the identity | Publish the record first (or use `--force` on purpose) |
| `ipa cert-request` denied / SAN refused | The CA's rules | The SAN must belong to the principal's host; check the CA ACL and profile |
| `openssl verify` error 62 | Wrong name in the certificate | Compare the issued SAN with the name clients use |
| The two key fingerprints differ | Certificate doesn't match the key | Issue again from the CSR made with this key |
| Browser shows the ingress's default certificate | Ingress `tls.hosts`/`secretName` or Gateway host name doesn't match | Check the Ingress/Gateway events and the Secret name and namespace |
| cert-manager `Order` stuck waiting | The ACME challenge can't be reached | From an IdM server, fetch the challenge URL; check DNS, firewall and solver class |
| cert-manager: `x509: certificate signed by unknown authority` to the directory | Missing `caBundle` | Put the base64 of the checked CA into the `ClusterIssuer` |
| Clients fail with error 20 / 19 | Client doesn't trust the IdM CA | Give clients the CA ([[kubernetes-trust-freeipa-ca_en#9. Troubleshooting\|VI-F-01 trust troubleshooting]]) |

## 9. References

- Red Hat, [RHEL 10 documentation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/10): *Managing certificates in IdM* (issuance, profiles, ACME).
- FreeIPA, [Certmonger](https://www.freeipa.org/page/Certmonger) and [ACME design](https://www.freeipa.org/page/V4/ACME).
- Kubernetes: [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/), [kubectl create secret tls](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_secret_tls/), [Ingress NGINX retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/), [Gateway API](https://gateway-api.sigs.k8s.io/).
- cert-manager, [ACME issuer](https://cert-manager.io/docs/configuration/acme/).
- OpenSSL [verify](https://docs.openssl.org/master/man1/openssl-verify/); IETF [RFC 8555](https://www.rfc-editor.org/rfc/rfc8555) (ACME), [RFC 9525](https://www.rfc-editor.org/rfc/rfc9525) (service identity).
