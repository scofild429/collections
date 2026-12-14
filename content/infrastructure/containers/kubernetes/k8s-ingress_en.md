---
title: "III.C.11 Kubernetes Ingress"
permalink: notes/kubernetes_and_docker/k8s_ingress_en
---

[[k8s-ingress_zh|III.C.11 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

Routing HTTP and HTTPS from outside the cluster to Services by host name and path, with a complete TLS example. The Service behind the Ingress is explained in [[k8s-services-and-networkpolicy_en|III.C.10 Services and NetworkPolicy]]; making a certificate for the example host is in [[linux-tls-certificates-in-practice_en#2. Local development: self-signed certificate|VI.B.02 TLS Certificates §2]], and certificates from the FreeIPA CA in [[kubernetes-workload-certificates_en|VI.F.02 Workload Certificates]].

## 1. Ingress and its controller

An Ingress defines HTTP/HTTPS routing rules; a compatible **controller** must implement them.

```mermaid
flowchart LR
  CL["Client<br/>https://webapp.example.test/"] -->|"DNS or hosts entry → controller address"| IC["Ingress controller<br/>(terminates TLS with webapp-tls-secret)"]
  IC -->|"host + path rule"| SVC["Service webapp-service :80"]
  SVC -->|"targetPort http"| P["Pods app=webapp"]
```

The original notes manually installed community Ingress NGINX `v1.10.0` with incomplete controller setup. That controller project retired in March 2026. Use a maintained controller and its supported installation process; the Ingress API itself is distinct from that retired implementation. See the [Kubernetes retirement statement](https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/).

## 2. Prerequisites

1. Install a maintained Ingress controller and expose it so clients can reach it.
2. Find its IngressClass with `kubectl get ingressclass`; replace `example-class` below.
3. Create the `ingress-demo` namespace and a TLS Secret containing a certificate for `webapp.example.test`.
4. Resolve that hostname to the controller's reachable address, through DNS or a local hosts entry ([[ubuntu-dns-resolver-configuration_en#2. Configuration files|IV.H.02 /etc/hosts]]).

```bash
kubectl create namespace ingress-demo
kubectl -n ingress-demo create secret tls webapp-tls-secret \
  --cert=/path/to/tls.crt --key=/path/to/tls.key
```

## 3. Application manifest

Save the following as `ingress-demo.yaml` and apply it after replacing the class. Controller installation, RBAC, and controller-specific configuration belong to the selected controller's supported deployment package.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: webapp-html
  namespace: ingress-demo
data:
  index.html: |
    <html><body><h1>Hello from WebApp!</h1></body></html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: webapp
  namespace: ingress-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: webapp
  template:
    metadata:
      labels:
        app: webapp
    spec:
      containers:
        - name: nginx
          image: nginx:alpine
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: html
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: html
          configMap:
            name: webapp-html
---
apiVersion: v1
kind: Service
metadata:
  name: webapp-service
  namespace: ingress-demo
spec:
  selector:
    app: webapp
  ports:
    - port: 80
      targetPort: http
---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: webapp-ingress
  namespace: ingress-demo
spec:
  ingressClassName: example-class
  tls:
    - hosts:
        - webapp.example.test
      secretName: webapp-tls-secret
  rules:
    - host: webapp.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: webapp-service
                port:
                  number: 80
```

## 4. Apply and test

```bash
kubectl apply -f ingress-demo.yaml
kubectl -n ingress-demo rollout status deployment/webapp
kubectl -n ingress-demo get ingress,service,pods
curl --cacert /path/to/ca.crt https://webapp.example.test/
```

- The TLS Secret and the backend Service must be in the Ingress's namespace.
- A root path does not require a controller-specific rewrite annotation.

See [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/).
