---
title: "I-D-02 Vector Search and DBs"
permalink: ai/ai_engineering/vector_search_and_vector_databases_en
---

[[vector-search-and-vector-databases_zh|I-D-02 中文版]] · [[artificial-intelligence/semantic-search/index|I-D Semantic search]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

**Vector search** finds the stored items whose meaning is closest to a question. Each item and the question are turned into vectors (embeddings), and the items are ranked by how close their vectors are to the question's.

This page walks through two examples: a movie recommender built with FAISS, and a Milvus database that can also filter by labels such as subject. It then compares the ways these notes store vectors and lists how the common vector search systems differ. Embeddings themselves are covered in [[embeddings-and-semantic-similarity_en|I-D-01 Embeddings and Semantic Similarity]]. Running Milvus and Qdrant yourself is covered in [[milvus-labs_en|I-E-01 Milvus Labs]] and [[qdrant-distributed-labs_en|I-E-02 Qdrant Distributed Labs]]. To add exact keyword matching to vector search, see [[hybrid-search-bm25-and-rrf_en|I-D-03 Hybrid Search]].

## 1. FAISS movie recommendation

**FAISS** is a library for finding the closest vectors quickly. This example uses it through LangChain's `FAISS` wrapper, with `HuggingFaceEmbeddings` turning text into vectors. The steps:

1. Write down ten movie titles and a short description of each.
2. Turn the descriptions into vectors and store them with `FAISS.from_texts(texts=descriptions, embedding=model)`.
3. Ask for the two closest matches with `similarity_search(query, k=2)`.
4. Find each result's `page_content` in the original list of descriptions to get the movie title back.

The movies are **Inception, The Matrix, Interstellar, The Dark Knight, Forrest Gump, Gladiator, The Shawshank Redemption, Titanic, Avatar and The Lord of the Rings**. Their descriptions cover dreams, a simulated reality, space travel, moral conflict, one man's life story, revenge, prison and hope, romance, an alien world and a fantasy quest.

For the question `I want to see a romatic story` (the typo was in the original), the saved output prints **The Shawshank Redemption** and **Titanic**.

> [!note] Interpreting the saved results
> The results are printed in the order of the original movie list, so you can't tell which one ranked first. The output also shows that search by meaning isn't perfect: a result doesn't always match the kind of movie the user had in mind.

A poor match doesn't prove that FAISS took a shortcut. It can search approximately (fast, but it may miss the true closest match) or exactly, and either way the vectors decide what counts as "close".

The example keeps titles and descriptions in two separate lists that line up. Storing each title alongside its description (as **metadata**) would make the link explicit, so you wouldn't need to find titles by matching text.

## 2. Milvus search with metadata filtering

**Milvus** is a database built for vectors. The example follows the same pattern (turn text into vectors, then search), but stores the data on a Milvus server in a **collection** (roughly, a table) and adds labels to each record.

| Setting | Value in the example |
|---|---|
| Active connection | `http://localhost:19530` |
| Commented-out alternative | `MilvusClient("milvus_demo.db")` |
| Collection | `demo_collection` |
| Vector dimension | 768 |
| Record fields | `id`, `vector`, `text`, `subject` |
| Search result limit | 2 |
| Returned fields | `text`, `subject` |

If `demo_collection` already exists, the code deletes it and creates it again. That way the example gives the same result every time, but any data already in the collection is lost.

The first batch holds three history texts about how AI started and about Alan Turing. The documents are turned into vectors with `encode_documents`, and the question "Who is Alan Turing?" with `encode_queries`. The saved results are:

- Turing's birthplace and childhood, with a reported `distance` of about **0.5860**.
- Turing's early AI research, with a reported `distance` of about **0.5118**.

The second batch adds three biology texts about drug design, predicting the properties of molecules and DDR1 (a protein). The question "tell me AI related information" comes with this filter, so only biology texts are allowed:

```python
filter="subject == 'biology'"
```

The saved results are the molecule-property and drug-design texts, with reported values of about **0.2703** and **0.1643**. The history texts are left out by the filter, even though they're about AI.

**How the two fit together:** vector similarity ranks the candidates by meaning, and metadata filters decide which candidates are allowed in the first place. The code doesn't say which distance measure to use, so don't compare `distance` values between systems just because the field has the same name.

The example also has two switched-off (commented-out) extras: a setting that downloads the model from a Hugging Face mirror if the normal download fails, and a test that searches with a random vector. A random vector is fine for checking that search runs at all, but it doesn't mean anything, so the results don't either.

## 3. Comparing the storage approaches in these notes

| Approach | Demonstrated capability | Notable feature of the example |
|---|---|---|
| Direct Sentence Transformer | Compare two vectors at a time | No storage needed |
| FAISS wrapper | Find the top matches among movie descriptions | A short recommendation program |
| Milvus | Store and search records with labels | A defined record layout and filtering by subject |
| SQLite | Save and reload vectors as bytes | You convert the bytes yourself; the database can't search by similarity ([[embeddings-in-sqlite_en\|I-D-04 Storing Embeddings in SQLite]]) |

## 4. Choosing a vector search system

"Ready for production" isn't a yes-or-no property of a library. Whether a system fits depends on the amount of work, whether data must survive restarts, how much downtime you can accept, who looks after it and how it's set up.

| System | Form and persistence | Metadata and scaling | Practical qualification |
|---|---|---|---|
| FAISS | A search library inside your program; its indexes can be saved to a file | IDs and vectors only; your program keeps the documents and labels | Runs on CPU or GPU; can be part of a real system, but it isn't a database server |
| Chroma local | Runs inside your program; data kept in memory only or saved to disk | Documents, vectors, labels, filters | Handy for apps on one machine; whether data is saved depends on the client you pick |
| Chroma server / distributed | A separate server, or spread over several machines | Labels, and a service that can grow | Chroma isn't always one machine; there's a distributed design and Chroma Cloud |
| Milvus Lite | A local database file used through PyMilvus | Add, read, change and delete vectors; filter by labels; small setups | More than just a vector engine: it handles labels too |
| Milvus Standalone | One server, plus the services it depends on | Vectors and ordinary values; limited by what one machine can do | Fine for real workloads if one machine has enough capacity and you can accept its downtime |
| Milvus Distributed | Several services spread over a cluster | Grows by adding more machines | Using GPUs needs a GPU-enabled build, index and settings, not just "cluster" mode |
| Qdrant | A database server, alone or spread over several machines; the Python client also has a local mode | Filters on stored labels (payload), splitting data into pieces (**shards**), keeping copies (**replication**) | Adding machines doesn't by itself set up copies or move existing shards onto them |

Sources: [FAISS](https://github.com/facebookresearch/faiss), [Chroma architecture](https://docs.trychroma.com/reference/architecture/overview), [Milvus deployment options](https://milvus.io/docs/install-overview.md), [Milvus Lite](https://milvus.io/docs/milvus_lite.md), [Milvus GPU installation](https://milvus.io/docs/install_cluster-helm-gpu.md), [Qdrant distributed deployment](https://qdrant.tech/documentation/scaling/distributed_deployment/).

**PyMilvus is the Python library you use to talk to Milvus**, not a way of running Milvus. Give `MilvusClient` a local file name and you get Milvus Lite; give it a server address and it connects to a running server. Check what your chosen release needs installed for Lite and for the extra embedding features.
