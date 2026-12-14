---
title: "AI Engineering"
---

# AI Engineering

Building applications with language models: prompting, embeddings and vector search, running vector databases, and LangChain and LangGraph agents with tools, state, middleware and interrupts. Start with [[AI_Engineering_Overview_EN|AI Engineering Overview]], which shows how the topics connect and lists the versions the examples used. Every note below links to its Chinese version at the top.

中文：从 [[AI_Engineering_Overview_ZH|AI 工程总览]] 开始；每篇笔记顶部都有中文版链接。

## Models and prompts

Using a language model well.

1. [[Prompting_and_Generation_Controls_EN|Language Models, Prompting and Generation Controls]]: milestones, pretraining and fine-tuning, sampling controls, and writing prompts.

## Embeddings and retrieval

Finding related text by meaning.

1. [[Embeddings_and_Semantic_Similarity_EN|Embeddings and Semantic Similarity]]: sentence embeddings, cosine similarity, and the models used in the examples.
2. [[Vector_Search_and_Vector_Databases_EN|Vector Search and Vector Databases]]: FAISS and Milvus examples, metadata filtering, and choosing a system.
3. [[Embeddings_in_SQLite_EN|Storing Embeddings in SQLite]]: vectors as BLOBs, and the dtype mismatch that corrupts them.

## Running vector databases

Lab deployments for trying a database yourself.

1. [[Milvus_Labs_EN|Milvus Labs]]: Milvus Standalone with Docker Compose, a diagnostic probe, and an insert-and-search smoke test.
2. [[Qdrant_Distributed_Labs_EN|Qdrant Distributed Labs]]: a Compose cluster, adding and removing nodes, and a StatefulSet on Kubernetes.

## Agents

Models that call tools, keep state and pause for people.

1. [[LangChain_Agents_Tools_and_State_EN|LangChain Agents, Tools and State]]: the tool loop, custom state, `Command` updates and checkpointing.
2. [[LangChain_Agent_Middleware_EN|LangChain Agent Middleware]]: hooks and wrappers, execution order, and a seven-layer customer-support example.
3. [[LangGraph_Interrupts_EN|LangGraph Interrupts]]: breakpoints, `interrupt()`, and what resuming re-runs.
