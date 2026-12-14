---
title: "V.B.01 Python：带哨兵值的 iter()"
unlisted: true
permalink: program/python_iter_with_sentinel_zh
---

[[python-iter-with-sentinel_en|V.B.01 English]] · [[programming/languages/python/index|V.B.00 Python]] · [[programming/languages/index|V.A–C.– 编程]]

内置函数 `iter()` 还有第二种形式，可以把一个函数变成迭代器：反复调用这个函数，直到它返回停止值为止。本篇介绍这种形式的工作方式，给出一个按固定大小分块读取数据流的例子及其等价循环，并列出容易出错的细节。

## 1. iter() 的两种形式

`iter(iterable)` 从可迭代对象得到迭代器。双参数形式 `iter(callable, sentinel)` 则反复**不带参数**地调用一个可调用对象，直到结果与停止值相等；这个停止值称为**哨兵值**（sentinel）。

每请求一次下一项，就调用一次。与哨兵值相等的结果会结束迭代，并且**不会被产出**。比较用的是相等（`==`），不是同一性（`is`）；例如 `0.0` 与 `0` 相等。

## 2. 示例：按固定大小分块读取

```python
from io import BytesIO

stream = BytesIO(b"abcdefg")
blocks = list(iter(lambda: stream.read(3), b""))
assert blocks == [b"abc", b"def", b"g"]
```

最后一次 `read(3)` 返回 `b""`，迭代随之结束。等价的循环写法是：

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

2026-12-11 用 Python 3.13 运行过这两个例子，断言均通过。

## 3. 需要记住的细节

- 迭代是惰性的：创建迭代器时不会调用该可调用对象。
- 哨兵值要选一个不可能是有效数据的值。
- 迭代器耗尽时抛出 `StopIteration`；`for` 循环会自动处理它。
- 可调用对象自己抛出的 `StopIteration` 也会结束迭代；其他异常会向外传播。

参见 [Python 内置函数 `iter`](https://docs.python.org/3/library/functions.html#iter)。
