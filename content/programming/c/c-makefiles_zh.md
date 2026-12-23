---
title: "V-A-02 Makefile"
unlisted: true
permalink: notes/linux_handbook/c_makefiles_zh
---

[[c-makefiles_en|V-A-02 English]] · [[programming/c/index|V-A C 系统编程]] · [[linux-handbook-overview_zh|VII-A-01 Linux 手册]]

把 C 源代码变成程序要经过好几步，每改一点就把所有步骤重做一遍很浪费时间。`make` 记得各部分之间谁依赖谁，只重做那些输入变了的步骤。这些指令写在一个叫 **Makefile** 的文件里。

这一篇用三种方式构建同一个小小的 C 程序，从最简单的 Makefile，到能自己找到源文件、自己跟踪头文件的版本。编译器命令本身见 [[c-gcc-and-libraries_zh|V-A-01 GCC 与库]]。

## 1. 规则

Makefile 是一串规则。每条规则写成 `目标: 依赖`，意思是“这个文件是用那些文件做出来的”。下面几行是 **配方**（recipe），也就是生成它的命令，每一行都**必须以 TAB 开头**，不能用空格。只要有一个依赖比目标新，make 就会重新生成这个目标。

```mermaid
flowchart LR
  C["main.c、add.c、…"] -->|"%.o: %.c"| O["main.o、add.o、…"]
  O -->|"app: $(obj)"| A["app"]
  H["*.h（通过 .d 文件跟踪）"] -.->|"修改了头文件"| O
```

## 2. Makefile 的三个版本

| 版本 | 重新构建的范围 | 新增内容 |
|---|---|---|
| V1 | 每次都全部重建 | 没有新增：只有一条规则 |
| V2 | 只重新编译改动过的 `.c` 文件 | 一条适用于所有目标文件（`.o`）的通用规则 |
| V3 | 只重建受改动的 `.c` **或**头文件影响的目标文件 | 自己找文件、跟踪头文件、加上 `clean` |

**目标文件**（object file，`.o`）是一个源文件翻译成的机器码，但还没有和别的部分拼成一个程序。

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

**V3：自己找文件、跟踪头文件、加一个 clean 目标：**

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

`-MMD -MP` 让 GCC 给每个目标文件写一个小小的 `.d` 文件，列出它用到的头文件。`-include` 会读入这些清单，所以你改了一个头文件，只有用到它的那些目标文件会被重建。

## 3. 自动变量

make 会在每条规则里自动填好这些变量，你就不用反复写文件名了：

| 变量 | 含义 |
|---|---|
| `$@` | 目标 |
| `$<` | 第一个依赖 |
| `$^` | 所有依赖（去重） |
| `$?` | 比目标新的依赖 |
