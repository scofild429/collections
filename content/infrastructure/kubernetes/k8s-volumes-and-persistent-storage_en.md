---
title: "III-C-13 Volumes and Storage"
permalink: notes/kubernetes_and_docker/k8s_volumes_and_persistent_storage_en
---

[[k8s-volumes-and-persistent-storage_zh|III-C-13 中文版]] · [[infrastructure/kubernetes/index|III-C Kubernetes]] · [[kubernetes-and-docker-overview_en|III-C-01 Kubernetes and Docker Overview]]

Anything a container writes to its own files is lost when the container is replaced. **Volumes** are folders that live outside the container. This page goes from scratch space that disappears with the Pod (`emptyDir`) to **persistent volumes**, storage that outlives Pods and that Pods ask for through a **claim**. It ends with a lab that uses a folder on one machine (`hostPath`). Volumes that carry configuration (ConfigMaps, Secrets, the Downward API) are in [[k8s-configmaps-secrets-and-downward-api_en|III-C-12 ConfigMaps, Secrets and the Downward API]].

## 1. emptyDir

`emptyDir` is a temporary folder that belongs to one Pod.

- It survives a container restarting, but is deleted when the Pod is removed from its machine.
- All containers in the Pod that mount it see the same files, so they can use it to share data.
- With `medium: Memory`, it's kept in memory instead of on disk, and counts against the Pod's memory.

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
| PersistentVolume (PV) | Whole cluster | A piece of real storage that's been set up, and what it can do |
| PersistentVolumeClaim (PVC) | One namespace | A request for storage ("10 GiB, writable"); gets matched (**bound**) to a PV |
| StorageClass | Whole cluster | A recipe for creating storage on demand, with its settings |
| Pod volume | One Pod | Points to a PVC (or other source) that containers can mount |

```mermaid
flowchart LR
  POD["Pod volume<br/>persistentVolumeClaim.claimName"] --> PVC["PVC<br/>size, access modes, class"]
  PVC -->|"binds to a compatible"| PV["PV"]
  SC["StorageClass"] -->|"dynamic provisioning creates"| PV
  ADM["Administrator"] -->|"static provisioning creates"| PV
```

- A StorageClass doesn't replace PVs. It **creates** PVs automatically when PVCs ask for them (**dynamic provisioning**).
- Matching a claim to a volume takes into account the storage class, size, access modes, volume mode and other conditions. `volumeName` asks for one particular PV, but it still has to fit.
- The important fields: `spec.capacity.storage` and `spec.persistentVolumeReclaimPolicy` on a PV; `spec.resources.requests.storage` on a PVC.
- `Retain` keeps the storage after the claim is deleted, for you to clean up by hand. `Delete` asks for the volume and the storage behind it to be deleted, if the provisioner supports that.
- A real dynamic provisioner, Ceph CSI with CephFS and RBD StorageClasses, is in [[ceph-csi-on-kubernetes_en|III-E-14 Ceph CSI on Kubernetes]].
- Kubernetes won't actually delete a PVC that a Pod is still using, or a PV that's still bound; it waits (protection **finalizers**). Stop whatever uses the storage before deleting it.

See [persistent volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/).

## 3. Lab: hostPath volume bound to a claim

`hostPath` mounts a folder from one particular machine. Pods on other machines see a different (or empty) folder, not this data. It also gives the Pod access to the machine's own files. So use it only for a lab like this one; for real use, pick storage that meets your needs for uptime and security.

This example makes sure the Pod runs on the machine that holds the data (how node labels work is in [[k8s-scheduling-and-node-placement_en#4. nodeSelector|III-C-08 Scheduling §4]]). Replace the hostname in both places with one of your real node names. `manual` is just a made-up class name that ties the PV and the PVC together, since this PV is created by hand.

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

- Put an `index.html` in the folder if you want NGINX to show a page.
- `ReadWriteOnce` means writable from one **machine**, not necessarily by only one Pod.
- The size you declare doesn't actually limit how much can be written to the folder.

## 4. Mounting hostPath directly

To mount a machine's folder without a PVC, replace the Pod's volume source with this:

```yaml
volumes:
  - name: web-data
    hostPath:
      path: /opt/volume/nginx
      type: DirectoryOrCreate
```

The correct names are `mountPath` and `claimName`. Watch for two easy typos: `path` under `volumeMounts`, and `chainName` under `persistentVolumeClaim`.
