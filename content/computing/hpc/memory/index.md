---
title: "II.B.00 Node memory"
cssclasses: [reading-index]
---

Map the cores, sockets and hardware threads in one node. Then trace the cost of fetching a local or remote memory page and keeping cached copies consistent.

- **[[hpc-node-hardware-hierarchy_en|II.B.01 Node Hardware Hierarchy]]** — Locate a hardware thread inside a core, socket, node and cluster.
- **[[hpc-numa-and-cache-coherence_en|II.B.02 NUMA and Cache Coherence]]** — Compare local and remote memory access, trace cache coherence and place threads and pages on Linux. Apply these placement choices to [[computing/hpc/parallel-programming/index|II.C.00 OpenMP threads and MPI ranks]].
