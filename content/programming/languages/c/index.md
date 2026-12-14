---
title: "C systems programming"
---

Build a C program from source and link it to libraries. Then look at how Linux processes exchange data and how threads coordinate access to it.

1. [[c-gcc-and-libraries_en|GCC, Static and Shared Libraries]] — compiling, linking, the dynamic loader, and `dlopen`.
2. [[c-makefiles_en|Makefiles]] — three Makefiles, from the simplest to automatic header tracking.
3. [[linux-ipc-mechanisms_en|IPC Mechanisms and Signals]] — pipes, FIFOs, message queues, shared memory, and signals.
4. [[c-posix-threads_en|POSIX Threads (pthreads)]] — mutexes, condition variables, read-write locks, and atomics.

## Related

See [[computing/hpc/parallel-programming/index|parallel programming]] for distributing work across an entire compute node or cluster.
