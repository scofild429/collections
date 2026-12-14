---
title: "I-D Semantic search"
cssclasses: [reading-index]
---

Embeddings and retrieval let you find sentences with similar meanings. Follow a sentence from its vector representation to its nearest neighbors, then combine vector search with keyword search. The SQLite example shows what can go wrong when you save a vector and read it back.

- **[[embeddings-and-semantic-similarity_en|I-D-01 Semantic Similarity]]** — Encode sentences with the example models and compare the vectors using cosine similarity.
- **[[vector-search-and-vector-databases_en|I-D-02 Vector Search and DBs]]** — Run FAISS and Milvus searches, filter by metadata and decide which system fits the workload.
- **[[hybrid-search-bm25-and-rrf_en|I-D-03 Hybrid Search]]** — Score keywords with TF-IDF and BM25, merge them with vector results using Reciprocal Rank Fusion and run a from-scratch version against Qdrant.
- **[[embeddings-in-sqlite_en|I-D-04 Embeddings in SQLite]]** — Store vectors as BLOBs and check for the dtype mismatch that corrupts the values on readback. Try a working deployment in [[artificial-intelligence/vector-databases/index|I-E the vector database labs]].
