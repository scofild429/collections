# FreeIPA CA → Kubernetes: Review Report and Workflow Explanation

Companion files in this folder:

| File | What it is |
|---|---|
| `FreeIPA_CA_PKI_Kubernetes_Workflow_EN.md` | The guide, **revised**: wrong arguments fixed, incomplete ones completed, missing steps added |
| `FreeIPA_CA_PKI_Kubernetes_Workflow_EN.original.md` | Untouched copy of the guide as received, for diffing |
| `FreeIPA_CA_Kubernetes_Workflow_A3.svg` | One-page A3 (420 × 297 mm, landscape) diagram of the whole workflow |
| this file | What was changed and why, then a phase-by-phase explanation of the workflow |

To see every change line by line:

```bash
diff -u FreeIPA_CA_PKI_Kubernetes_Workflow_EN.original.md FreeIPA_CA_PKI_Kubernetes_Workflow_EN.md
```

---

## Part I: Review report

### 1. How the arguments were examined

| Check | Method | Result |
|---|---|---|
| Every OpenSSL command and flag | Ran against OpenSSL 3.5.5 with a simulated FreeIPA-style root (`O=HPC.EXAMPLE.ORG, CN=Certificate Authority`) and a leaf for `app.hpc.example.org`. Used `openssl s_server` as a stand-in TLS endpoint. | All flags behave as the guide claims, including the negative cases. A wrong hostname gives `error 62 hostname mismatch`. A missing CA gives curl exit 60 with `unable to get local issuer certificate (20)`. |
| curl arguments | Run against the same test server (`--cacert`, `-o /dev/null -w '%{http_code}'`, `--resolve`) | Correct |
| YAML manifests | Parsed every block (Pod, NetworkPolicy, Ingress, Gateway + HTTPRoute, ClusterIssuer, fragments) | All valid |
| Python snippets | Compiled | Valid |
| Bash blocks | `bash -n` on every block, plus a scan for `<placeholder>` tokens that break when pasted | All pass |
| FreeIPA, Kubernetes, Keycloak, JupyterHub and cert-manager arguments | Checked against upstream documentation (sources in section 10) | Findings below |

**Not executed:** commands that need a live FreeIPA server or Kubernetes cluster (`ipa-server-install`, `ipa …`, `kubectl apply`, `firewall-cmd`). They were checked against the official documentation only. Run them first on a test VM and in a disposable namespace.

### 2. Summary

| Category | Count | Meaning |
|---|---|---|
| Wrong | 4 | The argument or claim is incorrect: the step fails or does nothing |
| Misleading / outdated | 4 | Works, but leads the reader to a bad result |
| Incomplete | 22 | Correct but missing arguments, checks or explanations needed to use it safely |
| Missing | 13 | Steps the workflow needs that the guide did not contain |

### 3. Corrections: what was wrong

| # | Section | Original | Problem | Fix applied |
|---|---|---|---|---|
| W1 | §5 | CA-less mode written as `--no-ca` | `ipa-server-install` has **no** `--no-ca` option. Running it fails with an unknown-option error. | CA-less mode is selected by supplying `--http-cert-file`, `--dirsrv-cert-file`, `--ca-cert-file` and `--pkinit-cert-file` or `--no-pkinit`. Without one of the last two, the install is rejected. A full CA-less example was added. |
| W2 | §8.2 | Pod `securityContext` has `runAsNonRoot: true` and no `runAsUser` | `curlimages/curl` declares `USER curl_user`, a name and not a number. Kubelet cannot prove a name is non-root, so the Pod never starts (`CreateContainerConfigError: … image has non-numeric user`). Every test in §8.3 therefore fails before TLS is reached. | Added `runAsUser: 100` and `runAsGroup: 101`, with an explanation. Also added `readOnlyRootFilesystem` and resource requests and limits. |
| W3 | §6.2 | `firewall-cmd --permanent --zone=internal --add-service=freeipa-4` | On a default Rocky Linux 9 install the interface is in zone `public`. Adding the service to `internal`, which has no interface or source bound to it, has **no effect**, so clients still cannot reach IPA. The text also promised to open the ports "to authorized client networks" while the command opens them to the whole zone. | Uses `ZONE=<active zone>` and lists services afterwards. Added a source-restricted `ipa-clients` zone example, with a note that Pod traffic usually arrives SNATed to the node IP. |
| W4 | §2.2 | Heading "The **four** objects you must distinguish" | The table lists **six** objects: CA key, CA certificate, server key, server certificate, CSR and CA bundle. | Heading corrected to "six". |

