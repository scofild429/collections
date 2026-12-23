---
title: "I-D-03 Hybrid Search"
org_id: "462669B7-A8A7-44B7-827F-AC7ADBC4F936"
---

[[hybrid-search-bm25-and-rrf_zh|I-D-03 中文版]] · [[artificial-intelligence/semantic-search/index|I-D Semantic search]] · [[ai-engineering-overview_en|I-C-01 AI Engineering]]

There are two main ways to search text. **Keyword search** finds exact words such as names, IDs and model numbers, but misses a passage that says the same thing in other words. **Vector search** finds passages with a similar meaning, but can miss the exact detail you asked for. **Hybrid search** runs both and merges the two result lists with **Reciprocal Rank Fusion (RRF)**.

This page builds up the keyword score step by step, from TF-IDF to BM25. It then shows why RRF merges the positions in each list rather than the scores, and ends with a complete hand-written program that searches a Qdrant database. Vector search on its own is covered in [[vector-search-and-vector-databases_en|I-D-02 Vector Search and DBs]].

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

In **retrieval-augmented generation** (RAG), a search step first picks passages from your documents, and the AI model (LLM) then answers using them. So the search step, the **retriever**, decides what the model gets to see. Each kind of search has blind spots, and conveniently, each covers the other's:

| Retrieval | Typical algorithm | Strengths | Weaknesses |
|---|---|---|---|
| Keyword search (sparse) | BM25 | Exact matches: names, abbreviations, IDs | No idea of meaning; a different word for the same thing doesn't match |
| Vector search (dense) | Cosine similarity of embeddings | Meaning, context, loosely worded questions | Weak on exact details; may return a related but wrong passage, which the LLM then repeats |

A hybrid search uses both:

