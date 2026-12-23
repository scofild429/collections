---
title: "I-C-01 AI 工程总览"
unlisted: true
permalink: ai/ai_engineering/ai_engineering_overview_zh
---

[[ai-engineering-overview_en|I-C-01 English]] · [[artificial-intelligence/text-generation/index|I-C 文本生成]] · [[artificial-intelligence/index|I 人工智能]]

这组笔记讲怎样在 **语言模型** 之上搭建应用，语言模型就是 ChatGPT 这类聊天机器人背后的 AI 系统。内容包括：写好指令（提示词），按意思查找文字（嵌入和向量搜索），存放这类数据的数据库，以及 **智能体**（agent）。智能体是一种程序：由模型决定用哪些工具，它会记住自己做过什么，并遵守你定的规则。

这一篇讲这些主题怎么串在一起，它们用到的三种“记忆”，阅读顺序，以及示例用的软件版本。模型本身是怎么训练的，见 [[artificial-intelligence/llm-training/index|I-B LLM 训练]]。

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

**嵌入笔记** 讲怎样找到和一个问题相关的信息。**智能体笔记** 讲模型怎样挑选动作、怎样使用动作返回的东西。一个搜索工具可以把两者连起来：它搜索向量存储，把匹配到的文字交给智能体，让智能体在回答里用上。**这个连接在这里只是一个想法，没有任何示例把它做出来**（图中的虚线箭头）。

## 2. 三种“记忆”

| 机制 | 保存的内容 | 用途 | 笔记 |
|---|---|---|---|
| 向量存储 | 变成一串串数字的文档（嵌入），有些示例里还有文字和额外的信息 | 找到意思相关的信息 | [[vector-search-and-vector-databases_zh\|I-D-02 向量搜索与向量数据库]] |
| 智能体状态 | 消息，以及 `first`、`second` 这类自定义字段 | 装着当前的对话和正在处理的值 | [[langchain-agents-tools-and-state_zh#2. 数学智能体中的自定义状态\|I-F-01 自定义状态]] |
| 检查点 | 保存下来的智能体状态，按对话编号（线程）归档 | 把状态从一次调用带到下一次。示例里它放在内存中，所以程序一停就没了 | [[langchain-agents-tools-and-state_zh#4. 检查点与交互循环\|I-F-01 检查点]] |

**中间件**（middleware）是包在智能体外面、控制它怎么工作的代码：调用什么时候运行、它能用哪些工具、出错时怎么办，以及记录什么（[[langchain-agent-middleware_zh|I-F-02 LangChain 智能体中间件]]）。

## 3. 阅读顺序

1. [[prompting-and-generation-controls_zh|I-C-02 语言模型、提示词与生成控制]]：使用模型的基础。
2. [[embeddings-and-semantic-similarity_zh|I-D-01 嵌入与语义相似度]]，然后读 [[vector-search-and-vector-databases_zh|I-D-02 向量搜索与向量数据库]]、[[hybrid-search-bm25-and-rrf_zh|I-D-03 混合检索]]（把关键词结果和向量结果合在一起）和 [[embeddings-in-sqlite_zh|I-D-04 在 SQLite 中存储嵌入]]。
3. 想自己运行向量数据库时，读 [[milvus-labs_zh|I-E-01 Milvus 实验]] 和 [[qdrant-distributed-labs_zh|I-E-02 Qdrant 分布式实验]]。在 Kubernetes 上运行 Milvus 见 [[k8s-milvus-on-kind-with-helm_zh|I-E-03 用 kind 和 Helm 在本地部署 Milvus]]。
4. [[langchain-agents-tools-and-state_zh|I-F-01 LangChain 智能体、工具与状态]]：工具、自定义状态和检查点。
5. [[langchain-agent-middleware_zh|I-F-02 LangChain 智能体中间件]]，最后是把各部分合在一起的客服示例。
6. [[langgraph-interrupts_zh|I-F-03 LangGraph 中断]]：让图暂停下来，等人输入。

## 4. 示例的运行环境

示例项目记下了下面这些版本。它们反映的是当时用的东西；我没有拿这些版本测试过这些笔记。项目要求 Python `>=3.13`，用的是 3.13。

| 直接依赖 | 声明的最低版本 | 锁定的版本 |
|---|---|---|
| `ipython` | 9.9.0 | 9.9.0 |
| `langchain` | 1.2.2 | 1.2.2 |
| `langchain-openai` | 1.1.7 | 1.1.7 |
| `langgraph` | 1.0.5 | 1.0.5 |

锁文件（把确切版本固定下来的文件）里列出的其他包：

| 分组 | 包 |
|---|---|
| 智能体基础 | `langchain-core 1.2.6`、`langgraph-prebuilt 1.0.5` |
| 检查点与访问图 | `langgraph-checkpoint 3.0.1`、`langgraph-sdk 0.3.1` |
| 访问模型与分词 | `openai 2.14.0`、`tiktoken 0.12.0` |
| 数据检查与类型 | `pydantic 2.12.5`、`pydantic-core 2.41.5` |
| 追踪（记录智能体做了什么） | `langsmith 0.6.1`。装了它不代表打开了追踪 |

- 嵌入示例用到了项目没有列出的包：`sentence_transformers`、`langchain_community`、`pymilvus` 和 NumPy，FAISS 示例还需要 FAISS。
- 调用模型的示例需要在 `OPENAI_API_KEY` 里放一个 API key（这个服务的密码），或者使用源代码里的客户端设置。
- Milvus 示例需要一个正在运行的 Milvus 服务器（[[milvus-labs_zh|I-E-01 Milvus 实验]]）。

这些笔记里标明“检查过”的代码，于 2026-12-11 在 Python 3.13、NumPy 2.5.4 和 LangGraph 1.3.2 下运行过。