### 4. Corrections: misleading or outdated

| # | Section | Original | Problem | Fix applied |
|---|---|---|---|---|
| M1 | §12.1 | Root CA expiry check `openssl x509 -checkend 2592000` (30 days) | 30 days is far too little time to redistribute a new trust anchor to every host, container image, Java truststore and namespace. | The CA check uses 365 days (`31536000`). 30 days is kept for workload leaves. The exit-code semantics of `-checkend` are explained. |
| M2 | §8.4 | Table lists `ssl.create_default_context(cafile=...)` as a general option | With `cafile=` the context trusts **only** that file and drops the system roots. That breaks public HTTPS in the same process. | The table now has a "Replaces or adds?" column for every runtime. The additive Python pattern stays below it. |
| M3 | §10.5 | `ingressClassName: nginx` with no caveat | The community Ingress NGINX controller was **retired in March 2026** and gets no security fixes. | Retirement note added, plus a Gateway API (`Gateway` + `HTTPRoute`) equivalent using the same `app-tls` Secret. |
| M4 | §14 | Requests documentation at `docs.python-requests.org` | Old domain | Changed to `requests.readthedocs.io`. |

### 5. Completions: arguments and steps that were incomplete

| # | Section | What was added |
|---|---|---|
| C1 | §5 | External CA flow made concrete. The CSR lands in `/root/ipa.csr`. `--external-cert-file` is **repeated**, once for the signed IPA CA and once for the parent chain. `--external-ca-type=ms-cs` is used for an AD CS parent. |
| C2 | §6.1 | `getent` can succeed from `/etc/hosts` alone, so `dig +short … A` was added as a DNS-only check. Added the IPv6-in-kernel requirement (`sysctl net.ipv6.conf.lo.disable_ipv6` = 0), the ≥ 4 GB RAM guideline, the lowercase-FQDN rule and the `/etc/hosts` rule. |
| C3 | §6.2 | Install `ipa-healthcheck`. `ipa-server-dns` is not needed with external DNS. |
| C4 | §6.3 | Argument table for `--hostname`, `--domain`, `--realm` and the absence of `--setup-dns`. |
| C5 | §6.3 | Table of **install-time-only** CA options: `--ca-subject`, `--subject-base`, `--ca-signing-algorithm`, `--random-serial-numbers` (RSNv3) and `-N/--no-ntp`. They must be decided before the first run. |
| C6 | §6.3 | Lists the DNS records external DNS must publish: SRV, TXT and **`ipa-ca`**, which issued certificates embed for OCSP and CRL and which is also the ACME endpoint. Added `dig` checks. |
| C7 | §6.3 | Lists the certificates the installer creates: Dogtag subsystem certificates, RA agent, HTTPD, LDAP and KDC PKINIT. |
| C8 | §6.4 | Command that lists **every** certificate in a bundle: `openssl crl2pkcs7 -nocrl -certfile … \| openssl pkcs7 -print_certs -noout`. The text had said "inspect each separately" without giving a command. |
| C9 | §6.4 | `getcert list` should show `status: MONITORING`. Added `ipa-healthcheck --failures-only`, `ipa ca-show ipa`, the expected Key Usage values, and the NSS database location of the CA key. Removed the unnecessary `sudo` on `ls`. |
| C10 | §6.4 | Argument table for `openssl s_client`, explaining `-connect`, `-servername`, `-verify_hostname`, `-CAfile`, `-verify_return_error`, `-showcerts` and `</dev/null`. |
| C11 | §7.1 | `curl -sS` and an explicit exit-code check. A certificate failure prints `000` and exits with 60. |
| C12 | §7.2 | Check the installed anchor with `trust list --filter=ca-anchors`. Enrolled hosts get their trust from `ipa-client-install` and later `ipa-certupdate`, so they need no manual anchor. |
| C13 | §8.1 | Idempotent namespace creation and the Pod Security `restricted` label. **Fingerprint check of the stored ConfigMap** (`jsonpath='{.data.ca\.crt}'`). Argument table. trust-manager for distributing to many namespaces. |
| C14 | §8.2 | `ls -lL` to follow the ConfigMap `..data` symlinks. |
| C15 | §8.3 | The exit code is always 60; the OpenSSL reason is 20 (leaf only) or 19 (root sent but not trusted). |
| C16 | §8.4 | Added `REQUESTS_CA_BUNDLE`, `SSL_CERT_FILE`/`SSL_CERT_DIR` (OpenSSL, Go) and `NODE_EXTRA_CA_CERTS` (Node.js, additive). Added a Java `keytool` truststore built from a copy of `cacerts`, with the password taken from an environment variable. |
| C17 | §9.1 | `ldapsearch` argument table, including why `-ZZ` (fail if StartTLS fails) is needed rather than `-Z`. |
| C18 | §10.2 | `openssl req` argument table. `-nodes` is spelled `-noenc` in OpenSSL 3 (both tested). FreeIPA rewrites the subject to `CN=…,O=REALM`. |
| C19 | §10.3 | Explicit `--profile-id=caIPAserviceCert`. `host-add` needs an A/AAAA record (`--force` only on purpose). SAN-to-principal rule. Narrow delegation via `ipa service-add-host` and certmonger. |
| C20 | §10.4 | Idempotent Secret update for renewals (`--dry-run=client -o yaml \| kubectl apply -f -`). Remove the workstation copy of the key afterwards. |
| C21 | §10.5 | `kubectl get ingress` for the address. `curl --resolve` to test before DNS exists, with name checks still enforced. `fsGroup` and `defaultMode` for Pods that mount the key. |
| C22 | §12.2, §12.3 | Check the projected file inside a running Pod. `rollout restart` and `rollout status`. An **old + new CA overlap** bundle during rotation. `ipa-backup` modes (full backup is offline; `--data --online`), `--gpg`, the backup location, `ipa-replica-install --setup-ca`, and the renewal and CRL server roles. |

