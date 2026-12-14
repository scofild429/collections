---
title: "II-A HPC"
permalink: notes/hpc/index
cssclasses: [reading-index]
---

Find the bottleneck in a computation by comparing arithmetic throughput, memory bandwidth and storage. Then see how to distribute work across cores and nodes.

- **[[hpc-overview_en|II-A-01 HPC Overview]]** — Locate the compute, memory and storage limits. Use the reading order and term index to explore each limit.
- **[[hpc-floating-point-precision_en|II-A-02 Floating Point]]** — Compare formats from FP64 to FP8 and see where a value loses precision or falls outside the available range.
- **[[hpc-peak-flops-and-roofline_en|II-A-03 FLOP/s and Roofline]]** — Calculate peak throughput from vector width, FMA units and clock rate. Explain why most programs stay below it. For GPU examples, see [[llm-flashattention-and-online-softmax_en|I-B-06 GPU acceleration]]. For data locality, see [[hpc-numa-and-cache-coherence_en|II-A-05 node memory]].
- **[[hpc-node-hardware-hierarchy_en|II-A-04 Node Hardware]]** — Locate a hardware thread inside a core, socket, node and cluster.
- **[[hpc-numa-and-cache-coherence_en|II-A-05 NUMA and Caches]]** — Compare local and remote memory access, trace cache coherence and place threads and pages on Linux. Apply these placement choices to [[hpc-openmp-and-mpi_en|II-A-06 OpenMP threads and MPI ranks]].
- **[[hpc-openmp-and-mpi_en|II-A-06 OpenMP and MPI]]** — Choose between threads and processes, then combine MPI and OpenMP in a hybrid Slurm job. Compare [[c-posix-threads_en|V-A-04 POSIX threads]] with OpenMP. See [[networking/rdma/index|IV-L RDMA]] for the network beneath MPI.
- **[[hpc-storage-devices-hdd-ssd-nvme_en|II-A-07 HDD, SSD and NVMe]]** — Compare drive speeds and see why NVMe can outperform SATA.
- **[[hpc-parallel-file-systems_en|II-A-08 Parallel Filesystems]]** — Match storage tiers to workloads and compare Lustre, Storage Scale (GPFS), BeeGFS and CephFS. For administration and access control on a shared cluster, see [[infrastructure/ceph/index|III-E Ceph]].
