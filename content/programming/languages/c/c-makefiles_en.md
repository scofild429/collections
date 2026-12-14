---
title: "V.A.02 Makefiles"
permalink: notes/linux_handbook/c_makefiles_en
---

[[c-makefiles_zh|V.A.02 中文版]] · [[programming/languages/c/index|V.A.00 C systems programming]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

`make` reruns only the build steps whose inputs changed. This note builds the same small C program three ways, from the simplest Makefile to one that finds source files and tracks headers automatically. The compiler commands themselves are in [[c-gcc-and-libraries_en|V.A.01 GCC and Libraries]].

## 1. Rules

A rule is `target: prerequisites` followed by recipe lines that **start with a TAB** (not spaces). Make rebuilds a target when a prerequisite is newer.

```mermaid
flowchart LR
  C["main.c, add.c, …"] -->|"%.o: %.c"| O["main.o, add.o, …"]
  O -->|"app: $(obj)"| A["app"]
  H["*.h (tracked through .d files)"] -.->|"edited header"| O
```

## 2. Three versions of a Makefile

| Version | Rebuilds | Adds |
|---|---|---|
| V1 | Everything, every time | Nothing: one rule |
| V2 | Only changed `.c` files | A pattern rule for objects |
| V3 | Only objects affected by a changed `.c` **or** header | Automatic file list, header tracking, `clean` |

**V1 — simplest** (rebuilds everything every time):

```makefile
app: main.c add.c sub.c mul.c
	gcc main.c add.c sub.c mul.c -o app
```

**V2 — incremental** (recompiles only changed `.c` files):

```makefile
app: main.o add.o sub.o mul.o
	gcc main.o add.o sub.o mul.o -o app

%.o: %.c
	gcc -c $< -o $@
```

**V3 — automatic file list, header tracking, clean target:**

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

`-MMD -MP` makes GCC write a `.d` file per object listing the headers it included; `-include` loads them, so editing a header rebuilds exactly the objects that use it.

## 3. Automatic variables

| Variable | Meaning |
|---|---|
| `$@` | The target |
| `$<` | The first prerequisite |
| `$^` | All prerequisites (without duplicates) |
| `$?` | Prerequisites newer than the target |
