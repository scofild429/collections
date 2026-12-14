---
title: "II.C.01 OpenMP 与 MPI"
unlisted: true
permalink: notes/hpc/hpc_openmp_and_mpi_zh
---

[[hpc-openmp-and-mpi_en|II.C.01 English]] · [[computing/hpc/parallel-programming/index|II.C.00 并行编程]] · [[hpc-overview_zh|II.A.01 HPC 总览]]

本篇介绍把一个计算分布到许多核心上的常用方式（节点内和跨节点），以及一个在 Slurm 上运行的混合 MPI + OpenMP 作业。让线程靠近其内存的方法见 [[hpc-numa-and-cache-coherence_zh#4. 实践中的 NUMA|II.B.02 NUMA §4]]。

## 1. 选择编程模型

| 模型 | 典型用途 | 说明 |
|---|---|---|
| **OpenMP** | 在一个节点内共享内存的线程 | 编译器指令（`#pragma omp parallel for`）。也支持任务和 GPU 卸载（`target`）。 |
| **MPI** | 通过消息通信的独立进程，可跨节点 | 也可在单个节点内使用。包括集合通信、单边通信和共享内存窗口。 |
| **混合 MPI + OpenMP** | 进程之间用 MPI（常常每个插槽或 NUMA 节点一个进程），每个进程内用 OpenMP 线程 | MPI rank 更少、更大；需要仔细放置，并要求足够的 MPI 线程级别（第 3 节）。 |
| **CUDA / HIP / SYCL** | GPU 计算核 | 通常与跨节点的 MPI 结合使用。 |

“OpenMP = 共享内存，MPI = 分布式内存”是很好的起点规则，但不是硬性限制。参见 [OpenMP 适用范围](https://www.openmp.org/spec-html/5.2/openmpse1.html) 和 [MPI 背景](https://www.mpi-forum.org/docs/mpi-4.1/mpi41-report/node13.htm)。

如果改为手写线程，用 pthread 函数和锁，见 [[c-posix-threads_zh|V.A.04 POSIX 线程（pthreads）]]。

## 2. 混合 MPI + OpenMP 示例（Slurm）

示例：每个节点 4 个 MPI rank，每个 rank 8 个 OpenMP 线程，每个线程绑定到自己的核心。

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

在代码中按需要的线程级别初始化 MPI，并检查库实际提供的级别。例如只有主线程调用 MPI 时：

```c
MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided);
```

然后检查 `provided`。
