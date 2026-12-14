---
title: "I.F.01 AI Engineering Overview"
permalink: ai/ai_engineering/ai_engineering_overview_en
---

[[ai-engineering-overview_zh|I.F.01 中文版]] · [[artificial-intelligence/engineering/generation/index|I.F.00 Text generation]] · [[artificial-intelligence/engineering/index|I.F–I.– AI Engineering]]

Building applications on top of language models: prompting, embeddings and vector search, the vector databases behind them, and agents that call tools, keep state and run through middleware. This overview shows how the topics connect, the three kinds of memory they use, a reading order, and the software versions of the examples. How the models themselves are trained is in [[artificial-intelligence/llm-training/index|I.C–E.– LLM Training]].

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
| Vector storage | Document embeddings and, depending on the example, text and metadata | Retrieve semantically related information | [[vector-search-and-vector-databases_en\|I.G.02 Vector Search and Vector Databases]] |
| Agent state | Messages and custom fields such as `first` and `second` | Represent the current conversation and working values | [[langchain-agents-tools-and-state_en#2. Custom state in the math agent\|I.I.01 Custom state]] |
| Checkpointer | Agent state associated with a thread | Carry state across invocations; the in-memory examples last only as long as the process | [[langchain-agents-tools-and-state_en#4. Checkpointing and the interactive loop\|I.I.01 Checkpointing]] |

Middleware controls how the agent operates: when calls run, which tools are allowed, how failures are handled and what gets logged ([[langchain-agent-middleware_en|I.I.02 LangChain Agent Middleware]]).

## 3. Reading order

1. [[prompting-and-generation-controls_en|I.F.02 Language Models, Prompting and Generation Controls]]: the basics for using a model.
2. [[embeddings-and-semantic-similarity_en|I.G.01 Embeddings and Semantic Similarity]], then [[vector-search-and-vector-databases_en|I.G.02 Vector Search and Vector Databases]] and [[embeddings-in-sqlite_en|I.G.03 Storing Embeddings in SQLite]].
3. [[milvus-labs_en|I.H.01 Milvus Labs]] and [[qdrant-distributed-labs_en|I.H.02 Qdrant Distributed Labs]], when you want to run a vector database yourself. Milvus on Kubernetes is in [[k8s-milvus-on-kind-with-helm_en|I.H.03 Milvus on a Local kind Cluster with Helm]].
4. [[langchain-agents-tools-and-state_en|I.I.01 LangChain Agents, Tools and State]]: tools, custom state and checkpointing.
5. [[langchain-agent-middleware_en|I.I.02 LangChain Agent Middleware]], ending with the combined customer-support example.
6. [[langgraph-interrupts_en|I.I.03 LangGraph Interrupts]]: pausing a graph for human input.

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
- The Milvus example needs a running server ([[milvus-labs_en|I.H.01 Milvus Labs]]).

The code that these notes mark as checked was run on 2026-12-11 with Python 3.13, NumPy 2.5.4 and LangGraph 1.3.2.
