---
title: "III.C.12 Kubernetes ConfigMaps, Secrets and the Downward API"
permalink: notes/kubernetes_and_docker/k8s_configmaps_secrets_and_downward_api_en
---

[[k8s-configmaps-secrets-and-downward-api_zh|III.C.12 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

How to hand configuration to containers as environment variables or files: ConfigMaps for ordinary settings, Secrets for confidential ones, and the Downward API for the Pod's own metadata. Also what happens to a running Pod when the configuration changes. Other volume types are in [[k8s-volumes-and-persistent-storage_en|III.C.13 Volumes and Persistent Storage]].

## 1. ConfigMaps

ConfigMaps hold non-confidential configuration. This example injects two environment variables and mounts one HTML file through a directory volume.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: frontend-cm
data:
  APP: frontend
  ENVIRONMENT: production
  index.html: |
    <!DOCTYPE html>
    <html>
      <head><title>Welcome</title></head>
      <body><h1>Hello from Kubernetes!</h1></body>
    </html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend-deploy
spec:
  replicas: 3
  selector:
    matchLabels:
      app: frontend
  template:
    metadata:
      labels:
        app: frontend
    spec:
      containers:
        - name: frontend-container
          image: nginx:alpine
          env:
            - name: APP
              valueFrom:
                configMapKeyRef:
                  name: frontend-cm
                  key: APP
            - name: ENVIRONMENT
              valueFrom:
                configMapKeyRef:
                  name: frontend-cm
                  key: ENVIRONMENT
          volumeMounts:
            - name: html-volume
              mountPath: /usr/share/nginx/html
              readOnly: true
      volumes:
        - name: html-volume
          configMap:
            name: frontend-cm
            items:
              - key: index.html
                path: index.html
```

## 2. Mounting a single file with subPath

The directory mount in §1 hides pre-existing files in the image at that directory. To mount just one file while keeping the other files, replace the container's `volumeMounts` with:

```yaml
volumeMounts:
  - name: html-volume
    mountPath: /usr/share/nginx/html/index.html
    subPath: index.html
    readOnly: true
```

A `subPath` mount does not receive updates (§4).

## 3. Secrets

Secrets hold confidential data and can also be consumed through environment variables or volumes. They are distinct API objects: use `secretKeyRef` or a `secret` volume source.

Base64 encoding is not encryption; configure suitable access control and encryption at rest. See [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/). A TLS Secret is created in [[k8s-ingress_en#2. Prerequisites|III.C.11 Ingress §2]].

## 4. When a ConfigMap or Secret changes

| Consumption method | Behavior after ConfigMap/Secret changes |
|---|---|
| Environment variables | Existing process values do not change; replace the Pod to pick up updates |
| Normal volume projection | Updates propagate eventually; the application must reread or reload files |
| `subPath` mount | Does not receive automatic projected updates |

See [ConfigMap consumption and updates](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 5. Downward API

The Downward API exposes selected Pod metadata and resource fields as environment variables or mounted files. It is not a channel for collecting another container's live application metrics. See [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

Container fragment:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
```