### 6. Additions: what was missing

| # | Added to | Content |
|---|---|---|
| A1 | §5 | Complete CA-less `ipa-server-install` example |
| A2 | §6.2 | Firewall zone bound to client **sources** |
| A3 | §8.4 | Init-container YAML that builds a combined bundle (system roots + IPA CA) in an `emptyDir` and points `SSL_CERT_FILE` and `REQUESTS_CA_BUNDLE` at it |
| A4 | §8.5 | Cluster DNS: forwarding `hpc.example.org` with Kubespray `coredns_external_zones` / `nodelocaldns_external_zones`, plus an in-Pod `nslookup` test |
| A5 | §8.5 | Egress `NetworkPolicy`: FreeIPA 443/636/389, port 80 for OCSP/CRL, and DNS. Covers both the CoreDNS selector and the NodeLocal DNSCache case. |
| A6 | §9.1 | FreeIPA directory DN layout (users, groups, sysaccounts) and creating a **system bind account** |
| A7 | §9.2 | Keycloak LDAP federation settings for FreeIPA: vendor, users DN, `uid`, `ipaUniqueID`, `READ_ONLY` and group mapper |
| A8 | §9.2 | JupyterHub `ldapauthenticator` 2.x TLS settings. The underlying `ldap3` library defaults to **no certificate validation** (`CERT_NONE`), so `validate=ssl.CERT_REQUIRED` must be set. |
| A9 | §9.3 | SSSD `ldap` provider TLS settings for non-enrolled use |
| A10 | §10.5 | Gateway API example |
| A11 | §10.6 | FreeIPA ACME (`ipa-acme-manage enable`) and a cert-manager `ClusterIssuer` with `caBundle`, plus its security caveats |
| A12 | §12.1 | `ipa-cacert-manage renew`, `ipa-certupdate`, `ipa cert-find`, `ipa cert-revoke --revocation-reason`, `ipa config-show` (renewal server) |
| A13 | §13 | New troubleshooting rows: error 19, Go and Java trust messages, the PodSecurity non-numeric-user error, `cert-request` denials, and `host-add` without DNS |

### 7. Arguments confirmed correct

These were in the original and are unchanged. Each was run or checked against the documentation:

