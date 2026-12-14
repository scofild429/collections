---
title: "II.C.00 Parallel programming"
cssclasses: [reading-index]
---

Decide how to share a calculation across cores and nodes. The worked Slurm job combines threads inside a process with communication between processes.

- **[[hpc-openmp-and-mpi_en|II.C.01 OpenMP and MPI]]** — Choose between threads and processes, then combine MPI and OpenMP in a hybrid Slurm job. Compare [[c-posix-threads_en|V.A.04 POSIX threads]] with OpenMP. See [[networking/data-center/rdma/index|IV.K.00 RDMA]] for the network beneath MPI.
