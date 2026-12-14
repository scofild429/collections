---
title: "V.A.04 POSIX 线程（pthreads）"
unlisted: true
permalink: notes/linux_handbook/c_posix_threads_zh
---

[[c-posix-threads_en|V.A.04 English]] · [[programming/languages/c/index|V.A.00 C 系统编程]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

同一进程的线程共享内存，因此需要锁来协调。本篇列出 pthread 函数和三种锁（互斥锁、条件变量、读写锁），最后介绍线程属性和无锁的原子操作。**进程之间**的通信见 [[linux-ipc-mechanisms_zh|V.A.03 进程间通信机制]]；为什么仅靠缓存一致性无法保证共享数据安全，见 [[hpc-numa-and-cache-coherence_zh#3. 缓存一致性与伪共享|II.B.02 NUMA 与缓存一致性 §3]]。用 OpenMP 指令或 MPI 进程把计算分散到多个核心、而不是手工管理线程，见 [[hpc-openmp-and-mpi_zh|II.C.01 OpenMP 与 MPI]]。

用 `-pthread` 编译和链接。大多数 pthread 函数**返回**错误码（0 = 成功），而不是设置 `errno`；实际代码中要检查它。下面的代码片段假设已经 `#include <pthread.h>`，有一个 `pthread_t tid` 和一个线程函数 `void *func(void *arg)`。

## 1. 线程函数

| 函数 | 用途 |
|---|---|
| `pthread_create()` | 启动线程 |
| `pthread_join()` | 等待线程结束并取得其返回值 |
| `pthread_detach()` | 让线程自行清理（之后不能再 join） |
| `pthread_exit()` | 结束调用它的线程 |
| `pthread_self()` | 自己的线程 ID |
| `pthread_cancel()` | **请求**取消；在取消点生效 |
| `pthread_setcancelstate()` / `pthread_setcanceltype()` | 启用/禁用取消；延迟取消与异步取消（异步取消很少是安全的） |

该用哪种同步工具：

| 需求 | 工具 | 章节 |
|---|---|---|
| 临界区内同一时刻只有一个线程 | 互斥锁 | [[#2. 互斥锁\|V.A.04 §2]] |
| 等待某个条件成立 | 条件变量 + 互斥锁 | [[#3. 条件变量\|V.A.04 §3]] |
| 多个读者*或*一个写者 | 读写锁 | [[#4. 读写锁\|V.A.04 §4]] |
| 简单的共享计数器或标志 | C11 原子操作 | [[#6. 用原子操作代替锁\|V.A.04 §6]] |

## 2. 互斥锁

临界区内同一时刻只有一个线程：

```c
pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;

pthread_mutex_lock(&mutex);
/* 临界区 */
pthread_mutex_unlock(&mutex);
```

## 3. 条件变量

等待某个条件成立：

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

多个读者*或*一个写者：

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

持有某个读写锁的写锁时，绝不要再对同一个锁加读锁：可能死锁，或以 `EDEADLK` 失败。参见 [pthread_rwlock_rdlock](https://www.man7.org/linux/man-pages/man3/pthread_rwlock_rdlock.3p.html)。

## 5. 线程属性

```c
pthread_attr_t attr;
pthread_attr_init(&attr);
pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);  /* 或 PTHREAD_CREATE_JOINABLE（默认） */
/* 可选：pthread_attr_setstacksize(&attr, size);  size 不得小于 PTHREAD_STACK_MIN */
pthread_create(&tid, &attr, func, arg);
pthread_attr_destroy(&attr);
```

## 6. 用原子操作代替锁

对于简单的共享计数器和标志，C11 原子操作（`<stdatomic.h>`）可以完全不用锁。
