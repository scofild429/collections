---
title: "I-D-04 在 SQLite 中存储嵌入"
unlisted: true
permalink: ai/ai_engineering/embeddings_in_sqlite_zh
---

[[embeddings-in-sqlite_en|I-D-04 English]] · [[artificial-intelligence/semantic-search/index|I-D 语义检索]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

保存嵌入不一定需要专门的数据库。**SQLite** 是一个装在单个文件里的小数据库，它可以把每个向量当作原始字节（一个 **blob**）存起来。问题在于：你的程序每次都得用同样的方式把向量变成字节、再变回来（**序列化**，serialization），而且得自己做搜索。这一篇走一遍一个示例：用 OpenAI 的服务把文字变成向量，再存起来。它解释为什么那次运行保存下来的输出是乱的，并给出一种能正确读回来的存法。余弦相似度的解释见 [[embeddings-and-semantic-similarity_zh#2. 余弦相似度|I-D-01 嵌入与语义相似度]]。

## 1. 向量化与持久化流程

`TextVectorizer` 用一个 API key 连接 OpenAI，这个 key 可以是你传进去的，也可以来自环境变量，模型用的是 `text-embedding-3-small`。它的 `vectorize(text)` 方法：

1. 调用 `client.embeddings.create(input=text, model=self.model)`。
2. 取出 `response.data[0].embedding`。
3. 把结果转换为 NumPy 数组。
4. 如果把文字变成向量失败了，就打印错误并返回 `None`。

`compare_vectors` 计算余弦相似度，但最后的演示从来没有调用它。

保存和读取的函数用的是一个 SQLite 数据库文件 `embeddings.db`，里面是这张表：

```sql
CREATE TABLE IF NOT EXISTS embeddings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT,
    embedding BLOB
);
```

- `save_embeddings_to_db` 用 `.tobytes()` 把每个向量变成字节，把文字和字节一起存进去。它用的是参数化 SQL，这样文字就不会被误当成 SQL 命令。
- `read_embeddings_from_db` 读出所有行，用 `np.frombuffer(..., dtype=np.float32)` 把字节变回数字，返回一个以文字为键的字典。
- 这个示例把三段短文字变成向量（分别关于食物和服务、一部电影、一次糟糕的酒店住宿），存起来，再读回来。

## 2. 序列化不一致的问题

> [!warning] 记录下的 SQLite 输出不是可靠的嵌入往返
> 数字可以用不同的格式（**dtype**）存，比如 64 位的 `float64` 或 32 位的 `float32`。保存的代码用了 `np.array(embedding)`，没有说用哪种格式，而读取的代码却假定是 `float32`。对于一串 Python 数字，NumPy 一般会选 `float64`。把 `float64` 的字节当成 `float32` 来读，并不会转换它们：它只是在错误的位置把字节切开，得到一堆胡乱的数字。保存下来的输出里有大得离谱的数值，正好符合这个错误。

教训是：**保存和读取要用同一种 dtype**，比如保存前特意转换成 `float32`。另外，把生成这个向量的模型、它有多少个数、以及 dtype 也存下来，以后才能看懂旧数据。

下面这个版本把 dtype 和字节顺序都固定下来，所以向量总能原样读回来：

```python
import numpy as np

def serialize_vector(values):
    vector = np.asarray(values, dtype="<f4")
    if vector.ndim != 1 or not np.isfinite(vector).all():
        raise ValueError("Expected a finite one-dimensional vector")
    return vector.tobytes()

def deserialize_vector(blob, dimension):
    if len(blob) != dimension * np.dtype("<f4").itemsize:
        raise ValueError("Stored byte length does not match dimension")
    return np.frombuffer(blob, dtype="<f4").copy()
```

2026-12-11 用 NumPy 2.5.4 检查过：存进去再读出来，得到的是原来的值（小端 `float32`）；而把 `float64` 的字节当作 `float32` 读，得到的是毫不相关的数字。

你告诉 `frombuffer` 什么格式，它就按什么格式读字节。它不会转换用别的格式存下来的数字。参见 [NumPy `frombuffer`](https://numpy.org/doc/stable/reference/generated/numpy.frombuffer.html)。

## 3. 示例的其他局限

- 把文字变成向量失败时，它返回 `None`，但保存的代码以为每个值都有 `.tobytes()`，所以会崩溃。
- 再运行一次，同样的行又会被加一遍；表里没有任何东西阻止重复的文字。
- 读进字典时，每段文字只保留一条，所以重复的会悄无声息地消失。
- 关于食物的那段文字在主循环之前变成过一次向量，在循环里又变了一次；第一次的结果从来没用过。
- 它演示了保存和读取，但没有演示搜索：没有任何代码拿一个问题去和读回来的向量比较、排序。

**和向量数据库比：** 这里 SQLite 只负责存数据，搜索还得程序自己做。FAISS 和 Milvus 则直接提供搜索功能（[[vector-search-and-vector-databases_zh|I-D-02 向量搜索与向量数据库]]）。
