---
title: "II-A-05 NUMA and Caches"
permalink: notes/hpc/hpc_numa_and_cache_coherence_en
---

[[hpc-numa-and-cache-coherence_zh|II-A-05 中文版]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_en|II-A-01 HPC Overview]]

In a big server, not all memory is equally close to every processor core. Some memory sits right next to a core and some sits by the other processor chip, and the far memory is slower to reach. This page explains where a core's data actually lives, how the cores' private copies of data stay in agreement, and how to keep work and data close together on Linux. The parts named here (socket, core, SMT) are explained in [[hpc-node-hardware-hierarchy_en|II-A-04 Node Hardware Hierarchy]]. Why memory speed matters so much is in [[hpc-peak-flops-and-roofline_en#4. Roofline: will the program reach the peak?|II-A-03 the roofline model]].

## 1. UMA: Uniform Memory Access

In a **UMA** design, every core reaches every part of memory with roughly the **same delay (latency) and the same speed (bandwidth)**. Older multi-processor computers, where all processors shared one connection (bus) to memory, worked like this.

Don't confuse UMA with "unified memory", where the processor and the graphics chip share one pool of memory (as in Apple silicon or CUDA Unified Memory). That's a different idea.

## 2. NUMA: Non-Uniform Memory Access

In a **NUMA** design, memory is split into regions called **NUMA nodes**, each attached to its own group of cores. Reaching your own region (local memory) is faster than reaching another group's region (remote memory). It's like a library with branches: borrowing from your own branch is quick, and fetching a book from another branch takes longer. See [Linux NUMA documentation](https://docs.kernel.org/mm/numa.html).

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

- In a typical server with two processor chips (two sockets), each chip has its own memory controllers and its own memory (DRAM). A remote access travels over the link between the chips (Intel UPI, AMD Infinity Fabric). The hardware does this by itself; no program on the other chip has to pass the data along. The data may even come from another core's cache instead of from memory.
- **One socket isn't always one NUMA node.** Intel *Sub-NUMA Clustering* and AMD EPYC *NPS2/NPS4* split one chip into several nodes.
- The other way round, some NUMA nodes have **memory but no cores**. These show up for memory attached through CXL, or for HBM (very fast stacked memory) in flat mode.

## 3. Cache coherence and false sharing

Each core keeps copies of recently used data in its own small, fast memory, its **cache**. The cache works in chunks called **cache lines**. If two cores hold a copy of the same line and one of them changes it, the other copy is out of date. **Cache coherence** is the hardware's way of keeping all copies in agreement. In the common designs (MESI and its variants), a write **cancels** (invalidates) the other cores' copies, and they fetch the line again the next time they read it.

This has two practical results:

| Consequence | Detail |
|---|---|
| **False sharing** | Coherence works on whole cache lines, usually 64 bytes. If two threads write to *different* variables that happen to sit in the same line, the line bounces back and forth between their caches, and the program slows to a crawl. The fix is to space each thread's data out so it fills its own line (padding or alignment). |
| Coherence is **not synchronization** | It doesn't make a series of steps happen as one unbroken step, or in a set order. For that, use atomic operations, locks and the rules of your programming language (see [[c-posix-threads_en\|V-A-04 POSIX Threads]]). |

## 4. Working with NUMA in practice

1. **Keep threads near their data.** Linux hands out memory in pages. By default, it places a page in the NUMA node of the thread that writes to it first (**first touch**). So fill your data in parallel, using the same threads that will work on it later. See [Linux NUMA memory policy](https://docs.kernel.org/admin-guide/mm/numa_memory_policy.html).
2. **Pin threads.** If Linux moves a thread to another core after first touch, its data is suddenly remote. Pinning (fixing each thread to a core) only helps when the memory is placed to match.
3. **Look at the real layout** of the machine instead of guessing:

```bash
lscpu                                # sockets, cores, threads, caches, NUMA nodes
lscpu -e=CPU,CORE,SOCKET,NODE        # which logical CPU belongs where
numactl --hardware                   # nodes, their memory, and the distance matrix
numastat                             # per-node allocation hits/misses
```

`numactl` and `numastat` come from the `numactl` package. To choose where a program runs and where its memory goes:

```bash
numactl --cpunodebind=0 --membind=0 ./app    # run on node 0 using only node-0 memory
numactl --interleave=all ./app               # spread pages across nodes (for bandwidth-bound shared data)

# OpenMP: one thread per core, packed close together
export OMP_PLACES=cores OMP_PROC_BIND=close
```

See [`numactl(8)`](https://man7.org/linux/man-pages/man8/numactl.8.html). How to pin a job that mixes MPI and OpenMP under Slurm is shown in [[hpc-openmp-and-mpi_en#2. Hybrid MPI + OpenMP on Slurm|II-A-06 OpenMP and MPI §2]].
