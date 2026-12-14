---
title: "II.E.03 单量子比特门与测量"
unlisted: true
permalink: notes/quantum_computation/quantum_single_qubit_gates_and_measurement_zh
---

[[quantum-single-qubit-gates-and-measurement_en|II.E.03 English]] · [[computing/quantum/qubits/index|II.E.00 量子比特与量子门]] · [[quantum-computation-overview_zh|II.E.01 量子计算]]

作用于单个量子比特的门（Pauli $X$、$Y$、$Z$，Hadamard $H$，相位门 $S$），以及测量如何把振幅变成概率。这里用到的态和基定义在 [[quantum-qubit-states-and-dirac-notation_zh|II.E.02 量子比特状态与狄拉克记号]] 中。

## 1. Pauli 门

Pauli 矩阵既是幺正门，也是厄米可观测量：

$$
X=\sigma_x=\begin{pmatrix}0&1\\1&0\end{pmatrix},
\qquad
Y=\sigma_y=\begin{pmatrix}0&-i\\i&0\end{pmatrix},
\qquad
Z=\sigma_z=\begin{pmatrix}1&0\\0&-1\end{pmatrix}.
$$

| 门 | 作用 | 对计算基的作用 |
|---|---|---|
| $X$ | **比特翻转** | $X\lvert0\rangle=\lvert1\rangle$，$X\lvert1\rangle=\lvert0\rangle$ |
| $Z$ | **相位翻转** | $Z\lvert0\rangle=\lvert0\rangle$，$Z\lvert1\rangle=-\lvert1\rangle$；因此 $Z\lvert+\rangle=\lvert-\rangle$ |
| $Y=iXZ$ | **比特与相位同时翻转** | $Y\lvert0\rangle=i\lvert1\rangle$，$Y\lvert1\rangle=-i\lvert0\rangle$ |

特别地，$Y|+i\rangle=|+i\rangle$，$Y|-i\rangle=-|-i\rangle$：它们是 $Y$ 的本征态，所以 $Y$ 不会交换它们。

## 2. Hadamard 门与相位门

**Hadamard 门**在计算基和 $X$ 基之间转换：

$$
H=\frac{1}{\sqrt{2}}\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad
H|0\rangle=|+\rangle,
\qquad
H|1\rangle=|-\rangle.
$$

由于 $H^2=I$，它也把 $|+\rangle$ 映射到 $|0\rangle$，把 $|-\rangle$ 映射到 $|1\rangle$。

**相位门**为

$$
S=\begin{pmatrix}1&0\\0&i\end{pmatrix},
\qquad
S|+\rangle=|+i\rangle,
\qquad
S|-\rangle=|-i\rangle.
$$

这里 $S$ 表示一个门；在后面的隐形传态协议中，下标 $S$ 表示另一个量子比特（[[quantum-teleportation_zh#1. 设定|II.F.01 隐形传态 §1]]）。

```mermaid
flowchart LR
  Z["Z 基<br/>|0⟩、|1⟩"] <-->|"H（H² = I）"| X["X 基<br/>|+⟩、|−⟩"]
  X -->|"S"| Y["Y 基<br/>|+i⟩、|−i⟩"]
```

多量子比特上的 Hadamard 变换见 [[quantum-oracles-and-hadamard-transform_zh#3. 单量子比特上的 Hadamard 变换|II.G.01 预言机与 Hadamard 变换 §3]]。

## 3. 投影测量

对归一化的态 $|\psi\rangle$ 和正交归一的测量基 $\{|x_k\rangle\}$，**玻恩规则**给出

$$
p(k)=\left|\langle x_k|\psi\rangle\right|^2.
$$

取模是必不可少的，因为振幅可以是复数。得到结果 $k$ 之后，态变为 $|x_k\rangle$（相差一个整体相位）。

测量一个 Pauli 可观测量，就是在它的本征基中测量：

| 可观测量 | 结果 $+1$ 对应的本征态 | 结果 $-1$ 对应的本征态 |
| --- | --- | --- |
| $Z$ | $\lvert0\rangle$ | $\lvert1\rangle$ |
| $X$ | $\lvert+\rangle$ | $\lvert-\rangle$ |
| $Y$ | $\lvert+i\rangle$ | $\lvert-i\rangle$ |

计算基测量通常报告比特标签 $0$ 和 $1$，分别对应 $Z$ 的本征值 $+1$ 和 $-1$。

## 4. 施加 Pauli 门与测量 Pauli 可观测量

施加一个 Pauli 门与测量该 Pauli 可观测量是不同的操作：

| | 施加 $X$（门） | 测量 $X$（可观测量） |
|---|---|---|
| 发生了什么 | 态被幺正算符 $X$ 变换 | 态坍缩为 $\lvert+\rangle$ 或 $\lvert-\rangle$ |
| 结果 | 没有经典结果 | $+1$ 或 $-1$，概率由玻恩规则给出 |
| 是否可逆 | 是（$X^2=I$） | 否 |
