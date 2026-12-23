---
title: "II-B-01 量子计算总览"
unlisted: true
permalink: notes/quantum_computation/quantum_computation_overview_zh
---

[[quantum-computation-overview_en|II-B-01 English]] · [[computing/quantum-computing/index|II-B 量子计算]]

普通电脑用 **比特**（bit）存信息，每个比特不是 0 就是 1。量子计算机用的是 **量子比特**（qubit），在你去看它之前，它可以同时处于 0 和 1 的某种混合状态。再加上量子比特之间一种叫 **纠缠**（entanglement）的联系，有些问题就能用更少的步骤解决。

这组笔记从单个量子比特讲起，一直讲到第一个量子算法：量子比特的状态、改变状态的操作（量子门）、测量、纠缠、量子隐形传态、预言机（oracle），以及 Deutsch–Jozsa 算法。这一篇说明各篇之间怎么一步步搭起来，以及该按什么顺序读。

## 1. 笔记地图

```mermaid
flowchart TD
  S["量子比特状态与狄拉克记号"] --> G["单量子比特门与测量"]
  G --> E["双量子比特门与纠缠"]
  E --> T["量子隐形传态"]
  G --> O["预言机与 Hadamard 变换"]
  E --> O
  O --> D["Deutsch–Jozsa 算法"]
  D -.-> GR["Grover 算法（尚未编写）"]
```

## 2. 阅读顺序

每一篇都会用到前面几篇的概念，所以请按这个顺序读：

| # | 笔记 | 这一篇新增了什么 |
|---|---|---|
| 1 | [[quantum-qubit-states-and-dirac-notation_zh\|II-B-02 量子比特状态与狄拉克记号]] | 写量子比特状态的简写法（右矢、左矢、内积），以及三组标准状态（$Z$、$X$、$Y$ 基） |
| 2 | [[quantum-single-qubit-gates-and-measurement_zh\|II-B-03 单量子比特门与测量]] | 单个量子比特上的基本操作（Pauli 门、Hadamard 门和相位门），以及把状态变成测量概率的规则（玻恩规则） |
| 3 | [[quantum-two-qubit-gates-and-entanglement_zh\|II-B-04 双量子比特门与纠缠]] | 怎么把两个量子比特放在一起描述（张量积）、CNOT 门，以及最简单的纠缠对（Bell 态） |
| 4 | [[quantum-teleportation_zh\|II-B-05 量子隐形传态]] | 用一对纠缠的量子比特和两个普通比特，把一个未知的量子比特状态送给别人 |
| 5 | [[quantum-oracles-and-hadamard-transform_zh\|II-B-06 预言机与 Hadamard 变换]] | 量子计算机怎么向一个函数“提问”（比特预言机和相位预言机、相位反冲），以及作用在很多量子比特上的 Hadamard 门（$H^{\otimes n}$） |
| 6 | [[quantum-deutsch-jozsa-algorithm_zh\|II-B-07 Deutsch–Jozsa 算法]] | 只问一次，就分辨出一个函数是“常数”的还是“平衡”的 |

## 3. 尚未编写：Grover 算法

*还没写。原来的笔记里，这个主题只有一个标题。*
