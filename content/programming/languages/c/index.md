---
title: "V.A.00 C systems programming"
cssclasses: [reading-index]
---

Build a C program from source and link it to libraries. Then look at how Linux processes exchange data and how threads coordinate access to it.

- **[[c-gcc-and-libraries_en|V.A.01 GCC, Static and Shared Libraries]]** — Compile and link a C program, then follow the dynamic loader and `dlopen`.
- **[[c-makefiles_en|V.A.02 Makefiles]]** — Build up three Makefiles, from the simplest rule to automatic header tracking.
- **[[linux-ipc-mechanisms_en|V.A.03 IPC Mechanisms and Signals]]** — Compare pipes, FIFOs, message queues, shared memory and signals for communication between processes.
- **[[c-posix-threads_en|V.A.04 POSIX Threads (pthreads)]]** — Coordinate threads with mutexes, condition variables, read-write locks and atomics. See [[computing/hpc/parallel-programming/index|II.C.00 parallel programming]] for distributing work across an entire compute node or cluster.
