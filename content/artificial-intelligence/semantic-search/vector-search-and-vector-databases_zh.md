---
title: "I-D-02 向量搜索与向量数据库"
unlisted: true
permalink: ai/ai_engineering/vector_search_and_vector_databases_zh
---

[[vector-search-and-vector-databases_en|I-D-02 English]] · [[artificial-intelligence/semantic-search/index|I-D 语义检索]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

向量搜索按照存储条目的嵌入与查询嵌入的接近程度对条目排序。本篇讲解两个示例：一个 FAISS 电影推荐，一个带元数据过滤的 Milvus 集合；然后比较这些笔记中用到的几种存储方式，并列出常见向量搜索系统之间的区别。嵌入本身见 [[embeddings-and-semantic-similarity_zh|I-D-01 嵌入与语义相似度]]；自己运行 Milvus 和 Qdrant 见 [[milvus-labs_zh|I-E-01 Milvus 实验]] 和 [[qdrant-distributed-labs_zh|I-E-02 Qdrant 分布式实验]]。要在向量搜索之外加入精确的关键词匹配，见 [[hybrid-search-bm25-and-rrf_zh|I-D-03 混合检索]]。

## 1. FAISS 电影推荐

推荐示例把 `HuggingFaceEmbeddings` 与 LangChain community 中的 `FAISS` 向量存储封装结合起来。流程如下：

1. 定义十部电影的片名和简介。
2. 用 `FAISS.from_texts(texts=descriptions, embedding=model)` 对简介做嵌入。
3. 用 `similarity_search(query, k=2)` 搜索。
4. 把每个返回文档的 `page_content` 与原始简介比对，找回对应的片名。

片单包括 **Inception、The Matrix、Interstellar、The Dark Knight、Forrest Gump、Gladiator、The Shawshank Redemption、Titanic、Avatar 和 The Lord of the Rings**。它们的简介分别涉及梦境、模拟现实、太空旅行、道德冲突、个人经历、复仇、监狱与希望、爱情、外星世界和奇幻冒险。

对于查询 `I want to see a romatic story`（“我想看一个浪漫的故事”；拼写错误来自原始查询），保存的输出打印出 **The Shawshank Redemption** 和 **Titanic**。

> [!note] 如何解读保存的结果
> 打印循环按原片单的顺序输出，所以显示顺序并不代表搜索排名。这个输出也说明语义检索可能不完美：返回的候选不一定符合用户想要的类型。

语义匹配不完美，并不能证明使用了近似最近邻搜索：FAISS 也支持精确索引。

这个示例把片名和简介放在两个平行的列表中。把片名存进文档的元数据，可以让对应关系更明确，也不必再靠文本相等来找回片名。

## 2. 带元数据过滤的 Milvus 搜索

Milvus 示例在同样的“嵌入再搜索”模式上，加入了服务端的集合（collection）和结构化元数据。

| 设置 | 示例中的值 |
|---|---|
| 实际使用的连接 | `http://localhost:19530` |
| 被注释掉的另一种写法 | `MilvusClient("milvus_demo.db")` |
| 集合 | `demo_collection` |
| 向量维度 | 768 |
| 记录字段 | `id`、`vector`、`text`、`subject` |
| 搜索结果上限 | 2 |
| 返回字段 | `text`、`subject` |

代码会在 `demo_collection` 已存在时先删除它，再重新创建。这让示例可以重复运行，代价是替换掉集合中原有的数据。

第一批数据是三段关于 AI 的创立和艾伦·图灵的历史文本。文档用 `encode_documents` 做嵌入；查询 "Who is Alan Turing?"（图灵是谁？）用 `encode_queries` 做嵌入。保存的结果返回：

- 图灵的出生地和成长经历，记录的 `distance` 约为 **0.5860**。
- 图灵早期的 AI 研究，记录的 `distance` 约为 **0.5118**。

第二批加入三段生物学文本，分别关于药物设计、分子性质预测和 DDR1。查询 "tell me AI related information"（告诉我与 AI 有关的信息）使用了这个过滤条件：

```python
filter="subject == 'biology'"
```

记录的结果包含分子性质和药物设计两段文本，记录值约为 **0.2703** 和 **0.1643**。过滤条件排除了历史文档。

**关键关系：**向量相似度按语义给候选排序；元数据过滤决定哪些候选有资格参与排序。代码没有显式选择距离度量，所以不能仅凭字段名 `distance` 去跨系统解读分数的含义。

示例中还有一段被注释掉的 Hugging Face 镜像配置，用于模型下载失败的情况；以及一段被注释掉的、用随机查询向量搜索的占位代码。随机向量可以测试搜索接口，但不包含文本查询的语义。

## 3. 比较这些笔记中的存储方式

| 方式 | 演示的能力 | 示例的特点 |
|---|---|---|
| 直接使用 Sentence Transformer | 两两比较向量 | 不需要向量存储 |
| FAISS 封装 | 在电影简介上做 top-k 搜索 | 简短的推荐流程 |
| Milvus | 插入和搜索带元数据的记录 | 集合 schema 和按主题过滤 |
| SQLite | 保存并重新读取嵌入的字节 | 手动序列化；数据库内没有相似度搜索（[[embeddings-in-sqlite_zh\|I-D-04 在 SQLite 中存储嵌入]]） |

## 4. 选择向量搜索系统

“能否用于生产”并不是一个库是或否的属性。是否合适取决于工作负载、持久化、可用性、运维支持以及部署方式。

| 系统 | 形态与持久化 | 元数据与扩展 | 实际限定 |
|---|---|---|---|
| FAISS | 相似度搜索库；索引可以序列化 | ID 和向量索引；文档和元数据由应用自己管理 | 有 CPU 和 GPU 实现；可以作为生产系统的一部分，但不是完整的数据库服务器 |
| Chroma 本地模式 | 嵌入式；临时或持久化客户端 | 文档、向量、元数据、过滤 | 适合本地应用；是否持久化取决于所选客户端 |
| Chroma 服务端 / 分布式 | 客户端-服务器模式和分布式模式 | 元数据与可扩展的服务部署 | Chroma 并不总是单节点；存在分布式架构和 Chroma Cloud |
| Milvus Lite | 通过 PyMilvus 访问的本地数据库文件 | 向量增删改查和元数据过滤；较小规模的部署 | 并不只是没有元数据的向量引擎 |
| Milvus Standalone | 单实例服务器加上必需的依赖组件 | 向量和标量数据；规模受限于单个实例 | 在容量和可用性满足要求时可以承担生产负载 |
| Milvus Distributed | 分布在集群中的多个服务 | 服务端组件可水平扩展 | GPU 支持需要兼容的构建、索引和配置，不是开启“集群”模式就行 |
| Qdrant | 单机或分布式数据库服务器；Python 客户端还提供本地模式 | payload 过滤、分片、副本 | 增加节点（peer）本身不会建立所需的副本，也不会重新平衡已有分片 |

来源：[FAISS](https://github.com/facebookresearch/faiss)、[Chroma 架构](https://docs.trychroma.com/reference/architecture/overview)、[Milvus 部署选项](https://milvus.io/docs/install-overview.md)、[Milvus Lite](https://milvus.io/docs/milvus_lite.md)、[Milvus GPU 安装](https://milvus.io/docs/install_cluster-helm-gpu.md)、[Qdrant 分布式部署](https://qdrant.tech/documentation/scaling/distributed_deployment/)。

**PyMilvus 是客户端 SDK**，不是一种部署模式。在 `MilvusClient` 中传入本地文件名会选择 Milvus Lite；传入服务器 URI 则连接正在运行的服务器。Lite 和嵌入相关附加组件的安装要求，以所选版本的说明为准。
