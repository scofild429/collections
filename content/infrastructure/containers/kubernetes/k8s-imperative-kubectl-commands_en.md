---
title: "III.C.04 Imperative kubectl and Dry Runs"
permalink: notes/kubernetes_and_docker/k8s_imperative_kubectl_commands_en
---

[[k8s-imperative-kubectl-commands_zh|III.C.04 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

Using `kubectl create`, `expose` and dry runs to generate manifests instead of writing them by hand, and the port flags that are easy to mix up. What the Service port fields mean is in [[k8s-services-and-networkpolicy_en#2. port, targetPort and containerPort|III.C.10 Services §2]].

## 1. Client versus server dry run

| Flag | What happens |
|---|---|
| `--dry-run=client -o yaml` | Generates a manifest without creating the object; not full server-side validation |
| `--dry-run=server` | Submits a dry-run request for API validation and admission processing, without persistence |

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

`kubectl expose deployment` reads an existing Deployment even with client dry run, which is why the Deployment is applied first. In this example, traffic to Service port 9090 reaches the application's listener on port 5678.

## 3. Port flags of kubectl run, create and expose

| Flag | Declares |
|---|---|
| `kubectl run --port`, `kubectl create deployment --port` | A container port |
| `kubectl expose --port` | The Service port |
| `kubectl expose --target-port` | The backend port. Its default is the Service port, not necessarily the declared container port, so specify it when the ports differ. |

See [`kubectl expose`](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_expose/).

## 4. Choosing a NodePort

`kubectl expose` supports `--type=NodePort` but has no flag to choose the specific node port. Set `spec.ports[].nodePort` in a manifest, or generate a Service with:

```bash
kubectl create service nodeport backend-nodeport \
  --tcp=9090:5678 --node-port=30090 \
  --dry-run=client -o yaml
```

Review the generated selector and change it to `app: backend-deploy` if it should target the Deployment from §2.
