---
title: "V-A-04 POSIX 线程"
unlisted: true
permalink: notes/linux_handbook/c_posix_threads_zh
---

[[c-posix-threads_en|V-A-04 English]] · [[programming/c/index|V-A C 系统编程]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

一个程序可以把工作分给几个同时运行的 **线程**（thread）。同一个程序的线程共用它的内存。这很方便，但如果两个线程同时改同一份数据，结果可能一团糟，所以它们需要 **锁**（lock）来轮流使用。

这一篇列出 POSIX 线程（pthread）的函数和三种锁（互斥锁、条件变量、读写锁），然后讲线程的设置和不用锁的原子操作。**不同程序之间**怎么通信，见 [[linux-ipc-mechanisms_zh|V-A-03 进程间通信机制]]。为什么光靠硬件的缓存一致性，还不能让共享数据安全，见 [[hpc-numa-and-cache-coherence_zh#3. 缓存一致性与伪共享|II-A-05 NUMA 与缓存一致性 §3]]。想用 OpenMP 或 MPI 把计算分到很多个核心上，而不是自己手动管理线程，见 [[hpc-openmp-and-mpi_zh|II-A-06 OpenMP 与 MPI]]。

编译和链接时都加上 `-pthread`。大多数 pthread 函数**返回**一个错误号（0 表示成功），而不是设置 `errno`，所以真正的代码里要检查这个返回值。下面的代码片段假设已经 `#include <pthread.h>`，有一个 `pthread_t tid` 和一个线程函数 `void *func(void *arg)`。

## 1. 线程函数

| 函数 | 用途 |
|---|---|
| `pthread_create()` | 启动线程 |
| `pthread_join()` | 等它结束，并拿到它的结果 |
| `pthread_detach()` | 让它结束时自己收拾干净（之后就不能再用 join 等它了） |
| `pthread_exit()` | 结束调用它的那个线程 |
| `pthread_self()` | 拿到自己的线程 ID |
| `pthread_cancel()` | **请**一个线程停下。它只会在某些安全的地方（取消点）停下 |
| `pthread_setcancelstate()` / `pthread_setcanceltype()` | 前者允许或禁止取消；后者选择只在安全的地方停，还是随时都能停（“异步”，很少是安全的） |

协调线程时该用哪种工具：

| 需求 | 工具 | 章节 |
|---|---|---|
| 同一时刻只能有一个线程运行某段代码（临界区） | 互斥锁 | [[#2. 互斥锁\|V-A-04 §2]] |
| 等到某件事成立 | 条件变量 + 互斥锁 | [[#3. 条件变量\|V-A-04 §3]] |
| 很多线程同时读，*或者*一个线程写 | 读写锁 | [[#4. 读写锁\|V-A-04 §4]] |
| 简单的共享计数器或标志 | C11 原子操作 | [[#6. 用原子操作代替锁\|V-A-04 §6]] |

## 2. 互斥锁

**互斥锁**（mutex，“mutual exclusion” 的缩写）就像只有一间厕所的钥匙：谁拿着钥匙谁进去，其他人都得等着。加锁和解锁之间的那段代码就是 **临界区**（critical section）：

```c
pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;

pthread_mutex_lock(&mutex);
/* 临界区 */
pthread_mutex_unlock(&mutex);
```

## 3. 条件变量

**条件变量**（condition variable）让一个线程睡着，等另一个线程告诉它情况变了再醒来，而不是一遍遍地去检查。它总是和一个互斥锁一起用：

```c
pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
pthread_cond_t  cond  = PTHREAD_COND_INITIALIZER;
bool ready = false;

/* 等待的线程 */
pthread_mutex_lock(&mutex);
while (!ready)                        /* 用循环：可能出现虚假唤醒 */
    pthread_cond_wait(&cond, &mutex); /* 等待时解锁，被唤醒时重新加锁 */
pthread_mutex_unlock(&mutex);

/* 发出通知的线程 */
pthread_mutex_lock(&mutex);
ready = true;
pthread_cond_signal(&cond);           /* 或用 pthread_cond_broadcast() 唤醒全部 */
pthread_mutex_unlock(&mutex);
```

```mermaid
sequenceDiagram
  participant W as 等待的线程
  participant M as 互斥锁 + 条件变量
  participant S as 发出通知的线程
  W->>M: 加锁；ready 为 false
  W->>M: pthread_cond_wait（释放互斥锁）
  S->>M: 加锁；ready = true
  S->>M: pthread_cond_signal；解锁
  M-->>W: 醒来时重新持有互斥锁
  W->>W: 重新检查 ready（循环），继续执行
  W->>M: 解锁
```

## 4. 读写锁

读共享数据不会改变它，所以很多线程同时读是安全的，只有写的时候才需要把其他人都挡在外面。**读写锁**（read-write lock）正好做到这一点：允许很多个读者，*或者*一个写者。

```c
pthread_rwlock_t rwlock;
pthread_rwlock_init(&rwlock, NULL);

pthread_rwlock_rdlock(&rwlock);   /* 共享：可同时有多个读者 */
/* 读取受保护的数据 */
pthread_rwlock_unlock(&rwlock);

pthread_rwlock_wrlock(&rwlock);   /* 独占：一个写者，没有读者 */
/* 修改受保护的数据 */
pthread_rwlock_unlock(&rwlock);

pthread_rwlock_destroy(&rwlock);
```

已经拿着某个锁的写锁时，绝不要再对同一个锁加读锁。这个线程可能会永远等着它自己（**死锁**，deadlock），或者这个调用会以 `EDEADLK` 失败。参见 [pthread_rwlock_rdlock](https://www.man7.org/linux/man-pages/man3/pthread_rwlock_rdlock.3p.html)。

## 5. 线程属性

属性是在线程启动之前选好的设置，比如它是不是分离的（detached），或者给它多少栈内存：

```c
pthread_attr_t attr;
pthread_attr_init(&attr);
pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);  /* 或 PTHREAD_CREATE_JOINABLE（默认） */
/* 可选：pthread_attr_setstacksize(&attr, size);  size 不得小于 PTHREAD_STACK_MIN */
pthread_create(&tid, &attr, func, arg);
pthread_attr_destroy(&attr);
```

## 6. 用原子操作代替锁

如果只是一个简单的共享计数器，或者一个开/关标志，根本不需要锁。C11 的 **原子操作**（atomics，`<stdatomic.h>`）让每一次读或更新都作为一个不可分割的步骤完成，所以别的线程不会看到它只做了一半。
