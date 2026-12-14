---
title: "Unix identity across systems"
---

Trace how Linux resolves a user and checks a login. Then follow the same UID and GID from a Kubernetes Pod or Slurm job to CephFS.

1. [[linux-identity-sssd-nss-pam_en|Linux Identity: SSSD, NSS and PAM]] — the Linux counterpart, the client side of FreeIPA.
2. [[identity-across-kubernetes-hpc-cephfs_en|Identity Across Kubernetes, HPC and CephFS]] — how both paths become one UID/GID across Kubernetes, Slurm and CephFS.

## Related

See [[freeipa-users-groups-and-policy_en|the domain’s users and policies]] and [[cephfs-mounting-and-permissions_en|permissions on a CephFS mount]].
