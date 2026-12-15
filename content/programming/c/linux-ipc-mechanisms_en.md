---
title: "V-A-03 IPC and Signals"
permalink: notes/linux_handbook/linux_ipc_mechanisms_en
---

[[linux-ipc-mechanisms_zh|V-A-03 中文版]] · [[programming/c/index|V-A C systems programming]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Each running program (process) on Linux has its own private memory, so two programs can't just read each other's data. **IPC** (inter-process communication) is the set of tools that lets them exchange data or tell each other that something happened. This page covers pipes, FIFOs, message queues, shared memory with semaphores, and signals. Threads inside **one** program share memory directly; they're covered in [[c-posix-threads_en|V-A-04 POSIX Threads]]. Finding and stopping processes from the terminal is in [[linux-processes-and-ports_en|VII-E-04 Processes and Ports]].

## 1. Concurrency concepts

| Term | Meaning |
|---|---|
| **Concurrency** | Several tasks are in progress during the same stretch of time. They may take turns on one core or really run at the same time. |
| **Parallelism** | Work really does happen at the same moment, on several cores. |
| **Synchronous vs asynchronous** | Synchronous: the call comes back with the result. Asynchronous: it comes back straight away and tells you later when the work is done. |
| **Blocking vs non-blocking** | Blocking: the call waits when it can't go on yet (for example, no data has arrived). Non-blocking: it returns at once and says "not yet". This depends on how the call or file is set up, not on how many threads there are. |

## 2. Choosing an IPC mechanism

**Related** processes are ones where one started the other (with `fork`). A **file descriptor** is the number a program uses to refer to an open file, pipe or connection.

| Mechanism | Who can talk | Data | Notes |
|---|---|---|---|
| Pipe `pipe()` | Related processes (after `fork`) | A stream of bytes, one way | The simplest ([[#3. Pipes\|V-A-03 §3]]) |
| FIFO `mkfifo` | Any processes on the same machine | A stream of bytes, one way | Has a name in the file system ([[#4. Named pipes (FIFO)\|V-A-03 §4]]) |
| Unix domain socket | Any processes on the same machine | A stream or separate packets, both ways | The most common choice today. Can pass open files and check who's on the other end |
| Message queue (SysV `msg*`, POSIX `mq_*`) | Any processes on the same machine | Separate messages, each with a type or priority | Stays in the kernel until someone removes it ([[#5. System V message queues\|V-A-03 §5]]) |
| Shared memory (SysV `shm*`, POSIX `shm_open` + `mmap`) | Any processes on the same machine | A block of memory both can see | The fastest. Needs a separate way to take turns ([[#6. Shared memory and semaphores\|V-A-03 §6]]) |
| Semaphore (SysV `sem*`, POSIX `sem_*`) | Any processes on the same machine | A counter | Only for taking turns ([[#6. Shared memory and semaphores\|V-A-03 §6]]) |
| Signal | Any processes on the same machine (if allowed) | Only a signal number | A nudge that something happened, not a way to send data ([[#7. Signals\|V-A-03 §7]]) |

```mermaid
flowchart TD
  Q{"What must be exchanged?"} -->|"Only 'something happened'"| SIG["Signal"]
  Q -->|"Data"| R{"Are the processes related (fork)?"}
  R -->|"Yes, one way"| P["Pipe"]
  R -->|"No"| T{"Shape of the data?"}
  T -->|"Byte stream, one way"| F["FIFO"]
  T -->|"Two-way stream / datagrams"| U["Unix domain socket"]
  T -->|"Typed messages"| MQ["Message queue"]
  T -->|"Large shared data, speed matters"| SHM["Shared memory + semaphore"]
```

## 3. Pipes

A **pipe** is a one-way channel: what one process writes into one end, the other reads from the other end, in the same order.

```c
int fd[2];
pipe(fd);              /* fd[0] = read end, fd[1] = write end */
/* fork(); then each process closes the end it doesn't use. */
```

- The pipe can only hold so much (64 KiB by default on Linux). When it's full, the writer waits until someone reads.
- The reader only sees "end of file" once **every** write end has been closed. If you forget to close an end you don't use, the reader waits forever and the program hangs.

## 4. Named pipes (FIFO)

```bash
mkfifo ./myfifo
```

A **FIFO** (first in, first out), or named pipe, is a pipe with a name in the file system, so unrelated programs can find it. One process opens it for writing (`O_WRONLY`) and another for reading (`O_RDONLY`). By default, each `open()` waits until the other side has opened it too (`O_NONBLOCK` changes that). Like a pipe, it's one long stream of bytes, so it doesn't keep separate messages apart.

## 5. System V message queues

A **message queue** is like a shared mailbox kept by the kernel. Each message is delivered whole, and readers can pick messages by type.

| Function | Purpose |
|---|---|
| `ftok()` | Make a key (a number both programs agree on) from a file path and an ID. Two different inputs can give the same key |
| `msgget()` | Create or open a queue |
| `msgsnd()` | Send a message |
| `msgrcv()` | Receive a message, optionally of one type only |
| `msgctl()` | Manage the queue; `IPC_RMID` deletes it |

- A message is a struct that **starts with a positive `long mtype`**, followed by the actual content. The size you pass, `msgsz`, counts only the content, not `mtype`.
- `msgrcv`'s `msgtyp`:

  | `msgtyp` | Receives |
  |---|---|
  | `0` | The first message of any type |
  | `> 0` | The first message of that type |
  | `< 0` | The first message with the lowest type ≤ \|msgtyp\| |

- **One way:** the server sends type 100, and the client receives type 100.
- **Both ways:** use two types, for example server → client = 100 and client → server = 200. Each side sends one type and receives the other. (For example, after `fork`, the parent sends while the child receives.)

```mermaid
sequenceDiagram
  participant S as Server
  participant Q as Message queue
  participant C as Client
  S->>Q: msgsnd(mtype = 100)
  Q->>C: msgrcv(msgtyp = 100)
  C->>Q: msgsnd(mtype = 200)
  Q->>S: msgrcv(msgtyp = 200)
```

## 6. Shared memory and semaphores

**Shared memory** is a block of memory that several processes can all see. It's the fastest way to share data, because nothing is copied. But nothing stops two processes from changing it at the same time. A **semaphore** is a counter that processes use to take turns: wait (count down) before using the shared data, signal (count up) when done.

System V functions:

| Function | Purpose |
|---|---|
| `shmget()` | Create or open a segment |
| `shmat()` / `shmdt()` | Connect the segment to this process's memory / disconnect it |
| `shmctl()` | Manage the segment; `IPC_RMID` marks it for deletion |
| `semget()` | Create or open a set of semaphores |
| `semop()` | Wait / signal (count down / count up) |
| `semctl()` | Set up, check or remove (`IPC_RMID`) |

- A segment marked `IPC_RMID` is only destroyed after the **last** process disconnects. `shmdt()` only disconnects the process that calls it. See [shmctl(2)](https://man7.org/linux/man-pages/man2/shmctl.2.html).
- Shared memory has no built-in way to take turns. Protect it with a semaphore or a mutex that processes can share.
- The POSIX versions (`shm_open` + `mmap`, `sem_open`) are simpler and work more like files.

These objects stay around after a program crashes. To see and clean up leftovers:

```bash
ipcs -m                  # shared memory segments
ipcs -q                  # message queues
ipcs -s                  # semaphore sets
ipcrm -m SHMID           # remove one segment by its ID
```

## 7. Signals

A **signal** is a short notice sent to a process, such as "please stop" (`SIGTERM`) or "the user pressed Ctrl+C" (`SIGINT`). It carries no data, only its number. The process can react with a function of its own, a **handler**.

| Function | Purpose |
|---|---|
| `sigaction()` | Set up a handler. **Use this one** |
| `signal()` | The older way to set a handler, `SIG_IGN` or `SIG_DFL`. It behaves differently on different systems |
| `kill(pid, sig)` | Send a signal to a process |
| `raise(sig)` | Send a signal to yourself |
| `alarm(n)` | Get `SIGALRM` after n seconds; `alarm(0)` cancels it |
| `pause()` | Sleep until a signal arrives. Only returns if a handler ran and finished |

```c
static volatile sig_atomic_t stop = 0;
static void on_sigint(int sig) { (void)sig; stop = 1; }   /* just set a flag */

struct sigaction sa = {0};
sa.sa_handler = on_sigint;
sigemptyset(&sa.sa_mask);
sigaction(SIGINT, &sa, NULL);
```

- A signal can interrupt your program anywhere, even in the middle of `printf`. So a handler may only call functions marked **async-signal-safe** (`write` yes; `printf` and `malloc` no). The safe pattern is to set a `volatile sig_atomic_t` flag in the handler and deal with it in the main loop.
- `SIGKILL` and `SIGSTOP` can't be caught, blocked or ignored.
- Sending signals from the shell (`kill`, `pkill`) is in [[linux-processes-and-ports_en|VII-E-04 Processes and Ports]].