1. The user's question comes in.
2. BM25 ranks passages by exact word matches. It builds on [[#2. TF-IDF: local frequency against global rarity|I-D-03 TF-IDF]] and adds saturation and length normalization ([[#3. BM25|I-D-03 BM25]]).
3. Vector search ranks passages by how close their meaning is ([[embeddings-and-semantic-similarity_en#2. Cosine similarity|I-D-01 cosine similarity]]).
4. RRF merges the two ranked lists using only each passage's position ([[#4. Reciprocal Rank Fusion|I-D-03 RRF]]).
5. The top few passages go to the LLM, which uses them to write its answer.

## 2. TF-IDF: local frequency against global rarity

**TF-IDF** (term frequency–inverse document frequency) measures how important a word is to one document in a collection. In one sentence: the words that best describe a document are common in that document but rare in the others.

| Part | Looks at | Question it answers |
|---|---|---|
| TF | One document | How often does the word occur here? |
| IDF | The whole collection | Does the word occur everywhere, or only in a few documents? |
| TF × IDF | Both | Is the word locally frequent and globally rare? |

Think of a shop in Tibet. It has plenty of bottled water (high TF), but so does every shop in the country (low IDF), so water says nothing special about this shop. It also has plenty of yak butter tea, which is rare elsewhere (high IDF). That's what makes this shop stand out.

### 2.1 The formulas

For a term $t$, a document $d$ and a collection of $N$ documents of which $n_t$ contain $t$:

$$
\mathrm{TF}(t,d) = \frac{\text{occurrences of } t \text{ in } d}{\text{number of terms in } d}
\qquad
\mathrm{IDF}(t) = \log\frac{N}{n_t + 1}
\qquad
\text{TF-IDF}(t,d) = \mathrm{TF}(t,d)\cdot\mathrm{IDF}(t)
$$

The $+1$ at the bottom is **smoothing**: it stops a division by zero for a word that appears in no document.

Why take the logarithm of $N/n_t$? Think of $n_t/N$ as the chance that a randomly picked document contains $t$. Then $\log(N/n_t) = -\log P(t)$ measures how much you learn from seeing $t$. A word found in every document tells you nothing. Each time a word gets ten times rarer, its weight goes up by the same fixed amount (one unit with base-10 logarithms). So rare words count more, but one extremely rare word doesn't drown out all the others.

### 2.2 A worked example

Take three tiny documents and count *like* and *likes* as the same word:

- Document A: "bee likes flower"
- Document B: "I like bee"
- Document C: "I like apple"

Each word of A appears once out of three words, so its TF is $1/3$. Using base-10 logarithms and IDF $= \log(N/n_t)$, without the smoothing:

| Word | Documents containing it | IDF | TF-IDF in A |
|---|---|---|---|
| flower | 1 (A) | $\log 3 \approx 0.477$ | $0.333 \times 0.477 \approx 0.159$ |
| bee | 2 (A, B) | $\log 1.5 \approx 0.176$ | $\approx 0.059$ |
| like | 3 (A, B, C) | $\log 1 = 0$ | $0$ |

*flower* scores highest because only A has it. *like* is everywhere, so it scores nothing.

With the $+1$ from the formula above, every IDF goes down: *bee* gets $\log(3/3) = 0$, *flower* $\log(3/2) \approx 0.176$ and *like* $\log(3/4) \approx -0.125$. The order stays the same, but now a word found in every document actually counts against it. That's why libraries smooth in other ways, as the next part shows.

### 2.3 With scikit-learn

The Python library scikit-learn has `TfidfVectorizer`, which computes the TF-IDF score of every word in every document at once:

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

Its numbers differ from the hand calculation because of its default settings:

- A word needs at least two letters, and words aren't cut down to their root form, so `I` is dropped and the words counted are `apple`, `bee`, `flower`, `like` and `likes`.
- TF is the plain count, and IDF is $\ln\frac{1 + N}{1 + n_t} + 1$, which is never zero or negative.
- Each document's scores are scaled so that, taken as a vector, it has length 1 (**L2 normalization**).

### 2.4 Strengths and limits

| Strengths | Limits |
|---|---|
| Simple idea, fast to compute, easy to write | Treats text as a "bag of words": word order is lost, so "cat chases mouse" equals "mouse chases cat" |
| Automatically gives little weight to filler words such as "the", "is" and "a" | Ignores meaning: "computer" and "PC" count as unrelated words |
| A good first thing to try, and hard to beat by much on simple tasks | For a big collection, the table of words by documents is huge and almost all zeros |

## 3. BM25

**BM25** (Best Matching 25) is the standard way to score keyword search. It fixes TF-IDF's two weak spots: repeating a word no longer raises the score forever, and long documents no longer win just by being long. For a question $Q$ with words $q_1, \dots, q_n$ and a document $D$:

$$
\mathrm{score}(D,Q) = \sum_{i=1}^{n} \mathrm{IDF}(q_i)\cdot\frac{f(q_i,D)\,(k_1+1)}{f(q_i,D) + k_1\left(1 - b + b\,\dfrac{|D|}{\mathrm{avgdl}}\right)}
$$

Here $f(q_i,D)$ is how many times $q_i$ appears in $D$, $|D|$ is the length of $D$ in words and avgdl is the average document length. The formula has three parts:

1. **IDF**: how rare each word of the question is, and so how much it counts.
2. **Word count that levels off** (**saturation**): the fraction grows with $f(q_i,D)$, but more and more slowly.
3. **Length adjustment**: the part with $b$ at the bottom.

The IDF used with BM25 is

$$
\mathrm{IDF}(q_i) = \ln\frac{N - n(q_i) + 0.5}{n(q_i) + 0.5} + 1
$$

where $N$ is the number of documents and $n(q_i)$ is how many contain $q_i$. The 0.5s keep the top and bottom of the fraction above zero, so the logarithm never blows up, even for a word found in no document or in all of them. The $+1$ raises every weight, but doesn't make them all positive: $\ln x + 1 < 0$ when $x < 1/e$, which happens when a word appears in more than about 73% of the documents. The search engines Lucene and Elasticsearch use $\ln\left(1 + \frac{N - n + 0.5}{n + 0.5}\right)$ instead, which is always positive.

### 3.1 How saturation and length normalization follow

Write $f = f(q_i,D)$ and $K = k_1\left(1 - b + b\,|D|/\mathrm{avgdl}\right)$. Each word of the question then adds $\mathrm{IDF}(q_i)\cdot\frac{f\,(k_1+1)}{f+K}$.

**Step 1: the word count levels off.** As $f$ grows, $\frac{f}{f+K} \to 1$, so the fraction gets close to $k_1 + 1$ but never goes past it. TF-IDF instead keeps growing with $f$, which rewards pages stuffed with keywords. For a document of average length with $k_1 = 1.5$ (so $K = 1.5$), one occurrence gives 1.0, two give 1.43, ten give 2.17 and eleven give 2.20. The second occurrence adds 0.43, the eleventh only 0.03. That matches common sense: the tenth mention of a word tells you much less about a document than the first.

**Step 2: $K$ sets the scale.** At $f = K$ the fraction is $\frac{K(k_1+1)}{2K} = \frac{k_1+1}{2}$, half its maximum. As $k_1$ gets close to 0, the fraction becomes 1 for any $f > 0$, so all that matters is whether the word is there. As $k_1$ grows, the fraction gets close to $f$ divided by the length factor, which is the plain word count.

**Step 3: length comes in through $K$.** For a document of average length, $K = k_1$. With $b = 1$, $K = k_1\,|D|/\mathrm{avgdl}$: a document twice as long as average needs twice as many occurrences for the same score, so in effect occurrences are counted per unit of length. With $b = 0$, length is ignored, and values in between are a mix. Long documents ($|D| > \mathrm{avgdl}$) lose a little and short ones gain a little. So a short passage that's all about the question ranks above a long document that mentions the word once among thousands of others.

### 3.2 The two parameters

| Parameter | Typical values | Controls | Effect |
|---|---|---|---|
| $k_1$ | 1.2 to 2.0 | How quickly the word count levels off | Smaller: levels off sooner, repeats matter less. Larger: closer to the plain count |
| $b$ | 0 to 1, default 0.75 | How much long documents are held back | 1: full length adjustment. 0: none |

The implementation in §5 uses $k_1 = 1.5$ and $b = 0.75$.

## 4. Reciprocal Rank Fusion

Adding up the scores from two kinds of search doesn't work well, because they're on different scales. BM25 scores have no upper limit, while cosine similarity stays between −1 and 1. A weighted sum such as $0.7A + 0.3B$ means first rescaling the scores and then tuning the weights for each collection. **Reciprocal Rank Fusion** avoids all that by using only each document's position (its **rank**) in each list:

$$
\mathrm{RRF}(d) = \sum_{r \in R} \frac{1}{k + r(d)}
$$

- $R$ is the set of ranked result lists, here the BM25 list and the vector list.
- $r(d)$ is the position of document $d$ in list $r$, with 1 for first place. A list that doesn't contain $d$ adds nothing.
- $k$ is a fixed number, usually 60. It stops a single first place from deciding everything.

### 4.1 Why ranks, and what k does

**Step 1: positions don't depend on the scale.** If you stretch or squash one search's scores in any way that keeps their order, the positions stay the same, and so does the RRF score. You don't need to rescale anything or pick weights.

**Step 2: $k$ evens out the top of each list.** First and second place differ by the factor $\frac{k+2}{k+1}$: 2 when $k = 0$, but only about 1.016 when $k = 60$. With a small $k$, one first place decides the result. With $k = 60$, a document near the top of both lists beats one that's first in only one list.

### 4.2 Workflow and example

1. **Search both ways**: run BM25 and vector search on the same question.
2. **Rank**: take the top results from each.
3. **Merge**: ignore the original scores and compute each document's RRF score from its positions.
4. **Re-rank**: sort by RRF score, highest first, and pass the top few to the LLM.

For the question "quantum computing applications":

| Document | BM25 rank | Vector rank | RRF score ($k = 60$) |
|---|---|---|---|
| Doc X | 3 | 1 | $1/63 + 1/61 \approx 0.03227$ |
| Doc Y | 1 | 5 | $1/61 + 1/65 \approx 0.03178$ |
| Doc Z | 2 | 4 | $1/62 + 1/64 \approx 0.03175$ |

Doc X wins because it's near the top of both lists. Doc Y is first for BM25 but only fifth for vector search, and ends up just ahead of Doc Z, which came second and fourth.

### 4.3 Advantages

1. **No rescaling**: there are no weights such as $0.7 \times A + 0.3 \times B$ to tune, so there's little to get wrong.
2. **The best of both**: it keeps exact matches (IDs, model numbers) as well as passages that are related in meaning.
3. **New words**: for words the embedding model never saw in training, BM25 still finds exact matches.

## 5. A from-scratch implementation

**(personal)** This script, written with these notes on 2026-02-10, does the whole search from §1. BM25 and RRF are written by hand; vector search is handed to a Qdrant database running on the same machine. To run Qdrant yourself, see [[qdrant-distributed-labs_en|I-E-02 Qdrant Cluster Labs]].

| Requirement | Value in the script |
|---|---|
| Qdrant | `localhost:6333`, collection `knowledge_base` |
| Stored fields (payload) | `text` (searched by BM25), `source_file` (printed) |
| Turning the question into a vector | OpenAI `text-embedding-3-small`, with `OPENAI_API_KEY` in the environment |
| Python packages | `openai`, `qdrant-client` |
| Defaults | BM25 $k_1 = 1.5$, $b = 0.75$; RRF $k = 60$; three times `limit` results from each kind of search |

The vectors in the database must come from the same embedding model as the question's vector, or the vector ranking means nothing. No output from the script was saved. Put together in order, the code blocks below make one file.

### 5.1 Tokenizer and corpus

The comment at the top repeats the formulas. `tokenize` makes the text lowercase and keeps runs of `a-z` and `0-9` as words. `load_corpus` reads every record from the database, 256 at a time and without their vectors, and keeps the words of each `text` field.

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

On every call, `bm25_search` counts how many documents contain each word and the average length (avgdl), works out the IDF from §3 for each word of the question and adds up the BM25 score for each document. Documents that score 0 are left out.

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

`vector_search` turns the question into a vector and asks Qdrant for the closest records.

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

`rrf_fuse` numbers each list from 1 and adds $1/(k + \text{rank})$ for every list a document appears in, so a document found by both searches gets two terms. `hybrid_search` runs the four steps of §4.2.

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

The test searches for "machine learning notes" and checks three things: results come back, their RRF scores are above zero and at least one passage mentions "machine learning". `main` runs the test.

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
| Chinese or accented text | `[a-z0-9]+` throws those characters away, so BM25 never matches them | Split words in a way that suits the language, for example short runs of characters for Chinese |
| A large collection | Every question reads every record and counts everything again | Keep the counts between questions, or store keyword (sparse) vectors in the database |
| Question and database use different embedding models | The vector ranking means nothing | Turn questions into vectors with the model that built the database |
| A word in most documents | The IDF from §3 goes negative above about 73% | Use $\ln(1 + \dots)$ as Lucene does, or drop such words |
| Adding up raw scores with weights | BM25 and cosine use different scales, so one search drowns out the other | Merge positions with RRF |

Qdrant 1.10 and later can store keyword (sparse) vectors next to ordinary (dense) ones and merge the two searches with RRF on the server.

## 7. Summary

- **TF-IDF** is the starting point: a word that's common in one document and rare elsewhere is important. It's simple, but ignores word order and meaning.
- **BM25** improves on TF-IDF: repeated words level off ($k_1$) and long documents are held back ($b$). It's the standard for keyword search.
- **RRF** merges keyword and vector results using only positions in each list, so you never have to rescale scores.
- **Hybrid search = BM25 + vector search + RRF** is a common choice for the search step in RAG. Keyword search catches exact matches; vector search catches passages that say the same thing in other words.

## 8. References

- G. V. Cormack, C. L. A. Clarke and S. Büttcher, "Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods", SIGIR 2009: the RRF formula and $k = 60$.
- S. Robertson and H. Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond", Foundations and Trends in Information Retrieval, 2009.
- scikit-learn: [text feature extraction](https://scikit-learn.org/stable/modules/feature_extraction.html) and [TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html).
