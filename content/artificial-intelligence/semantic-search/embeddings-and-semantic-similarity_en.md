---
title: "I-D-01 Semantic Similarity"
permalink: ai/ai_engineering/embeddings_and_semantic_similarity_en
---

[[embeddings-and-semantic-similarity_zh|I-D-01 中文版]] · [[artificial-intelligence/semantic-search/index|I-D Semantic search]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

An embedding model maps text to a vector, and comparing vectors estimates how similar two texts are in meaning without requiring identical wording. This note covers a local example with Sentence Transformers, cosine similarity, and the embedding models used in these notes. Searching many vectors is covered in [[vector-search-and-vector-databases_en|I-D-02 Vector Search and Vector Databases]], storing them in a database in [[embeddings-in-sqlite_en|I-D-04 Storing Embeddings in SQLite]].

## 1. Text becomes a numeric representation

An embedding model maps text to a vector. Comparing the vectors gives an estimate of semantic similarity that does not depend on identical wording.

A sentence embedding describes a whole text. It differs from the token embedding table inside a language model, which turns each token ID into the model's input vector; see [[llm-tokenizers-and-embeddings_en#3. From text to model input|I-B-02 from text to model input]].

The local example loads `SentenceTransformer("all-MiniLM-L6-v2")`, calls `model.encode(sentences)`, and compares the resulting vectors with `model.similarity(embeddings, embeddings)`. It embeds three sentences:

1. "The weather is lovely today."
2. "It's so sunny outside!"
3. "He drove to the stadium."

The recorded embedding array has the shape **`(3, 384)`**: three texts, each represented by 384 values.

| Sentence pair | Recorded similarity | Interpretation |
|---|---:|---|
| Each sentence with itself | 1.0000 | Identical representation |
| Weather and sunshine | 0.6660 | Closely related subject matter |
| Weather and driving to a stadium | 0.1046 | Weak relationship |
| Sunshine and driving to a stadium | 0.1411 | Weak relationship |

The 384-dimensional model and the similarity workflow match the [Sentence Transformers documentation](https://sbert.net/docs/sentence_transformer/usage/semantic_textual_similarity.html). The numbers above are the recorded output of the original run; they were not re-run for these notes.

## 2. Cosine similarity

The SQLite example implements cosine similarity explicitly:

$$
\operatorname{cosine\_similarity}(a,b)=\frac{a\cdot b}{\lVert a\rVert\lVert b\rVert}
$$

The numerator is the dot product; the denominator normalizes by the vector lengths. This compares vector direction. For nonzero real vectors, cosine similarity lies in [-1, 1]; it is not a probability. A zero vector has undefined cosine similarity and should be rejected or handled explicitly. The example function returns `None` when either input is `None`, but it does not guard against zero-length vectors.

**Relationship to retrieval:** a query and the candidate documents must have compatible embeddings from the same embedding space. The similarity scores then give a basis for ranking the candidates. Equal dimensions alone do not make embeddings from different models compatible.

## 3. Embedding models used in these notes

| Example | Model named in the example | Vector size shown |
|---|---|---|
| Direct local sentence comparison (section 1) | `all-MiniLM-L6-v2` | 384 |
| [[vector-search-and-vector-databases_en#1. FAISS movie recommendation\|I-D-02 FAISS movie recommendation]] | `sentence-transformers/all-MiniLM-L6-v2` | Same named model family as the local example |
| [[vector-search-and-vector-databases_en#2. Milvus search with metadata filtering\|I-D-02 Milvus default embedding function]] | A comment identifies `paraphrase-albert-small-v2` | 768 |
| [[embeddings-in-sqlite_en\|I-D-04 SQLite persistence]] | OpenAI `text-embedding-3-small` | Not explicitly reported |

These are the models recorded in the examples, not a claim about current library defaults.
