---
title: "HPC Fundamentals: Compute, Memory, and Storage"
aliases:
  - HPC
craft_id: 05CD040B-D59E-4D8D-9569-D99604DD67B2
craft_source: "craftdocs://open?spaceId=f0e27734-d8b8-47ce-be9d-9b35def0cb70&blockId=05CD040B-D59E-4D8D-9569-D99604DD67B2"
imported: 2026-09-27
---

# HPC Fundamentals: Compute, Memory, and Storage

How fast an HPC system really runs depends on three things: how many floating-point operations the cores can issue (**compute**), whether memory can feed them fast enough (**memory**), and whether data can be read and written at scale (**storage**). These notes cover each in turn, with an illustrative calculation. They describe general architecture, not any particular HPC center.

## 1. Compute: SIMD, precision, and peak FLOP/s

### SIMD and vector width

**SIMD** (*Single Instruction, Multiple Data*) means one instruction applies the same operation to several data elements packed into a wide vector register.

| Instruction set | Register width | FP64 lanes | FP32 lanes | FP16/BF16 lanes |
|---|---:|---:|---:|---:|
| x86 SSE, Arm NEON | 128 bits | 2 | 4 | 8 |
| x86 AVX / AVX2 | 256 bits | 4 | 8 | 16 |
| x86 AVX-512 | 512 bits | 8 | 16 | 32 |
| Arm SVE / SVE2 | 128–2048 bits (chip-specific) | width ÷ 64 | width ÷ 32 | width ÷ 16 |

Lanes = register width ÷ element size. Halving the precision doubles the lanes, and also halves array storage, so the same cache holds twice as many elements.

Vector width in the instruction set is not the same as hardware width. For example, AMD Zen 4 supports AVX-512 but executes most 512-bit operations as two halves on 256-bit datapaths. Intel consumer CPUs since 12th gen (Alder Lake) do not expose AVX-512 at all. Always check the specific microarchitecture. See [Intel AVX-512 overview](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-avx-512-instructions.html).

### Floating-point precision

| Format | Total bits | Significand bits | ≈ Decimal digits | Machine epsilon | Largest finite value |
|---|---:|---:|---:|---:|---:|
| FP64 (double) | 64 | 53 | 15.9 | 2.2 × 10⁻¹⁶ | 1.8 × 10³⁰⁸ |
| FP32 (single) | 32 | 24 | 7.2 | 1.2 × 10⁻⁷ | 3.4 × 10³⁸ |
| FP16 (half) | 16 | 11 | 3.3 | 9.8 × 10⁻⁴ | 65 504 |
| BF16 (bfloat16) | 16 | 8 | 2.4 | 7.8 × 10⁻³ | 3.4 × 10³⁸ |

