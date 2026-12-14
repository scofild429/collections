---
title: "VI.I.00 Unix identity across systems"
cssclasses: [reading-index]
---

Trace how Linux resolves a user and checks a login. Then follow the same UID and GID from a Kubernetes Pod or Slurm job to CephFS.

- **[[linux-identity-sssd-nss-pam_en|VI.I.01 Linux Identity: SSSD, NSS and PAM]]** — Trace the Linux side of a FreeIPA login through SSSD, NSS and PAM. Look up [[freeipa-users-groups-and-policy_en|VI.E.06 the domain’s users and policies]].
- **[VI.I.02 Identity workflow (SVG)](identity_workflow_a3.svg)** — Follow a user through authentication and account lookup before checking file access.
- **[[identity-across-kubernetes-hpc-cephfs_en|VI.I.03 Identity Across Kubernetes, HPC and CephFS]]** — Follow a Kubernetes Pod and a Slurm job to CephFS and compare the UID and GID each presents. Check [[cephfs-mounting-and-permissions_en|III.E.11 permissions on a CephFS mount]].
