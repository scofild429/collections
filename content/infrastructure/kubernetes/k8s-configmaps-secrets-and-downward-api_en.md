---
title: "III-C-12 ConfigMaps, Secrets"
permalink: notes/kubernetes_and_docker/k8s_configmaps_secrets_and_downward_api_en
---

[[k8s-configmaps-secrets-and-downward-api_zh|III-C-12 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

Programs need settings: a database address, a greeting, a password. Kubernetes lets you keep those settings outside the container image and hand them in when the container starts, either as **environment variables** (named values the program can read) or as files.

This page covers **ConfigMaps** for ordinary settings, **Secrets** for private ones and the **Downward API**, which tells a Pod facts about itself, such as its own name. It also explains what happens to a running Pod when the settings change. Other volume types are in [[k8s-volumes-and-persistent-storage_en|III-C-13 Volumes and Persistent Storage]].

## 1. ConfigMaps

A ConfigMap holds settings that don't need to be kept secret. This example passes in two environment variables and places one HTML file into a folder inside the container (by **mounting** it as a volume).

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

Mounting onto a folder, as in §1, hides whatever files the image already had in that folder. To place just one file and keep the others, replace the container's `volumeMounts` with:

```yaml
volumeMounts:
  - name: html-volume
    mountPath: /usr/share/nginx/html/index.html
    subPath: index.html
    readOnly: true
```

The catch: a `subPath` mount never sees later changes (§4).

## 3. Secrets

Secrets hold private data such as passwords and keys. Like ConfigMaps, they can be passed in as environment variables or files. They're a separate kind of object, though, so you refer to them with `secretKeyRef` or a `secret` volume.

Secrets are stored in **Base64**, which only disguises the text; anyone can turn it back. It's not encryption. So also limit who may read Secrets, and switch on encryption for the stored data. See [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/). A TLS Secret is created in [[k8s-ingress_en#2. Prerequisites|III-C-11 Ingress §2]].

## 4. When a ConfigMap or Secret changes

| Consumption method | Behavior after ConfigMap/Secret changes |
|---|---|
| Environment variables | The running program keeps the old values; replace the Pod to get the new ones |
| Normal volume (files) | The files update after a short delay; the program has to read them again |
| `subPath` mount | Never updates by itself |

See [ConfigMap consumption and updates](https://kubernetes.io/docs/concepts/configuration/configmap/).

## 5. Downward API

The Downward API gives a container some facts about its own Pod, such as its name, labels or memory limit, as environment variables or files. It can't be used to read live figures from another container's program. See [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

Part of a container definition:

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