- `openssl x509 -in … -noout -subject -issuer -dates -fingerprint -sha256`, `-text`, `-ext subjectAltName`, `-checkend`, `-serial`
- `openssl s_client -connect -servername -verify_hostname -CAfile -verify_return_error -showcerts`, and `-starttls ldap` (a valid value in OpenSSL 3)
- `openssl req -new -newkey rsa:3072 -nodes -keyout -out -subj -addext`, and `openssl req -in -noout -verify -text`
- `openssl verify -purpose sslserver -verify_hostname -CAfile`
- The public-key hash comparison: `openssl pkey -pubout -outform DER | openssl dgst -sha256` against `openssl x509 -pubkey | openssl pkey -pubin …` (the hashes matched in the test)
- `curl --cacert … -o /dev/null -w '%{http_code}\n'`
- `ipa dns-update-system-records --dry-run --out FILE`
- `ipa cert-request CSR --principal --certificate-out`, `ipa host-add`, `ipa service-add`
- `update-ca-trust extract`, `update-ca-certificates` and their anchor directories
- `kubectl create configmap --from-file=key=path --dry-run=client -o yaml | kubectl apply -f -`, `kubectl wait --for=condition=Ready`, `kubectl create secret tls --cert --key`
- `LDAPTLS_CACERT` / `LDAPTLS_REQCERT=demand` and `ldapsearch -x -H -b '' -s base … namingContexts -ZZ`
- `KC_TRUSTSTORE_PATHS` (Keycloak 24+)
- Ingress `networking.k8s.io/v1` schema

---

## Part II: The workflow explained

The A3 diagram has three bands: **A** is the main path (phases 0–6), **B** is the optional server certificates and the lifecycle (phases 8–9), and **C** covers applications (phase 7), the verification checklist, the trust domains and troubleshooting. Colours show where each step runs: **blue** on the FreeIPA VM, **amber** on the admin workstation, **green** in Kubernetes. A red `SECRET` tag marks material that must never leave where it was created. A green `PUBLIC` tag marks material that can be copied but must not be tampered with.

### The mental model: three separate operations

```text
ISSUE:   requester key pair -> CSR -> CA checks identity & policy -> CA signs -> leaf certificate
TRUST:   CA certificate obtained over an authenticated channel -> client trust store
CONNECT: server sends leaf + proves key possession -> client verifies chain, name, time -> encrypted session
```

Almost every misconfiguration comes from mixing these up. Typical examples are giving a Pod a server certificate when it only needs trust, copying a CA key to where only a CA certificate belongs, or expecting TLS to log the user in.

---

### Phase 0: Decide the CA architecture (admin and organization)

**Goal:** choose who the root of trust is *before* installing, because the choice and several CA options cannot be changed casually later.

| Choice | What runs | Trust clients need | When to pick |
|---|---|---|---|
| Integrated self-signed root (default) | Dogtag CA on the IPA VM with its own root key | The IPA root certificate | Independent HPC PKI; university allows private roots |
| Externally signed sub-CA (`--external-ca`) | Dogtag CA whose certificate is signed by the university CA | The university root (often already present) | Central PKI policy permits subordinate CAs |
| CA-less (cert files, no `--no-ca`) | No CA; you supply HTTP and LDAP certificates | Whatever CA issued them | Issuance managed elsewhere; FreeIPA cannot issue workload certificates |

