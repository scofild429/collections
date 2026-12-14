---
title: "I-D-03 Hybrid Search"
org_id: "462669B7-A8A7-44B7-827F-AC7ADBC4F936"
---

[[hybrid-search-bm25-and-rrf_zh|I-D-03 中文版]] · [[artificial-intelligence/semantic-search/index|I-D Semantic search]] · [[ai-engineering-overview_en|I-C-01 AI Engineering]]

Keyword search finds exact terms such as names, IDs and model numbers but misses synonyms. Vector search finds passages with a similar meaning but can miss the exact detail. **Hybrid search** runs both and merges their rankings with **Reciprocal Rank Fusion (RRF)**. This note builds the keyword score from TF-IDF to BM25, shows why RRF fuses ranks instead of scores, and ends with a from-scratch implementation that searches a Qdrant collection. Vector search on its own is covered in [[vector-search-and-vector-databases_en|I-D-02 Vector Search and DBs]].

```mermaid
flowchart LR
    Q["User query"] --> K["BM25 keyword search (sparse)"]
    Q --> V["Vector search (dense)"]
    K -->|"ranked list"| F["RRF: sum of 1/(k + rank)"]
    V -->|"ranked list"| F
    F --> T["Top-N passages"]
    T --> L["LLM answer"]
```

## 1. Why combine keyword and vector search

In a retrieval-augmented generation (RAG) system, the retriever decides which passages the LLM sees. Each kind of retrieval has blind spots, and their blind spots are complementary:

| Retrieval | Typical algorithm | Strengths | Weaknesses |
|---|---|---|---|
| Keyword search (sparse) | BM25 | Exact matches: proper nouns, abbreviations, IDs | No notion of meaning; synonyms fail |
| Vector search (dense) | Cosine similarity of embeddings | Meaning, context, loosely worded queries | Insensitive to precise details; may return related but wrong passages, which the LLM then repeats |

A hybrid pipeline uses both:

