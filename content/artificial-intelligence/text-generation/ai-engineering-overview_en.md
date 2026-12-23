---
title: "I-C-01 AI Engineering"
permalink: ai/ai_engineering/ai_engineering_overview_en
---

[[ai-engineering-overview_zh|I-C-01 中文版]] · [[artificial-intelligence/text-generation/index|I-C Text generation]] · [[artificial-intelligence/index|I Artificial intelligence]]

These notes are about building apps on top of **language models**, the AI systems behind chatbots such as ChatGPT. They cover writing good instructions (prompts), finding text by meaning (embeddings and vector search), the databases that store such data, and **agents**: programs where the model decides which tools to use, keeps track of what it has done and follows rules you set.

This page shows how the topics fit together, the three kinds of "memory" they use, the order to read them in and the software versions of the examples. How the models themselves are trained is in [[artificial-intelligence/llm-training/index|I-B LLM Training]].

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

The **embedding notes** explain how to find the information that's relevant to a question. The **agent notes** explain how a model picks actions and uses what they return. A search tool could join the two: it would search a vector store, hand the matching text to an agent and let the agent use it in its answer. **That link is only an idea here. None of the examples builds it** (the dotted arrow in the diagram).

## 2. Three kinds of memory

| Mechanism | What it holds | Purpose | Note |
|---|---|---|---|
| Vector storage | Documents turned into lists of numbers (embeddings), and in some examples the text and extra details | Find information with a related meaning | [[vector-search-and-vector-databases_en\|I-D-02 Vector Search and Vector Databases]] |
| Agent state | Messages and custom fields such as `first` and `second` | Hold the current conversation and the values being worked on | [[langchain-agents-tools-and-state_en#2. Custom state in the math agent\|I-F-01 Custom state]] |
| Checkpointer | Saved agent state, filed under a conversation ID (a thread) | Keep state from one call to the next. In the examples it's kept in memory, so it's lost when the program stops | [[langchain-agents-tools-and-state_en#4. Checkpointing and the interactive loop\|I-F-01 Checkpointing]] |

**Middleware** is code that sits around the agent and controls how it works: when calls run, which tools it may use, what happens when something fails and what gets logged ([[langchain-agent-middleware_en|I-F-02 LangChain Agent Middleware]]).

## 3. Reading order

1. [[prompting-and-generation-controls_en|I-C-02 Language Models, Prompting and Generation Controls]]: the basics of using a model.
2. [[embeddings-and-semantic-similarity_en|I-D-01 Embeddings and Semantic Similarity]], then [[vector-search-and-vector-databases_en|I-D-02 Vector Search and Vector Databases]], [[hybrid-search-bm25-and-rrf_en|I-D-03 Hybrid Search]] (keyword and vector results merged) and [[embeddings-in-sqlite_en|I-D-04 Storing Embeddings in SQLite]].
3. [[milvus-labs_en|I-E-01 Milvus Labs]] and [[qdrant-distributed-labs_en|I-E-02 Qdrant Distributed Labs]], if you want to run a vector database yourself. Milvus on Kubernetes is in [[k8s-milvus-on-kind-with-helm_en|I-E-03 Milvus on a Local kind Cluster with Helm]].
4. [[langchain-agents-tools-and-state_en|I-F-01 LangChain Agents, Tools and State]]: tools, custom state and checkpointing.
5. [[langchain-agent-middleware_en|I-F-02 LangChain Agent Middleware]], ending with the combined customer-support example.
6. [[langgraph-interrupts_en|I-F-03 LangGraph Interrupts]]: pausing a graph for human input.

## 4. Environment of the examples

The example project recorded the versions below. They show what was used at the time; I haven't tested these notes against them. The project needed Python `>=3.13` and used 3.13.

| Direct dependency | Declared minimum | Locked version |
|---|---|---|
| `ipython` | 9.9.0 | 9.9.0 |
| `langchain` | 1.2.2 | 1.2.2 |
| `langchain-openai` | 1.1.7 | 1.1.7 |
| `langgraph` | 1.0.5 | 1.0.5 |

Other packages listed in the lock file (the file that pins exact versions):

| Group | Packages |
|---|---|
| Agent foundations | `langchain-core 1.2.6`, `langgraph-prebuilt 1.0.5` |
| Checkpointing and graph access | `langgraph-checkpoint 3.0.1`, `langgraph-sdk 0.3.1` |
| Model access and tokenization | `openai 2.14.0`, `tiktoken 0.12.0` |
| Validation and typing | `pydantic 2.12.5`, `pydantic-core 2.41.5` |
| Tracing (recording what the agent did) | `langsmith 0.6.1`. Being installed doesn't mean tracing was switched on |

- The embedding examples use packages the project didn't list: `sentence_transformers`, `langchain_community`, `pymilvus` and NumPy, plus FAISS for the FAISS example.
- The examples that call a model need an API key (a password for the service) in `OPENAI_API_KEY`, or the client settings used in the source.
- The Milvus example needs a running Milvus server ([[milvus-labs_en|I-E-01 Milvus Labs]]).

The code these notes mark as checked was run on 2026-12-11 with Python 3.13, NumPy 2.5.4 and LangGraph 1.3.2.
