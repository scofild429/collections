---
title: "I-D-01 语义相似度"
unlisted: true
permalink: ai/ai_engineering/embeddings_and_semantic_similarity_zh
---

[[embeddings-and-semantic-similarity_en|I-D-01 English]] · [[artificial-intelligence/semantic-search/index|I-D 语义检索]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

嵌入模型（embedding model）把文本映射成向量；比较向量，就能在措辞不必相同的情况下估计两段文本在语义上的相似程度。本篇介绍一个使用 Sentence Transformers 的本地示例、余弦相似度，以及这些笔记中用到的嵌入模型。在大量向量中搜索见 [[vector-search-and-vector-databases_zh|I-D-02 向量搜索与向量数据库]]，把向量存进数据库见 [[embeddings-in-sqlite_zh|I-D-04 在 SQLite 中存储嵌入]]。

## 1. 文本变成数值表示

嵌入模型把文本映射成向量。比较这些向量，可以得到不依赖相同措辞的语义相似度估计。

句子嵌入描述的是整段文本。它不同于语言模型内部的词元嵌入表：后者把每个 token ID 变成模型的输入向量，见 [[llm-tokenizers-and-embeddings_zh#3. 从文本到模型输入|I-B-02 从文本到模型输入]]。

本地示例加载 `SentenceTransformer("all-MiniLM-L6-v2")`，调用 `model.encode(sentences)`，再用 `model.similarity(embeddings, embeddings)` 比较得到的向量。它对三个句子做嵌入：

1. "The weather is lovely today."（今天天气很好。）
2. "It's so sunny outside!"（外面阳光真好！）
3. "He drove to the stadium."（他开车去了体育场。）

记录下来的嵌入数组形状为 **`(3, 384)`**：三段文本，每段用 384 个数值表示。

| 句子对 | 记录的相似度 | 解读 |
|---|---:|---|
| 每个句子与自身 | 1.0000 | 表示完全相同 |
| 天气与阳光 | 0.6660 | 主题密切相关 |
| 天气与开车去体育场 | 0.1046 | 关系很弱 |
| 阳光与开车去体育场 | 0.1411 | 关系很弱 |

384 维的模型和这种相似度计算流程与 [Sentence Transformers 文档](https://sbert.net/docs/sentence_transformer/usage/semantic_textual_similarity.html)一致。上面的数字是当初运行时记录的输出，没有为这些笔记重新运行。

## 2. 余弦相似度

SQLite 示例显式实现了余弦相似度：

$$
\operatorname{cosine\_similarity}(a,b)=\frac{a\cdot b}{\lVert a\rVert\lVert b\rVert}
$$

分子是点积，分母用向量长度做归一化。它比较的是向量的方向。对于非零实向量，余弦相似度位于 [-1, 1] 之间；它不是概率。零向量的余弦相似度没有定义，应当拒绝或显式处理。示例函数在任一输入为 `None` 时返回 `None`，但没有防范零长度向量。

**与检索的关系：**查询和候选文档必须使用来自同一嵌入空间、相互兼容的嵌入。这样，相似度分数才能作为给候选排序的依据。仅仅维度相同，并不能说明不同模型的嵌入可以互相比较。

## 3. 这些笔记中使用的嵌入模型

| 示例 | 示例中给出的模型 | 显示的向量维度 |
|---|---|---|
| 本地直接比较句子（第 1 节） | `all-MiniLM-L6-v2` | 384 |
| [[vector-search-and-vector-databases_zh#1. FAISS 电影推荐\|I-D-02 FAISS 电影推荐]] | `sentence-transformers/all-MiniLM-L6-v2` | 与本地示例属于同名模型系列 |
| [[vector-search-and-vector-databases_zh#2. 带元数据过滤的 Milvus 搜索\|I-D-02 Milvus 默认嵌入函数]] | 注释中写明 `paraphrase-albert-small-v2` | 768 |
| [[embeddings-in-sqlite_zh\|I-D-04 SQLite 持久化]] | OpenAI `text-embedding-3-small` | 没有明确记录 |

这些是示例中记录的模型，并不代表各个库当前的默认值。
