---
title: "I.F.01 AI 工程总览"
unlisted: true
permalink: ai/ai_engineering/ai_engineering_overview_zh
---

[[ai-engineering-overview_en|I.F.01 English]] · [[artificial-intelligence/engineering/generation/index|I.F.00 文本生成]] · [[artificial-intelligence/engineering/index|I.F–I.– AI 工程]]

在语言模型之上构建应用：提示词、嵌入与向量搜索、支撑它们的向量数据库，以及能调用工具、保存状态、经由中间件运行的智能体。本总览说明这些主题之间的联系、它们用到的三种“记忆”、阅读顺序，以及示例使用的软件版本。模型本身如何训练见 [[artificial-intelligence/llm-training/index|I.C–E.– LLM 训练]]。

## 1. 主题之间的联系

```mermaid
flowchart TD
    Text[文本文档与查询] --> Embeddings[嵌入模型]
    Embeddings --> Vectors[数值向量]
    Vectors --> Similarity[语义相似度]
    Similarity --> Search[搜索与推荐]
    Vectors --> Storage[FAISS、Milvus 或 SQLite 存储]
    Storage --> Search
    Search -. 将来可能的检索工具 .-> Tools[智能体工具]
    User[用户消息] --> Agent[由模型驱动的智能体]
    Agent --> Tools
    Tools --> State[工具结果与状态更新]
    State --> Agent
    Checkpointer[内存检查点与线程 ID] --- State
    Middleware[生命周期与调用中间件] --- Agent
    Middleware --- Tools
```

**嵌入相关的笔记**说明如何检索相关信息。**智能体相关的笔记**说明模型如何选择动作并利用其结果。检索工具可以把两者连接起来：搜索向量存储，把相关文本返回给智能体，让智能体在回答中使用。**这种集成只是概念上的延伸；没有任何示例实现了它**（图中的虚线箭头）。

## 2. 三种“记忆”

| 机制 | 保存的内容 | 用途 | 笔记 |
|---|---|---|---|
| 向量存储 | 文档嵌入，以及（视示例而定）文本和元数据 | 检索语义相关的信息 | [[vector-search-and-vector-databases_zh\|I.G.02 向量搜索与向量数据库]] |
| 智能体状态 | 消息，以及 `first`、`second` 等自定义字段 | 表示当前对话和工作数据 | [[langchain-agents-tools-and-state_zh#2. 数学智能体中的自定义状态\|I.I.01 自定义状态]] |
| 检查点 | 与某个线程关联的智能体状态 | 在多次调用之间延续状态；内存中的示例只在进程存活期间有效 | [[langchain-agents-tools-and-state_zh#4. 检查点与交互循环\|I.I.01 检查点]] |

中间件控制智能体的运行方式：调用何时执行、允许哪些工具、如何处理失败，以及记录什么（[[langchain-agent-middleware_zh|I.I.02 LangChain 智能体中间件]]）。

## 3. 阅读顺序

1. [[prompting-and-generation-controls_zh|I.F.02 语言模型、提示词与生成控制]]：使用模型的基础。
2. [[embeddings-and-semantic-similarity_zh|I.G.01 嵌入与语义相似度]]，然后是 [[vector-search-and-vector-databases_zh|I.G.02 向量搜索与向量数据库]] 和 [[embeddings-in-sqlite_zh|I.G.03 在 SQLite 中存储嵌入]]。
3. 想自己运行向量数据库时，读 [[milvus-labs_zh|I.H.01 Milvus 实验]] 和 [[qdrant-distributed-labs_zh|I.H.02 Qdrant 分布式实验]]。在 Kubernetes 上运行 Milvus 见 [[k8s-milvus-on-kind-with-helm_zh|I.H.03 用 kind 和 Helm 在本地部署 Milvus]]。
4. [[langchain-agents-tools-and-state_zh|I.I.01 LangChain 智能体、工具与状态]]：工具、自定义状态和检查点。
5. [[langchain-agent-middleware_zh|I.I.02 LangChain 智能体中间件]]，最后是综合性的客服示例。
6. [[langgraph-interrupts_zh|I.I.03 LangGraph 中断]]：让图暂停以等待人工输入。

## 4. 示例的运行环境

示例项目记录了下面这些版本。它们是历史快照，并不是为这些笔记测试过的环境。项目要求 Python `>=3.13`，并选用了 3.13。

| 直接依赖 | 声明的最低版本 | 锁定的版本 |
|---|---|---|
| `ipython` | 9.9.0 | 9.9.0 |
| `langchain` | 1.2.2 | 1.2.2 |
| `langchain-openai` | 1.1.7 | 1.1.7 |
| `langgraph` | 1.0.5 | 1.0.5 |

锁文件中的辅助包：

| 分组 | 包 |
|---|---|
| 智能体基础 | `langchain-core 1.2.6`、`langgraph-prebuilt 1.0.5` |
| 检查点与图访问 | `langgraph-checkpoint 3.0.1`、`langgraph-sdk 0.3.1` |
| 模型访问与分词 | `openai 2.14.0`、`tiktoken 0.12.0` |
| 校验与类型 | `pydantic 2.12.5`、`pydantic-core 2.41.5` |
| 链路追踪 | `langsmith 0.6.1`；装了它并不代表配置了追踪 |

- 嵌入示例导入了项目没有声明的包：`sentence_transformers`、`langchain_community`、`pymilvus` 和 NumPy；FAISS 示例还需要 FAISS。
- 依赖模型的示例需要在 `OPENAI_API_KEY` 中提供 API key（或使用源代码中的客户端配置）。
- Milvus 示例需要一个正在运行的服务器（[[milvus-labs_zh|I.H.01 Milvus 实验]]）。

这些笔记中标明“验证过”的代码，于 2026-12-11 在 Python 3.13、NumPy 2.5.4 和 LangGraph 1.3.2 下运行过。
