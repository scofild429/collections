---
title: "V.A.03 IPC Mechanisms and Signals"
permalink: notes/linux_handbook/linux_ipc_mechanisms_en
---

[[linux-ipc-mechanisms_zh|V.A.03 中文版]] · [[programming/languages/c/index|V.A.00 C systems programming]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

How separate processes on one Linux machine exchange data and notifications: pipes, FIFOs, message queues, shared memory with semaphores, and signals. Threads inside **one** process share memory directly and are covered in [[c-posix-threads_en|V.A.04 POSIX Threads]]; finding and stopping processes from the shell is in [[linux-processes-and-ports_en|VII.E.04 Processes and Ports]].

## 1. Concurrency concepts

| Term | Meaning |
|---|---|
| **Concurrency** | Several tasks make progress during overlapping time periods. They may interleave on one core or run at the same time. |
| **Parallelism** | Work literally executes at the same time, on several cores. |
| **Synchronous vs asynchronous** | Whether a call returns with the result, or returns immediately and reports completion later. |
| **Blocking vs non-blocking** | Whether a call waits when it can't proceed (e.g., no data yet). This is a property of the API/file descriptor, not of the number of threads. |

## 2. Choosing an IPC mechanism

| Mechanism | Who can talk | Data | Notes |
|---|---|---|---|
| Pipe `pipe()` | Related processes (after `fork`) | Byte stream, one way | Simplest ([[#3. Pipes\|V.A.03 §3]]) |
| FIFO `mkfifo` | Any local processes | Byte stream, one way | Has a filesystem name ([[#4. Named pipes (FIFO)\|V.A.03 §4]]) |
| Unix domain socket | Any local processes | Stream or datagrams, two way | Most common modern choice; can pass file descriptors and check the peer's UID |
| Message queue (SysV `msg*`, POSIX `mq_*`) | Any local processes | Discrete messages with type/priority | Persists in the kernel until removed ([[#5. System V message queues\|V.A.03 §5]]) |
| Shared memory (SysV `shm*`, POSIX `shm_open` + `mmap`) | Any local processes | Shared bytes | Fastest; needs separate synchronization ([[#6. Shared memory and semaphores\|V.A.03 §6]]) |
| Semaphore (SysV `sem*`, POSIX `sem_*`) | Any local processes | Counter | Synchronization only ([[#6. Shared memory and semaphores\|V.A.03 §6]]) |
| Signal | Any local processes (permission permitting) | Signal number only | Notification, not data transfer ([[#7. Signals\|V.A.03 §7]]) |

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

```c
int fd[2];
pipe(fd);              /* fd[0] = read end, fd[1] = write end */
/* fork(); then each process closes the end it doesn't use. */
```

- A writer blocks when the pipe buffer (64 KiB by default on Linux) is full, until someone reads.
- The reader gets end-of-file only after **every** write end is closed — forgetting to close unused ends makes programs hang.

## 4. Named pipes (FIFO)

```bash
mkfifo ./myfifo
```

One process opens it `O_WRONLY`, another `O_RDONLY`. By default each `open()` blocks until the other side opens too (`O_NONBLOCK` changes that). Like a pipe, it is a byte stream: message boundaries are not preserved.

## 5. System V message queues

| Function | Purpose |
|---|---|
| `ftok()` | Derive an IPC key from a path + id (collisions are possible) |
| `msgget()` | Create or open a queue |
| `msgsnd()` | Send a message |
| `msgrcv()` | Receive a message, optionally by type |
| `msgctl()` | Control; `IPC_RMID` deletes the queue |

- A message is a struct that **starts with a positive `long mtype`**, followed by the payload. The size argument `msgsz` counts only the payload, not `mtype`.
- `msgrcv`'s `msgtyp`:

  | `msgtyp` | Receives |
  |---|---|
  | `0` | The first message of any type |
  | `> 0` | The first message of that type |
  | `< 0` | The first message with the lowest type ≤ \|msgtyp\| |

- **One-way pattern:** the server sends type 100, the client receives type 100.
- **Two-way pattern:** use two types, e.g. server → client = 100, client → server = 200; each side sends one type and receives the other (e.g. after `fork`, the parent sends while the child receives).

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

System V API:

| Function | Purpose |
|---|---|
| `shmget()` | Create or open a segment |
| `shmat()` / `shmdt()` | Attach to / detach from this process's address space |
| `shmctl()` | Control; `IPC_RMID` marks the segment for deletion |
| `semget()` | Create or open a semaphore set |
| `semop()` | Wait / signal (decrement / increment) |
| `semctl()` | Initialize, query, or remove (`IPC_RMID`) |

- A segment marked `IPC_RMID` is destroyed only after the **last** process detaches; `shmdt()` detaches only the caller. See [shmctl(2)](https://man7.org/linux/man-pages/man2/shmctl.2.html).
- Shared memory gives no synchronization of its own — protect it with a semaphore or a process-shared mutex.
- The POSIX equivalents (`shm_open` + `mmap`, `sem_open`) have a simpler, file-like API.

Inspect and clean up leftovers:

```bash
ipcs -m                  # shared memory segments
ipcs -q                  # message queues
ipcs -s                  # semaphore sets
ipcrm -m SHMID           # remove one segment by its ID
```

## 7. Signals

| Function | Purpose |
|---|---|
| `sigaction()` | Install a handler — **use this** |
| `signal()` | Older, less portable way to set a handler, `SIG_IGN`, or `SIG_DFL` |
| `kill(pid, sig)` | Send a signal to a process |
| `raise(sig)` | Send a signal to yourself |
| `alarm(n)` | Deliver `SIGALRM` after n seconds; `alarm(0)` cancels |
| `pause()` | Sleep until a signal arrives; returns only if a handler ran and returned |

```c
static volatile sig_atomic_t stop = 0;
static void on_sigint(int sig) { (void)sig; stop = 1; }   /* just set a flag */

struct sigaction sa = {0};
sa.sa_handler = on_sigint;
sigemptyset(&sa.sa_mask);
sigaction(SIGINT, &sa, NULL);
```

- A handler may only call **async-signal-safe** functions (`write` yes; `printf`, `malloc` no). Setting a `volatile sig_atomic_t` flag and handling it in the main loop is the safe pattern.
- `SIGKILL` and `SIGSTOP` can't be caught, blocked, or ignored.
- Sending signals from the shell (`kill`, `pkill`) is in [[linux-processes-and-ports_en|VII.E.04 Processes and Ports]].
