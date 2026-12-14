---
title: "AI Engineering Overview"
---

# AI Engineering Overview

中文版：[[AI_Engineering_Overview_ZH]] · Index: [[AI/AI_Engineering/index|AI Engineering]]

Building applications on top of language models: prompting, embeddings and vector search, the vector databases behind them, and agents that call tools, keep state and run through middleware. This overview shows how the topics connect, the three kinds of memory they use, a reading order, and the software versions of the examples. How the models themselves are trained is in [[AI/LLM_Training/index|LLM Training]].

## 1. How the topics connect

```mermaid
flowchart TD
    Text[Text documents and queries] --> Embeddings[Embedding model]
    Embeddings --> Vectors[Numeric vectors]
    Vectors --> Similarity[Semantic similarity]
    Similarity --> Search[Search and recommendations]
    Vectors --> Storage[FAISS, Milvus, or SQLite storage]
    Storage --> Search
    Search -. Possible future retrieval tool .-> Tools[Agent tools]
    User[User message] --> Agent[Model-driven agent]
    Agent --> Tools
    Tools --> State[Tool results and state updates]
    State --> Agent
    Checkpointer[In-memory checkpointer and thread ID] --- State
    Middleware[Lifecycle and call middleware] --- Agent
    Middleware --- Tools
```

The **embedding notes** explain how to retrieve relevant information. The **agent notes** explain how a model chooses actions and uses their results. A retrieval tool could connect the two: search a vector store, return the relevant text to an agent, and let the agent use it in its answer. **That integration is a conceptual extension; none of the examples implements it** (the dotted arrow in the diagram).

## 2. Three kinds of memory

| Mechanism | What it holds | Purpose | Note |
|---|---|---|---|
| Vector storage | Document embeddings and, depending on the example, text and metadata | Retrieve semantically related information | [[Vector_Search_and_Vector_Databases_EN\|Vector Search and Vector Databases]] |
| Agent state | Messages and custom fields such as `first` and `second` | Represent the current conversation and working values | [[LangChain_Agents_Tools_and_State_EN#2. Custom state in the math agent\|Custom state]] |
| Checkpointer | Agent state associated with a thread | Carry state across invocations; the in-memory examples last only as long as the process | [[LangChain_Agents_Tools_and_State_EN#4. Checkpointing and the interactive loop\|Checkpointing]] |

Middleware controls how the agent operates: when calls run, which tools are allowed, how failures are handled and what gets logged ([[LangChain_Agent_Middleware_EN|LangChain Agent Middleware]]).

## 3. Reading order

1. [[Prompting_and_Generation_Controls_EN|Language Models, Prompting and Generation Controls]]: the basics for using a model.
2. [[Embeddings_and_Semantic_Similarity_EN|Embeddings and Semantic Similarity]], then [[Vector_Search_and_Vector_Databases_EN|Vector Search and Vector Databases]] and [[Embeddings_in_SQLite_EN|Storing Embeddings in SQLite]].
3. [[Milvus_Labs_EN|Milvus Labs]] and [[Qdrant_Distributed_Labs_EN|Qdrant Distributed Labs]], when you want to run a vector database yourself. Milvus on Kubernetes is in [[K8s_Milvus_on_kind_with_Helm_EN|Milvus on a Local kind Cluster with Helm]].
4. [[LangChain_Agents_Tools_and_State_EN|LangChain Agents, Tools and State]]: tools, custom state and checkpointing.
5. [[LangChain_Agent_Middleware_EN|LangChain Agent Middleware]], ending with the combined customer-support example.
6. [[LangGraph_Interrupts_EN|LangGraph Interrupts]]: pausing a graph for human input.

## 4. Environment of the examples

The example project recorded the versions below. They are a historical snapshot, not an environment tested for these notes. The project required Python `>=3.13` and selected 3.13.

| Direct dependency | Declared minimum | Locked version |
|---|---|---|
| `ipython` | 9.9.0 | 9.9.0 |
| `langchain` | 1.2.2 | 1.2.2 |
| `langchain-openai` | 1.1.7 | 1.1.7 |
| `langgraph` | 1.0.5 | 1.0.5 |

Supporting packages in the lock file:

| Group | Packages |
|---|---|
| Agent foundations | `langchain-core 1.2.6`, `langgraph-prebuilt 1.0.5` |
| Checkpointing and graph access | `langgraph-checkpoint 3.0.1`, `langgraph-sdk 0.3.1` |
| Model access and tokenization | `openai 2.14.0`, `tiktoken 0.12.0` |
| Validation and typing | `pydantic 2.12.5`, `pydantic-core 2.41.5` |
| Tracing | `langsmith 0.6.1`; its presence does not mean that tracing was configured |

- The embedding examples import packages that the project did not declare: `sentence_transformers`, `langchain_community`, `pymilvus` and NumPy, plus FAISS for the FAISS example.
- The model-backed examples need an API key in `OPENAI_API_KEY` (or the client configuration used in the source).
- The Milvus example needs a running server ([[Milvus_Labs_EN|Milvus Labs]]).

The code that these notes mark as checked was run on 2026-12-11 with Python 3.13, NumPy 2.5.4 and LangGraph 1.3.2.
