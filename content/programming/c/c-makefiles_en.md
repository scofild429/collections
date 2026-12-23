---
title: "V-A-02 Makefiles"
permalink: notes/linux_handbook/c_makefiles_en
---

[[c-makefiles_zh|V-A-02 中文版]] · [[programming/c/index|V-A C systems programming]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Turning C source code into a program takes several steps, and redoing all of them after every small edit wastes time. `make` remembers how the pieces depend on each other and only redoes the steps whose inputs have changed. The instructions go in a file called a **Makefile**.

This page builds the same small C program three ways, from the simplest Makefile to one that finds the source files and tracks header files by itself. The compiler commands themselves are in [[c-gcc-and-libraries_en|V-A-01 GCC and Libraries]].

## 1. Rules

A Makefile is a list of rules. Each rule says `target: prerequisites`, meaning "this file is made from those files". The lines below it, the **recipe**, are the commands that make it, and each one **must start with a TAB**, not spaces. Make rebuilds a target when any of its prerequisites is newer than it.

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
| V2 | Only the `.c` files that changed | One general rule for all object (`.o`) files |
| V3 | Only the object files affected by a changed `.c` **or** header file | Finds files by itself, tracks headers, adds `clean` |

An **object file** (`.o`) is one source file translated to machine code but not yet joined into a program.

**V1 — simplest** (rebuilds everything every time):

```makefile
app: main.c add.c sub.c mul.c
	gcc main.c add.c sub.c mul.c -o app
```

**V2 — incremental** (recompiles only the `.c` files that changed):

```makefile
app: main.o add.o sub.o mul.o
	gcc main.o add.o sub.o mul.o -o app

%.o: %.c
	gcc -c $< -o $@
```

**V3 — finds the files, tracks headers, adds a clean target:**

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

`-MMD -MP` makes GCC write a small `.d` file for each object file, listing the header files it used. `-include` reads those lists, so when you edit a header, exactly the object files that use it get rebuilt.

## 3. Automatic variables

Make fills these in for each rule, so you don't have to repeat file names:

| Variable | Meaning |
|---|---|
| `$@` | The target |
| `$<` | The first prerequisite |
| `$^` | All prerequisites (without duplicates) |
| `$?` | Prerequisites newer than the target |