1. The user query arrives.
2. BM25 ranks passages by exact term matches. It builds on [[#2. TF-IDF: local frequency against global rarity|I-D-03 TF-IDF]] and adds saturation and length normalization ([[#3. BM25|I-D-03 BM25]]).
3. Vector search ranks passages by embedding similarity ([[embeddings-and-semantic-similarity_en#2. Cosine similarity|I-D-01 cosine similarity]]).
4. RRF fuses the two ranked lists by rank alone ([[#4. Reciprocal Rank Fusion|I-D-03 RRF]]).
5. The top-N passages are passed to the LLM as context for its answer.

## 2. TF-IDF: local frequency against global rarity

**TF-IDF** (term frequency–inverse document frequency) measures how important a word is to one document within a collection. In one sentence: a word that is frequent in this document (locally hot) but rare across the others (globally rare) represents the document best.

| Part | Looks at | Question it answers |
|---|---|---|
| TF | One document | How often does the word occur here? |
| IDF | The whole collection | Does the word occur everywhere, or only in a few documents? |
| TF × IDF | Both | Is the word locally frequent and globally rare? |

An analogy: bottled water is plentiful in one shop (high TF) but sold in every shop in the country (low IDF), so it is no local specialty. Yak butter tea is plentiful in that shop and rare elsewhere (high IDF), so it is.

### 2.1 The formulas

For a term $t$, a document $d$ and a collection of $N$ documents of which $n_t$ contain $t$:

$$
\mathrm{TF}(t,d) = \frac{\text{occurrences of } t \text{ in } d}{\text{number of terms in } d}
\qquad
\mathrm{IDF}(t) = \log\frac{N}{n_t + 1}
\qquad
\text{TF-IDF}(t,d) = \mathrm{TF}(t,d)\cdot\mathrm{IDF}(t)
$$

The $+1$ in the denominator is smoothing: it avoids a division by zero for a term that occurs in no document.

Why a logarithm of $N/n_t$? Read $n_t/N$ as the probability that a randomly chosen document contains $t$. Then $\log(N/n_t) = -\log P(t)$ is the information gained by seeing $t$. A word in every document carries none, and each tenfold drop in frequency adds the same amount (one unit with base-10 logarithms). Rare terms gain weight without one very rare term dwarfing the rest.

### 2.2 A worked example

Take three documents and treat *like* and *likes* as the same word:

- Document A: "bee likes flower"
- Document B: "I like bee"
- Document C: "I like apple"

Each word of A occurs once among its three words, so its TF is $1/3$. With base-10 logarithms and IDF $= \log(N/n_t)$, without the smoothing term:

| Word | Documents containing it | IDF | TF-IDF in A |
|---|---|---|---|
| flower | 1 (A) | $\log 3 \approx 0.477$ | $0.333 \times 0.477 \approx 0.159$ |
| bee | 2 (A, B) | $\log 1.5 \approx 0.176$ | $\approx 0.059$ |
| like | 3 (A, B, C) | $\log 1 = 0$ | $0$ |

*flower* scores highest because it is a feature of A alone; *like* occurs everywhere and scores nothing.

With the $+1$ of the formula above, every IDF drops: *bee* gets $\log(3/3) = 0$, *flower* $\log(3/2) \approx 0.176$ and *like* $\log(3/4) \approx -0.125$. The order stays the same, but a word found in every document now counts against the document. Libraries therefore smooth differently, as the next subsection shows.

### 2.3 With scikit-learn

`TfidfVectorizer` computes the whole TF-IDF matrix:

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

Its numbers differ from the hand calculation because of its defaults:

- Tokens need at least two characters and are not stemmed, so `I` is dropped and the features are `apple`, `bee`, `flower`, `like` and `likes`.
- TF is the raw count, and IDF is $\ln\frac{1 + N}{1 + n_t} + 1$, which is never zero or negative.
- Each row is scaled to unit length (L2 normalization).

### 2.4 Strengths and limits

| Strengths | Limits |
|---|---|
| Simple logic, cheap to compute, easy to implement | Bag of words: ignores word order, so "cat chases mouse" equals "mouse chases cat" |
| Down-weights stop words such as "the", "is" and "a" automatically | Ignores meaning: "computer" and "PC" are unrelated words |
| A strong baseline for text tasks | The term-document matrix becomes very sparse for large collections |

## 3. BM25

**BM25** (Best Matching 25) is the standard scoring function for keyword search. It refines TF-IDF where TF-IDF is weakest: term frequency no longer raises the score without limit, and long documents no longer win by length alone. For a query $Q$ with terms $q_1, \dots, q_n$ and a document $D$:

$$
\mathrm{score}(D,Q) = \sum_{i=1}^{n} \mathrm{IDF}(q_i)\cdot\frac{f(q_i,D)\,(k_1+1)}{f(q_i,D) + k_1\left(1 - b + b\,\dfrac{|D|}{\mathrm{avgdl}}\right)}
$$

Here $f(q_i,D)$ counts the occurrences of $q_i$ in $D$, $|D|$ is the length of $D$ in terms and avgdl is the average document length. The formula has three parts:

1. **IDF**: the rarity, and so the weight, of each query term.
2. **Term frequency with saturation**: the fraction rises with $f(q_i,D)$ but levels off.
3. **Length normalization**: the factor with $b$ in the denominator.

The IDF used with BM25 is

$$
\mathrm{IDF}(q_i) = \ln\frac{N - n(q_i) + 0.5}{n(q_i) + 0.5} + 1
$$

where $N$ is the number of documents and $n(q_i)$ the number that contain $q_i$. The 0.5 terms keep the numerator and the denominator above zero, so the logarithm stays finite for a term found in no document or in every document. The $+1$ raises all weights, but it does not make them all positive: $\ln x + 1 < 0$ when $x < 1/e$, which happens when a term occurs in more than about 73% of the documents. Lucene and Elasticsearch use $\ln\left(1 + \frac{N - n + 0.5}{n + 0.5}\right)$ instead, which is always positive.

### 3.1 How saturation and length normalization follow

Write $f = f(q_i,D)$ and $K = k_1\left(1 - b + b\,|D|/\mathrm{avgdl}\right)$. Each query term then contributes $\mathrm{IDF}(q_i)\cdot\frac{f\,(k_1+1)}{f+K}$.

**Step 1: the term frequency saturates.** As $f$ grows, $\frac{f}{f+K} \to 1$, so the fraction approaches $k_1 + 1$ and never exceeds it. TF-IDF instead grows in proportion to $f$, which rewards keyword stuffing. For a document of average length with $k_1 = 1.5$ (so $K = 1.5$), one occurrence gives 1.0, two give 1.43, ten give 2.17 and eleven give 2.20. The second occurrence adds 0.43, the eleventh only 0.03: the tenth mention of a word says much less about the document than the first.

**Step 2: $K$ sets the scale.** At $f = K$ the fraction is $\frac{K(k_1+1)}{2K} = \frac{k_1+1}{2}$, half its maximum. As $k_1 \to 0$ the fraction becomes 1 for any $f > 0$, so only presence counts. As $k_1$ grows, the fraction approaches $f$ divided by the length factor: plain term frequency.

**Step 3: length enters through $K$.** For a document of average length, $K = k_1$. With $b = 1$, $K = k_1\,|D|/\mathrm{avgdl}$: a document twice the average length needs twice the occurrences for the same contribution, so occurrences are effectively counted per unit of length. With $b = 0$ length is ignored, and values in between interpolate. Long documents ($|D| > \mathrm{avgdl}$) are penalized and short ones rewarded, so a short, focused passage that matches the query ranks above a long document that mentions the term once among thousands of words.

### 3.2 The two parameters

| Parameter | Typical values | Controls | Effect |
|---|---|---|---|
| $k_1$ | 1.2 to 2.0 | How fast term frequency saturates | Smaller: saturates sooner, repeats matter less. Larger: closer to raw term frequency |
| $b$ | 0 to 1, default 0.75 | How strongly length is penalized | 1: full length normalization. 0: none |

The implementation in §5 uses $k_1 = 1.5$ and $b = 0.75$.

## 4. Reciprocal Rank Fusion

Combining two retrievers by score is awkward: BM25 scores have no upper bound, while cosine similarity stays between −1 and 1. A weighted sum such as $0.7A + 0.3B$ needs the scores normalized and the weights tuned for each collection. **Reciprocal Rank Fusion** uses only the rank of each document in each list:

$$
\mathrm{RRF}(d) = \sum_{r \in R} \frac{1}{k + r(d)}
$$

- $R$ is the set of ranked result lists, here the BM25 list and the vector list.
- $r(d)$ is the rank of document $d$ in list $r$, with rank 1 for first place. A list that does not contain $d$ adds nothing.
- $k$ is a smoothing constant, usually 60. It keeps a top-ranked document from dominating.

### 4.1 Why ranks, and what k does

**Step 1: ranks are scale-free.** Rescaling one retriever's scores by any increasing function leaves its ranks, and so the RRF score, unchanged. No normalization or weights are needed.

**Step 2: $k$ flattens the head of each list.** The contributions of ranks 1 and 2 differ by the factor $\frac{k+2}{k+1}$: 2 when $k = 0$, but only about 1.016 when $k = 60$. With a small $k$, a single first place decides the result. With $k = 60$, a document that ranks high in both lists beats one that is first in only one list.

### 4.2 Workflow and example

1. **Parallel retrieval**: run BM25 and vector search on the same query.
2. **Rankings**: take the top-K list from each.
3. **Fusion**: ignore the original scores and compute the RRF score from the ranks.
4. **Re-ranking**: sort by RRF score in descending order and pass the top-N to the LLM.

For the query "quantum computing applications":

| Document | BM25 rank | Vector rank | RRF score ($k = 60$) |
|---|---|---|---|
| Doc X | 3 | 1 | $1/63 + 1/61 \approx 0.03227$ |
| Doc Y | 1 | 5 | $1/61 + 1/65 \approx 0.03178$ |
| Doc Z | 2 | 4 | $1/62 + 1/64 \approx 0.03175$ |

Doc X wins because it is near the top of both lists. Doc Y is first for BM25 but only fifth for vector search, and ends up just ahead of Doc Z, which is second and fourth.

### 4.3 Advantages

1. **No normalization**: there are no weights such as $0.7 \times A + 0.3 \times B$ to tune, which makes RRF robust.
2. **Complementary strengths**: it keeps both literal matches (IDs, model numbers) and semantically related passages.
3. **Cold start**: for new terms that the embedding model never saw in training, BM25 still matches the words literally.

## 5. A from-scratch implementation

**(personal)** This script, written with these notes on 2026-02-10, implements the pipeline of §1. BM25 and RRF are written by hand, and vector search is delegated to a local Qdrant collection. To run Qdrant yourself, see [[qdrant-distributed-labs_en|I-E-02 Qdrant Cluster Labs]].

| Requirement | Value in the script |
|---|---|
| Qdrant | `localhost:6333`, collection `knowledge_base` |
| Payload fields | `text` (searched by BM25), `source_file` (printed) |
| Query embeddings | OpenAI `text-embedding-3-small`, with `OPENAI_API_KEY` in the environment |
| Python packages | `openai`, `qdrant-client` |
| Defaults | BM25 $k_1 = 1.5$, $b = 0.75$; RRF $k = 60$; three times `limit` candidates from each retriever |

The collection's vectors must come from the same embedding model as the query, or the vector ranks are meaningless. The source records no output for the script. Joined in order, the blocks below form one file.

### 5.1 Tokenizer and corpus

The module docstring restates the formulas. `tokenize` lowercases the text and keeps runs of `a-z` and `0-9`. `load_corpus` scrolls through every point of the collection, 256 at a time and without vectors, and keeps the tokens of each `text` payload.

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

### 5.2 BM25 scoring

`bm25_search` computes the document frequencies and avgdl from the corpus on every call, the IDF of §3 for each query term and the BM25 sum for each document. Documents with a score of 0 are left out.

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

### 5.3 Vector search

`vector_search` embeds the query and asks Qdrant for the nearest points.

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

### 5.4 Fusion and the pipeline

`rrf_fuse` numbers each list from 1 and adds $1/(k + \text{rank})$ for every list in which a document appears, so a document found by both retrievers collects two terms. `hybrid_search` runs the four steps of §4.2.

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

### 5.5 Test and entry point

The test searches for "machine learning notes" and checks that results come back, that their RRF scores are positive and that at least one passage mentions "machine learning". `main` runs the test.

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

## 6. Pitfalls

| Situation | What happens | What to do |
|---|---|---|
| Chinese or accented text | `[a-z0-9]+` drops those characters, so BM25 never matches them | Use a tokenizer for the language, such as character n-grams for Chinese |
| A large collection | Every query scrolls all points and recounts the document frequencies | Keep the statistics between queries, or store sparse vectors in the database |
| Query and collection use different embedding models | Vector ranks are meaningless | Embed queries with the model that built the collection |
| A term in most documents | The IDF of §3 turns negative above about 73% | Use $\ln(1 + \dots)$ as Lucene does, or drop such terms |
| A weighted sum of raw scores | BM25 and cosine scales differ, so one retriever dominates | Fuse ranks with RRF |

Qdrant 1.10 and later can store sparse vectors next to dense ones and fuse the two searches with RRF on the server.

## 7. Summary

- **TF-IDF** is the foundation: locally frequent and globally rare means important. It is simple but ignores word order and meaning.
- **BM25** improves on TF-IDF with term-frequency saturation ($k_1$) and length normalization ($b$). It is the standard for keyword search.
- **RRF** is the fusion layer: it combines keyword and vector results using only rank positions, which avoids score normalization entirely.
- **Hybrid search = BM25 + vector search + RRF** is a common best practice for RAG retrieval. It gives precision on exact matches and recall through semantic similarity.

## 8. References

- G. V. Cormack, C. L. A. Clarke and S. Büttcher, "Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods", SIGIR 2009: the RRF formula and $k = 60$.
- S. Robertson and H. Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond", Foundations and Trends in Information Retrieval, 2009.
- scikit-learn: [text feature extraction](https://scikit-learn.org/stable/modules/feature_extraction.html) and [TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html).
