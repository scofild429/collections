---
title: "V-B-01 带哨兵值的 iter()"
unlisted: true
permalink: program/python_iter_with_sentinel_zh
---

[[python-iter-with-sentinel_en|V-B-01 English]] · [[programming/python/index|V-B Python]] · [[programming/index|V 编程]]

在 Python 里，**迭代器**（iterator）一次交出一项，`for` 循环用的就是它。内置的 `iter()` 有一种不太为人知的第二种写法，能把一个普通函数变成迭代器：它不停地调用这个函数，直到函数返回你选定的停止值为止。这一篇讲它是怎么工作的，给出一个按固定大小分块读取数据的例子，并和它所替代的普通循环放在一起对比，最后列出容易弄错的细节。

## 1. iter() 的两种形式

常见的写法 `iter(iterable)`，是从列表这类能循环的东西里拿到一个迭代器。两个参数的写法 `iter(callable, sentinel)` 则不一样：它一遍又一遍地**不带参数**调用一个函数（任何 **可调用对象**，callable），直到结果等于一个停止值。这个停止值叫 **哨兵值**（sentinel）。

循环每要一次下一项，函数就被调用一次。等于哨兵值的结果会结束循环，而且**不会交出来**。比较用的是 `==`（值相等），不是 `is`（是不是同一个对象）。所以比如 `0.0` 也算等于 `0`。

## 2. 示例：按固定大小分块读取

```python
from io import BytesIO

stream = BytesIO(b"abcdefg")
blocks = list(iter(lambda: stream.read(3), b""))
assert blocks == [b"abc", b"def", b"g"]
```

数据读完时，`read(3)` 返回 `b""`（空的字节串），循环就结束了。同样的事用普通循环来写是这样：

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

我在 2026-12-11 用 Python 3.13 跑过这两个例子，里面的检查（`assert`）都通过了。

## 3. 需要记住的细节

- 一开始什么都不会发生：创建迭代器时还不会调用函数，要等需要下一项时才调用。
- 哨兵值要选一个绝不可能是你想要的真实数据的值。
- 迭代器用完时会抛出 `StopIteration`，`for` 循环会替你处理它。
- 如果函数自己抛出 `StopIteration`，也会结束循环。其他错误会原样传给你的代码。

参见 [Python 内置函数 `iter`](https://docs.python.org/3/library/functions.html#iter)。
