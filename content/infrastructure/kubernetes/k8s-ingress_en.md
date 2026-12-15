---
title: "III-C-11 Kubernetes Ingress"
permalink: notes/kubernetes_and_docker/k8s_ingress_en
---

[[k8s-ingress_zh|III-C-11 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

An **Ingress** is the front door for web traffic coming into the cluster. It looks at the web address someone asked for, both the host name (`shop.example.com`) and the path (`/cart`), and sends the request to the right Service inside. This page includes a complete example with HTTPS (TLS). The Service behind the Ingress is explained in [[k8s-services-and-networkpolicy_en|III-C-10 Services and NetworkPolicy]]; making a certificate for the example host is in [[linux-tls-certificates-in-practice_en#2. Local development: self-signed certificate|VI-B-02 TLS Certificates §2]], and certificates from the FreeIPA CA in [[kubernetes-workload-certificates_en|VI-F-02 Workload Certificates]].

## 1. Ingress and its controller

An Ingress only writes down the routing rules. Something has to carry them out: a separate program called an **Ingress controller**. Without one, the rules do nothing.

```mermaid
flowchart LR
  CL["Client<br/>https://webapp.example.test/"] -->|"DNS or hosts entry → controller address"| IC["Ingress controller<br/>(terminates TLS with webapp-tls-secret)"]
  IC -->|"host + path rule"| SVC["Service webapp-service :80"]
  SVC -->|"targetPort http"| P["Pods app=webapp"]
```

The original notes installed the community Ingress NGINX `v1.10.0` controller by hand, and the setup was incomplete. That project shut down in March 2026. Use a controller that's still maintained, and install it the way its makers recommend. Ingress itself is still part of Kubernetes; only that one controller was retired. See the [Kubernetes retirement statement](https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/).

## 2. Prerequisites

1. Install a maintained Ingress controller and make it reachable from outside the cluster.
2. Find its class name (IngressClass) with `kubectl get ingressclass`, and use it in place of `example-class` below.
3. Create the `ingress-demo` namespace and a TLS Secret holding a certificate for `webapp.example.test`.
4. Make that name point to the controller's address, through DNS or a line in your hosts file ([[ubuntu-dns-resolver-configuration_en#2. Configuration files|IV-I-02 /etc/hosts]]).

```bash
kubectl create namespace ingress-demo
kubectl -n ingress-demo create secret tls webapp-tls-secret \
  --cert=/path/to/tls.crt --key=/path/to/tls.key
```

## 3. Application manifest

Save the following as `ingress-demo.yaml`, put in your class name and apply it. Installing the controller itself, its permissions (RBAC) and its own settings come from the controller's installation package, not from this file.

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

- The TLS Secret and the Service behind the Ingress must be in the same namespace as the Ingress.
- For the root path `/`, you don't need any controller-specific setting to rewrite the address.

See [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/).
