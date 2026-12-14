---
title: "II.C.01 OpenMP and MPI"
permalink: notes/hpc/hpc_openmp_and_mpi_en
---

[[hpc-openmp-and-mpi_zh|II.C.01 中文版]] · [[computing/hpc/parallel-programming/index|II.C.00 Parallel programming]] · [[hpc-overview_en|II.A.01 HPC Overview]]

The common ways to spread one computation over many cores, inside a node and across nodes, and a hybrid MPI + OpenMP job on Slurm. Placing threads next to their memory is explained in [[hpc-numa-and-cache-coherence_en#4. Working with NUMA in practice|II.B.02 NUMA §4]].

## 1. Choosing a model

| Model | Typical use | Notes |
|---|---|---|
| **OpenMP** | Threads sharing memory inside one node | Compiler directives (`#pragma omp parallel for`). Also supports tasks and GPU offload (`target`). |
| **MPI** | Separate processes exchanging messages, across nodes | Also works inside one node. Includes collective operations, one-sided communication, and shared-memory windows. |
| **Hybrid MPI + OpenMP** | MPI between processes (often one per socket or NUMA node), OpenMP threads inside each | Fewer, larger MPI ranks; needs careful placement and a sufficient MPI thread level (§3). |
| **CUDA / HIP / SYCL** | GPU kernels | Usually combined with MPI across nodes. |

"OpenMP = shared memory, MPI = distributed memory" is a good starting rule, not a hard restriction. See [OpenMP scope](https://www.openmp.org/spec-html/5.2/openmpse1.html) and [MPI background](https://www.mpi-forum.org/docs/mpi-4.1/mpi41-report/node13.htm).

Writing threads by hand instead, with the pthread functions and their locks, is in [[c-posix-threads_en|V.A.04 POSIX Threads (pthreads)]].

## 2. Hybrid MPI + OpenMP on Slurm

Example: 4 MPI ranks per node, 8 OpenMP threads each, every thread pinned to its own core.

```mermaid
flowchart LR
  subgraph NODE["One node: 4 ranks × 8 threads = 32 cores"]
    R0["MPI rank 0<br/>8 OpenMP threads"]
    R1["MPI rank 1<br/>8 OpenMP threads"]
    R2["MPI rank 2<br/>8 OpenMP threads"]
    R3["MPI rank 3<br/>8 OpenMP threads"]
  end
  R0 <-->|"MPI messages"| R1
  R2 <-->|"MPI messages"| R3
  NODE <-->|"MPI over the network"| OTHER["Ranks on other nodes"]
```

```bash
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=4
#SBATCH --cpus-per-task=8
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export OMP_PLACES=cores OMP_PROC_BIND=close
# Pass --cpus-per-task to srun explicitly: some Slurm versions don't inherit it from sbatch.
srun --cpus-per-task=$SLURM_CPUS_PER_TASK --cpu-bind=cores ./app
```

## 3. MPI thread level

In the code, initialize MPI with the thread level you need, and check what the library actually provides. For example, when only the main thread makes MPI calls:

```c
MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
```

Then check `provided`.
