---
title: "I-D-02 向量搜索与向量数据库"
unlisted: true
permalink: ai/ai_engineering/vector_search_and_vector_databases_zh
---

[[vector-search-and-vector-databases_en|I-D-02 English]] · [[artificial-intelligence/semantic-search/index|I-D 语义检索]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

**向量搜索**（vector search）找出意思和一个问题最接近的那些存储条目。每个条目和问题都被变成向量（嵌入），再按条目的向量离问题的向量有多近来排序。

这一篇看两个例子：一个用 FAISS 做的电影推荐，以及一个还能按主题这类标签过滤的 Milvus 数据库。然后比较这些笔记存向量的几种方式，并列出常见的向量搜索系统有什么不同。嵌入本身见 [[embeddings-and-semantic-similarity_zh|I-D-01 嵌入与语义相似度]]。自己运行 Milvus 和 Qdrant 见 [[milvus-labs_zh|I-E-01 Milvus 实验]] 和 [[qdrant-distributed-labs_zh|I-E-02 Qdrant 分布式实验]]。要给向量搜索加上精确的关键词匹配，见 [[hybrid-search-bm25-and-rrf_zh|I-D-03 混合检索]]。

## 1. FAISS 电影推荐

**FAISS** 是一个快速找出最接近的向量的库。这个例子通过 LangChain 的 `FAISS` 封装来用它，由 `HuggingFaceEmbeddings` 把文字变成向量。步骤如下：

1. 写下十部电影的片名，以及每部的一句简介。
2. 用 `FAISS.from_texts(texts=descriptions, embedding=model)` 把简介变成向量并存起来。
3. 用 `similarity_search(query, k=2)` 找出最接近的两个。
4. 在原来的简介列表里找到每个结果的 `page_content`，从而拿回电影的片名。

这些电影是 **Inception、The Matrix、Interstellar、The Dark Knight、Forrest Gump、Gladiator、The Shawshank Redemption、Titanic、Avatar 和 The Lord of the Rings**。它们的简介分别讲梦境、模拟出来的现实、太空旅行、道德冲突、一个人的一生、复仇、监狱与希望、爱情、外星世界和奇幻冒险。

对于问题 `I want to see a romatic story`（“我想看一个浪漫的故事”；拼写错误是原来就有的），保存下来的输出打印出 **The Shawshank Redemption** 和 **Titanic**。

> [!note] 如何解读保存的结果
> 结果是按原来片单的顺序打印的，所以你看不出哪个排第一。这个输出也说明，按意思搜索并不完美：结果不一定符合用户心里想的那种电影。

匹配得不好，并不能证明 FAISS 走了捷径。它可以近似地搜索（快，但可能漏掉真正最接近的那个），也可以精确地搜索；不管哪种，都是向量决定什么算“接近”。

这个例子把片名和简介放在两个一一对应的列表里。把每个片名和它的简介存在一起（作为 **元数据**，metadata），对应关系就明确了，你也就不用再靠比对文字来找片名。

## 2. 带元数据过滤的 Milvus 搜索

**Milvus** 是一个专门为向量打造的数据库。这个例子走的是同样的套路（先把文字变成向量，再搜索），但把数据存在 Milvus 服务器上的一个 **集合**（collection，大致相当于一张表）里，并给每条记录加上标签。

| 设置 | 示例中的值 |
|---|---|
| 实际使用的连接 | `http://localhost:19530` |
| 被注释掉的另一种写法 | `MilvusClient("milvus_demo.db")` |
| 集合 | `demo_collection` |
| 向量维度 | 768 |
| 记录字段 | `id`、`vector`、`text`、`subject` |
| 搜索结果上限 | 2 |
| 返回字段 | `text`、`subject` |

如果 `demo_collection` 已经存在，代码会先删掉它再重新创建。这样例子每次运行结果都一样，但集合里原有的数据会丢掉。

第一批数据是三段历史文字，讲 AI 是怎么开始的，以及艾伦·图灵。文档用 `encode_documents` 变成向量，问题 "Who is Alan Turing?"（图灵是谁？）用 `encode_queries` 变成向量。保存下来的结果是：

- 图灵的出生地和成长经历，记录的 `distance` 约为 **0.5860**。
- 图灵早期的 AI 研究，记录的 `distance` 约为 **0.5118**。

第二批加入三段生物学文字，分别讲药物设计、预测分子的性质，以及 DDR1（一种蛋白质）。问题 "tell me AI related information"（告诉我与 AI 有关的信息）加上了下面的过滤条件，只允许生物学文字参加搜索：

```python
filter="subject == 'biology'"
```

保存下来的结果是讲分子性质和药物设计的两段文字，记录的值约为 **0.2703** 和 **0.1643**。历史文字被过滤掉了，尽管它们讲的也是 AI。

**两者怎么配合：** 向量相似度按意思给候选排序，元数据过滤则一开始就决定哪些候选能参加。代码没有说用哪种距离度量，所以不要因为字段名都叫 `distance`，就拿不同系统的值来比较。

这个例子还有两段被关掉（注释掉）的额外代码：一段设置在正常下载失败时改从 Hugging Face 镜像下载模型；另一段用随机向量做搜索测试。用随机向量检查搜索能不能跑起来是可以的，但随机向量本身没有意义，所以搜索结果也没有意义。

## 3. 比较这些笔记中的存储方式

| 方式 | 演示的能力 | 示例的特点 |
|---|---|---|
| 直接使用 Sentence Transformer | 一次比较两个向量 | 不需要存储 |
| FAISS 封装 | 在电影简介里找出最接近的几个 | 一个简短的推荐程序 |
| Milvus | 存储和搜索带标签的记录 | 定好的记录结构，以及按主题过滤 |
| SQLite | 把向量当字节存起来再读回来 | 字节要你自己转换；数据库不能按相似度搜索（[[embeddings-in-sqlite_zh\|I-D-04 在 SQLite 中存储嵌入]]） |

## 4. 选择向量搜索系统

“能不能用于生产”并不是一个库非是即否的属性。一个系统合不合适，取决于工作量多大、数据是否必须在重启后保留、你能接受多长的停机时间、谁来维护它，以及它是怎么部署的。

| 系统 | 形态与持久化 | 元数据与扩展 | 实际限定 |
|---|---|---|---|
| FAISS | 你程序里的一个搜索库；它的索引可以存成文件 | 只有 ID 和向量；文档和标签由你的程序自己保管 | 能在 CPU 或 GPU 上跑；可以是真实系统的一部分，但它不是数据库服务器 |
| Chroma 本地模式 | 在你的程序里运行；数据只放在内存里，或者存到磁盘上 | 文档、向量、标签、过滤 | 适合单机上的应用；数据是否保存，取决于你选的客户端 |
| Chroma 服务端 / 分布式 | 单独的服务器，或者分散在好几台机器上 | 标签，以及一个能扩展的服务 | Chroma 并不总是单机；有分布式的设计和 Chroma Cloud |
| Milvus Lite | 通过 PyMilvus 使用的一个本地数据库文件 | 增、查、改、删向量；按标签过滤；小规模部署 | 不只是一个向量引擎：它也能处理标签 |
| Milvus Standalone | 一台服务器，加上它依赖的服务 | 向量和普通的值；受限于一台机器的能力 | 只要一台机器的容量够、你能接受它的停机时间，就能承担真实的工作 |
| Milvus Distributed | 分散在一个集群里的好几个服务 | 通过加机器来扩展 | 用 GPU 需要支持 GPU 的版本、索引和设置，不是开个“集群”模式就行 |
| Qdrant | 一个数据库服务器，单机或分散在好几台机器上；Python 客户端还有本地模式 | 按存储的标签（payload）过滤，把数据分成几块（**分片**），保留副本（**复制**） | 加机器本身不会建立副本，也不会把已有的分片挪过去 |

来源：[FAISS](https://github.com/facebookresearch/faiss)、[Chroma 架构](https://docs.trychroma.com/reference/architecture/overview)、[Milvus 部署选项](https://milvus.io/docs/install-overview.md)、[Milvus Lite](https://milvus.io/docs/milvus_lite.md)、[Milvus GPU 安装](https://milvus.io/docs/install_cluster-helm-gpu.md)、[Qdrant 分布式部署](https://qdrant.tech/documentation/scaling/distributed_deployment/)。

**PyMilvus 是你用来和 Milvus 打交道的 Python 库**，不是一种运行 Milvus 的方式。给 `MilvusClient` 一个本地文件名，你得到的就是 Milvus Lite；给它一个服务器地址，它就连接一个正在运行的服务器。用 Lite 和额外的嵌入功能需要装什么，要查你所选版本的说明。
