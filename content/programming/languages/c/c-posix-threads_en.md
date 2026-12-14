---
title: "V.A.04 POSIX Threads (pthreads)"
permalink: notes/linux_handbook/c_posix_threads_en
---

[[c-posix-threads_zh|V.A.04 中文版]] · [[programming/languages/c/index|V.A.00 C systems programming]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Threads of one process share its memory, so they need locks to coordinate. This note lists the pthread functions and the three lock types (mutex, condition variable, read-write lock), with thread attributes and lock-free atomics at the end. Communication **between** processes is in [[linux-ipc-mechanisms_en|V.A.03 IPC Mechanisms]]; why cache coherence alone doesn't make shared data safe is in [[hpc-numa-and-cache-coherence_en#3. Cache coherence and false sharing|II.B.02 NUMA and Cache Coherence §3]]. Spreading a computation over many cores with OpenMP directives or MPI processes, instead of managing threads by hand, is in [[hpc-openmp-and-mpi_en|II.C.01 OpenMP and MPI]].

Compile and link with `-pthread`. Most pthread functions **return** an error number (0 = success) instead of setting `errno`; check it in real code. The snippets below assume `#include <pthread.h>`, a `pthread_t tid`, and a thread function `void *func(void *arg)`.

## 1. Thread functions

| Function | Purpose |
|---|---|
| `pthread_create()` | Start a thread |
| `pthread_join()` | Wait for it and get its return value |
| `pthread_detach()` | Let it clean up by itself (can no longer be joined) |
| `pthread_exit()` | End the calling thread |
| `pthread_self()` | Own thread ID |
| `pthread_cancel()` | **Request** cancellation; acted on at cancellation points |
| `pthread_setcancelstate()` / `pthread_setcanceltype()` | Enable/disable cancellation; deferred vs asynchronous (asynchronous is rarely safe) |

Which synchronization tool to use:

| Need | Tool | Section |
|---|---|---|
| One thread at a time in a critical section | Mutex | [[#2. Mutex\|V.A.04 §2]] |
| Wait until some condition becomes true | Condition variable + mutex | [[#3. Condition variable\|V.A.04 §3]] |
| Many readers *or* one writer | Read-write lock | [[#4. Read-write lock\|V.A.04 §4]] |
| A simple shared counter or flag | C11 atomic | [[#6. Atomics instead of locks\|V.A.04 §6]] |

## 2. Mutex

One thread at a time in the critical section:

```c
pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;

pthread_mutex_lock(&mutex);
/* critical section */
pthread_mutex_unlock(&mutex);
```

## 3. Condition variable

Wait until some condition becomes true:

```c
pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
pthread_cond_t  cond  = PTHREAD_COND_INITIALIZER;
bool ready = false;

/* waiting thread */
pthread_mutex_lock(&mutex);
while (!ready)                        /* loop: wakeups can be spurious */
    pthread_cond_wait(&cond, &mutex); /* unlocks while waiting, relocks on wakeup */
pthread_mutex_unlock(&mutex);

/* signaling thread */
pthread_mutex_lock(&mutex);
ready = true;
pthread_cond_signal(&cond);           /* or pthread_cond_broadcast() to wake all */
pthread_mutex_unlock(&mutex);
```

```mermaid
sequenceDiagram
  participant W as Waiting thread
  participant M as Mutex + cond
  participant S as Signaling thread
  W->>M: lock, ready is false
  W->>M: pthread_cond_wait (releases the mutex)
  S->>M: lock, set ready = true
  S->>M: pthread_cond_signal, then unlock
  M-->>W: wakes up holding the mutex again
  W->>W: re-checks ready (loop), continues
  W->>M: unlock
```

## 4. Read-write lock

Many readers *or* one writer:

```c
pthread_rwlock_t rwlock;
pthread_rwlock_init(&rwlock, NULL);

pthread_rwlock_rdlock(&rwlock);   /* shared: several readers at once */
/* read protected data */
pthread_rwlock_unlock(&rwlock);

pthread_rwlock_wrlock(&rwlock);   /* exclusive: one writer, no readers */
/* modify protected data */
pthread_rwlock_unlock(&rwlock);

pthread_rwlock_destroy(&rwlock);
```

Never take a read lock while holding the write lock on the same rwlock — it may deadlock or fail with `EDEADLK`. See [pthread_rwlock_rdlock](https://www.man7.org/linux/man-pages/man3/pthread_rwlock_rdlock.3p.html).

## 5. Thread attributes

```c
pthread_attr_t attr;
pthread_attr_init(&attr);
pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);  /* or PTHREAD_CREATE_JOINABLE (default) */
/* optional: pthread_attr_setstacksize(&attr, size);  size must meet PTHREAD_STACK_MIN */
pthread_create(&tid, &attr, func, arg);
pthread_attr_destroy(&attr);
```

## 6. Atomics instead of locks

For simple shared counters and flags, C11 atomics (`<stdatomic.h>`) avoid a lock altogether.
