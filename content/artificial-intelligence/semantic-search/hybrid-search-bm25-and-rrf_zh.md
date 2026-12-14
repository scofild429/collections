---
title: "I-D-03 混合检索"
unlisted: true
---

[[hybrid-search-bm25-and-rrf_en|I-D-03 English]] · [[artificial-intelligence/semantic-search/index|I-D 语义检索]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

关键词搜索能找到名称、ID、型号这类精确词语，却会漏掉同义词；向量搜索能找到意思相近的段落，却可能漏掉精确的细节。**混合检索**（hybrid search）同时运行两者，再用**倒数排名融合**（Reciprocal Rank Fusion，简称 *RRF*）合并它们的排名。本篇从 TF-IDF 推导到 BM25，说明 RRF 为什么融合排名而不是分数，最后给出一个从零实现、检索 Qdrant 集合的脚本。单独的向量搜索见 [[vector-search-and-vector-databases_zh|I-D-02 向量搜索与向量数据库]]。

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

在检索增强生成（retrieval-augmented generation，简称 *RAG*）系统中，检索器决定 LLM 能看到哪些段落。每种检索方式都有盲区，而且两者的盲区互补：

| 检索方式 | 代表算法 | 优点 | 缺点 |
|---|---|---|---|
| 关键词搜索（稀疏） | BM25 | 精确匹配：专有名词、缩写、ID | 不理解语义，同义词无效 |
| 向量搜索（稠密） | 嵌入的余弦相似度 | 理解语义和上下文，适合措辞模糊的查询 | 对精确细节不敏感；可能返回相关但错误的段落，LLM 随后会照搬 |

混合检索流水线同时使用两者：

1. 用户查询到达。
2. BM25 按精确的词语匹配对段落排序。它沿用 [[#2. TF-IDF：局部频率与全局稀有度|I-D-03 TF-IDF]] 的思路，并加入饱和与长度归一化（[[#3. BM25|I-D-03 BM25]]）。
3. 向量搜索按嵌入相似度对段落排序（[[embeddings-and-semantic-similarity_zh#2. 余弦相似度|I-D-01 余弦相似度]]）。
4. RRF 只依据排名融合两个列表（[[#4. 倒数排名融合|I-D-03 RRF]]）。
5. 排名前 N 的段落作为上下文交给 LLM 生成回答。

## 2. TF-IDF：局部频率与全局稀有度

**TF-IDF**（term frequency–inverse document frequency，词频–逆文档频率）衡量一个词对集合中某篇文档有多重要。一句话概括：在本文档中出现频繁（局部热门）、在其他文档中却很少见（全局稀有）的词，最能代表这篇文档。

| 部分 | 观察范围 | 回答的问题 |
|---|---|---|
| TF | 单篇文档 | 这个词在这里出现得有多频繁？ |
| IDF | 整个集合 | 这个词是到处都有，还是只出现在少数文档中？ |
| TF × IDF | 两者 | 这个词是否局部频繁且全局稀有？ |

打个比方：瓶装水在一家店里很多（TF 高），但全国每家便利店都有（IDF 低），所以算不上特产；酥油茶在这家店里很多，在别处却很少见（IDF 高），所以是特产。

### 2.1 公式

对词 $t$、文档 $d$，以及一个包含 $N$ 篇文档、其中 $n_t$ 篇含有 $t$ 的集合：

$$
\mathrm{TF}(t,d) = \frac{\text{occurrences of } t \text{ in } d}{\text{number of terms in } d}
\qquad
\mathrm{IDF}(t) = \log\frac{N}{n_t + 1}
\qquad
\text{TF-IDF}(t,d) = \mathrm{TF}(t,d)\cdot\mathrm{IDF}(t)
$$

TF 的分子是 $t$ 在 $d$ 中出现的次数，分母是 $d$ 的总词数。IDF 分母中的 $+1$ 是平滑项：避免某个词不出现在任何文档中时除以零。

为什么取 $N/n_t$ 的对数？把 $n_t/N$ 看作随机抽取的一篇文档含有 $t$ 的概率，那么 $\log(N/n_t) = -\log P(t)$ 就是看到 $t$ 所获得的信息量。每篇文档都有的词不携带信息，而词频每降为原来的十分之一，权重就增加相同的量（以 10 为底时为 1 个单位）。这样稀有词获得更高的权重，又不会让某个极其稀有的词压倒其他所有词。

### 2.2 计算示例

取三篇文档，并把 *like* 和 *likes* 视为同一个词：

- 文档 A："bee likes flower"
- 文档 B："I like bee"
- 文档 C："I like apple"

A 中的每个词在它的三个词里各出现一次，所以 TF 都是 $1/3$。以 10 为底取对数，IDF 取 $\log(N/n_t)$，不加平滑项：

| 词 | 包含它的文档 | IDF | 在 A 中的 TF-IDF |
|---|---|---|---|
| flower | 1 篇（A） | $\log 3 \approx 0.477$ | $0.333 \times 0.477 \approx 0.159$ |
| bee | 2 篇（A、B） | $\log 1.5 \approx 0.176$ | $\approx 0.059$ |
| like | 3 篇（A、B、C） | $\log 1 = 0$ | $0$ |

*flower* 得分最高，因为它是 A 独有的特征；*like* 到处都有，得分为零。

加上上面公式中的 $+1$ 后，所有 IDF 都会下降：*bee* 变为 $\log(3/3) = 0$，*flower* 变为 $\log(3/2) \approx 0.176$，*like* 变为 $\log(3/4) \approx -0.125$。排序不变，但出现在所有文档中的词反而会拉低文档的得分。因此各种库采用不同的平滑方式，见下一小节。

### 2.3 使用 scikit-learn

`TfidfVectorizer` 计算整个 TF-IDF 矩阵：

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

它的结果与手算不同，原因在于它的默认设置：

- 词元至少要有两个字符，而且不做词干还原，所以 `I` 被丢弃，特征为 `apple`、`bee`、`flower`、`like` 和 `likes`。
- TF 用原始计数，IDF 为 $\ln\frac{1 + N}{1 + n_t} + 1$，永远不会为零或负数。
- 每一行都缩放到单位长度（L2 归一化）。

### 2.4 优点与局限

| 优点 | 局限 |
|---|---|
| 逻辑简单，计算成本低，容易实现 | 词袋模型：忽略词序，"cat chases mouse" 与 "mouse chases cat" 无法区分 |
| 自动降低 "the"、"is"、"a" 等停用词的权重 | 忽略语义："computer" 和 "PC" 被视为毫不相关的词 |
| 是文本任务的强基线 | 在大规模集合中，词–文档矩阵会极其稀疏 |

## 3. BM25

**BM25**（Best Matching 25）是关键词搜索的标准打分函数。它在 TF-IDF 最薄弱的两处做了改进：词频不再无限制地抬高分数，长文档也不再单凭篇幅占优。对包含词 $q_1, \dots, q_n$ 的查询 $Q$ 和文档 $D$：

$$
\mathrm{score}(D,Q) = \sum_{i=1}^{n} \mathrm{IDF}(q_i)\cdot\frac{f(q_i,D)\,(k_1+1)}{f(q_i,D) + k_1\left(1 - b + b\,\dfrac{|D|}{\mathrm{avgdl}}\right)}
$$

其中 $f(q_i,D)$ 是 $q_i$ 在 $D$ 中出现的次数，$|D|$ 是 $D$ 的长度（以词计），avgdl 是平均文档长度。公式由三部分组成：

1. **IDF**：每个查询词的稀有度，也就是它的权重。
2. **带饱和的词频**：这个分式随 $f(q_i,D)$ 增大而上升，但会趋于平稳。
3. **长度归一化**：分母中带 $b$ 的因子。

BM25 使用的 IDF 为

$$
\mathrm{IDF}(q_i) = \ln\frac{N - n(q_i) + 0.5}{n(q_i) + 0.5} + 1
$$

其中 $N$ 是文档总数，$n(q_i)$ 是包含 $q_i$ 的文档数。两个 0.5 让分子和分母都保持大于零，因此即使一个词不出现在任何文档中、或出现在所有文档中，对数也保持有限。$+1$ 抬高了所有权重，却不能保证它们都为正：当 $x < 1/e$ 时 $\ln x + 1 < 0$，也就是当一个词出现在约 73% 以上的文档中时。Lucene 和 Elasticsearch 改用 $\ln\left(1 + \frac{N - n + 0.5}{n + 0.5}\right)$，它总是为正。

### 3.1 饱和与长度归一化从何而来

记 $f = f(q_i,D)$，$K = k_1\left(1 - b + b\,|D|/\mathrm{avgdl}\right)$。每个查询词的贡献为 $\mathrm{IDF}(q_i)\cdot\frac{f\,(k_1+1)}{f+K}$。

**第 1 步：词频会饱和。** 随着 $f$ 增大，$\frac{f}{f+K} \to 1$，所以这个分式趋近 $k_1 + 1$，且永远不会超过它。TF-IDF 则与 $f$ 成正比增长，会奖励关键词堆砌。对于平均长度的文档，取 $k_1 = 1.5$（此时 $K = 1.5$），出现 1 次得 1.0，2 次得 1.43，10 次得 2.17，11 次得 2.20。第 2 次出现增加 0.43，第 11 次只增加 0.03：一个词第 10 次出现所说明的内容，远少于它第 1 次出现。

**第 2 步：$K$ 决定尺度。** 当 $f = K$ 时，分式等于 $\frac{K(k_1+1)}{2K} = \frac{k_1+1}{2}$，即最大值的一半。当 $k_1 \to 0$ 时，只要 $f > 0$ 分式就等于 1，只看是否出现。当 $k_1$ 增大时，分式趋近 $f$ 除以长度因子，也就是普通词频。

**第 3 步：长度通过 $K$ 起作用。** 对于平均长度的文档，$K = k_1$。当 $b = 1$ 时，$K = k_1\,|D|/\mathrm{avgdl}$：长度为平均值两倍的文档需要两倍的出现次数才能得到同样的贡献，相当于按单位长度计算出现次数。当 $b = 0$ 时忽略长度，中间的取值介于两者之间。长文档（$|D| > \mathrm{avgdl}$）受到惩罚，短文档得到奖励，因此一个简短、切题的匹配段落，会排在一篇只在数千个词中顺带提到该词一次的长文档之前。

### 3.2 两个参数

| 参数 | 常用取值 | 控制 | 效果 |
|---|---|---|---|
| $k_1$ | 1.2 到 2.0 | 词频饱和的速度 | 越小饱和越快，重复出现越不重要；越大越接近原始词频 |
| $b$ | 0 到 1，默认 0.75 | 长度惩罚的强度 | 1：完全长度归一化；0：不做长度归一化 |

§5 的实现使用 $k_1 = 1.5$、$b = 0.75$。

## 4. 倒数排名融合

按分数组合两个检索器并不方便：BM25 分数没有上限，而余弦相似度介于 −1 和 1 之间。像 $0.7A + 0.3B$ 这样的加权和，需要先把分数归一化，还要针对每个集合调整权重。**倒数排名融合**只使用每篇文档在各个列表中的排名：

$$
\mathrm{RRF}(d) = \sum_{r \in R} \frac{1}{k + r(d)}
$$

- $R$ 是排名结果列表的集合，这里是 BM25 列表和向量列表。
- $r(d)$ 是文档 $d$ 在列表 $r$ 中的排名，第一名为 1。不包含 $d$ 的列表不贡献分数。
- $k$ 是平滑常数，通常取 60，用来防止排名靠前的文档权重过大。

### 4.1 为什么用排名，k 起什么作用

**第 1 步：排名与尺度无关。** 用任意递增函数重新缩放一个检索器的分数，它的排名不变，RRF 分数也就不变。因此既不需要归一化，也不需要权重。

**第 2 步：$k$ 拉平列表的头部。** 第 1 名与第 2 名的贡献之比为 $\frac{k+2}{k+1}$：$k = 0$ 时为 2，$k = 60$ 时只有约 1.016。$k$ 很小时，单个列表中的第一名就能决定结果；$k = 60$ 时，在两个列表中都排名靠前的文档，会胜过只在一个列表中排第一的文档。

### 4.2 流程与示例

1. **并行检索**：对同一查询同时运行 BM25 和向量搜索。
2. **获取排名**：从两者各取前 K 个结果。
3. **融合计算**：忽略原始分数，只根据排名计算 RRF 分数。
4. **重新排序**：按 RRF 分数降序排列，把前 N 个交给 LLM。

对查询 "quantum computing applications"（量子计算的应用）：

| 文档 | BM25 排名 | 向量排名 | RRF 分数（$k = 60$） |
|---|---|---|---|
| Doc X | 3 | 1 | $1/63 + 1/61 \approx 0.03227$ |
| Doc Y | 1 | 5 | $1/61 + 1/65 \approx 0.03178$ |
| Doc Z | 2 | 4 | $1/62 + 1/64 \approx 0.03175$ |

Doc X 胜出，因为它在两个列表中都靠前。Doc Y 在 BM25 中排第一，但在向量搜索中只排第五，最终仅以微弱优势领先于分别排第二和第四的 Doc Z。

### 4.3 优点

1. **无需归一化**：不用调 $0.7 \times A + 0.3 \times B$ 这类权重，因此非常稳健。
2. **优势互补**：既保留字面上的精确匹配（ID、型号），也保留语义相关的段落。
3. **冷启动友好**：对于嵌入模型在训练中没见过的新词，BM25 依然能按字面匹配。

## 5. 从零实现

**（个人）** 这个脚本与这些笔记一同写于 2026-02-10，实现了 §1 的流水线。BM25 和 RRF 是手写的，向量搜索交给本地的 Qdrant 集合。自己运行 Qdrant 见 [[qdrant-distributed-labs_zh|I-E-02 Qdrant 集群实验]]。

| 要求 | 脚本中的取值 |
|---|---|
| Qdrant | `localhost:6333`，集合 `knowledge_base` |
| 载荷字段 | `text`（BM25 检索的文本）、`source_file`（打印输出） |
| 查询嵌入 | OpenAI `text-embedding-3-small`，环境变量中需有 `OPENAI_API_KEY` |
| Python 包 | `openai`、`qdrant-client` |
| 默认值 | BM25 $k_1 = 1.5$、$b = 0.75$；RRF $k = 60$；每个检索器取 `limit` 的三倍作为候选 |

集合中的向量必须与查询使用同一个嵌入模型生成，否则向量排名毫无意义。原始笔记没有记录脚本的输出。下面各代码块按顺序拼接即为完整文件。

### 5.1 分词器与语料

模块文档字符串重述了各个公式。`tokenize` 把文本转为小写，只保留由 `a-z` 和 `0-9` 组成的连续片段。`load_corpus` 每次取 256 个点、不带向量地遍历集合中的所有点，并保存每个 `text` 载荷的词元。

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

`bm25_search` 每次调用都从语料重新计算文档频率和 avgdl，为每个查询词计算 §3 的 IDF，再为每篇文档计算 BM25 总和。得分为 0 的文档不返回。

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

`vector_search` 为查询生成嵌入，并向 Qdrant 请求最近的点。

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

`rrf_fuse` 从 1 开始为每个列表编号，文档每出现在一个列表中，就加上 $1/(k + \text{rank})$，所以两个检索器都找到的文档会累加两项。`hybrid_search` 执行 §4.2 的四个步骤。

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

测试用 "machine learning notes" 进行检索，检查是否有结果返回、RRF 分数是否为正，以及是否至少有一个段落提到 "machine learning"。`main` 运行这个测试。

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
| 中文或带重音符号的文本 | `[a-z0-9]+` 会丢弃这些字符，BM25 永远匹配不到它们 | 使用适合该语言的分词器，例如对中文使用字符 n-gram |
| 大型集合 | 每次查询都要遍历所有点并重新统计文档频率 | 在查询之间保留这些统计量，或在数据库中存储稀疏向量 |
| 查询与集合使用不同的嵌入模型 | 向量排名毫无意义 | 用构建集合时的同一个模型为查询生成嵌入 |
| 某个词出现在大多数文档中 | §3 的 IDF 在约 73% 以上变为负数 | 像 Lucene 那样使用 $\ln(1 + \dots)$，或去掉这类词 |
| 对原始分数加权求和 | BM25 与余弦相似度的尺度不同，一个检索器会压倒另一个 | 用 RRF 融合排名 |

Qdrant 1.10 及以上版本可以在稠密向量旁存储稀疏向量，并在服务端用 RRF 融合两种搜索。

## 7. 小结

- **TF-IDF** 是基础：局部频繁且全局稀有即为重要。它简单，但忽略词序和语义。
- **BM25** 在 TF-IDF 的基础上加入词频饱和（$k_1$）和长度归一化（$b$），是关键词搜索的标准。
- **RRF** 是融合层：只用排名位置合并关键词和向量结果，彻底避开分数归一化的问题。
- **混合检索 = BM25 + 向量搜索 + RRF** 是 RAG 检索中常见的最佳实践，既有精确匹配带来的准确率，又有语义相似带来的召回率。

## 8. 参考资料

- G. V. Cormack, C. L. A. Clarke and S. Büttcher, "Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods", SIGIR 2009：RRF 公式与 $k = 60$。
- S. Robertson and H. Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond", Foundations and Trends in Information Retrieval, 2009。
- scikit-learn：[文本特征提取](https://scikit-learn.org/stable/modules/feature_extraction.html)和 [TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)。
