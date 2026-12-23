---
title: "I-D-01 语义相似度"
unlisted: true
permalink: ai/ai_engineering/embeddings_and_semantic_similarity_zh
---

[[embeddings-and-semantic-similarity_en|I-D-01 English]] · [[artificial-intelligence/semantic-search/index|I-D 语义检索]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

“外面阳光真好”和“今天天气很好”一个字都不一样，电脑怎么知道它们说的几乎是一回事？**嵌入模型**（embedding model）把每段文字变成一串数字，也就是一个 **向量**（vector），让意思相近的文字得到相近的向量。你可以把每个向量想成一张“意思地图”上的一个点：相关的文字挨在一起。

这一篇用 Sentence Transformers 在你自己的电脑上跑一个小例子，解释余弦相似度（比较向量的常用方法），并列出这些笔记用到的嵌入模型。在大量向量中搜索见 [[vector-search-and-vector-databases_zh|I-D-02 向量搜索与向量数据库]]，把向量存进数据库见 [[embeddings-in-sqlite_zh|I-D-04 在 SQLite 中存储嵌入]]。

## 1. 文本变成数值表示

嵌入模型把文字变成向量。比较两个向量，就能估计这两段文字在意思上有多接近（它们的 **语义相似度**，semantic similarity），哪怕它们用的词不一样。

句子嵌入描述的是一整段文字。这和语言模型内部的 token 嵌入表不一样，后者把每一小段文字变成模型的输入，见 [[llm-tokenizers-and-embeddings_zh#3. 从文本到模型输入|I-B-02 从文本到模型输入]]。

这个示例加载 `SentenceTransformer("all-MiniLM-L6-v2")`，调用 `model.encode(sentences)` 把句子变成向量，再用 `model.similarity(embeddings, embeddings)` 比较它们。它用了三个句子：

1. "The weather is lovely today."（今天天气很好。）
2. "It's so sunny outside!"（外面阳光真好！）
3. "He drove to the stadium."（他开车去了体育场。）

结果的形状是 **`(3, 384)`**：三段文字，每段变成 384 个数。

| 句子对 | 记录的相似度 | 解读 |
|---|---:|---|
| 每个句子和它自己 | 1.0000 | 完全一样 |
| 天气和阳光 | 0.6660 | 话题紧密相关 |
| 天气和开车去体育场 | 0.1046 | 几乎没关系 |
| 阳光和开车去体育场 | 0.1411 | 几乎没关系 |

这个输出 384 个数的模型和这些步骤，与 [Sentence Transformers 文档](https://sbert.net/docs/sentence_transformer/usage/semantic_textual_similarity.html)一致。上面的数字是当初运行时记下来的；我没有为这些笔记再运行一遍。

## 2. 余弦相似度

**余弦相似度**（cosine similarity）比较的是两个向量指向的方向，不管它们有多长。方向相同得 1，互相垂直得 0。SQLite 示例用这个公式来算它：

$$
\operatorname{cosine\_similarity}(a,b)=\frac{a\cdot b}{\lVert a\rVert\lVert b\rVert}
$$

分子是 **点积**（dot product，把两个向量的数一个对一个地相乘再加起来）。分母除以两个向量的长度，所以只有方向起作用。对于不全是零的实向量，结果在 -1 到 1 之间。它不是概率。对于全是零的向量，这个公式算不出答案，所以要拒绝这种向量或者单独处理。示例函数在任何一个输入是 `None` 时返回 `None`，但没有检查全零向量。

**用于搜索时：** 问题（查询）和文档必须用同一个模型变成向量，这样它们才在同一张意思地图上。然后用相似度分数来给文档排序。两个碰巧都输出 384 个数的模型，仍然不在同一张地图上，所以它们的向量不能拿来比较。

## 3. 这些笔记中使用的嵌入模型

| 示例 | 示例中给出的模型 | 显示的向量维度 |
|---|---|---|
| 在本机直接比较句子（第 1 节） | `all-MiniLM-L6-v2` | 384 |
| [[vector-search-and-vector-databases_zh#1. FAISS 电影推荐\|I-D-02 FAISS 电影推荐]] | `sentence-transformers/all-MiniLM-L6-v2` | 和本机示例是同名的模型系列 |
| [[vector-search-and-vector-databases_zh#2. 带元数据过滤的 Milvus 搜索\|I-D-02 Milvus 默认嵌入函数]] | 注释里写的是 `paraphrase-albert-small-v2` | 768 |
| [[embeddings-in-sqlite_zh\|I-D-04 SQLite 持久化]] | OpenAI `text-embedding-3-small` | 没有明确记录 |

这些是示例当时用的模型。现在各个库的默认值可能不一样了。