(Significand bits include the implicit leading bit. BF16 keeps FP32's range but has far less precision; it is common in machine learning, rarely in classic simulation.)

Lower precision is faster and smaller, but it fails in specific ways:

- **Absorption** — adding a small number to a much larger one can lose the small number entirely.
- **Cancellation** — subtracting two nearly equal numbers leaves few correct digits.
- **Overflow / underflow** — results outside the representable range become infinity, or lose precision as subnormals, or flush to zero.
- **Order dependence** — floating-point addition is not associative, so a parallel reduction that changes the summation order can change the rounded result. FP64 has all of these problems too, just at much smaller scales.

Example of absorption in FP32: at 2²⁴ = 16 777 216 the gap between adjacent FP32 numbers is 2, so adding 1 changes nothing.

```python
import struct

def fp32(value):
    """Round a Python float (FP64) to the nearest FP32 value."""
    return struct.unpack("f", struct.pack("f", value))[0]

large = fp32(2**24)
assert fp32(large + 1.0) == large          # +1 is absorbed
assert fp32(large + 2.0) == large + 2.0    # +2 survives
```

Choose precision by the error your algorithm can tolerate and its numerical stability, not by speed alone. Mixed precision (e.g., compute in FP32, accumulate in FP64) is a common compromise.

### FLOPs, FMA, latency, and throughput

- A **FLOP** is one floating-point operation; **FLOP/s** is a rate.
- **FMA** (fused multiply-add) computes `a * b + c` with a single rounding. By convention it counts as **2 FLOPs per element**.
- **Latency** = cycles until a result can be used. **Throughput** = how many independent instructions can start per cycle.

These two are very different. On many recent x86 cores an FMA has about 4 cycles of latency, and two FMA units can each start a new one every cycle. A loop with a single accumulator (`sum += a[i] * b[i]`) waits for the previous result each time and reaches only a fraction of peak. To keep both units busy you need about latency × throughput = 4 × 2 = **8 independent accumulators** (compilers do this when allowed to reassociate, e.g., `-ffast-math` or OpenMP `reduction`). Check the specific processor's tables in the [Intel optimization reference](https://cdrdv2-public.intel.com/814199/356477-Optimization-Reference-Manual-V2-002.pdf) or similar vendor data.

### Theoretical peak FLOP/s

$$
P_\text{peak} = N_\text{cores} \times f \times \underbrace{\frac{W}{b} \times 2 \times N_\text{FMA}}_{\text{FLOPs per core per cycle}}
$$

where $f$ is the sustained clock frequency, $W$ the vector width in bits, $b$ the element size in bits, 2 the FLOPs per FMA, and $N_\text{FMA}$ the number of full-width FMA instructions a core can start per cycle.

**Worked example** — assume:

- 512-bit vectors on FP32: $W/b = 512/32 = 16$ elements per instruction
- 2 full-width FMA instructions per core per cycle
- 32 physical cores, sustaining 3.0 GHz under this vector load

$$
P = 32 \times 3.0\times10^9 \times 16 \times 2 \times 2 = 6.144\times10^{12}\ \text{FLOP/s}
$$

That is **6.144 TFLOP/s in FP32**, or **3.072 TFLOP/s in FP64** (8 lanes instead of 16).

Caveats:

- This is an arithmetic ceiling, never a measured application speed.
- Clocks under heavy vector load are often lower than the advertised base/boost clock.
- Count **physical cores**. SMT/Hyper-Threading siblings share the same FMA units and add no peak FLOP/s.

### Roofline: will the program reach the peak?

Most programs are limited by **memory bandwidth**, not arithmetic. The roofline model makes this explicit:

$$
P_\text{attainable} = \min\left(P_\text{peak},\ I \times B_\text{mem}\right),
\qquad I = \frac{\text{FLOPs}}{\text{bytes moved to/from memory}}
$$

$I$ is the **arithmetic intensity** of the kernel and $B_\text{mem}$ the memory bandwidth.

Continue the example in FP64 (3.072 TFLOP/s) with 8 channels of DDR4-3200: $B_\text{mem} = 8 \times 25.6 = 204.8$ GB/s.

- **Machine balance** = 3072 / 204.8 ≈ **15 FLOP/byte**. A kernel needs at least this intensity to be compute-bound.
- **STREAM triad** `a[i] = b[i] + s * c[i]`: 2 FLOPs per 24 bytes (read `b`, `c`; write `a`) → $I ≈ 0.083$ → at most ≈ **17 GFLOP/s**, about 0.6 % of peak.
- **Dense matrix multiply** (blocked DGEMM) reuses data from cache, reaches high intensity, and can get close to peak.

So the first optimization question is usually "how do I move fewer bytes?" (cache blocking, data layout, lower precision), not "how do I issue more FLOPs?".

## 2. Hardware hierarchy

```text
Cluster
└── Node (one server, one OS instance)
    ├── Socket ── CPU package (one or more dies / chiplets)
    │   ├── NUMA domain(s): memory controllers + local DRAM
    │   ├── Shared last-level cache (L3)
    │   └── Core: own L1/L2 caches, vector + FMA units
    │       └── Hardware threads (SMT), e.g. 2 per core
    ├── Accelerators (GPUs) on PCIe / NVLink
    └── Network interface (InfiniBand, Ethernet/RoCE) → other nodes
```

| Term | Meaning |
|---|---|
| Cluster | Many nodes connected by a fast network and managed together (scheduler, shared filesystems). Nodes need not be identical. |
| Compute node | One server running its own OS; the unit a batch scheduler such as Slurm allocates. |
| Motherboard | Board holding the sockets, memory slots, and I/O. Usually one per node; a dense chassis (e.g., "2U4N") holds several nodes, each with its own board. |
| Socket | Physical slot for one CPU package. |
| CPU package | The physical processor: cores, caches, memory controllers, and I/O. May contain several dies (e.g., AMD EPYC chiplets). |
| Core | An independent execution unit with its own registers, L1/L2 caches, and vector units. |
| Logical CPU / hardware thread | What the OS schedules. With SMT, several share one core's execution units. |

- Intel **Hyper-Threading** is one SMT implementation, usually 2 threads per core. SMT helps hide stalls but does not double compute; for FLOP-bound HPC codes it is often disabled or left unused.
- Modern CPUs have **integrated memory controllers**. The old design with a separate "northbridge" memory controller is historical.

## 3. Memory: UMA, NUMA, and cache coherence

### UMA — Uniform Memory Access

Every core sees roughly the **same latency and bandwidth** to all of memory. Classic single-bus symmetric multiprocessors were UMA. Don't confuse UMA with "unified memory" (CPU and GPU sharing one memory pool, as in Apple silicon or CUDA Unified Memory) — that is a different idea.

### NUMA — Non-Uniform Memory Access

Memory is split into **locality domains** (NUMA nodes). Access to the local node is faster than access to a remote one. See [Linux NUMA documentation](https://docs.kernel.org/mm/numa.html).

- In a typical two-socket server, each socket has its own memory controllers and DRAM. A remote access travels over the socket interconnect (Intel UPI, AMD Infinity Fabric). The hardware handles this; no software on the other CPU has to forward the data, and the line may even come from another core's cache instead of DRAM.
- **One socket is not always one NUMA node.** Intel *Sub-NUMA Clustering* and AMD EPYC *NPS2/NPS4* split one socket into several nodes. Conversely, **memory-only NUMA nodes** (no CPUs) appear for CXL-attached memory or HBM in flat mode.

### Cache coherence and false sharing

Cache coherence keeps every core's view of a cache line consistent. In the common invalidation-based protocols (MESI and variants), a write **invalidates** other cores' copies; they re-fetch the line when they next read it.

Two practical consequences:

- **False sharing** — coherence works on whole cache lines (typically 64 bytes). If two threads write *different* variables that sit in the same line, the line ping-pongs between their caches and performance collapses. Fix it by padding or aligning per-thread data to the line size.
- Coherence is **not synchronization**. It does not make a sequence of operations atomic or ordered; use atomics, locks, and the language's memory model for that.

### Working with NUMA in practice

- **Keep threads near their data.** Under Linux's default policy a page is placed on the NUMA node of the thread that first writes it (**first touch**). So initialize data in parallel, with the same threads that later use it. See [Linux NUMA memory policy](https://docs.kernel.org/admin-guide/mm/numa_memory_policy.html).
- **Pin threads.** If threads migrate after first touch, their data becomes remote. Pinning without matching memory placement does not help either.
- Inspect the real topology instead of assuming it:

```bash
lscpu                                # sockets, cores, threads, caches, NUMA nodes
lscpu -e=CPU,CORE,SOCKET,NODE        # which logical CPU belongs where
numactl --hardware                   # nodes, their memory, and the distance matrix
numastat                             # per-node allocation hits/misses
```

`numactl` and `numastat` come from the `numactl` package. To control placement:

```bash
numactl --cpunodebind=0 --membind=0 ./app    # run on node 0 using only node-0 memory
numactl --interleave=all ./app               # spread pages across nodes (for bandwidth-bound shared data)

# OpenMP: one thread per core, packed close together
export OMP_PLACES=cores OMP_PROC_BIND=close
```

See [`numactl(8)`](https://man7.org/linux/man-pages/man8/numactl.8.html).

## 4. Parallel programming models: OpenMP and MPI

| Model | Typical use | Notes |
|---|---|---|
| **OpenMP** | Threads sharing memory inside one node | Compiler directives (`#pragma omp parallel for`). Also supports tasks and GPU offload (`target`). |
| **MPI** | Separate processes exchanging messages, across nodes | Also works inside one node. Includes collective operations, one-sided communication, and shared-memory windows. |
| **Hybrid MPI + OpenMP** | MPI between processes (often one per socket or NUMA node), OpenMP threads inside each | Fewer, larger MPI ranks; needs careful placement and a sufficient MPI thread level. |
| **CUDA / HIP / SYCL** | GPU kernels | Usually combined with MPI across nodes. |

"OpenMP = shared memory, MPI = distributed memory" is a good starting rule, not a hard restriction. See [OpenMP scope](https://www.openmp.org/spec-html/5.2/openmpse1.html) and [MPI background](https://www.mpi-forum.org/docs/mpi-4.1/mpi41-report/node13.htm).

Hybrid example on a Slurm cluster: 4 MPI ranks per node, 8 OpenMP threads each, every thread pinned to its own core.

```bash
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=4
#SBATCH --cpus-per-task=8
export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export OMP_PLACES=cores OMP_PROC_BIND=close
# Pass --cpus-per-task to srun explicitly: some Slurm versions don't inherit it from sbatch.
srun --cpus-per-task=$SLURM_CPUS_PER_TASK --cpu-bind=cores ./app
```

In the code, initialize MPI with the thread level you need, e.g. `MPI_Init_thread(&argc, &argv, MPI_THREAD_FUNNELED, &provided)` when only the main thread makes MPI calls, and check `provided`.

## 5. Storage hardware: HDD, SSD, NVMe

**HDD/SSD is the storage medium; SATA/SAS/NVMe is the interface/protocol.** An SSD can be SATA, SAS, or NVMe.

| Device | Sequential throughput | Random-access latency |
|---|---|---|
| HDD (7200 rpm) | ~150–280 MB/s | ~5–10 ms (≈ 100–200 random IOPS) |
| SATA SSD | ~550 MB/s (capped by the 6 Gb/s link) | tens of µs |
| NVMe SSD, PCIe 4.0 ×4 | up to ~7 GB/s | ~10–100 µs |
| NVMe SSD, PCIe 5.0 ×4 | up to ~14 GB/s | ~10–100 µs |

(Order-of-magnitude figures; real numbers depend on the device, queue depth, and workload.)

Why NVMe is faster than SATA beyond raw link speed:

- **Queues** — SATA/AHCI has 1 command queue of 32 entries. NVMe allows up to ~64 K I/O queues of up to ~64 K entries each, typically one per CPU core, so cores submit I/O without sharing a lock.
- **Leaner protocol** — fewer register accesses per command. See [why NVMe has lower latency](https://nvmexpress.org/faq-items/why-does-nvme-technology-have-lower-latency-than-sata-or-sas/).
- The drive transfers data by **DMA**, but it is still block storage: it is not load/store-addressable like RAM, and it still needs a driver and some CPU work.

**NVMe over Fabrics (NVMe-oF)** carries the same protocol over a network — RDMA (InfiniBand, [[RDMA_RoCE_Overview_EN|RoCE]]), TCP, or Fibre Channel — so remote flash behaves almost like a local drive. See [NVM Express specifications](https://nvmexpress.org/specifications/).

Rule of thumb: HDDs give cheap capacity (archives, large sequential data); SSDs give low latency and high IOPS (metadata, small random I/O, scratch).

## 6. Parallel and distributed filesystems

### Why they exist

A single NFS server becomes a bottleneck when thousands of processes read and write at once. Parallel filesystems solve this with two ideas:

1. **Separate metadata from data.** Metadata (names, directories, permissions, file layout) is handled by metadata servers; file contents live on many storage servers.
2. **Stripe files across servers.** One large file is split into chunks on many storage targets, so many clients — or one client with many streams — use the aggregate bandwidth of all of them.

### Typical storage tiers at an HPC site

| Tier | Purpose | Typical properties |
|---|---|---|
| Home | Source code, configs, small files | Small quota, backed up, often NFS |
| Project / work | Shared group data | Larger quota, maybe backed up |
| Scratch | Running jobs' I/O | Fastest parallel filesystem, not backed up, old files purged |
| Archive | Long-term retention | Tape or object storage, slow to recall |

Which filesystem serves which tier is a site decision.

### Lustre

Lustre (not "Luster") is the most widely used open-source parallel filesystem on large supercomputers. It gives clients a normal POSIX filesystem view. Its components:

| Service | Target (storage) | Role |
|---|---|---|
| MGS — management server | MGT | Cluster configuration |
| MDS — metadata server | MDT | Namespace: directories, names, permissions, file layouts |
| OSS — object storage server | OST | File contents, striped across OSTs |

- **Scaling metadata**: *DNE* (Distributed Namespace) spreads directories over several MDTs.
- **Small files**: *Data-on-MDT* (DoM) can keep the first part of a file on the MDT, so separation of data and metadata is not absolute.
- Servers run in the kernel on ldiskfs (ext4-based) or ZFS backends, tightly tied to specific kernel versions. Powerful, but operationally demanding.

Useful client commands:

```bash
lfs df -h                          # capacity of every MDT and OST
lfs getstripe file                 # how a file is striped
lfs setstripe -c 8 -S 4M dir/      # new files in dir/: 8 OSTs, 4 MiB stripes
```

Wider striping helps large files accessed in parallel; it hurts many small files. See [Lustre architecture](https://wiki.lustre.org/Lustre_Architecture_for_Admins).

### IBM Storage Scale (GPFS)

A commercial parallel filesystem widely used in HPC and enterprise. Unlike Lustre it has **no dedicated metadata server**: metadata is distributed across the nodes, and each file's metadata is coordinated by a node currently using it. It stripes data across all disks and offers policy-driven tiering (e.g., to tape).

### BeeGFS

BeeGFS uses the same split into **management**, **metadata**, and **storage** services plus a **client**, and stripes files across storage targets. See [BeeGFS architecture](https://doc.beegfs.io/latest/architecture/overview.html).

It is often called "easier than Lustre" because its servers are ordinary **user-space daemons** running on top of standard local filesystems (ext4, XFS, ZFS); only the client is a kernel module. That makes installation and upgrades simpler. "Easy" still depends on scale and on how high availability is handled.

### Ceph and CephFS

Ceph is a general-purpose distributed storage system built on **RADOS** (a reliable object store). It provides three interfaces on top of RADOS: object (**RGW**, S3-compatible), block (**RBD**), and filesystem (**CephFS**). See [Ceph architecture](https://docs.ceph.com/en/latest/architecture/).

| Component | Role |
|---|---|
| OSD | Stores objects on one disk; handles replication/erasure coding and recovery |
| MON | Keeps the cluster map (quorum) |
| MGR | Monitoring and management modules |
| MDS | CephFS only: coordinates the namespace and caches metadata |

- Both CephFS metadata and file data are stored as objects in **RADOS pools**; the MDS daemons manage metadata but don't own separate disks.
- **CRUSH** rules map each pool's data to OSDs and failure domains. Nothing puts metadata on SSD automatically, but you can give the metadata pool a rule that selects SSD/NVMe OSDs — Ceph recommends fast storage for it. See [creating a CephFS filesystem](https://docs.ceph.com/en/latest/cephfs/createfs/) and [CRUSH maps](https://docs.ceph.com/en/latest/rados/operations/crush-map/).
- Strengths: self-healing, flexible replication/erasure coding, one cluster serving object, block, and file. It is chosen more for flexibility and resilience than for maximum streaming bandwidth. Some HPC sites use CephFS for home or project space; scratch is more often Lustre, Storage Scale, or BeeGFS.

### Comparison

| | Lustre | Storage Scale (GPFS) | BeeGFS | CephFS | NFS |
|---|---|---|---|---|---|
| Metadata | Dedicated MDS/MDT; DNE scales out | Distributed across nodes | Dedicated metadata service(s) | MDS daemons; stored in RADOS | Single server |
| Data | Striped across OSTs | Striped across all disks | Striped across storage targets | Objects placed by CRUSH | One server |
| Server software | Kernel space | Kernel space | User space | User space | Kernel or user space |
| Typical HPC role | Large-scale scratch | Scratch, project, enterprise | Scratch on small/medium clusters | Home/project, cloud storage | Home, software trees |
