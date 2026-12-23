---
title: "I-D-04 Embeddings in SQLite"
permalink: ai/ai_engineering/embeddings_in_sqlite_en
---

[[embeddings-in-sqlite_zh|I-D-04 中文版]] · [[artificial-intelligence/semantic-search/index|I-D Semantic search]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

You don't need a special database to keep embeddings. **SQLite**, a small database that lives in a single file, can store each vector as raw bytes (a **blob**). The catch: your program has to turn vectors into bytes and back the same way every time (**serialization**), and it has to do the searching itself.

This page walks through an example that turns text into vectors with OpenAI's service and stores them. It explains why the saved output from that run is garbled, and shows a way to store vectors that reads back correctly. Cosine similarity is explained in [[embeddings-and-semantic-similarity_en#2. Cosine similarity|I-D-01 Embeddings and Semantic Similarity]].

## 1. Vectorization and persistence workflow

`TextVectorizer` connects to OpenAI with an API key, either one you pass in or one from the environment, and uses the model `text-embedding-3-small`. Its `vectorize(text)` method:

1. Calls `client.embeddings.create(input=text, model=self.model)`.
2. Extracts `response.data[0].embedding`.
3. Converts the result to a NumPy array.
4. Prints an error and returns `None` if vectorization fails.

`compare_vectors` computes cosine similarity, but the demo at the end never calls it.

The saving and loading functions use an SQLite database file, `embeddings.db`, with this table:

```sql
CREATE TABLE IF NOT EXISTS embeddings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT,
    embedding BLOB
);
```

- `save_embeddings_to_db` turns each vector into bytes with `.tobytes()` and stores the text and the bytes together. It uses parameterized SQL, which keeps the text from being mistaken for SQL commands.
- `read_embeddings_from_db` reads all rows, turns the bytes back into numbers with `np.frombuffer(..., dtype=np.float32)` and returns a dictionary with the text as the key.
- The sample turns three short texts into vectors (about food and service, a movie, and a bad hotel stay), saves them and loads them again.

## 2. The serialization mismatch

> [!warning] The recorded SQLite output is not a reliable embedding round trip
> Numbers can be stored in different formats (**dtypes**), for example 64-bit `float64` or 32-bit `float32`. The saving code uses `np.array(embedding)` without saying which format, while the loading code assumes `float32`. For a list of Python numbers, NumPy normally picks `float64`. Reading `float64` bytes as `float32` doesn't convert them: it chops the bytes up in the wrong places and produces nonsense. The saved output contains absurdly large values, which fits this mistake.

The lesson: **save and load with the same dtype**, for example by converting to `float32` on purpose before saving. It also helps to store which model made the vector, how many numbers it has and the dtype, so you can make sense of old data later.

This version fixes both the dtype and the byte order, so the vector always reads back exactly:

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

Checked with NumPy 2.5.4 on 2026-12-11: saving and loading gives back the original values (as little-endian `float32`), while `float64` bytes read as `float32` give unrelated numbers.

`frombuffer` reads the bytes in whatever format you tell it. It doesn't convert numbers that were saved in a different format. See [NumPy `frombuffer`](https://numpy.org/doc/stable/reference/generated/numpy.frombuffer.html).

## 3. Other limitations of the example

- When turning text into a vector fails, it returns `None`, but the saving code expects every value to have `.tobytes()`, so it would crash.
- Running it again adds the same rows again; nothing in the table stops duplicate text.
- Loading into a dictionary keeps only one entry per text, so duplicates silently disappear.
- The food text is turned into a vector once before the main loop and again inside it; the first result is never used.
- It shows saving and loading, but not searching: nothing compares a question against the loaded vectors and ranks them.

**Compared with vector databases:** here SQLite only stores the data; the program would still have to do the searching itself. FAISS and Milvus provide search operations directly ([[vector-search-and-vector-databases_en|I-D-02 Vector Search and Vector Databases]]).
