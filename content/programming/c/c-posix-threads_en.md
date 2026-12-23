---
title: "V-A-04 POSIX Threads"
permalink: notes/linux_handbook/c_posix_threads_en
---

[[c-posix-threads_zh|V-A-04 中文版]] · [[programming/c/index|V-A C systems programming]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

A program can split its work into several **threads** that run at the same time. Threads of the same program share its memory. That's handy, but if two threads change the same data at once, the result can be garbage, so they need **locks** to take turns.

This page lists the POSIX thread (pthread) functions and the three kinds of lock (mutex, condition variable, read-write lock), then thread settings and lock-free atomics. Communication **between** separate programs is in [[linux-ipc-mechanisms_en|V-A-03 IPC Mechanisms]]. Why the hardware's cache coherence alone doesn't make shared data safe is in [[hpc-numa-and-cache-coherence_en#3. Cache coherence and false sharing|II-A-05 NUMA and Cache Coherence §3]]. To spread a calculation over many cores with OpenMP or MPI instead of managing threads by hand, see [[hpc-openmp-and-mpi_en|II-A-06 OpenMP and MPI]].

Compile and link with `-pthread`. Most pthread functions **return** an error number (0 means success) instead of setting `errno`, so check that number in real code. The snippets below assume `#include <pthread.h>`, a `pthread_t tid` and a thread function `void *func(void *arg)`.

## 1. Thread functions

| Function | Purpose |
|---|---|
| `pthread_create()` | Start a thread |
| `pthread_join()` | Wait for it to finish and get its result |
| `pthread_detach()` | Let it clean up after itself when it ends (you can't wait for it with join any more) |
| `pthread_exit()` | End the thread that calls it |
| `pthread_self()` | Get your own thread ID |
| `pthread_cancel()` | **Ask** a thread to stop. It only stops at certain safe points (cancellation points) |
| `pthread_setcancelstate()` / `pthread_setcanceltype()` | Allow or block cancelling; stop at safe points only, or at any moment ("asynchronous", rarely safe) |

Which tool to use for coordinating threads:

| Need | Tool | Section |
|---|---|---|
| Only one thread at a time may run a piece of code (a critical section) | Mutex | [[#2. Mutex\|V-A-04 §2]] |
| Wait until something becomes true | Condition variable + mutex | [[#3. Condition variable\|V-A-04 §3]] |
| Many threads reading at once, *or* one thread writing | Read-write lock | [[#4. Read-write lock\|V-A-04 §4]] |
| A simple shared counter or flag | C11 atomic | [[#6. Atomics instead of locks\|V-A-04 §6]] |

## 2. Mutex

A **mutex** (short for "mutual exclusion") works like the key to a single bathroom: whoever holds it goes in, and everyone else waits. The code between lock and unlock is the **critical section**:

```c
pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;

pthread_mutex_lock(&mutex);
/* critical section */
pthread_mutex_unlock(&mutex);
```

## 3. Condition variable

A **condition variable** lets a thread sleep until another thread tells it that something has changed, instead of checking over and over. It always works together with a mutex:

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

Reading shared data doesn't change it, so many threads can safely read at once. Only writing needs everyone else kept out. A **read-write lock** allows exactly that: many readers *or* one writer.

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

Never take a read lock while you already hold the write lock on the same lock. The thread may wait for itself forever (a **deadlock**) or the call may fail with `EDEADLK`. See [pthread_rwlock_rdlock](https://www.man7.org/linux/man-pages/man3/pthread_rwlock_rdlock.3p.html).

## 5. Thread attributes

Attributes are settings you choose before a thread starts, such as whether it's detached or how much stack memory it gets:

```c
pthread_attr_t attr;
pthread_attr_init(&attr);
pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);  /* or PTHREAD_CREATE_JOINABLE (default) */
/* optional: pthread_attr_setstacksize(&attr, size);  size must meet PTHREAD_STACK_MIN */
pthread_create(&tid, &attr, func, arg);
pthread_attr_destroy(&attr);
```

## 6. Atomics instead of locks

For a simple shared counter or on/off flag, you don't need a lock at all. C11 **atomics** (`<stdatomic.h>`) make each single read or update happen as one unbreakable step, so no other thread can see it half-done.
