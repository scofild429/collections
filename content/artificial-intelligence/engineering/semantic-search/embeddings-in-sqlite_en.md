---
title: "I.G.03 Storing Embeddings in SQLite"
permalink: ai/ai_engineering/embeddings_in_sqlite_en
---

[[embeddings-in-sqlite_zh|I.G.03 中文版]] · [[artificial-intelligence/engineering/semantic-search/index|I.G.00 Semantic search]] · [[ai-engineering-overview_en|I.F.01 AI Engineering Overview]]

Embeddings can be stored in an ordinary SQLite table as binary blobs, but the application then has to serialize them consistently and do the similarity search itself. This note walks through an example that vectorizes text with the OpenAI API and stores the vectors, explains why its recorded output is not a reliable round trip, and shows a consistent serialization. Cosine similarity is defined in [[embeddings-and-semantic-similarity_en#2. Cosine similarity|I.G.01 Embeddings and Semantic Similarity]].

## 1. Vectorization and persistence workflow

`TextVectorizer` creates an OpenAI client from a passed API key or from the environment configuration, and selects `text-embedding-3-small`. Its `vectorize(text)` method:

1. Calls `client.embeddings.create(input=text, model=self.model)`.
2. Extracts `response.data[0].embedding`.
3. Converts the result to a NumPy array.
4. Prints an error and returns `None` if vectorization fails.

`compare_vectors` implements the cosine formula, although the final demonstration does not call it.

The persistence functions use an `embeddings.db` SQLite database with this table:

```sql
CREATE TABLE IF NOT EXISTS embeddings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT,
    embedding BLOB
);
```

- `save_embeddings_to_db` converts the vectors to bytes with `.tobytes()` and inserts text/BLOB pairs with parameterized SQL.
- `read_embeddings_from_db` selects all rows, decodes their bytes with `np.frombuffer(..., dtype=np.float32)`, and returns a dictionary keyed by text.
- The sample embeds three snippets, about food and service, a movie, and a bad hotel experience, then saves and reloads them.

## 2. The serialization mismatch

> [!warning] The recorded SQLite output is not a reliable embedding round trip
> The writer uses `np.array(embedding)` without choosing a dtype, while the reader assumes `float32`. For a list of Python floats, NumPy normally creates a `float64` array. Reading those bytes as `float32` reinterprets the data instead of converting it. The saved output includes implausibly large values, which fits this mismatch.

The lesson is to use the **same dtype for serialization and deserialization**, for example by converting explicitly to `float32` before writing. Recording the model identity, the dimension and the dtype would also make stored vectors easier to interpret later.

A consistent binary round trip can use an explicit byte order and dtype:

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

Checked with NumPy 2.5.4 on 2026-12-11: the round trip returns the original values as little-endian `float32`, while the bytes of a `float64` array read as `float32` give unrelated numbers.

`frombuffer` interprets existing bytes according to the dtype you pass; it does not convert numbers that were stored with a different dtype. See [NumPy `frombuffer`](https://numpy.org/doc/stable/reference/generated/numpy.frombuffer.html).

## 3. Other limitations of the example

- Failed vectorization returns `None`, but saving assumes that every value supports `.tobytes()`.
- Repeated runs insert duplicate rows; the table does not enforce unique text.
- Loading into a dictionary collapses duplicate text keys.
- The food snippet is embedded once before the main loop and again inside it; the first result is unused.
- Persistence is demonstrated, but a query-and-rank workflow over the reloaded vectors is not implemented.

**Relationship to vector databases:** SQLite supplies only the storage here; the application would still need to compute the similarity search itself. FAISS and Milvus provide search operations directly ([[vector-search-and-vector-databases_en|I.G.02 Vector Search and Vector Databases]]).
