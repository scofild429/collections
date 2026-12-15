---
title: "III-C-10 Service Networking"
permalink: notes/kubernetes_and_docker/k8s_services_and_networkpolicy_en
---

[[k8s-services-and-networkpolicy_zh|III-C-10 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

Pods come and go, and each new one gets a new address. A **Service** solves this: it gives a changing group of Pods one fixed address, like a company switchboard number that reaches whoever is on duty. This page explains Services, what the three port fields mean and how a **NetworkPolicy** limits which Pods may talk to which. HTTP routing from outside the cluster is in [[k8s-ingress_en|III-C-11 Ingress]]; generating Services from the command line is in [[k8s-imperative-kubectl-commands_en|III-C-04 Imperative kubectl]].

## 1. Services

A Service stands in front of a set of destinations, usually the Pods picked by a [[k8s-labels-selectors-and-annotations_en#2. Selectors|III-C-03 label selector]]. Most Services get a fixed internal IP address and a DNS name. The exceptions are headless Services (`clusterIP: None`) and `ExternalName`. How traffic is shared between the Pods depends on the setup; it isn't always perfectly even. See [Services](https://kubernetes.io/docs/concepts/services-networking/service/).

| Type | Purpose |
|---|---|
| `ClusterIP` | The default; an address reachable only inside the cluster |
| `NodePort` | Opens a port on the machines, usually between 30000 and 32767 |
| `LoadBalancer` | Asks the cloud or another provider for a load balancer in front |
| `ExternalName` | Just a DNS nickname for an outside name; it doesn't pass traffic on or get its own address |

## 2. port, targetPort and containerPort

```mermaid
flowchart LR
  C["Client in the cluster"] -->|"Service IP : port (e.g. 9090)"| S["Service"]
  S -->|"targetPort (e.g. 5678)"| P["Pod: process listening on 5678"]
  P -.-|"containerPort 5678: documentation / name only"| P
```

| Field | Meaning |
|---|---|
| `port` | The port the Service listens on |
| `targetPort` | The port on the Pod that traffic is sent to (a number, or the name of a container port) |
| `containerPort` | Notes a port in the Pod definition and can give it a name; it doesn't make anything listen or open a port on the machine |

The three numbers don't have to be the same. A worked example with different numbers is in [[k8s-imperative-kubectl-commands_en#2. Generate and apply a Deployment and Service|III-C-04 Imperative kubectl §2]].

## 3. NetworkPolicy

A NetworkPolicy is a firewall rule for Pods. It picks Pods in its namespace and says which incoming (**ingress**) and outgoing (**egress**) traffic is allowed.

- It only works if the cluster's network plugin supports it; otherwise it's silently ignored.
- If no policy covers a Pod in a direction, all traffic in that direction is allowed.
- When several policies apply, everything any of them allows is allowed.

See [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Example: block all incoming traffic to every Pod in the current namespace, unless another policy allows it.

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
