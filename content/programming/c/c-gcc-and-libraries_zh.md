---
title: "V-A-01 GCC 与库"
unlisted: true
permalink: notes/linux_handbook/c_gcc_and_libraries_zh
---

[[c-gcc-and-libraries_en|V-A-01 English]] · [[programming/c/index|V-A C 系统编程]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

要把 C 代码变成程序，GCC 先把每个源文件 **编译**（compile）成机器码，再把这些部分 **链接**（link）成一个程序。这一篇讲这两步，讲怎么做两种可以重复使用的 **库**（library，一包现成的代码）：静态库（`.a`）和共享库（`.so`），讲程序启动时 Linux 怎么找到共享库，以及程序怎么在运行过程中用 `dlopen` 再加载一个库。要让这些命令自动执行，见 [[c-makefiles_zh|V-A-02 Makefile]]。

## 1. GCC 基础

```bash
gcc -Wall -Wextra -g -O2 main.c -o app          # 警告、调试信息、优化
gcc -c file.c -o file.o                          # 只编译
gcc file1.o file2.o -o app                       # 链接
gcc -I ./include main.c -L ./lib -lmylib -o app  # 头文件在 ./include，libmylib 在 ./lib
```

| 参数 | 加上的是 |
|---|---|
| `-I DIR` | 一个头文件目录 |
| `-L DIR` | 一个库目录 |
| `-lNAME` | 链接 `libNAME.so` 或 `libNAME.a` |

把 `-l` 选项放在用到它们的源文件和目标文件**后面**。链接器是从左往右处理的，只有已经知道需要什么，它才会从库里挑出来。

## 2. 静态库（.a）

```bash
gcc -c *.c -I ../include                 # 1. 编译成目标文件
ar rcs libtest.a *.o                     # 2. 打包成归档文件
nm libtest.a                             # 3. 查看其中的符号
gcc main.c -I ./include -L ./lib -ltest -o app   # 4. 链接进程序
```

- 链接器把需要的部分复制**进**程序文件。这样程序运行时不再需要这个库，但库每更新一次，就得重新链接程序，而且每个程序都带着自己的一份副本。
- 如果 `libtest.so` 和 `libtest.a` 都在，`-ltest` 会选 `.so`。要强制用静态的那个，写 `-l:libtest.a`。
- 链接一个 `.a` 并不会让整个程序变成静态链接。要那样，用 `-static`。

## 3. 共享库（.so）

```bash
gcc -c -fPIC add.c sub.c                 # 位置无关代码
gcc -shared -Wl,-soname,libmymath.so.1 -o libmymath.so.1.0.0 add.o sub.o
ln -s libmymath.so.1.0.0 libmymath.so.1  # 运行时名称（soname）
ln -s libmymath.so.1 libmymath.so        # 链接时名称，供 -lmymath 使用

gcc -Wall -o mathDemo mathDemo.c -L. -lmymath -Wl,-rpath,'$ORIGIN'
./mathDemo
ldd ./mathDemo                           # 会加载哪些 .so 文件，从哪里加载
```

```mermaid
flowchart LR
  L["libmymath.so<br/>（链接时名称，-lmymath）"] -->|"符号链接"| S["libmymath.so.1<br/>（soname，记录在程序中）"]
  S -->|"符号链接"| R["libmymath.so.1.0.0<br/>（真实文件）"]
```

共享库是一个单独的文件，程序每次启动时去加载它，所以好几个程序可以共用一份，库更新了也不用重新链接。**PIC**（位置无关代码，`-fPIC`）让它不管被加载到内存的哪个位置都能正常工作。

- **soname**（`libmymath.so.1`）是记录在程序里的名字。只有当改动会让按旧版本构建的程序出问题时，才提升第一个数字（主版本号）。用 `readelf -d` 查看它。
- `$ORIGIN` 表示“程序所在的文件夹”。单引号防止 shell 把它替换成别的东西。

## 4. 动态加载器的搜索顺序

程序启动时，由 **动态加载器**（dynamic loader，`ld.so`）去找它的共享库。它按下面的顺序找这些地方（见 `man ld.so`）：

1. 二进制文件中的 `DT_RPATH`（旧机制；有 `DT_RUNPATH` 时会被忽略）
2. `LD_LIBRARY_PATH`
3. 二进制文件中的 `DT_RUNPATH`：现代链接器下 `-Wl,-rpath` 生成的就是它
4. `/etc/ld.so.cache`，由 `sudo ldconfig` 根据 `/etc/ld.so.conf.d/*.conf` 生成
5. `/lib`、`/usr/lib`（及其多架构子目录）

所以你可以这样做：

| 范围 | 做法 |
|---|---|
| 当前 shell | `export LD_LIBRARY_PATH="$PWD/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"`：测试时方便，但不要给整个系统设置它 |
| 整个系统 | 把目录写进 `/etc/ld.so.conf.d/` 中的一个文件，然后 `sudo ldconfig` |
| 写进二进制文件 | `-Wl,-rpath,/absolute/dir` 或 `-Wl,-rpath,'$ORIGIN'` |

参见 [GCC 链接选项](https://gcc.gnu.org/onlinedocs/gcc/Link-Options.html)。

**Go / cgo：** Go 代码调用 C 时，在源码里用 `#cgo LDFLAGS: -L… -l…`，或者用 `CGO_LDFLAGS` 来传递链接选项。rpath 也可以这样设置。参见 [cgo](https://go.dev/cmd/cgo/)。

## 5. 用 dlopen 在运行时加载库

```c
#include <dlfcn.h>
#include <stdio.h>

int main(void) {
    void *handle = dlopen("./libmymath.so", RTLD_NOW);
    if (!handle) { fprintf(stderr, "%s\n", dlerror()); return 1; }

    dlerror();                                            /* 清除旧的错误 */
    int (*add)(int, int) = (int (*)(int, int))dlsym(handle, "add");
    const char *err = dlerror();
    if (err) { fprintf(stderr, "%s\n", err); dlclose(handle); return 1; }

    printf("%d\n", add(2, 3));
    dlclose(handle);
    return 0;
}
```

- 插件和可选功能通常就是这样加载的。
- 在 glibc 2.34 及以后的版本里，这些函数属于主 C 库。较老的系统需要加 `-ldl`。
- 对 C++ 库，要给函数加上 `extern "C"`。否则 C++ 会在内部改掉它们的名字（“名字修饰”，name mangling），`dlsym` 就找不到了。
