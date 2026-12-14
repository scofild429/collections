---
title: "V.A.02 Makefile"
unlisted: true
permalink: notes/linux_handbook/c_makefiles_zh
---

[[c-makefiles_en|V.A.02 English]] · [[programming/languages/c/index|V.A.00 C 系统编程]] · [[linux-handbook-overview_zh|VII.A.01 Linux 手册]]

`make` 只重新执行输入发生变化的构建步骤。本篇用三种方式构建同一个小型 C 程序，从最简单的 Makefile 到能自动查找源文件并跟踪头文件的版本。编译器命令本身见 [[c-gcc-and-libraries_zh|V.A.01 GCC 与库]]。

## 1. 规则

一条规则是 `目标: 依赖`，后面跟着以 **TAB 开头**（不是空格）的命令行。当某个依赖比目标新时，make 会重新构建该目标。

```mermaid
flowchart LR
  C["main.c、add.c、…"] -->|"%.o: %.c"| O["main.o、add.o、…"]
  O -->|"app: $(obj)"| A["app"]
  H["*.h（通过 .d 文件跟踪）"] -.->|"修改了头文件"| O
```

## 2. Makefile 的三个版本

| 版本 | 重新构建的范围 | 新增内容 |
|---|---|---|
| V1 | 每次都全部重建 | 无：只有一条规则 |
| V2 | 只重新编译改动过的 `.c` 文件 | 目标文件的模式规则 |
| V3 | 只重建受改动的 `.c` **或**头文件影响的目标文件 | 自动文件列表、头文件跟踪、`clean` |

**V1：最简单**（每次都全部重建）：

```makefile
app: main.c add.c sub.c mul.c
	gcc main.c add.c sub.c mul.c -o app
```

**V2：增量构建**（只重新编译改动过的 `.c` 文件）：

```makefile
app: main.o add.o sub.o mul.o
	gcc main.o add.o sub.o mul.o -o app

%.o: %.c
	gcc -c $< -o $@
```

**V3：自动文件列表、头文件跟踪、clean 目标：**

```makefile
CC      := gcc
CFLAGS  := -Wall -Wextra -O2 -MMD -MP
src     := $(wildcard *.c)
obj     := $(src:.c=.o)
target  := app

$(target): $(obj)
	$(CC) $^ -o $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

-include $(obj:.o=.d)

.PHONY: clean
clean:
	rm -f $(obj) $(obj:.o=.d) $(target)
```

`-MMD -MP` 让 GCC 为每个目标文件写一个 `.d` 文件，列出它包含的头文件；`-include` 加载这些文件，因此修改一个头文件时，恰好会重建用到它的那些目标文件。

## 3. 自动变量

| 变量 | 含义 |
|---|---|
| `$@` | 目标 |
| `$<` | 第一个依赖 |
| `$^` | 所有依赖（去重） |
| `$?` | 比目标新的依赖 |
