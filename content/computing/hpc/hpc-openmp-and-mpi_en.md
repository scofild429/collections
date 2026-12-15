---
title: "II-A-06 OpenMP and MPI"
permalink: notes/hpc/hpc_openmp_and_mpi_en
---

[[hpc-openmp-and-mpi_zh|II-A-06 中文版]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_en|II-A-01 HPC Overview]]

A big calculation finishes sooner when many processor cores work on it at once. This page compares the common ways to split the work: across the cores of one computer (node), and across many nodes. It ends with an example job that mixes both, run with the Slurm job scheduler. How to keep each worker close to its memory is explained in [[hpc-numa-and-cache-coherence_en#4. Working with NUMA in practice|II-A-05 NUMA §4]].

## 1. Choosing a model

Two words come up again and again. A **thread** is a worker inside one program; all threads of a program share the same memory. A **process** is a whole running program with its own private memory; processes have to send each other messages to share data. In MPI, each process is called a **rank**.

| Model | Typical use | Notes |
|---|---|---|
| **OpenMP** | Threads that share memory inside one node | You add hints to the code (`#pragma omp parallel for`) and the compiler splits the work. It can also hand work to a GPU (`target`). |
| **MPI** | Separate processes that send each other messages, across nodes | Also works inside one node. It includes operations that involve all processes at once, one-sided messages and shared-memory areas. |
| **Hybrid MPI + OpenMP** | MPI between processes (often one per processor chip or memory region), OpenMP threads inside each | Fewer, bigger MPI ranks. Needs careful placement and the right MPI thread level (§3). |
| **CUDA / HIP / SYCL** | Programs that run on GPUs | Usually combined with MPI to spread over nodes. |

"OpenMP is for shared memory, MPI is for separate memories" is a good rule to start with, not a strict limit. See [OpenMP scope](https://www.openmp.org/spec-html/5.2/openmpse1.html) and [MPI background](https://www.mpi-forum.org/docs/mpi-4.1/mpi41-report/node13.htm).

To write threads by hand instead, with the pthread functions and their locks, see [[c-posix-threads_en|V-A-04 POSIX Threads (pthreads)]].

## 2. Hybrid MPI + OpenMP on Slurm

Example: 4 MPI ranks per node with 8 OpenMP threads each. Every thread is **pinned** to its own core, which means it always runs there and never moves.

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

When threads and MPI are mixed, MPI has to know how the threads will use it. In the code, start MPI with the thread level you need, then check what the MPI library actually gives you. For example, when only the main thread sends MPI messages:

```c
MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
```

Then check `provided`. If it's lower than what you asked for, the library can't safely support your threads.
