---
title: "II-A-06 OpenMP 与 MPI"
unlisted: true
permalink: notes/hpc/hpc_openmp_and_mpi_zh
---

[[hpc-openmp-and-mpi_en|II-A-06 English]] · [[computing/hpc/index|II-A HPC]] · [[hpc-overview_zh|II-A-01 HPC 总览]]

一个大计算，让很多处理器核心同时干，就能更快算完。这一篇比较几种常用的分工方式：在一台电脑（节点）的各个核心之间分，以及在很多节点之间分。最后给出一个把两者混在一起、用 Slurm 作业调度器运行的例子。怎么让每个干活的线程或进程靠近它的内存，见 [[hpc-numa-and-cache-coherence_zh#4. 实践中的 NUMA|II-A-05 NUMA §4]]。

## 1. 选择编程模型

有两个词会反复出现。**线程**（thread）是一个程序里的一个干活的，同一个程序的所有线程共用同一块内存。**进程**（process）是一个完整的、正在运行的程序，有自己的私有内存；进程之间要互相发消息才能共享数据。在 MPI 里，每个进程叫一个 **rank**。

| 模型 | 典型用途 | 说明 |
|---|---|---|
| **OpenMP** | 在一个节点内共用内存的线程 | 你在代码里加上提示（`#pragma omp parallel for`），编译器就会把工作分开。它也能把工作交给 GPU（`target`）。 |
| **MPI** | 互相发消息的独立进程，可以跨节点 | 在一个节点内也能用。它包括所有进程一起参与的操作、单方面发送的消息，以及共享内存区域。 |
| **混合 MPI + OpenMP** | 进程之间用 MPI（常常每块处理器芯片或每个内存区域一个进程），每个进程里面用 OpenMP 线程 | MPI rank 更少、更大。需要仔细安排位置，并选对 MPI 线程级别（第 3 节）。 |
| **CUDA / HIP / SYCL** | 在 GPU 上运行的程序 | 通常和 MPI 一起用，分布到多个节点上。 |

“OpenMP 用于共享内存，MPI 用于各自独立的内存”是一个很好的入门规则，但不是硬性限制。参见 [OpenMP 适用范围](https://www.openmp.org/spec-html/5.2/openmpse1.html) 和 [MPI 背景](https://www.mpi-forum.org/docs/mpi-4.1/mpi41-report/node13.htm)。

如果想自己手写线程，用 pthread 函数和它们的锁，见 [[c-posix-threads_zh|V-A-04 POSIX 线程（pthreads）]]。

## 2. 混合 MPI + OpenMP 示例（Slurm）

示例：每个节点 4 个 MPI rank，每个 rank 8 个 OpenMP 线程。每个线程都 **绑定**（pin）在自己的核心上，也就是说它一直在那里运行，从不挪动。

```mermaid
flowchart LR
  subgraph NODE["一个节点：4 个 rank × 8 个线程 = 32 个核心"]
    R0["MPI rank 0<br/>8 个 OpenMP 线程"]
    R1["MPI rank 1<br/>8 个 OpenMP 线程"]
    R2["MPI rank 2<br/>8 个 OpenMP 线程"]
    R3["MPI rank 3<br/>8 个 OpenMP 线程"]
  end
  R0 <-->|"MPI 消息"| R1
  R2 <-->|"MPI 消息"| R3
  NODE <-->|"经网络的 MPI"| OTHER["其他节点上的 rank"]
```

```bash
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=4
#SBATCH --cpus-per-task=8
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export OMP_PLACES=cores OMP_PROC_BIND=close
# 显式把 --cpus-per-task 传给 srun：某些 Slurm 版本不会从 sbatch 继承它。
srun --cpus-per-task=$SLURM_CPUS_PER_TASK --cpu-bind=cores ./app
```

## 3. MPI 线程级别

线程和 MPI 混用时，MPI 得知道线程会怎么用它。在代码里，用你需要的线程级别来启动 MPI，然后检查 MPI 库实际给了你什么级别。例如，只有主线程发送 MPI 消息时：

```c
MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
```

然后检查 `provided`。如果它比你要求的低，说明这个库没法安全地支持你的线程。
