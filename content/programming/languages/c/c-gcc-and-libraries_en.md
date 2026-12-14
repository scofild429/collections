---
title: "V.A.01 GCC, Static and Shared Libraries"
permalink: notes/linux_handbook/c_gcc_and_libraries_en
---

[[c-gcc-and-libraries_zh|V.A.01 中文版]] · [[programming/languages/c/index|V.A.00 C systems programming]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Compiling and linking C with GCC, building static (`.a`) and shared (`.so`) libraries, where the dynamic loader finds shared libraries at run time, and loading a library on demand with `dlopen`. Automating these commands is in [[c-makefiles_en|V.A.02 Makefiles]].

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

Put `-l` options **after** the sources/objects that use them; the linker resolves left to right.

## 2. Static libraries (.a)

```bash
gcc -c *.c -I ../include                 # 1. compile to object files
ar rcs libtest.a *.o                     # 2. bundle them into an archive
nm libtest.a                             # 3. inspect its symbols
gcc main.c -I ./include -L ./lib -ltest -o app   # 4. link into a program
```

- The linker copies the needed object files **into** the executable: no runtime dependency, but every library update means relinking, and each program carries its own copy.
- If both `libtest.so` and `libtest.a` exist, `-ltest` prefers the `.so`. Force the static one with `-l:libtest.a`.
- Linking one `.a` doesn't make the whole program static (that's `-static`).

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

- The **soname** (`libmymath.so.1`) is recorded in the program; bump the major number only for incompatible changes. Check with `readelf -d`.
- `$ORIGIN` means "the directory of the executable"; single quotes stop the shell from expanding it.

## 4. Where the dynamic loader looks

In order (see `man ld.so`):

1. `DT_RPATH` in the binary (legacy; ignored when `DT_RUNPATH` exists)
2. `LD_LIBRARY_PATH`
3. `DT_RUNPATH` in the binary: what `-Wl,-rpath` produces with modern linkers
4. `/etc/ld.so.cache`, built by `sudo ldconfig` from `/etc/ld.so.conf.d/*.conf`
5. `/lib`, `/usr/lib` (and their multiarch subdirectories)

So the options are:

| Scope | How |
|---|---|
| Per shell | `export LD_LIBRARY_PATH="$PWD/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"`: quick for testing; avoid setting it globally |
| System-wide | Add the directory to a file in `/etc/ld.so.conf.d/`, then `sudo ldconfig` |
| In the binary | `-Wl,-rpath,/absolute/dir` or `-Wl,-rpath,'$ORIGIN'` |

See [GCC link options](https://gcc.gnu.org/onlinedocs/gcc/Link-Options.html).

**Go / cgo:** pass linker flags with `#cgo LDFLAGS: -L… -l…` in the source or `CGO_LDFLAGS`; an rpath can be set the same way. See [cgo](https://go.dev/cmd/cgo/).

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

- Used for plugins and optional features.
- On glibc 2.34+ these functions are in libc; older systems need `-ldl`.
- For C++ libraries, export the symbols with `extern "C"` so the names aren't mangled.
