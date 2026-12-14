---
title: "I.G.03 在 SQLite 中存储嵌入"
unlisted: true
permalink: ai/ai_engineering/embeddings_in_sqlite_zh
---

[[embeddings-in-sqlite_en|I.G.03 English]] · [[artificial-intelligence/engineering/semantic-search/index|I.G.00 语义检索]] · [[ai-engineering-overview_zh|I.F.01 AI 工程总览]]

嵌入可以作为二进制 blob 存进普通的 SQLite 表，但这样一来，应用必须自己保证序列化前后一致，并自己完成相似度搜索。本篇讲解一个用 OpenAI API 把文本向量化并存储向量的示例，说明为什么它记录下的输出不是可靠的往返（round trip），并给出一种一致的序列化方法。余弦相似度的定义见 [[embeddings-and-semantic-similarity_zh#2. 余弦相似度|I.G.01 嵌入与语义相似度]]。

## 1. 向量化与持久化流程

`TextVectorizer` 根据传入的 API key 或环境配置创建 OpenAI 客户端，并选用 `text-embedding-3-small`。它的 `vectorize(text)` 方法：

1. 调用 `client.embeddings.create(input=text, model=self.model)`。
2. 取出 `response.data[0].embedding`。
3. 把结果转换为 NumPy 数组。
4. 向量化失败时打印错误并返回 `None`。

`compare_vectors` 实现了余弦公式，但最后的演示并没有调用它。

持久化函数使用一个名为 `embeddings.db` 的 SQLite 数据库，表结构如下：

```sql
CREATE TABLE IF NOT EXISTS embeddings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT,
    embedding BLOB
);
```

- `save_embeddings_to_db` 用 `.tobytes()` 把向量转换为字节，并用参数化 SQL 插入“文本 / BLOB”对。
- `read_embeddings_from_db` 读取所有行，用 `np.frombuffer(..., dtype=np.float32)` 解码字节，返回以文本为键的字典。
- 示例对三段文本做嵌入（分别关于食物和服务、一部电影、一次糟糕的酒店经历），然后保存并重新读取。

## 2. 序列化不一致的问题

> [!warning] 记录下的 SQLite 输出不是可靠的嵌入往返
> 写入方使用 `np.array(embedding)` 而没有指定 dtype，读取方却假定是 `float32`。对于由 Python 浮点数组成的列表，NumPy 通常会创建 `float64` 数组。把这些字节当作 `float32` 读取，是在重新解释数据，而不是转换数据。保存的输出中出现了大得不合理的数值，与这种不一致相符。

要吸取的经验是：**序列化和反序列化必须使用相同的 dtype**，例如在写入前显式转换为 `float32`。同时记录模型标识、维度和 dtype，也会让以后更容易解读存储的向量。

一种一致的二进制往返做法是显式指定字节序和 dtype：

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

2026-12-11 用 NumPy 2.5.4 验证过：往返后得到原来的值（小端 `float32`）；而把 `float64` 数组的字节当作 `float32` 读取，得到的是毫不相关的数字。

`frombuffer` 按传入的 dtype 解释已有的字节；它不会转换以其他 dtype 存储的数字。参见 [NumPy `frombuffer`](https://numpy.org/doc/stable/reference/generated/numpy.frombuffer.html)。

## 3. 示例的其他局限

- 向量化失败时返回 `None`，但保存时却假定每个值都支持 `.tobytes()`。
- 重复运行会插入重复的行；表没有强制文本唯一。
- 读入字典时，重复的文本键会被合并。
- 关于食物的那段文本在主循环之前嵌入了一次，在循环中又嵌入了一次；第一次的结果没有被使用。
- 示例演示了持久化，但没有实现对重新读取的向量做查询和排序。

**与向量数据库的关系：**这里 SQLite 只负责存储；应用仍然需要自己完成相似度搜索。FAISS 和 Milvus 则直接提供搜索操作（[[vector-search-and-vector-databases_zh|I.G.02 向量搜索与向量数据库]]）。
