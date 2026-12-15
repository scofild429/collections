---
title: "V-B-01 iter() and Sentinels"
permalink: program/python_iter_with_sentinel_en
---

[[python-iter-with-sentinel_zh|V-B-01 中文版]] · [[programming/python/index|V-B Python]] · [[programming/index|V Programming]]

In Python, an **iterator** hands out items one at a time, which is what a `for` loop uses. The built-in `iter()` has a little-known second form that turns a plain function into an iterator: it keeps calling the function until the function returns a chosen stop value. This page explains how that works, shows an example that reads data in fixed-size chunks next to the ordinary loop it replaces, and lists the details that are easy to get wrong.

## 1. Two forms of iter()

The usual form, `iter(iterable)`, gets an iterator from something you can loop over, such as a list. The two-argument form, `iter(callable, sentinel)`, works differently. It calls a function (any **callable**) **with no arguments**, again and again, until the result equals a stop value called the **sentinel**.

Each time the loop asks for the next item, the function is called once. A result equal to the sentinel ends the loop and is **not handed out**. The check uses `==` (equal value), not `is` (the very same object). So, for example, `0.0` counts as equal to `0`.

## 2. Example: read fixed-size blocks

```python
from io import BytesIO

stream = BytesIO(b"abcdefg")
blocks = list(iter(lambda: stream.read(3), b""))
assert blocks == [b"abc", b"def", b"g"]
```

At the end of the data, `read(3)` returns `b""` (empty bytes), which ends the loop. The same thing written as an ordinary loop:

```python
from io import BytesIO

stream = BytesIO(b"abcdefg")
blocks = []
while True:
    block = stream.read(3)
    if block == b"":
        break
    blocks.append(block)
assert blocks == [b"abc", b"def", b"g"]
```

I ran both examples with Python 3.13 on 2026-12-11, and the checks (`assert`) pass.

## 3. Details to remember

- Nothing happens up front: creating the iterator doesn't call the function yet. It's only called when the next item is needed.
- Pick a sentinel that can never be a real item you want to keep.
- When the iterator runs out, it raises `StopIteration`. A `for` loop deals with that for you.
- If the function itself raises `StopIteration`, that also ends the loop. Any other error is passed on to your code.

See [Python built-in `iter`](https://docs.python.org/3/library/functions.html#iter).
