---
title: "I-D-01 Semantic Similarity"
permalink: ai/ai_engineering/embeddings_and_semantic_similarity_en
---

[[embeddings-and-semantic-similarity_zh|I-D-01 中文版]] · [[artificial-intelligence/semantic-search/index|I-D Semantic search]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

How can a computer tell that "It's sunny outside" and "The weather is lovely" mean nearly the same thing, even though they share no words? An **embedding model** turns each text into a list of numbers, a **vector**, so that texts with similar meanings get similar vectors. You can picture each vector as a point on a map of meanings: related texts sit close together.

This page walks through a small example on your own computer with Sentence Transformers, explains cosine similarity (the usual way to compare vectors) and lists the embedding models these notes use. Searching through many vectors is covered in [[vector-search-and-vector-databases_en|I-D-02 Vector Search and Vector Databases]], and storing them in a database in [[embeddings-in-sqlite_en|I-D-04 Storing Embeddings in SQLite]].

## 1. Text becomes a numeric representation

An embedding model turns text into a vector. Comparing two vectors gives an estimate of how close the texts are in meaning (their **semantic similarity**), even when they use different words.

A sentence embedding describes a whole text. That's different from the token embedding table inside a language model, which turns each small piece of text into the model's input; see [[llm-tokenizers-and-embeddings_en#3. From text to model input|I-B-02 from text to model input]].

The example loads `SentenceTransformer("all-MiniLM-L6-v2")`, calls `model.encode(sentences)` to turn the sentences into vectors, and compares them with `model.similarity(embeddings, embeddings)`. It uses three sentences:

1. "The weather is lovely today."
2. "It's so sunny outside!"
3. "He drove to the stadium."

The result has the shape **`(3, 384)`**: three texts, each turned into 384 numbers.

| Sentence pair | Recorded similarity | Interpretation |
|---|---:|---|
| Each sentence with itself | 1.0000 | Exactly the same |
| Weather and sunshine | 0.6660 | Closely related topics |
| Weather and driving to a stadium | 0.1046 | Barely related |
| Sunshine and driving to a stadium | 0.1411 | Barely related |

The 384-number model and these steps match the [Sentence Transformers documentation](https://sbert.net/docs/sentence_transformer/usage/semantic_textual_similarity.html). The numbers above were recorded from the original run; I didn't run it again for these notes.

## 2. Cosine similarity

**Cosine similarity** compares the direction two vectors point in, ignoring how long they are. Pointing the same way gives 1, at right angles gives 0. The SQLite example computes it with this formula:

$$
\operatorname{cosine\_similarity}(a,b)=\frac{a\cdot b}{\lVert a\rVert\lVert b\rVert}
$$

The top is the **dot product** (multiply the vectors number by number and add up). The bottom divides by both vectors' lengths, so only the direction counts. For real vectors that aren't all zeros, the result is between -1 and 1. It isn't a probability. For a vector of all zeros the formula has no answer, so reject such vectors or handle them separately. The example function returns `None` when either input is `None`, but it doesn't check for all-zero vectors.

**For search:** the question (query) and the documents must be turned into vectors by the same model, so they share one map of meanings. Then the similarity scores tell you how to rank the documents. Two models that both happen to give 384 numbers still don't share a map, so their vectors can't be compared.

## 3. Embedding models used in these notes

| Example | Model named in the example | Vector size shown |
|---|---|---|
| Direct local sentence comparison (section 1) | `all-MiniLM-L6-v2` | 384 |
| [[vector-search-and-vector-databases_en#1. FAISS movie recommendation\|I-D-02 FAISS movie recommendation]] | `sentence-transformers/all-MiniLM-L6-v2` | Same named model family as the local example |
| [[vector-search-and-vector-databases_en#2. Milvus search with metadata filtering\|I-D-02 Milvus default embedding function]] | A comment identifies `paraphrase-albert-small-v2` | 768 |
| [[embeddings-in-sqlite_en\|I-D-04 SQLite persistence]] | OpenAI `text-embedding-3-small` | Not explicitly reported |

These are the models the examples used at the time. Today's library defaults may be different.
