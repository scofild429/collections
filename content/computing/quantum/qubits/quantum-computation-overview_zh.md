---
title: "II.E.01 量子计算总览"
unlisted: true
permalink: notes/quantum_computation/quantum_computation_overview_zh
---

[[quantum-computation-overview_en|II.E.01 English]] · [[computing/quantum/qubits/index|II.E.00 量子比特与量子门]] · [[computing/quantum/index|II.E–G.– 量子计算]]

这组笔记从单个量子比特一直讲到第一个算法：量子比特状态、量子门与测量、纠缠、量子隐形传态、预言机（oracle），以及 Deutsch–Jozsa 算法。本篇说明各篇笔记之间的依赖关系和阅读顺序。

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

| # | 笔记 | 新增内容 |
|---|---|---|
| 1 | [[quantum-qubit-states-and-dirac-notation_zh\|II.E.02 量子比特状态与狄拉克记号]] | 右矢、左矢、内积；$Z$、$X$、$Y$ 基 |
| 2 | [[quantum-single-qubit-gates-and-measurement_zh\|II.E.03 单量子比特门与测量]] | Pauli 门、Hadamard 门和相位门；玻恩规则 |
| 3 | [[quantum-two-qubit-gates-and-entanglement_zh\|II.E.04 双量子比特门与纠缠]] | 张量积、CNOT、Bell 态 |
| 4 | [[quantum-teleportation_zh\|II.F.01 量子隐形传态]] | 用一个 Bell 对和两个经典比特传送未知状态 |
| 5 | [[quantum-oracles-and-hadamard-transform_zh\|II.G.01 预言机与 Hadamard 变换]] | 比特预言机与相位预言机、相位反冲、$H^{\otimes n}$ |
| 6 | [[quantum-deutsch-jozsa-algorithm_zh\|II.G.02 Deutsch–Jozsa 算法]] | 只查询一次预言机就区分常数函数与平衡函数 |

## 3. 尚未编写：Grover 算法

*待补充：原笔记中这一主题只有一个标题。*
