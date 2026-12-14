---
title: "II.B.02 NUMA and Cache Coherence"
permalink: notes/hpc/hpc_numa_and_cache_coherence_en
---

[[hpc-numa-and-cache-coherence_zh|II.B.02 中文版]] · [[computing/hpc/memory/index|II.B.00 Node memory]] · [[hpc-overview_en|II.A.01 HPC Overview]]

Where a core's data physically lives, why some memory is slower to reach than other memory, how caches stay consistent, and how to place threads and pages on Linux. The layers named here (socket, core, SMT) are defined in [[hpc-node-hardware-hierarchy_en|II.B.01 Node Hardware Hierarchy]]; why bandwidth matters so much is in [[hpc-peak-flops-and-roofline_en#4. Roofline: will the program reach the peak?|II.A.03 the roofline model]].

## 1. UMA: Uniform Memory Access

Every core sees roughly the **same latency and bandwidth** to all of memory. Classic single-bus symmetric multiprocessors were UMA.

Don't confuse UMA with "unified memory" (CPU and GPU sharing one memory pool, as in Apple silicon or CUDA Unified Memory): that is a different idea.

## 2. NUMA: Non-Uniform Memory Access

Memory is split into **locality domains** (NUMA nodes). Access to the local node is faster than access to a remote one. See [Linux NUMA documentation](https://docs.kernel.org/mm/numa.html).

```mermaid
flowchart LR
  subgraph S0["Socket 0 = NUMA node 0"]
    C0["Cores + caches"] --- M0["Memory controllers"] --- D0["Local DRAM"]
  end
  subgraph S1["Socket 1 = NUMA node 1"]
    C1["Cores + caches"] --- M1["Memory controllers"] --- D1["Local DRAM"]
  end
  C0 <-->|"socket interconnect (UPI / Infinity Fabric): remote access"| C1
```

- In a typical two-socket server, each socket has its own memory controllers and DRAM. A remote access travels over the socket interconnect (Intel UPI, AMD Infinity Fabric). The hardware handles this; no software on the other CPU has to forward the data, and the line may even come from another core's cache instead of DRAM.
- **One socket is not always one NUMA node.** Intel *Sub-NUMA Clustering* and AMD EPYC *NPS2/NPS4* split one socket into several nodes.
- Conversely, **memory-only NUMA nodes** (no CPUs) appear for CXL-attached memory or HBM in flat mode.

## 3. Cache coherence and false sharing

Cache coherence keeps every core's view of a cache line consistent. In the common invalidation-based protocols (MESI and variants), a write **invalidates** other cores' copies; they re-fetch the line when they next read it.

Two practical consequences:

| Consequence | Detail |
|---|---|
| **False sharing** | Coherence works on whole cache lines (typically 64 bytes). If two threads write *different* variables that sit in the same line, the line ping-pongs between their caches and performance collapses. Fix it by padding or aligning per-thread data to the line size. |
| Coherence is **not synchronization** | It does not make a sequence of operations atomic or ordered; use atomics, locks, and the language's memory model for that (see [[c-posix-threads_en\|V.A.04 POSIX Threads]]). |

## 4. Working with NUMA in practice

1. **Keep threads near their data.** Under Linux's default policy a page is placed on the NUMA node of the thread that first writes it (**first touch**). So initialize data in parallel, with the same threads that later use it. See [Linux NUMA memory policy](https://docs.kernel.org/admin-guide/mm/numa_memory_policy.html).
2. **Pin threads.** If threads migrate after first touch, their data becomes remote. Pinning without matching memory placement does not help either.
3. **Inspect the real topology** instead of assuming it:

```bash
lscpu                                # sockets, cores, threads, caches, NUMA nodes
lscpu -e=CPU,CORE,SOCKET,NODE        # which logical CPU belongs where
numactl --hardware                   # nodes, their memory, and the distance matrix
numastat                             # per-node allocation hits/misses
```

`numactl` and `numastat` come from the `numactl` package. To control placement:

```bash
numactl --cpunodebind=0 --membind=0 ./app    # run on node 0 using only node-0 memory
numactl --interleave=all ./app               # spread pages across nodes (for bandwidth-bound shared data)

# OpenMP: one thread per core, packed close together
export OMP_PLACES=cores OMP_PROC_BIND=close
```

See [`numactl(8)`](https://man7.org/linux/man-pages/man8/numactl.8.html). Pinning for a hybrid MPI + OpenMP job under Slurm is shown in [[hpc-openmp-and-mpi_en#2. Hybrid MPI + OpenMP on Slurm|II.C.01 OpenMP and MPI §2]].