**Install-time CA options:** `--ca-subject` (the root's name everyone sees), `--subject-base` (suffix of every issued subject), `--ca-signing-algorithm`, and `--random-serial-numbers` (only possible for a new CA).

**Gate:** written approval from the PKI or security team on which model is allowed.

---

### Phase 1: Prepare the Rocky Linux VM

**Goal:** a host whose name, address, time and network are stable, because the CA will bind identities to these names for years.

| Step | Command / argument | Why |
|---|---|---|
| Set name | `hostnamectl set-hostname ipa01.hpc.example.org` | The IPA server name is permanent; it becomes the SAN of its certificates |
| Resolver check | `getent ahostsv4 …` | What the VM itself resolves, including `/etc/hosts` |
| DNS check | `dig +short … A`, `dig +short -x IP` | What **clients** resolve. Forward and reverse must agree. |
| IPv6 | `sysctl net.ipv6.conf.lo.disable_ipv6` → `0` | IPA services need the IPv6 stack, even without an IPv6 network |
| Time | `timedatectl`, `chronyc tracking` | Certificate validity and Kerberos both fail on clock skew |
| Packages | `dnf install ipa-server ipa-healthcheck ca-certificates bind-utils` | `ca-certificates` is a **trust store**, not a CA |
| Firewall | `firewall-cmd --permanent --zone="$ZONE" --add-service=freeipa-4` | Opens 80, 443, 389, 636, 88 and 464 in the *active* zone, or in a source-restricted zone |

**Gate:** `hostname -f` prints the FQDN. Forward and reverse DNS match. Time is synchronized. The firewall zone shows `freeipa-4`.

---

### Phase 2: Install FreeIPA and create the CA

`ipa-server-install --hostname=… --domain=… --realm=…`, run interactively so passwords stay out of shell history.

What happens inside:

1. 389 Directory Server (LDAP) and the Kerberos KDC are configured for realm `HPC.EXAMPLE.ORG`.
2. **Dogtag generates the CA key pair inside its NSS database.** This is the only `SECRET` that everything depends on. It is never exported as a file and never goes to Kubernetes.
3. Dogtag self-signs the CA certificate, published as `/etc/ipa/ca.crt` (`PUBLIC`).
4. The CA issues the leaves FreeIPA itself uses: Apache HTTPS, LDAP, KDC PKINIT, the Dogtag subsystem certificates and the RA agent certificate. certmonger tracks and renews them.
5. Because DNS is external, `ipa dns-update-system-records --dry-run --out ipa-dns-records.nsupdate` produces the records the DNS administrator must publish: `_ldap._tcp` and `_kerberos._udp/_tcp` SRV records, the `_kerberos` TXT record, and the **`ipa-ca`** A/AAAA record. Issued certificates embed `ipa-ca` for OCSP and CRL, and it is the ACME endpoint.

**Gate:** the installer finishes cleanly and the DNS records are published.

---

### Phase 3: Verify the server and its CA

| Command | Expected | Meaning |
|---|---|---|
| `ipactl status` | All services `RUNNING` | Directory, KDC, Dogtag, HTTPD, etc. are up |
| `getcert list` | Every request `MONITORING` | certmonger can renew FreeIPA's own certificates |
| `ipa-healthcheck --failures-only` | Empty output | No known misconfiguration |
| `openssl x509 -in /etc/ipa/ca.crt -noout -subject -issuer …` | subject = issuer, `CA:TRUE`, `Certificate Sign, CRL Sign` | It is a root CA certificate |
| `openssl crl2pkcs7 … \| openssl pkcs7 -print_certs` | One entry (self-signed root) | No surprise extra certificates in the bundle |
| `openssl s_client … -verify_hostname … -CAfile /etc/ipa/ca.crt -verify_return_error` | `Verify return code: 0 (ok)` | The HTTPS leaf chains to the CA **and** matches the name |

`-servername` only sends SNI. The name is checked by `-verify_hostname`, and `-verify_return_error` makes a failure fatal. Without those two flags a "successful" s_client run proves very little.

---

### Phase 4: Bootstrap trust on the admin workstation

**This is the most security-critical copy in the whole workflow.** Whoever controls the first copy of `ca.crt` controls everything that will later trust it.

1. Copy over an already-authenticated channel: `scp ipaadmin@ipa01…:/etc/ipa/ca.crt ./freeipa-ca.crt`, where the SSH host key was verified beforehand. Do not use a plain HTTPS download that you would have to trust blindly.
2. Compare `openssl x509 -fingerprint -sha256` with the value read on the VM console.
3. Test without changing any system store: `curl -sS --cacert ./freeipa-ca.crt https://ipa01…/ipa/ui/`. Exit 0 means TLS is fine. An HTTP 401 is still a TLS success.
4. Optional, for non-enrolled managed hosts: copy to `/etc/pki/ca-trust/source/anchors/` and run `update-ca-trust extract` (Rocky), or use `/usr/local/share/ca-certificates/` and `update-ca-certificates` (Ubuntu). Enrolled hosts get this from `ipa-client-install` and later `ipa-certupdate`.

**Gate:** the fingerprint matches.

---

### Phase 5: Distribute trust into Kubernetes

```bash
kubectl -n pki-demo create configmap freeipa-ca --from-file=ca.crt=./freeipa-ca.crt \
  --dry-run=client -o yaml | kubectl apply -f -
```

- `--from-file=ca.crt=./freeipa-ca.crt` gives the key **name** inside the ConfigMap (`ca.crt`, which becomes the file name in the Pod), then `=`, then the local source file.
- `--dry-run=client -o yaml | kubectl apply -f -` makes it idempotent: the same command creates the object and later updates it during rotation.
- A ConfigMap is fine because the certificate is public. What must be protected is **write access** (RBAC). Anyone who can edit it can make Pods trust an attacker's CA.
- Verify that the stored copy has the same fingerprint (`jsonpath='{.data.ca\.crt}' | openssl x509 -fingerprint`).
- ConfigMaps are per namespace: repeat for each namespace, or let trust-manager publish one bundle into selected namespaces.

**Gate:** the ConfigMap fingerprint equals the bootstrap fingerprint.

---

### Phase 6: A Pod as a TLS client of FreeIPA

1. **Mount:** a `configMap` volume, read-only, appears as `/etc/freeipa-ca/ca.crt`. Use a normal directory mount, not `subPath`, so later updates are projected.
2. **Run as non-root properly:** `runAsNonRoot: true` **plus** a numeric `runAsUser`. Otherwise images that declare a named user never start.
3. **Point the application at the file.** Mounting alone changes nothing:

| Runtime | Setting | Effect on default roots |
|---|---|---|
| curl | `--cacert`, `CURL_CA_BUNDLE` | replaces |
| Python requests | `verify=`, `REQUESTS_CA_BUNDLE` | replaces |
| Python ssl | `create_default_context()` + `load_verify_locations()` | **adds** |
| OpenSSL apps, Go | `SSL_CERT_FILE` | replaces (point it at a combined bundle) |
| Node.js | `NODE_EXTRA_CA_CERTS` | **adds** |
| Keycloak | `KC_TRUSTSTORE_PATHS` | **adds** |
| OpenLDAP | `TLS_CACERT` + `TLS_REQCERT demand` | replaces |
| Java | truststore from a copy of `cacerts` + IPA CA | adds, if built that way |

   If a process needs public roots **and** the IPA CA and its setting replaces the defaults, an init container concatenates the image's system bundle with `ca.crt` into an `emptyDir`, and the application uses that file.

4. **Network:** CoreDNS must resolve `ipa01.hpc.example.org` (forward the zone if upstream does not know it). Egress NetworkPolicy must allow 53, 443, 636 and/or 389, and 80 only if revocation is checked. The FreeIPA firewall must admit the node network.
5. **Prove it:** `curl` without `--cacert` fails with exit 60, and with `--cacert` the HTTP server answers. Never "fix" this with `-k`.

**Gate:** the failure without the CA and the success with it are both observed. This proves the CA file, and not something else, made the difference.

---

### What the client checks on every connection (band C2)

1. Resolve the FQDN. DNS gives an address, not trust.
2. TCP connect and send ClientHello with **SNI** and a key share.
3. Build the chain from the server's leaf up to a **locally installed** trust anchor, checking signatures, `CA:TRUE` and path constraints. A root sent by the server is not trusted just because it arrived (error 19).
4. Check the validity period against the local clock, which is why time sync matters.
5. Check that the requested hostname is in a **DNS SAN**. CN is not used (RFC 9525).
6. Check that the EKU includes `serverAuth`, and revocation (OCSP/CRL via `ipa-ca`) if the client enforces it.
7. The server **signs the handshake** with its leaf private key, proving possession. Keys are agreed and application data flows encrypted.

The CA is not contacted per connection and the CA key never leaves Dogtag. One CA certificate validates every leaf the CA issues.

---

### Phase 7: Applications consume the trust (band C1)

TLS only authenticates the **server** and protects the channel. Who the user is and what they may do is decided separately:

- **LDAP:** use `ldaps://ipa01…:636`, or `ldap://…:389` with **mandatory** StartTLS (`-ZZ`). Never allow fallback to plaintext binds. Applications bind with a dedicated **system account** (`uid=…,cn=sysaccounts,cn=etc,dc=hpc,dc=example,dc=org`) whose password lives in a Secret, never in the CA ConfigMap.
- **Keycloak:** `KC_TRUSTSTORE_PATHS=/etc/freeipa-ca/ca.crt`. In LDAP federation use vendor *Red Hat Directory Server*, users DN `cn=users,cn=accounts,…`, UUID attribute `ipaUniqueID` and `READ_ONLY`. LDAP hostname checking is always strict.
- **JupyterHub:** with OIDC it must trust the CA of the **OIDC issuer it talks to**, which is not necessarily the IPA CA. With `ldapauthenticator` 2.x, set `tls_kwargs = {"ca_certs_file": …, "validate": ssl.CERT_REQUIRED}`, because the `ldap3` default does not validate.
- **SSSD / Slurm:** identity comes from enrolled hosts (`ipa-client-install`). Do not enroll short-lived Pods or copy host keytabs into user Pods. CephX and filesystem permissions stay separate.

---

### Phase 8 (optional): a Kubernetes workload gets its own IPA certificate

This reverses the roles: now a service *inside* Kubernetes (`app.hpc.example.org`) is the TLS server. Colours in band B show where each step runs.

| Step | Where | Command | Key arguments |
|---|---|---|---|
| 8a Key + CSR | admin (secured) | `openssl req -new -newkey rsa:3072 -noenc -keyout app.key -out app.csr -subj '/CN=app…' -addext 'subjectAltName=DNS:app…'` | `umask 077` first. The key stays here (`SECRET`). Only the CSR travels. |
| 8b Authorize | IPA | `ipa host-add app…`, `ipa service-add HTTP/app…` | Creates the identity the CA will vouch for. Needs the DNS A record. |
| 8c Issue | IPA | `ipa cert-request app.csr --principal=HTTP/app… --profile-id=caIPAserviceCert --certificate-out=app.crt` | SAN must match the principal's host. The CA ACL must allow the profile. |
| 8d Verify | admin | `openssl verify -purpose sslserver -verify_hostname app… -CAfile freeipa-ca.crt app.crt`, plus public-key hash comparison | Proves the chain, EKU and name, and that the certificate belongs to the key |
| 8e Store | Kubernetes | `kubectl create secret tls app-tls --cert=app.crt --key=app.key` | Base64 is not encryption: enable etcd encryption at rest and restrict Secret RBAC |
| 8f Serve | Kubernetes | Ingress `tls.secretName: app-tls`, or Gateway `certificateRefs` | TLS terminates at the ingress; the backend hop is plain HTTP unless configured otherwise |

**Automate** instead of repeating 8a–8e by hand. Either an enrolled "certops" host runs certmonger for services it is allowed to manage (`ipa service-add-host`), or FreeIPA ACME (`ipa-acme-manage enable`) feeds a cert-manager `ClusterIssuer` (`server: https://ipa-ca…/acme/directory` with `caBundle`). Never load the IPA root key into a cert-manager CA issuer.

---

### Phase 9: Lifecycle (band B, right)

The loop is **Monitor → Renew → Distribute + reload → Verify → Monitor**.

| Event | Action | Pod trust changes? |
|---|---|---|
| FreeIPA's own leaves expire | certmonger renews automatically. Watch `getcert list`. | No |
| Workload leaf expires | Re-issue (or ACME/certmonger), `kubectl apply` the Secret, reload the server | No |
| IPA CA certificate renewed (same key) | `ipa-cacert-manage renew`, then `ipa-certupdate` on every enrolled machine. Update the ConfigMaps, Java truststores and images. | **Yes, before the old certificate expires** |
| CA key rotation / new root | Ship a bundle with **old + new** roots, migrate the leaves, then remove the old root | Yes |
| Leaf key compromised | `ipa cert-revoke $SERIAL --revocation-reason=1`, new key and certificate, investigate | No |
| CA key compromised | Incident plan: new CA, re-issue everything, remove the old anchor everywhere | Yes, urgently |

Supporting practices:

- **Backups:** `ipa-backup` (a full backup stops services briefly; contains the CA key, so encrypt it with `--gpg`) or `ipa-backup --data --online`.
- **High availability:** `ipa-replica-install --setup-ca`. Know which server is the CA renewal server (`ipa config-show`) and which is the CRL generation server (`ipa-crlgen-manage status`).
- **Reload discipline:** ConfigMap and Secret updates propagate to volumes (not to `subPath` mounts), but processes that cached their trust store, or init-container-built bundles, need `kubectl rollout restart`.

---

### 8. Keep the trust domains separate (band C3)

| Domain | Signs | Used for | Do not |
|---|---|---|---|
| FreeIPA PKI | IPA HTTPS/LDAP leaves and optional application leaves | Pods verifying FreeIPA and IPA-issued applications | Put its key anywhere but Dogtag |
| Kubernetes PKI (Kubespray) | API server, kubelet and client certificates; etcd may have its own CA | `kube-root-ca.crt` + service-account token → **API server only** | Replace it with the IPA CA, or use `kube-root-ca.crt` for workloads |
| OIDC, Kerberos, CephX | Tokens (JWKS), tickets (KDC keys), storage capabilities | User and workload authentication and authorization | Confuse them with TLS trust |

### 9. Read failures by layer (band C4)

Work up the stack and fix the lowest broken layer first:

1. **DNS:** `Could not resolve host`. Check CoreDNS forwarding for `hpc.example.org`.
2. **Network:** timeout or connection refused. Check the firewalld zone and sources, NetworkPolicy and routing.
3. **Trust:** curl exit 60, OpenSSL error 20 (missing anchor or intermediate) or 19 (root sent but untrusted). Check that the CA file is actually used.
4. **Identity:** error 62 `hostname mismatch`. Use the FQDN and inspect the issued SAN.
5. **Time:** `certificate has expired` / `not yet valid`. Check clocks and validity dates.
6. **AuthN/AuthZ:** HTTP 401/403, LDAP bind failure. TLS is already fine; check credentials and groups.
7. **Cache:** old behaviour after an update. Check for a `subPath` mount and restart the workload.
8. **Pod start:** `image has non-numeric user`. Set a numeric `runAsUser`.

---

### 10. Sources used for verification

- Red Hat, [Installing an IdM server without a CA (RHEL 9)](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/installing_identity_management/installing-an-ipa-server-without-a-ca_installing-identity-management) and FreeIPA, [CA-less install design](https://www.freeipa.org/page/V3/CA-less_install): CA-less options; there is no `--no-ca`
- Red Hat Bugzilla, [1437953](https://bugzilla.redhat.com/show_bug.cgi?id=1437953): CA-less install requires `--pkinit-cert-file` or `--no-pkinit`
- [ipa-server-install(1)](https://www.mankier.com/1/ipa-server-install): `--ca-subject`, `--subject-base`, `--random-serial-numbers` and their defaults
- Red Hat, [Updating DNS records systematically when using external DNS](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/8/html/configuring_and_managing_identity_management/updating-dns-records-systematically-when-using-external-dns_configuring-and-managing-idm): `dns-update-system-records --dry-run --out`
- Red Hat, [Port requirements for IdM](https://docs.redhat.com/ko/documentation/red_hat_enterprise_linux/10/html/installing_identity_management/port-requirements-for-idm): the `freeipa-4` firewalld service and ports
- Red Hat, [Preparing for data loss with IdM backups (RHEL 9)](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/preparing_for_disaster_recovery_with_identity_management/preparing-for-data-loss-with-idm-backups_preparing-for-disaster-recovery): full backups are offline; `--data --online`
- Sylva project, [merge request 8055](https://gitlab.com/sylva-projects/sylva-core/-/merge_requests/8055): `curlimages/curl` runs as the non-numeric `curl_user` (UID 100, GID 101)
- Kubernetes, [Ingress NGINX Retirement: What You Need to Know](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/) and the [Steering/SRC statement](https://www.kubernetes.io/blog/2026/01/29/ingress-nginx-statement/)
- Keycloak, [Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore): `truststore-paths`; `tls-hostname-verifier` does not apply to LDAP
- PyPI, [jupyterhub-ldapauthenticator 2.0.1](https://pypi.org/project/jupyterhub-ldapauthenticator/2.0.1): `tls_strategy` and `tls_kwargs`
- FreeIPA, [ACME design](https://www.freeipa.org/page/V4/ACME); Red Hat Developer, [Automatic certificate issuing with IdM and cert-manager](https://developers.redhat.com/articles/2024/12/17/automatic-certificate-issuing-idm-and-cert-manager-operator-openshift): ACME endpoint and `caBundle`
