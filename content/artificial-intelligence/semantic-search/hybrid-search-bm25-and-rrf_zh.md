---
title: "I-D-03 混合检索"
unlisted: true
---

[[hybrid-search-bm25-and-rrf_en|I-D-03 English]] · [[artificial-intelligence/semantic-search/index|I-D 语义检索]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

搜索文字主要有两种办法。**关键词搜索**（keyword search）能找到名称、ID、型号这类精确的词，但一段话如果换了说法讲同一件事，它就找不到。**向量搜索**（vector search）能找到意思相近的段落，但可能漏掉你问的那个精确细节。**混合检索**（hybrid search）两种都跑，再用 **倒数排名融合**（Reciprocal Rank Fusion，*RRF*）把两份结果列表合起来。

这一篇一步一步搭出关键词分数，从 TF-IDF 到 BM25。然后说明为什么 RRF 合并的是每份列表里的名次而不是分数，最后给出一个手写的完整程序，用来搜索一个 Qdrant 数据库。单独的向量搜索见 [[vector-search-and-vector-databases_zh|I-D-02 向量搜索与向量数据库]]。

```mermaid
flowchart LR
    Q["用户查询"] --> K["BM25 关键词搜索（稀疏）"]
    Q --> V["向量搜索（稠密）"]
    K -->|"排名列表"| F["RRF：对 1/(k + 排名) 求和"]
    V -->|"排名列表"| F
    F --> T["前 N 个段落"]
    T --> L["LLM 回答"]
```

## 1. 为什么要结合关键词搜索和向量搜索

在 **检索增强生成**（retrieval-augmented generation，*RAG*）里，先由一个搜索步骤从你的文档里挑出段落，再由 AI 模型（LLM）用它们来回答。所以这个搜索步骤，也就是 **检索器**（retriever），决定了模型能看到什么。每种搜索都有盲区，而巧的是，两者正好能补上对方的盲区：

| 检索方式 | 代表算法 | 优点 | 缺点 |
|---|---|---|---|
| 关键词搜索（稀疏） | BM25 | 精确匹配：名称、缩写、ID | 不懂意思；同一件事换个词说就匹配不上 |
| 向量搜索（稠密） | 嵌入的余弦相似度 | 懂意思和上下文，适合说得含糊的问题 | 对精确细节不敏感；可能返回一段相关但错误的话，LLM 接着就会照搬 |

混合检索两者都用：

1. 用户的问题进来。
2. BM25 按精确的词语匹配给段落排序。它建立在 [[#2. TF-IDF：局部频率与全局稀有度|I-D-03 TF-IDF]] 之上，并加上了饱和与长度调整（[[#3. BM25|I-D-03 BM25]]）。
3. 向量搜索按意思有多接近给段落排序（[[embeddings-and-semantic-similarity_zh#2. 余弦相似度|I-D-01 余弦相似度]]）。
4. RRF 只用每个段落的名次，把两份排好的列表合起来（[[#4. 倒数排名融合|I-D-03 RRF]]）。
5. 排在最前面的几个段落交给 LLM，它用这些段落写出回答。

## 2. TF-IDF：局部频率与全局稀有度

**TF-IDF**（term frequency–inverse document frequency，词频–逆文档频率）衡量一个词对一批文档中的某一篇有多重要。一句话说：最能描述一篇文档的词，是在这篇里常见、在别的文档里却少见的词。

| 部分 | 看的范围 | 回答的问题 |
|---|---|---|
| TF | 单篇文档 | 这个词在这里出现得有多频繁？ |
| IDF | 整个集合 | 这个词是到处都有，还是只出现在少数文档中？ |
| TF × IDF | 两者 | 这个词是不是在这里常见、在别处少见？ |

想象西藏的一家小店。店里有很多瓶装水（TF 高），但全国每家店都有（IDF 低），所以水说明不了这家店有什么特别。店里还有很多酥油茶，而别的地方很少见（IDF 高）。这才是让这家店与众不同的东西。

### 2.1 公式

对词 $t$、文档 $d$，以及一个包含 $N$ 篇文档、其中 $n_t$ 篇含有 $t$ 的集合：

$$
\mathrm{TF}(t,d) = \frac{\text{occurrences of } t \text{ in } d}{\text{number of terms in } d}
\qquad
\mathrm{IDF}(t) = \log\frac{N}{n_t + 1}
\qquad
\text{TF-IDF}(t,d) = \mathrm{TF}(t,d)\cdot\mathrm{IDF}(t)
$$

分母里的 $+1$ 叫 **平滑**（smoothing）：一个词不出现在任何文档里时，它能防止除以零。

为什么要对 $N/n_t$ 取对数？把 $n_t/N$ 看成随便抽一篇文档、它含有 $t$ 的概率。那么 $\log(N/n_t) = -\log P(t)$ 衡量的就是看到 $t$ 能让你知道多少。每篇文档都有的词什么也没告诉你。一个词每变得稀有十倍，它的权重就增加同样的固定量（以 10 为底时是 1 个单位）。所以稀有的词更重要，但一个极其稀有的词也不会把其他所有词都压下去。

### 2.2 计算示例

取三篇很短的文档，并把 *like* 和 *likes* 算作同一个词：

- 文档 A："bee likes flower"
- 文档 B："I like bee"
- 文档 C："I like apple"

A 的每个词在三个词里都出现一次，所以 TF 都是 $1/3$。用以 10 为底的对数，IDF 取 $\log(N/n_t)$，不加平滑：

| 词 | 包含它的文档 | IDF | 在 A 中的 TF-IDF |
|---|---|---|---|
| flower | 1 篇（A） | $\log 3 \approx 0.477$ | $0.333 \times 0.477 \approx 0.159$ |
| bee | 2 篇（A、B） | $\log 1.5 \approx 0.176$ | $\approx 0.059$ |
| like | 3 篇（A、B、C） | $\log 1 = 0$ | $0$ |

*flower* 得分最高，因为只有 A 有它。*like* 到处都有，所以一分没有。

加上上面公式里的 $+1$ 后，所有 IDF 都下降了：*bee* 变成 $\log(3/3) = 0$，*flower* 变成 $\log(3/2) \approx 0.176$，*like* 变成 $\log(3/4) \approx -0.125$。排序不变，但现在一个每篇文档都有的词，反而会扣分。这就是为什么各种库用别的方式做平滑，下一小节会讲。

### 2.3 使用 scikit-learn

Python 库 scikit-learn 有一个 `TfidfVectorizer`，它一次就算出每篇文档里每个词的 TF-IDF 分数：

```python
from sklearn.feature_extraction.text import TfidfVectorizer

# Corpus
corpus = [
    'bee likes flower',
    'I like bee',
    'I like apple',
]

# Initialize and compute
vectorizer = TfidfVectorizer()
X = vectorizer.fit_transform(corpus)

# Print feature words and corresponding TF-IDF matrix
print(vectorizer.get_feature_names_out())
print(X.toarray())
```

它的数字和手算的不一样，原因在于它的默认设置：

- 一个词至少要有两个字母，而且不会把词还原成词根，所以 `I` 被丢掉，被统计的词是 `apple`、`bee`、`flower`、`like` 和 `likes`。
- TF 用的是直接的次数，IDF 是 $\ln\frac{1 + N}{1 + n_t} + 1$，它永远不会是零或负数。
- 每篇文档的分数都会缩放，让它作为一个向量时长度为 1（**L2 归一化**）。

### 2.4 优点与局限

| 优点 | 局限 |
|---|---|
| 思路简单，算得快，容易写 | 把文字当成“一袋词”：词序丢了，所以 "cat chases mouse" 和 "mouse chases cat" 一样 |
| 自动给 "the"、"is"、"a" 这类凑数的词很低的权重 | 不管意思："computer" 和 "PC" 被当成毫不相关的词 |
| 是很好的第一个尝试，在简单任务上很难被大幅超越 | 文档一多，词乘文档的那张表就非常大，而且几乎全是零 |

## 3. BM25

**BM25**（Best Matching 25）是给关键词搜索打分的标准方法。它修好了 TF-IDF 的两个弱点：一个词重复再多次，分数也不会一直涨；长文档也不再光靠长就赢。对于由词 $q_1, \dots, q_n$ 组成的问题 $Q$ 和文档 $D$：

$$
\mathrm{score}(D,Q) = \sum_{i=1}^{n} \mathrm{IDF}(q_i)\cdot\frac{f(q_i,D)\,(k_1+1)}{f(q_i,D) + k_1\left(1 - b + b\,\dfrac{|D|}{\mathrm{avgdl}}\right)}
$$

其中 $f(q_i,D)$ 是 $q_i$ 在 $D$ 中出现的次数，$|D|$ 是 $D$ 的长度（按词算），avgdl 是文档的平均长度。公式有三部分：

1. **IDF**：问题里每个词有多稀有，也就是它有多重要。
2. **会趋于平稳的词频**（**饱和**，saturation）：这个分式随 $f(q_i,D)$ 增大，但增长越来越慢。
3. **长度调整**：分母里带 $b$ 的那部分。

BM25 使用的 IDF 为

$$
\mathrm{IDF}(q_i) = \ln\frac{N - n(q_i) + 0.5}{n(q_i) + 0.5} + 1
$$

其中 $N$ 是文档总数，$n(q_i)$ 是包含 $q_i$ 的文档数。两个 0.5 让分子和分母都保持大于零，所以即使一个词不出现在任何文档里，或者出现在所有文档里，对数也不会失控。$+1$ 抬高了每个权重，但不能让它们全都变成正数：当 $x < 1/e$ 时 $\ln x + 1 < 0$。换句话说，一个词如果出现在大约 73% 以上的文档里，它的权重就是负的。搜索引擎 Lucene 和 Elasticsearch 改用 $\ln\left(1 + \frac{N - n + 0.5}{n + 0.5}\right)$，它总是为正。

### 3.1 饱和与长度归一化从何而来

记 $f = f(q_i,D)$，$K = k_1\left(1 - b + b\,|D|/\mathrm{avgdl}\right)$。问题里的每个词贡献 $\mathrm{IDF}(q_i)\cdot\frac{f\,(k_1+1)}{f+K}$。

**第 1 步：词频会趋于平稳。** 随着 $f$ 增大，$\frac{f}{f+K} \to 1$，所以这个分式越来越接近 $k_1 + 1$，但永远不会超过它。TF-IDF 则会随 $f$ 一直涨，这等于奖励塞满关键词的页面。对于平均长度的文档，取 $k_1 = 1.5$（所以 $K = 1.5$），出现 1 次得 1.0，2 次得 1.43，10 次得 2.17，11 次得 2.20。第 2 次出现加了 0.43，第 11 次只加 0.03。这符合常识：一个词第 10 次出现，告诉你的关于这篇文档的东西，远比第 1 次少。

**第 2 步：$K$ 决定尺度。** 当 $f = K$ 时，分式等于 $\frac{K(k_1+1)}{2K} = \frac{k_1+1}{2}$，是最大值的一半。当 $k_1$ 接近 0 时，只要 $f > 0$ 分式就等于 1，所以唯一要紧的是这个词在不在。当 $k_1$ 变大时，分式接近 $f$ 除以长度因子，也就是普通的词频。

**第 3 步：长度通过 $K$ 起作用。** 对于平均长度的文档，$K = k_1$。当 $b = 1$ 时，$K = k_1\,|D|/\mathrm{avgdl}$：一篇长度是平均两倍的文档，需要两倍的出现次数才能拿到同样的分数，所以实际上是按每单位长度来数出现次数。当 $b = 0$ 时完全不管长度；中间的取值介于两者之间。长文档（$|D| > \mathrm{avgdl}$）吃一点亏，短文档占一点便宜。所以一段简短、通篇都在讲这个问题的文字，会排在一篇只在几千个词里顺带提了一次这个词的长文档前面。

### 3.2 两个参数

| 参数 | 常用取值 | 控制什么 | 效果 |
|---|---|---|---|
| $k_1$ | 1.2 到 2.0 | 词频多快趋于平稳 | 越小越早平稳，重复越不重要；越大越接近直接的次数 |
| $b$ | 0 到 1，默认 0.75 | 长文档被压低多少 | 1：完全做长度调整；0：不做 |

§5 的实现使用 $k_1 = 1.5$、$b = 0.75$。

## 4. 倒数排名融合

把两种搜索的分数直接加起来效果不好，因为它们的尺度不同。BM25 分数没有上限，而余弦相似度在 −1 和 1 之间。像 $0.7A + 0.3B$ 这样的加权和，得先重新缩放分数，再针对每批文档调权重。**倒数排名融合** 绕开了这些，它只用每篇文档在每份列表里的位置（它的 **名次**，rank）：

$$
\mathrm{RRF}(d) = \sum_{r \in R} \frac{1}{k + r(d)}
$$

- $R$ 是排好名的结果列表的集合，这里是 BM25 列表和向量列表。
- $r(d)$ 是文档 $d$ 在列表 $r$ 里的名次，第一名为 1。不包含 $d$ 的列表什么也不加。
- $k$ 是一个固定的数，通常取 60。它防止单单一个第一名就决定一切。

### 4.1 为什么用排名，k 起什么作用

**第 1 步：名次和尺度无关。** 如果你用任何保持顺序的方式拉伸或压缩一种搜索的分数，名次不变，RRF 分数也就不变。你不需要重新缩放任何东西，也不需要挑权重。

**第 2 步：$k$ 拉平每份列表的头部。** 第 1 名和第 2 名相差的倍数是 $\frac{k+2}{k+1}$：$k = 0$ 时是 2，$k = 60$ 时只有约 1.016。$k$ 很小时，一个第一名就决定了结果。$k = 60$ 时，一篇在两份列表里都靠前的文档，会胜过只在一份列表里排第一的文档。

### 4.2 流程与示例

1. **两种都搜**：对同一个问题跑 BM25 和向量搜索。
2. **排名**：各取前面的若干个结果。
3. **合并**：不管原来的分数，按名次算出每篇文档的 RRF 分数。
4. **重新排序**：按 RRF 分数从高到低排，把前几个交给 LLM。

对于问题 "quantum computing applications"（量子计算的应用）：

| 文档 | BM25 排名 | 向量排名 | RRF 分数（$k = 60$） |
|---|---|---|---|
| Doc X | 3 | 1 | $1/63 + 1/61 \approx 0.03227$ |
| Doc Y | 1 | 5 | $1/61 + 1/65 \approx 0.03178$ |
| Doc Z | 2 | 4 | $1/62 + 1/64 \approx 0.03175$ |

Doc X 赢了，因为它在两份列表里都靠前。Doc Y 在 BM25 里排第一，但在向量搜索里只排第五，最后只比排第二和第四的 Doc Z 领先一点点。

### 4.3 优点

1. **不用重新缩放**：没有 $0.7 \times A + 0.3 \times B$ 这类权重要调，所以不容易出错。
2. **两边的长处都有**：既保留精确匹配（ID、型号），也保留意思相关的段落。
3. **新词**：对于嵌入模型训练时从没见过的词，BM25 照样能找到精确匹配。

## 5. 从零实现

**（个人）** 这个脚本和这些笔记一起写于 2026-02-10，实现了 §1 里的整个搜索过程。BM25 和 RRF 是手写的；向量搜索交给同一台机器上运行的 Qdrant 数据库。自己运行 Qdrant 见 [[qdrant-distributed-labs_zh|I-E-02 Qdrant 集群实验]]。

| 需要什么 | 脚本中的取值 |
|---|---|
| Qdrant | `localhost:6333`，集合 `knowledge_base` |
| 存储的字段（payload） | `text`（BM25 搜索的文字）、`source_file`（会打印出来） |
| 把问题变成向量 | OpenAI `text-embedding-3-small`，环境变量里要有 `OPENAI_API_KEY` |
| Python 包 | `openai`、`qdrant-client` |
| 默认值 | BM25 $k_1 = 1.5$、$b = 0.75$；RRF $k = 60$；每种搜索取 `limit` 三倍的结果 |

数据库里的向量必须和问题的向量出自同一个嵌入模型，否则向量排名毫无意义。脚本的输出没有保存下来。把下面的代码块按顺序拼在一起，就是一个完整的文件。

### 5.1 分词器与语料

开头的注释把公式又写了一遍。`tokenize` 把文字转成小写，把连续的 `a-z` 和 `0-9` 当作一个词保留下来。`load_corpus` 从数据库读出所有记录（每次 256 条，不带向量），并保存每个 `text` 字段里的词。

```python
"""
From-scratch implementation of hybrid search: BM25 + Vector Search + RRF.
need OPENAI API key in environment

All scoring formulas follow RAG.org:
  - TF(t,d) = count(t,d) / |d|
  - IDF(q)  = ln((N - n(q) + 0.5) / (n(q) + 0.5)) + 1        [BM25 variant]
  - BM25    = Σ IDF(qi) * f(qi,D)*(k1+1) / (f(qi,D) + k1*(1 - b + b*|D|/avgdl))
  - RRF     = Σ 1/(k + rank(d))
"""

import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

import openai
from qdrant_client import QdrantClient


# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

def tokenize(text: str) -> list[str]:
    """Lowercase and extract alphanumeric tokens."""
    return re.findall(r"[a-z0-9]+", text.lower())


# ---------------------------------------------------------------------------
# Corpus loader
# ---------------------------------------------------------------------------

@dataclass
class Document:
    id: str
    tokens: list[str]
    payload: dict[str, Any] = field(default_factory=dict)


def load_corpus(
    collection_name: str = "knowledge_base",
    host: str = "localhost",
    port: int = 6333,
) -> list[Document]:
    """Scroll all points from Qdrant and build an in-memory corpus."""
    client = QdrantClient(host=host, port=port)
    documents: list[Document] = []
    offset = None

    while True:
        results, next_offset = client.scroll(
            collection_name=collection_name,
            offset=offset,
            limit=256,
            with_payload=True,
            with_vectors=False,
        )
        for point in results:
            text = (point.payload or {}).get("text", "")
            documents.append(Document(
                id=str(point.id),
                tokens=tokenize(text),
                payload=point.payload or {},
            ))
        if next_offset is None:
            break
        offset = next_offset

    return documents
```

### 5.2 BM25 打分

每次调用时，`bm25_search` 都会数一遍每个词出现在多少篇文档里、平均长度（avgdl）是多少，为问题里的每个词算出 §3 的 IDF，再把每篇文档的 BM25 分数加起来。得 0 分的文档不返回。

```python
# ---------------------------------------------------------------------------
# BM25 scoring (from scratch)
# ---------------------------------------------------------------------------

def bm25_search(
    query: str,
    corpus: list[Document],
    limit: int = 15,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[tuple[Document, float]]:
    """
    Score every document against the query using BM25.

    BM25(D, Q) = Σ IDF(qi) * f(qi,D)*(k1+1) / (f(qi,D) + k1*(1-b + b*|D|/avgdl))

    IDF(qi) = ln((N - n(qi) + 0.5) / (n(qi) + 0.5)) + 1
    """
    query_tokens = tokenize(query)
    if not query_tokens or not corpus:
        return []

    N = len(corpus)
    avgdl = sum(len(doc.tokens) for doc in corpus) / N

    # Document frequency: how many docs contain each term
    df: dict[str, int] = defaultdict(int)
    for doc in corpus:
        seen = set(doc.tokens)
        for token in seen:
            df[token] += 1

    # Precompute IDF for query terms
    idf: dict[str, float] = {}
    for qt in query_tokens:
        n_q = df.get(qt, 0)
        idf[qt] = math.log((N - n_q + 0.5) / (n_q + 0.5)) + 1

    # Score each document
    scored: list[tuple[Document, float]] = []
    for doc in corpus:
        score = 0.0
        doc_len = len(doc.tokens)
        # Term frequency map for this document
        tf: dict[str, int] = defaultdict(int)
        for t in doc.tokens:
            tf[t] += 1

        for qt in query_tokens:
            f_q = tf.get(qt, 0)
            if f_q == 0:
                continue
            numerator = f_q * (k1 + 1)
            denominator = f_q + k1 * (1 - b + b * doc_len / avgdl)
            score += idf[qt] * numerator / denominator

        if score > 0:
            scored.append((doc, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:limit]
```

### 5.3 向量搜索

`vector_search` 把问题变成向量，再向 Qdrant 要最接近的那些记录。

```python
# ---------------------------------------------------------------------------
# Vector search (via Qdrant)
# ---------------------------------------------------------------------------

@dataclass
class VectorResult:
    id: str
    score: float
    payload: dict[str, Any] = field(default_factory=dict)


def vector_search(
    query: str,
    collection_name: str = "knowledge_base",
    host: str = "localhost",
    port: int = 6333,
    limit: int = 15,
) -> list[VectorResult]:
    """Generate an OpenAI embedding and query Qdrant for nearest neighbors."""
    embedding = openai.OpenAI().embeddings.create(
        model="text-embedding-3-small", input=query
    ).data[0].embedding

    client = QdrantClient(host=host, port=port)
    response = client.query_points(
        collection_name=collection_name,
        query=embedding,
        limit=limit,
        with_payload=True,
    )
    points = response.points if hasattr(response, "points") else response

    return [
        VectorResult(id=str(p.id), score=p.score, payload=p.payload or {})
        for p in points
    ]
```

### 5.4 融合与流水线

`rrf_fuse` 从 1 开始给每份列表编号，一篇文档每出现在一份列表里，就加上 $1/(k + \text{rank})$，所以两种搜索都找到的文档会得到两项。`hybrid_search` 执行 §4.2 的四个步骤。

```python
# ---------------------------------------------------------------------------
# RRF fusion
# ---------------------------------------------------------------------------

@dataclass
class SearchResult:
    id: str
    score: float
    payload: dict[str, Any] = field(default_factory=dict)


def rrf_fuse(
    bm25_results: list[tuple[Document, float]],
    vec_results: list[VectorResult],
    limit: int = 5,
    k: int = 60,
) -> list[SearchResult]:
    """
    Reciprocal Rank Fusion: score(d) = Σ 1/(k + rank(d))
    """
    rrf_scores: dict[str, float] = defaultdict(float)
    payloads: dict[str, dict[str, Any]] = {}

    for rank, (doc, _bm25_score) in enumerate(bm25_results, start=1):
        rrf_scores[doc.id] += 1.0 / (k + rank)
        payloads.setdefault(doc.id, doc.payload)

    for rank, vr in enumerate(vec_results, start=1):
        rrf_scores[vr.id] += 1.0 / (k + rank)
        payloads.setdefault(vr.id, vr.payload)

    sorted_ids = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:limit]

    return [
        SearchResult(id=pid, score=score, payload=payloads[pid])
        for pid, score in sorted_ids
    ]


# ---------------------------------------------------------------------------
# Entry point: hybrid search
# ---------------------------------------------------------------------------

def hybrid_search(
    query: str,
    collection_name: str = "knowledge_base",
    host: str = "localhost",
    port: int = 6333,
    limit: int = 5,
    bm25_k1: float = 1.5,
    bm25_b: float = 0.75,
    rrf_k: int = 60,
) -> list[SearchResult]:
    """
    Full hybrid search pipeline:
      1. Load corpus from Qdrant
      2. BM25 search (from scratch)
      3. Vector search (via Qdrant + OpenAI embeddings)
      4. RRF fusion
    """
    prefetch = limit * 3

    # 1. Build BM25 corpus
    corpus = load_corpus(collection_name, host, port)

    # 2. BM25 search
    bm25_results = bm25_search(query, corpus, limit=prefetch, k1=bm25_k1, b=bm25_b)

    # 3. Vector search
    vec_results = vector_search(query, collection_name, host, port, limit=prefetch)

    # 4. RRF fusion
    return rrf_fuse(bm25_results, vec_results, limit=limit, k=rrf_k)
```

### 5.5 测试与入口

测试搜索 "machine learning notes"，检查三件事：有结果返回，它们的 RRF 分数大于零，以及至少有一段提到 "machine learning"。`main` 运行这个测试。

```python
def test_machine_learning_notes_exist():
    """Query 'machine learning notes' and verify relevant results are returned."""
    results = hybrid_search("machine learning notes", limit=5)

    # At least one result should come back
    assert len(results) > 0, "Expected at least one result for 'machine learning notes'"

    # All RRF scores should be positive
    for r in results:
        assert r.score > 0, f"RRF score should be positive, got {r.score}"

    # At least one result should mention machine learning in its text payload
    texts = [r.payload.get("text", "").lower() for r in results]
    assert any(
        "machine learning" in t for t in texts
    ), f"No result contained 'machine learning'. Top texts: {[t[:80] for t in texts]}"

    # Print results for visibility
    for i, r in enumerate(results, 1):
        snippet = r.payload.get("text", "")[:120].replace("\n", " ")
        print(f"  #{i}  rrf_score={r.score:.5f}  id={r.id}")
        print(f"       source={r.payload.get('source_file', 'N/A')}")
        print(f"       text={snippet}...")


def main():
    print("Hello from rrf_from_scratch!")
    test_machine_learning_notes_exist()
    print("Test passed!")


if __name__ == "__main__":
    main()
```

## 6. 常见陷阱

| 情况 | 会发生什么 | 怎么做 |
|---|---|---|
| 中文或带重音符号的文字 | `[a-z0-9]+` 会把这些字符扔掉，所以 BM25 永远匹配不到它们 | 用适合这种语言的方式切词，比如中文按几个字一组切 |
| 文档很多 | 每个问题都要把每条记录读一遍、把所有东西重新数一遍 | 把这些统计保存下来供后面的问题复用，或者在数据库里存关键词（稀疏）向量 |
| 问题和数据库用了不同的嵌入模型 | 向量排名毫无意义 | 用建数据库时的那个模型把问题变成向量 |
| 某个词出现在大多数文档里 | §3 的 IDF 在约 73% 以上变成负数 | 像 Lucene 那样用 $\ln(1 + \dots)$，或者去掉这类词 |
| 把原始分数加权相加 | BM25 和余弦相似度尺度不同，一种搜索会把另一种压下去 | 用 RRF 合并名次 |

Qdrant 1.10 及以上版本可以把关键词（稀疏）向量和普通（稠密）向量存在一起，并在服务器上用 RRF 合并两种搜索。

## 7. 小结

- **TF-IDF** 是起点：在一篇文档里常见、在别处少见的词就重要。它简单，但不管词序和意思。
- **BM25** 改进了 TF-IDF：重复的词会趋于平稳（$k_1$），长文档会被压低一些（$b$）。它是关键词搜索的标准。
- **RRF** 只用每份列表里的名次来合并关键词和向量的结果，所以你永远不用重新缩放分数。
- **混合检索 = BM25 + 向量搜索 + RRF** 是 RAG 中搜索步骤的常见选择。关键词搜索抓住精确匹配；向量搜索抓住换了说法讲同一件事的段落。

## 8. 参考资料

- G. V. Cormack, C. L. A. Clarke and S. Büttcher, "Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods", SIGIR 2009：RRF 公式与 $k = 60$。
- S. Robertson and H. Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond", Foundations and Trends in Information Retrieval, 2009。
- scikit-learn：[文本特征提取](https://scikit-learn.org/stable/modules/feature_extraction.html)和 [TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)。
