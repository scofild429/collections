---
title: "III.C.13 Kubernetes Volumes and Persistent Storage"
permalink: notes/kubernetes_and_docker/k8s_volumes_and_persistent_storage_en
---

[[k8s-volumes-and-persistent-storage_zh|III.C.13 中文版]] · [[infrastructure/containers/kubernetes/index|III.C.00 Kubernetes]] · [[kubernetes-and-docker-overview_en|III.C.01 Kubernetes and Docker Overview]]

Storage for Pods, from scratch space that dies with the Pod (`emptyDir`) to persistent volumes bound through claims, with a `hostPath` lab example. Volumes that carry configuration (ConfigMaps, Secrets, the Downward API) are in [[k8s-configmaps-secrets-and-downward-api_en|III.C.12 ConfigMaps, Secrets and the Downward API]].

## 1. emptyDir

`emptyDir` provides temporary Pod-scoped storage.

- It survives container restarts but is deleted when the Pod is removed from its node.
- Containers mounting the same volume see the same files.
- A memory-backed `emptyDir` (`medium: Memory`) consumes memory.

See [volumes](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir).

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: emptydir-example
spec:
  containers:
    - name: writer
      image: busybox:stable
      command: [sh, -c, "echo shared-data > /data/message; sleep 3600"]
      volumeMounts:
        - name: temp-storage
          mountPath: /data
    - name: reader
      image: busybox:stable
      command: [sh, -c, "sleep 3600"]
      volumeMounts:
        - name: temp-storage
          mountPath: /data
  volumes:
    - name: temp-storage
      emptyDir: {}
```

## 2. PersistentVolumes, claims and StorageClasses

| Object | Scope | Purpose |
|---|---|---|
| PersistentVolume (PV) | Cluster | Represents provisioned storage and its capabilities |
| PersistentVolumeClaim (PVC) | Namespace | Requests capacity and access characteristics; binds to a PV |
| StorageClass | Cluster | Defines provisioning behavior and parameters |
| Pod volume | Pod | References a PVC or another volume source for containers to mount |

```mermaid
flowchart LR
  POD["Pod volume<br/>persistentVolumeClaim.claimName"] --> PVC["PVC<br/>size, access modes, class"]
  PVC -->|"binds to a compatible"| PV["PV"]
  SC["StorageClass"] -->|"dynamic provisioning creates"| PV
  ADM["Administrator"] -->|"static provisioning creates"| PV
```

- A StorageClass does not replace PVs: dynamic provisioning **creates** PVs for PVCs.
- Binding considers storage class, capacity, access modes, volume mode, and other constraints. `volumeName` requests a particular PV but does not bypass compatibility checks.
- Key fields: `spec.capacity.storage` and `spec.persistentVolumeReclaimPolicy` on a PV; `spec.resources.requests.storage` on a PVC.
- `Retain` preserves storage for manual reclamation; `Delete` requests deletion of the volume and backing storage when supported by the provisioner.
- A real dynamic provisioner, Ceph CSI with CephFS and RBD StorageClasses, is in [[ceph-csi-on-kubernetes_en|III.E.14 Ceph CSI on Kubernetes]].
- Protection finalizers defer deletion of in-use PVCs or bound PVs. Stop consumers before deleting their storage.

See [persistent volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

## 3. Lab: hostPath volume bound to a claim

`hostPath` mounts a path from a particular node. Pods on different nodes do not share its data. It exposes host files and is appropriate here only as a local lab example; in production, use storage appropriate to your availability and security requirements.

This example explicitly places the consumer on the node holding the data (the node label mechanism is in [[k8s-scheduling-and-node-placement_en#4. nodeSelector|III.C.08 Scheduling §4]]); replace the hostname in both places with an actual node label value. `manual` is an arbitrary matching class name for this statically provisioned example.

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: log-volume
spec:
  capacity:
    storage: 1Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: manual
  hostPath:
    path: /opt/volume/nginx
    type: DirectoryOrCreate
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values: [my-second-cluster-worker]
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: my-pvc
spec:
  storageClassName: manual
  volumeName: log-volume
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: volume-demo
spec:
  nodeSelector:
    kubernetes.io/hostname: my-second-cluster-worker
  containers:
    - name: nginx
      image: nginx:alpine
      volumeMounts:
        - name: web-data
          mountPath: /usr/share/nginx/html
  volumes:
    - name: web-data
      persistentVolumeClaim:
        claimName: my-pvc
```

- The directory must contain an `index.html` if you want NGINX to serve a page.
- `ReadWriteOnce` means writable from one **node**, not necessarily from only one Pod.
- The capacity declaration does not impose a host-directory disk quota.

## 4. Mounting hostPath directly

To mount a host path without a PVC, replace the Pod's volume source with this fragment:

```yaml
volumes:
  - name: web-data
    hostPath:
      path: /opt/volume/nginx
      type: DirectoryOrCreate
```

The correct keys are `mountPath` and `claimName`, not `path` under `volumeMounts` or `chainName` under `persistentVolumeClaim`.
