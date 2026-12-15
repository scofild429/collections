---
title: "III-C-04 Imperative kubectl"
permalink: notes/kubernetes_and_docker/k8s_imperative_kubectl_commands_en
---

[[k8s-imperative-kubectl-commands_zh|III-C-04 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

A **manifest** is a YAML file describing something you want Kubernetes to run. Instead of writing one from scratch, you can have `kubectl create` and its sister command `expose` write it for you with a **dry run**, which shows what would be created without creating it. This page shows how, and sorts out the port options that are easy to mix up. What the Service port fields mean is in [[k8s-services-and-networkpolicy_en#2. port, targetPort and containerPort|III-C-10 Services §2]].

## 1. Client versus server dry run

| Flag | What happens |
|---|---|
| `--dry-run=client -o yaml` | Writes out the manifest on your machine without creating anything; the cluster doesn't check it fully |
| `--dry-run=server` | Sends it to the cluster to be checked by all its rules, but nothing is saved |

## 2. Generate and apply a Deployment and Service

```bash
kubectl create deployment backend-deploy \
  --image=hashicorp/http-echo \
  --replicas=3 \
  --port=5678 \
  --dry-run=client -o yaml > backend-deploy.yaml

# Review and apply the generated Deployment before exposing it.
kubectl apply -f backend-deploy.yaml
kubectl expose deployment backend-deploy \
  --type=ClusterIP \
  --port=9090 \
  --target-port=5678 \
  --name=backend-svc \
  --dry-run=client -o yaml > backend-svc.yaml
kubectl apply --dry-run=server -f backend-svc.yaml
kubectl apply -f backend-svc.yaml
```

`kubectl expose deployment` needs to read the Deployment from the cluster, even in a client dry run. That's why the Deployment is applied first. In this example, traffic sent to the Service on port 9090 reaches the app, which listens on port 5678.

## 3. Port flags of kubectl run, create and expose

| Flag | Declares |
|---|---|
| `kubectl run --port`, `kubectl create deployment --port` | The port the container listens on |
| `kubectl expose --port` | The port the Service listens on |
| `kubectl expose --target-port` | The port traffic is passed on to. If you leave it out, it's the same as the Service port, which may not be the container's port, so set it whenever the two differ. |

See [`kubectl expose`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_expose/).

## 4. Choosing a NodePort

A **NodePort** Service opens the same port on every machine in the cluster. `kubectl expose` can make one with `--type=NodePort`, but it can't choose which port number. Set `spec.ports[].nodePort` in a manifest, or generate a Service with:

```bash
kubectl create service nodeport backend-nodeport \
  --tcp=9090:5678 --node-port=30090 \
  --dry-run=client -o yaml
```

Check the generated selector (the label it uses to find Pods). Change it to `app: backend-deploy` if it should send traffic to the Deployment from §2.
