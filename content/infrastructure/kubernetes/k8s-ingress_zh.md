---
title: "III-C-11 Kubernetes Ingress"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_ingress_zh
---

[[k8s-ingress_en|III-C-11 English]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_zh|III-C-01 Kubernetes 与 Docker 总览]]

**Ingress** 是网页流量进入集群的大门。它查看请求要访问的网址，包括主机名（`shop.example.com`）和路径（`/cart`），然后把请求送到里面对应的 Service。

这一篇包含一个带 HTTPS（TLS）的完整示例。Ingress 背后的 Service 见 [[k8s-services-and-networkpolicy_zh|III-C-10 Service 与 NetworkPolicy]]；为示例主机制作证书见 [[linux-tls-certificates-in-practice_zh#2. 本地开发：自签名证书|VI-B-02 TLS 证书 §2]]，使用 FreeIPA CA 签发的证书见 [[kubernetes-workload-certificates_zh|VI-F-02 工作负载证书]]。

## 1. Ingress 与它的控制器

Ingress 只是把路由规则写下来。得有东西去执行它们：一个单独的程序，叫 **Ingress 控制器**（Ingress controller）。没有控制器，这些规则什么也不做。

```mermaid
flowchart LR
  CL["客户端<br/>https://webapp.example.test/"] -->|"DNS 或 hosts 条目 → 控制器地址"| IC["Ingress 控制器<br/>（用 webapp-tls-secret 终止 TLS）"]
  IC -->|"主机 + 路径规则"| SVC["Service webapp-service :80"]
  SVC -->|"targetPort http"| P["Pod app=webapp"]
```

请选一个仍在维护的控制器，并按它的作者推荐的方式安装。许多较早的教程安装的是社区版 **Ingress NGINX** 控制器（例如 `v1.10.0`），但这个项目已在 2026 年 3 月停止维护。Ingress 本身仍然是 Kubernetes 的一部分；退役的只是那一个控制器。参见 [Kubernetes 的退役声明](https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/)。

## 2. 前提条件

1. 安装一个仍在维护的 Ingress 控制器，让集群外面能访问到它。
2. 用 `kubectl get ingressclass` 找到它的类名（IngressClass），把下文的 `example-class` 换成它。
3. 创建 `ingress-demo` 命名空间，以及一个装着 `webapp.example.test` 证书的 TLS Secret。
4. 通过 DNS 或 hosts 文件里的一行（[[ubuntu-dns-resolver-configuration_zh#2. 配置文件|IV-I-02 /etc/hosts]]），让这个名字指向控制器的地址。

```bash
kubectl create namespace ingress-demo
kubectl -n ingress-demo create secret tls webapp-tls-secret \
  --cert=/path/to/tls.crt --key=/path/to/tls.key
```

## 3. 应用清单

把下面的内容保存为 `ingress-demo.yaml`，填上你的类名，再应用它。控制器本身的安装、它的权限（RBAC）和它自己的设置，来自控制器的安装包，而不是这个文件。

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

## 4. 应用并测试

```bash
kubectl apply -f ingress-demo.yaml
kubectl -n ingress-demo rollout status deployment/webapp
kubectl -n ingress-demo get ingress,service,pods
curl --cacert /path/to/ca.crt https://webapp.example.test/
```

- TLS Secret 和 Ingress 背后的 Service 必须和 Ingress 在同一个命名空间里。
- 对根路径 `/`，你不需要任何控制器特有的设置来改写地址。

参见 [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)。
