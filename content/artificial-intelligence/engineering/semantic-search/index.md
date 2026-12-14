---
title: "I.G.00 Semantic search"
cssclasses: [reading-index]
---

Embeddings and retrieval let you find sentences with similar meanings. Follow a sentence from its vector representation to its nearest neighbors. The SQLite example shows what can go wrong when you save a vector and read it back.

- **[[embeddings-and-semantic-similarity_en|I.G.01 Embeddings and Semantic Similarity]]** — Encode sentences with the example models and compare the vectors using cosine similarity.
- **[[vector-search-and-vector-databases_en|I.G.02 Vector Search and Vector Databases]]** — Run FAISS and Milvus searches, filter by metadata and decide which system fits the workload.
- **[[embeddings-in-sqlite_en|I.G.03 Storing Embeddings in SQLite]]** — Store vectors as BLOBs and check for the dtype mismatch that corrupts the values on readback. Try a working deployment in [[artificial-intelligence/engineering/vector-databases/index|I.H.00 the vector database labs]].
