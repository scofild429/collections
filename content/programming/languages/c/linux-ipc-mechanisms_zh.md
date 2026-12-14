---
title: "V.A.03 进程间通信机制与信号"
unlisted: true
permalink: notes/linux_handbook/linux_ipc_mechanisms_zh
---

[[linux-ipc-mechanisms_en|V.A.03 English]] · [[programming/languages/c/index|V.A.00 C 系统编程]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍同一台 Linux 机器上的不同进程如何交换数据和通知：管道、FIFO、消息队列、共享内存加信号量，以及信号。**同一个**进程内的线程直接共享内存，见 [[c-posix-threads_zh|V.A.04 POSIX 线程]]；在 shell 中查找和结束进程见 [[linux-processes-and-ports_zh|VII.E.04 进程与端口]]。

## 1. 并发相关概念

| 术语 | 含义 |
|---|---|
| **并发** | 多个任务在相互重叠的时间段内推进。它们可能在一个核心上交替执行，也可能同时运行。 |
| **并行** | 工作真正在同一时刻、在多个核心上执行。 |
| **同步与异步** | 调用是带着结果返回，还是立即返回、稍后再报告完成。 |
| **阻塞与非阻塞** | 调用在无法继续（例如还没有数据）时是否等待。这是 API/文件描述符的属性，与线程数量无关。 |

## 2. 选择进程间通信机制

| 机制 | 谁可以通信 | 数据 | 说明 |
|---|---|---|---|
| 管道 `pipe()` | 有亲缘关系的进程（`fork` 之后） | 字节流，单向 | 最简单（[[#3. 管道\|V.A.03 §3]]） |
| FIFO `mkfifo` | 任意本地进程 | 字节流，单向 | 在文件系统中有名字（[[#4. 命名管道（FIFO）\|V.A.03 §4]]） |
| Unix 域套接字 | 任意本地进程 | 流或数据报，双向 | 现代最常用的选择；可以传递文件描述符，并检查对端的 UID |
| 消息队列（SysV `msg*`、POSIX `mq_*`） | 任意本地进程 | 带类型/优先级的离散消息 | 在内核中一直存在，直到被删除（[[#5. System V 消息队列\|V.A.03 §5]]） |
| 共享内存（SysV `shm*`、POSIX `shm_open` + `mmap`） | 任意本地进程 | 共享的字节 | 最快；需要另外做同步（[[#6. 共享内存与信号量\|V.A.03 §6]]） |
| 信号量（SysV `sem*`、POSIX `sem_*`） | 任意本地进程 | 计数器 | 只用于同步（[[#6. 共享内存与信号量\|V.A.03 §6]]） |
| 信号 | 任意本地进程（权限允许时） | 只有信号编号 | 用于通知，不用于传输数据（[[#7. 信号\|V.A.03 §7]]） |

```mermaid
flowchart TD
  Q{"要交换什么？"} -->|"只是“发生了某件事”"| SIG["信号"]
  Q -->|"数据"| R{"进程之间有亲缘关系（fork）吗？"}
  R -->|"有，单向"| P["管道"]
  R -->|"没有"| T{"数据是什么形式？"}
  T -->|"字节流，单向"| F["FIFO"]
  T -->|"双向流 / 数据报"| U["Unix 域套接字"]
  T -->|"带类型的消息"| MQ["消息队列"]
  T -->|"大量共享数据，看重速度"| SHM["共享内存 + 信号量"]
```

## 3. 管道

```c
int fd[2];
pipe(fd);              /* fd[0] = 读端，fd[1] = 写端 */
/* fork(); 然后每个进程关闭自己不用的那一端。 */
```

- 管道缓冲区（Linux 默认 64 KiB）满时，写入方会阻塞，直到有人读取。
- 只有在**所有**写端都关闭之后，读取方才会读到文件结束（EOF）：忘记关闭不用的那一端会让程序挂起。

## 4. 命名管道（FIFO）

```bash
mkfifo ./myfifo
```

一个进程以 `O_WRONLY` 打开它，另一个以 `O_RDONLY` 打开。默认情况下，每个 `open()` 都会阻塞，直到另一方也打开（`O_NONBLOCK` 会改变这一行为）。与管道一样，它是字节流：不保留消息边界。

## 5. System V 消息队列

| 函数 | 用途 |
|---|---|
| `ftok()` | 由路径 + id 生成 IPC 键（可能冲突） |
| `msgget()` | 创建或打开队列 |
| `msgsnd()` | 发送消息 |
| `msgrcv()` | 接收消息，可按类型筛选 |
| `msgctl()` | 控制；`IPC_RMID` 删除队列 |

- 消息是一个结构体，**以一个正的 `long mtype` 开头**，后面是数据。大小参数 `msgsz` 只计算数据部分，不包括 `mtype`。
- `msgrcv` 的 `msgtyp`：

  | `msgtyp` | 接收 |
  |---|---|
  | `0` | 任意类型的第一条消息 |
  | `> 0` | 该类型的第一条消息 |
  | `< 0` | 类型 ≤ \|msgtyp\| 中类型值最小的第一条消息 |

- **单向模式：** 服务端发送类型 100，客户端接收类型 100。
- **双向模式：** 使用两种类型，例如服务端 → 客户端 = 100，客户端 → 服务端 = 200；每一方发送一种类型、接收另一种（例如 `fork` 之后父进程发送，子进程接收）。

```mermaid
sequenceDiagram
  participant S as 服务端
  participant Q as 消息队列
  participant C as 客户端
  S->>Q: msgsnd(mtype = 100)
  Q->>C: msgrcv(msgtyp = 100)
  C->>Q: msgsnd(mtype = 200)
  Q->>S: msgrcv(msgtyp = 200)
```

## 6. 共享内存与信号量

System V API：

| 函数 | 用途 |
|---|---|
| `shmget()` | 创建或打开共享内存段 |
| `shmat()` / `shmdt()` | 挂接到 / 脱离本进程的地址空间 |
| `shmctl()` | 控制；`IPC_RMID` 把共享内存段标记为待删除 |
| `semget()` | 创建或打开信号量集 |
| `semop()` | 等待 / 释放（减一 / 加一） |
| `semctl()` | 初始化、查询或删除（`IPC_RMID`） |

- 标记为 `IPC_RMID` 的共享内存段要等**最后一个**进程脱离后才会销毁；`shmdt()` 只让调用者自己脱离。参见 [shmctl(2)](https://man7.org/linux/man-pages/man2/shmctl.2.html)。
- 共享内存本身不提供任何同步：要用信号量或进程间共享的互斥锁来保护它。
- POSIX 中对应的接口（`shm_open` + `mmap`、`sem_open`）使用更简单、类似文件的 API。

查看并清理残留的对象：

```bash
ipcs -m                  # 共享内存段
ipcs -q                  # 消息队列
ipcs -s                  # 信号量集
ipcrm -m SHMID           # 按 ID 删除一个共享内存段
```

## 7. 信号

| 函数 | 用途 |
|---|---|
| `sigaction()` | 安装信号处理函数：**应当用它** |
| `signal()` | 较旧、可移植性较差的设置方式，可设处理函数、`SIG_IGN` 或 `SIG_DFL` |
| `kill(pid, sig)` | 向某个进程发送信号 |
| `raise(sig)` | 向自己发送信号 |
| `alarm(n)` | n 秒后发送 `SIGALRM`；`alarm(0)` 取消 |
| `pause()` | 休眠直到收到信号；只有在某个处理函数运行并返回后才返回 |

```c
static volatile sig_atomic_t stop = 0;
static void on_sigint(int sig) { (void)sig; stop = 1; }   /* 只设置一个标志 */

struct sigaction sa = {0};
sa.sa_handler = on_sigint;
sigemptyset(&sa.sa_mask);
sigaction(SIGINT, &sa, NULL);
```

- 处理函数中只能调用**异步信号安全**的函数（`write` 可以；`printf`、`malloc` 不行）。安全的做法是设置一个 `volatile sig_atomic_t` 标志，然后在主循环中处理。
- `SIGKILL` 和 `SIGSTOP` 无法被捕获、阻塞或忽略。
- 在 shell 中发送信号（`kill`、`pkill`）见 [[linux-processes-and-ports_zh|VII.E.04 进程与端口]]。
