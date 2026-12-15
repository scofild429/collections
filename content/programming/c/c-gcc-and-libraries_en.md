---
title: "V-A-01 GCC and Libraries"
permalink: notes/linux_handbook/c_gcc_and_libraries_en
---

[[c-gcc-and-libraries_zh|V-A-01 中文版]] · [[programming/c/index|V-A C systems programming]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

To turn C code into a program, GCC first **compiles** each source file into machine code, then **links** the pieces together into one program. This page covers both steps, how to make reusable **libraries** (bundles of ready-made code) in two kinds, static (`.a`) and shared (`.so`), how Linux finds shared libraries when a program starts, and how a program can load a library later, while it runs, with `dlopen`. To run these commands automatically, see [[c-makefiles_en|V-A-02 Makefiles]].

## 1. GCC basics

```bash
gcc -Wall -Wextra -g -O2 main.c -o app          # warnings, debug info, optimization
gcc -c file.c -o file.o                          # compile only
gcc file1.o file2.o -o app                       # link
gcc -I ./include main.c -L ./lib -lmylib -o app  # headers in ./include, libmylib in ./lib
```

| Flag | Adds |
|---|---|
| `-I DIR` | A header directory |
| `-L DIR` | A library directory |
| `-lNAME` | Links `libNAME.so` or `libNAME.a` |

Put `-l` options **after** the source and object files that use them. The linker works from left to right, so it only picks what's needed from a library if it already knows it's needed.

## 2. Static libraries (.a)

```bash
gcc -c *.c -I ../include                 # 1. compile to object files
ar rcs libtest.a *.o                     # 2. bundle them into an archive
nm libtest.a                             # 3. inspect its symbols
gcc main.c -I ./include -L ./lib -ltest -o app   # 4. link into a program
```

- The linker copies the parts it needs **into** the program file. The program then runs without the library, but every library update means linking the program again, and each program carries its own copy.
- If both `libtest.so` and `libtest.a` exist, `-ltest` picks the `.so`. To force the static one, use `-l:libtest.a`.
- Linking one `.a` doesn't make the whole program static. For that, use `-static`.

## 3. Shared libraries (.so)

```bash
gcc -c -fPIC add.c sub.c                 # position-independent code
gcc -shared -Wl,-soname,libmymath.so.1 -o libmymath.so.1.0.0 add.o sub.o
ln -s libmymath.so.1.0.0 libmymath.so.1  # runtime name (the soname)
ln -s libmymath.so.1 libmymath.so        # link-time name, used by -lmymath

gcc -Wall -o mathDemo mathDemo.c -L. -lmymath -Wl,-rpath,'$ORIGIN'
./mathDemo
ldd ./mathDemo                           # which .so files will be loaded, from where
```

```mermaid
flowchart LR
  L["libmymath.so<br/>(link-time name, -lmymath)"] -->|"symlink"| S["libmymath.so.1<br/>(soname, recorded in the program)"]
  S -->|"symlink"| R["libmymath.so.1.0.0<br/>(real file)"]
```

A shared library is a separate file that the program loads each time it starts, so several programs can share one copy and pick up updates without relinking. **PIC** (position-independent code, `-fPIC`) lets it work wherever in memory it's loaded.

- The **soname** (`libmymath.so.1`) is the name recorded in the program. Only raise the first number (the major version) when a change would break programs built against the old version. Check it with `readelf -d`.
- `$ORIGIN` means "the folder the program is in". The single quotes stop the shell from replacing it with something else.

## 4. Where the dynamic loader looks

When a program starts, the **dynamic loader** (`ld.so`) finds its shared libraries. It looks in these places, in this order (see `man ld.so`):

1. `DT_RPATH` in the binary (legacy; ignored when `DT_RUNPATH` exists)
2. `LD_LIBRARY_PATH`
3. `DT_RUNPATH` in the binary: what `-Wl,-rpath` produces with modern linkers
4. `/etc/ld.so.cache`, built by `sudo ldconfig` from `/etc/ld.so.conf.d/*.conf`
5. `/lib`, `/usr/lib` (and their multiarch subdirectories)

So the options are:

| Scope | How |
|---|---|
| Per shell | `export LD_LIBRARY_PATH="$PWD/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"`: quick for testing, but don't set it for the whole system |
| System-wide | Add the directory to a file in `/etc/ld.so.conf.d/`, then `sudo ldconfig` |
| In the binary | `-Wl,-rpath,/absolute/dir` or `-Wl,-rpath,'$ORIGIN'` |

See [GCC link options](https://gcc.gnu.org/onlinedocs/gcc/Link-Options.html).

**Go / cgo:** when Go code calls C, pass the linker options with `#cgo LDFLAGS: -L… -l…` in the source, or with `CGO_LDFLAGS`. You can set an rpath the same way. See [cgo](https://go.dev/cmd/cgo/).

## 5. Load a library at runtime with dlopen

```c
#include <dlfcn.h>
#include <stdio.h>

int main(void) {
    void *handle = dlopen("./libmymath.so", RTLD_NOW);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }

    dlerror();                                            /* clear old errors */
    int (*add)(int, int) = (int (*)(int, int))dlsym(handle, "add");
    const char *err = dlerror();
    if (err) { fprintf(stderr, "%s\n", err); dlclose(handle); return 1; }

    printf("%d\n", add(2, 3));
    dlclose(handle);
    return 0;
}
```

- This is how plugins and optional features are usually loaded.
- On glibc 2.34 and later, these functions are part of the main C library. Older systems need `-ldl`.
- For C++ libraries, mark the functions with `extern "C"`. Otherwise C++ changes their names internally ("name mangling") and `dlsym` can't find them.
