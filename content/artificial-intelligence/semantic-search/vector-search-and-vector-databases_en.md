---
title: "I-D-02 Vector Search and DBs"
permalink: ai/ai_engineering/vector_search_and_vector_databases_en
---

[[vector-search-and-vector-databases_zh|I-D-02 中文版]] · [[artificial-intelligence/semantic-search/index|I-D Semantic search]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

Vector search ranks stored items by how close their embeddings are to the embedding of a query. This note walks through two examples, a FAISS movie recommender and a Milvus collection with metadata filtering, compares the storage approaches used in these notes, and lists what distinguishes the common vector search systems. Embeddings themselves are covered in [[embeddings-and-semantic-similarity_en|I-D-01 Embeddings and Semantic Similarity]]; running Milvus and Qdrant yourself in [[milvus-labs_en|I-E-01 Milvus Labs]] and [[qdrant-distributed-labs_en|I-E-02 Qdrant Distributed Labs]]. To add exact keyword matching to vector search, see [[hybrid-search-bm25-and-rrf_en|I-D-03 Hybrid Search]].

## 1. FAISS movie recommendation

The recommendation example combines `HuggingFaceEmbeddings` with the LangChain community `FAISS` vector-store wrapper. Its workflow:

1. Define ten movie titles and their descriptions.
2. Embed the descriptions with `FAISS.from_texts(texts=descriptions, embedding=model)`.
3. Search with `similarity_search(query, k=2)`.
4. Match each returned document's `page_content` to the original description to recover its movie title.

The catalog contains **Inception, The Matrix, Interstellar, The Dark Knight, Forrest Gump, Gladiator, The Shawshank Redemption, Titanic, Avatar and The Lord of the Rings**. Their descriptions cover dreams, simulated reality, space travel, moral conflict, personal history, revenge, prison and hope, romance, an alien world, and a fantasy quest.

For the query `I want to see a romatic story` (the typo is in the original query), the saved output prints **The Shawshank Redemption** and **Titanic**.

> [!note] Interpreting the saved results
> The printing loop follows the original catalog order, so the displayed order does not show the search ranking. The output also shows that semantic retrieval can be imperfect: a returned candidate need not match the genre the user intended.

An imperfect semantic match does not prove that approximate nearest-neighbor search was used: FAISS also supports exact indexes.

The example keeps titles and descriptions in parallel lists. Storing the movie titles in the document metadata would make the relationship explicit and remove the need to recover titles through text equality.

## 2. Milvus search with metadata filtering

The Milvus example adds a server-backed collection and structured metadata to the same embed-and-search pattern.

| Setting | Value in the example |
|---|---|
| Active connection | `http://localhost:19530` |
| Commented-out alternative | `MilvusClient("milvus_demo.db")` |
| Collection | `demo_collection` |
| Vector dimension | 768 |
| Record fields | `id`, `vector`, `text`, `subject` |
| Search result limit | 2 |
| Returned fields | `text`, `subject` |

The code drops `demo_collection` if it already exists, then recreates it. This makes the example repeatable, at the cost of replacing the collection's existing data.

The first batch contains three history texts about the founding of AI and Alan Turing. Documents are embedded with `encode_documents`; the query "Who is Alan Turing?" is embedded with `encode_queries`. The saved results return:

- Turing's birthplace and upbringing, with a reported `distance` of approximately **0.5860**.
- Turing's early AI research, with a reported `distance` of approximately **0.5118**.

The second batch adds three biology texts about drug design, molecular-property prediction and DDR1. The query "tell me AI related information" applies this filter:

```python
filter="subject == 'biology'"
```

The recorded results contain the molecular-property and drug-design texts, with reported values of approximately **0.2703** and **0.1643**. The filter excludes the history documents.

**Key relationship:** vector similarity ranks the candidates by meaning; metadata filters restrict which candidates are eligible. The code does not choose a distance metric explicitly, so the field name `distance` alone should not be used to interpret scores across systems.

The example also contains a commented-out Hugging Face mirror configuration for model-download failures, and a commented-out placeholder that searches with a random query vector. Random vectors can exercise a search interface, but they do not encode the meaning of a text query.

## 3. Comparing the storage approaches in these notes

| Approach | Demonstrated capability | Notable feature of the example |
|---|---|---|
| Direct Sentence Transformer | Pairwise vector comparison | No vector store needed |
| FAISS wrapper | Top-k search over movie descriptions | Short recommendation pipeline |
| Milvus | Insert and search records with metadata | Collection schema and subject filtering |
| SQLite | Save and reload embedding bytes | Manual serialization; no similarity search in the database ([[embeddings-in-sqlite_en\|I-D-04 Storing Embeddings in SQLite]]) |

## 4. Choosing a vector search system

"Production use" is not a yes-or-no feature of a library. Suitability depends on the workload, persistence, availability, operational support and how the system is deployed.

| System | Form and persistence | Metadata and scaling | Practical qualification |
|---|---|---|---|
| FAISS | Similarity-search library; indexes can be serialized | IDs and vector indexes; the application manages documents and metadata | CPU and GPU implementations; can be part of production systems, but is not a full database server |
| Chroma local | Embedded; ephemeral or persistent client | Documents, vectors, metadata, filters | Useful for local applications; persistence depends on the client chosen |
| Chroma server / distributed | Client-server and distributed modes | Metadata and scalable service deployment | Chroma is not always single-node; a distributed architecture and Chroma Cloud exist |
| Milvus Lite | Local database file accessed through PyMilvus | Vector CRUD and metadata filtering; smaller deployments | Not merely a vector engine without metadata |
| Milvus Standalone | Single-instance server plus required dependencies | Vector and scalar data; scale limited by one instance | Can serve production workloads with adequate capacity and availability requirements |
| Milvus Distributed | Multiple services across a cluster | Horizontal scaling of the server components | GPU support requires a compatible build, index and configuration, not merely "cluster" mode |
| Qdrant | Standalone or distributed database server; the Python client also offers a local mode | Payload filtering, sharding, replication | Adding peers does not by itself set up the desired replication or rebalance existing shards |

Sources: [FAISS](https://github.com/facebookresearch/faiss), [Chroma architecture](https://docs.trychroma.com/reference/architecture/overview), [Milvus deployment options](https://milvus.io/docs/install-overview.md), [Milvus Lite](https://milvus.io/docs/milvus_lite.md), [Milvus GPU installation](https://milvus.io/docs/install_cluster-helm-gpu.md), [Qdrant distributed deployment](https://qdrant.tech/documentation/scaling/distributed_deployment/).

**PyMilvus is a client SDK**, not a deployment mode. A local file name in `MilvusClient` selects Milvus Lite; a server URI connects to a running server. Check the installation requirements of the chosen release for Lite and for the embedding extras.
