---
title: "Node memory"
---

Map the cores, sockets and hardware threads in one node. Then trace the cost of fetching a local or remote memory page and keeping cached copies consistent.

1. [[hpc-node-hardware-hierarchy_en|Node Hardware Hierarchy]] — cluster, node, socket, core and hardware thread, and what each name means.
2. [[hpc-numa-and-cache-coherence_en|NUMA and Cache Coherence]] — near and far memory, how caches stay consistent, and placing threads and pages on Linux.

## Related

Apply these placement choices to [[computing/hpc/parallel-programming/index|OpenMP threads and MPI ranks]].
