---
title: "III.C.11 Kubernetes Ingress"
unlisted: true
permalink: notes/kubernetes_and_docker/k8s_ingress_zh
---

[[k8s-ingress_en|III.C.11 English]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_zh|III.C.01 Kubernetes 与 Docker 总览]]

本篇说明如何按主机名和路径，把来自集群外部的 HTTP 和 HTTPS 路由到 Service，并给出一个完整的 TLS 示例。Ingress 背后的 Service 见 [[k8s-services-and-networkpolicy_zh|III.C.10 Service 与 NetworkPolicy]]；为示例主机制作证书见 [[linux-tls-certificates-in-practice_zh#2. 本地开发：自签名证书|VI.B.02 TLS 证书 §2]]，使用 FreeIPA CA 签发的证书见 [[kubernetes-workload-certificates_zh|VI.F.02 工作负载证书]]。

## 1. Ingress 与它的控制器

Ingress 定义 HTTP/HTTPS 路由规则；必须由兼容的**控制器**来实现这些规则。

```mermaid
flowchart LR
  CL["客户端<br/>https://webapp.example.test/"] -->|"DNS 或 hosts 条目 → 控制器地址"| IC["Ingress 控制器<br/>（用 webapp-tls-secret 终止 TLS）"]
  IC -->|"主机 + 路径规则"| SVC["Service webapp-service :80"]
  SVC -->|"targetPort http"| P["Pod app=webapp"]
```

原笔记手动安装了社区版 Ingress NGINX `v1.10.0`，而且控制器的配置并不完整。该控制器项目已于 2026 年 3 月退役。请使用仍在维护的控制器及其受支持的安装方式；Ingress API 本身与那个已退役的实现是两回事。参见 [Kubernetes 的退役声明](https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/)。

## 2. 前提条件

1. 安装一个仍在维护的 Ingress 控制器，并把它暴露出来，让客户端能访问到。
2. 用 `kubectl get ingressclass` 找到它的 IngressClass，替换下文的 `example-class`。
3. 创建 `ingress-demo` 命名空间，以及一个包含 `webapp.example.test` 证书的 TLS Secret。
4. 通过 DNS 或本地 hosts 条目（[[ubuntu-dns-resolver-configuration_zh#2. 配置文件|IV.H.02 /etc/hosts]]），把该主机名解析到控制器可访问的地址。

```bash
kubectl create namespace ingress-demo
kubectl -n ingress-demo create secret tls webapp-tls-secret \
  --cert=/path/to/tls.crt --key=/path/to/tls.key
```

## 3. 应用清单

把下面的内容保存为 `ingress-demo.yaml`，替换 class 之后再应用。控制器的安装、RBAC 和控制器特有的配置，属于所选控制器受支持的部署包。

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

- TLS Secret 和后端 Service 必须与 Ingress 位于同一命名空间。
- 根路径不需要控制器特有的重写注解。

参见 [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/)。
