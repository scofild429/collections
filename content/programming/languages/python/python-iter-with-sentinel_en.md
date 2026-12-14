---
title: "V.B.01 Python: iter() with a Sentinel"
permalink: program/python_iter_with_sentinel_en
---

[[python-iter-with-sentinel_zh|V.B.01 中文版]] · [[programming/languages/python/index|V.B.00 Python]] · [[programming/languages/index|V.A–C.– Programming]]

The built-in `iter()` has a second form that turns a function into an iterator: it keeps calling the function until the function returns a stop value. This note covers how that form works, an example that reads a stream in fixed-size blocks together with the equivalent loop, and the details that are easy to get wrong.

## 1. Two forms of iter()

`iter(iterable)` obtains an iterator from an iterable. The two-argument form `iter(callable, sentinel)` instead repeatedly calls a callable **with no arguments** until its result compares equal to a stop value, the **sentinel**.

Each request for the next item makes one call. A result equal to the sentinel ends iteration and is **not yielded**. The comparison uses equality (`==`), not identity (`is`); for example, `0.0` compares equal to `0`.

## 2. Example: read fixed-size blocks

```python
from io import BytesIO

stream = BytesIO(b"abcdefg")
blocks = list(iter(lambda: stream.read(3), b""))
assert blocks == [b"abc", b"def", b"g"]
```

The final `read(3)` returns `b""`, which ends the iteration. An equivalent loop is:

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

Both examples were run with Python 3.13 on 2026-12-11; the assertions pass.

## 3. Details to remember

- Iteration is lazy: creating the iterator does not call the callable.
- Choose a sentinel that cannot be a valid item you want to keep.
- Iterator exhaustion raises `StopIteration`; a `for` loop handles it automatically.
- A `StopIteration` raised by the callable also ends the iteration. Other exceptions propagate.

See [Python built-in `iter`](https://docs.python.org/3/library/functions.html#iter).
