---
title: "V.A.01 GCC、静态库与共享库"
unlisted: true
permalink: notes/linux_handbook/c_gcc_and_libraries_zh
---

[[c-gcc-and-libraries_en|V.A.01 English]] · [[programming/languages/c/index|V.A.00 C 系统编程]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

本篇介绍用 GCC 编译和链接 C 程序，构建静态库（`.a`）和共享库（`.so`），动态加载器在运行时到哪里寻找共享库，以及用 `dlopen` 按需加载库。把这些命令自动化见 [[c-makefiles_zh|V.A.02 Makefile]]。

## 1. GCC 基础

```bash
gcc -Wall -Wextra -g -O2 main.c -o app          # 警告、调试信息、优化
gcc -c file.c -o file.o                          # 只编译
gcc file1.o file2.o -o app                       # 链接
gcc -I ./include main.c -L ./lib -lmylib -o app  # 头文件在 ./include，libmylib 在 ./lib
```

| 参数 | 添加的内容 |
|---|---|
| `-I DIR` | 头文件目录 |
| `-L DIR` | 库目录 |
| `-lNAME` | 链接 `libNAME.so` 或 `libNAME.a` |

把 `-l` 选项放在使用它们的源文件/目标文件**之后**；链接器从左到右解析。

## 2. 静态库（.a）

```bash
gcc -c *.c -I ../include                 # 1. 编译成目标文件
ar rcs libtest.a *.o                     # 2. 打包成归档文件
nm libtest.a                             # 3. 查看其中的符号
gcc main.c -I ./include -L ./lib -ltest -o app   # 4. 链接进程序
```

- 链接器把需要的目标文件复制**进**可执行文件：没有运行时依赖，但库每次更新都要重新链接，而且每个程序都带着自己的一份副本。
- 如果 `libtest.so` 和 `libtest.a` 同时存在，`-ltest` 优先使用 `.so`。用 `-l:libtest.a` 强制使用静态库。
- 链接一个 `.a` 并不会让整个程序变成静态链接（那是 `-static`）。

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

- **soname**（`libmymath.so.1`）被记录在程序中；只有不兼容的修改才提升主版本号。用 `readelf -d` 查看。
- `$ORIGIN` 表示“可执行文件所在的目录”；单引号防止 shell 展开它。

## 4. 动态加载器的搜索顺序

按以下顺序（见 `man ld.so`）：

1. 二进制文件中的 `DT_RPATH`（旧机制；存在 `DT_RUNPATH` 时被忽略）
2. `LD_LIBRARY_PATH`
3. 二进制文件中的 `DT_RUNPATH`：现代链接器下 `-Wl,-rpath` 生成的就是它
4. `/etc/ld.so.cache`，由 `sudo ldconfig` 根据 `/etc/ld.so.conf.d/*.conf` 生成
5. `/lib`、`/usr/lib`（及其多架构子目录）

因此可选的做法有：

| 范围 | 做法 |
|---|---|
| 当前 shell | `export LD_LIBRARY_PATH="$PWD/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"`：适合快速测试；避免全局设置 |
| 整个系统 | 把目录写进 `/etc/ld.so.conf.d/` 中的一个文件，然后 `sudo ldconfig` |
| 写进二进制文件 | `-Wl,-rpath,/absolute/dir` 或 `-Wl,-rpath,'$ORIGIN'` |

参见 [GCC 链接选项](https://gcc.gnu.org/onlinedocs/gcc/Link-Options.html)。

**Go / cgo：** 在源码中用 `#cgo LDFLAGS: -L… -l…` 或用 `CGO_LDFLAGS` 传递链接参数；rpath 也可以这样设置。参见 [cgo](https://go.dev/cmd/cgo/)。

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

- 用于插件和可选功能。
- 在 glibc 2.34+ 上，这些函数位于 libc 中；旧系统需要 `-ldl`。
- 对 C++ 库，要用 `extern "C"` 导出符号，避免名字被修饰（mangle）。
