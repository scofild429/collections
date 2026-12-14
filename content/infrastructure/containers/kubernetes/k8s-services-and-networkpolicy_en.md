---
title: "III.C.10 Kubernetes Services and NetworkPolicy"
permalink: notes/kubernetes_and_docker/k8s_services_and_networkpolicy_en
---

[[k8s-services-and-networkpolicy_zh|III.C.10 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

How a Service gives a changing set of Pods one stable address, what the three port fields mean, and how NetworkPolicy restricts traffic between Pods. HTTP routing from outside the cluster is in [[k8s-ingress_en|III.C.11 Ingress]]; generating Services from the command line is in [[k8s-imperative-kubectl-commands_en|III.C.04 Imperative kubectl]].

## 1. Services

A Service provides a stable abstraction over endpoints, often Pods selected by [[k8s-labels-selectors-and-annotations_en#2. Selectors|III.C.03 label selector]]. Most Services have a stable virtual IP and DNS name; headless Services (`clusterIP: None`) and `ExternalName` are exceptions. Traffic distribution depends on the implementation and policies; it is not necessarily perfectly even. See [Services](https://kubernetes.io/docs/concepts/services-networking/service/).

| Type | Purpose |
|---|---|
| `ClusterIP` | Default; exposes a cluster-internal virtual IP |
| `NodePort` | Exposes a port on nodes, usually in the range 30000–32767 |
| `LoadBalancer` | Requests a load balancer from a supporting implementation |
| `ExternalName` | Returns a DNS alias; does not proxy traffic or allocate a virtual IP |

## 2. port, targetPort and containerPort

```mermaid
flowchart LR
  C["Client in the cluster"] -->|"Service IP : port (e.g. 9090)"| S["Service"]
  S -->|"targetPort (e.g. 5678)"| P["Pod: process listening on 5678"]
  P -.-|"containerPort 5678: documentation / name only"| P
```

| Field | Meaning |
|---|---|
| `port` | The Service's listening port |
| `targetPort` | The backend port traffic is sent to (a number or a named container port) |
| `containerPort` | Documents a port in the Pod spec and can name it; it does not start a listener or publish a host port |

These numbers do not all need to match. A worked example with different numbers is in [[k8s-imperative-kubectl-commands_en#2. Generate and apply a Deployment and Service|III.C.04 Imperative kubectl §2]].

## 3. NetworkPolicy

A NetworkPolicy selects Pods in its namespace and defines allowed ingress and/or egress.

- Enforcement requires a compatible network plugin.
- Without policies isolating a Pod in a given direction, traffic in that direction is allowed by default.
- Applicable allow rules are additive.

See [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Example: deny inbound traffic to all Pods in the current namespace unless another policy allows it.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
spec:
  podSelector: {}
  policyTypes:
    - Ingress
```
