---
title: "II-B-03 单量子比特门"
unlisted: true
permalink: notes/quantum_computation/quantum_single_qubit_gates_and_measurement_zh
---

[[quantum-single-qubit-gates-and-measurement_en|II-B-03 English]] · [[computing/quantum-computing/index|II-B 量子计算]] · [[quantum-computation-overview_zh|II-B-01 量子计算]]

**量子门**（gate）是改变量子比特状态的操作，就像 AND 或 NOT 改变普通比特一样。这一篇讲作用在一个量子比特上的门（Pauli $X$、$Y$、$Z$，Hadamard $H$ 和相位门 $S$），以及测量一个量子比特时会发生什么：它的振幅变成每种结果出现的概率。这里用到的状态和基，解释见 [[quantum-qubit-states-and-dirac-notation_zh|II-B-02 量子比特状态与狄拉克记号]]。

## 1. Pauli 门

三个 Pauli 矩阵身兼两职。作为门，它们是 **幺正的**（unitary），也就是说它们从不改变一个状态的总大小，而且总能撤销。作为可以测量的量（**可观测量**，observable），它们是 **厄米的**（Hermitian），这保证测出来的结果是实数：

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

特别地，$Y|+i\rangle=|+i\rangle$，$Y|-i\rangle=-|-i\rangle$。$Y$ 让这两个状态的方向保持不变，只是乘上一个数，所以它们是 $Y$ 的 **本征态**（eigenstate）。因此 $Y$ 不会把它们互换。

## 2. Hadamard 门与相位门

**Hadamard 门**在计算基和 $X$ 基之间来回切换：

$$
H=\frac{1}{\sqrt{2}}\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad
H|0\rangle=|+\rangle,
\qquad
H|1\rangle=|-\rangle.
$$

作用两次 $H$ 等于什么都没做（$H^2=I$，$I$ 是“什么都不做”的门）。所以它也会把 $|+\rangle$ 变回 $|0\rangle$，把 $|-\rangle$ 变回 $|1\rangle$。

**相位门**只改变 $|1\rangle$ 前面的那个数：

$$
S=\begin{pmatrix}1&0\\0&i\end{pmatrix},
\qquad
S|+\rangle=|+i\rangle,
\qquad
S|-\rangle=|-i\rangle.
$$

这里的 $S$ 是一个门。后面在隐形传态的步骤里，写成下标的 $S$ 是另一个量子比特的名字（[[quantum-teleportation_zh#1. 设定|II-B-05 隐形传态 §1]]）。两者毫无关系。

```mermaid
flowchart LR
  Z["Z 基<br/>|0⟩、|1⟩"] <-->|"H（H² = I）"| X["X 基<br/>|+⟩、|−⟩"]
  X -->|"S"| Y["Y 基<br/>|+i⟩、|−i⟩"]
```

多量子比特上的 Hadamard 变换见 [[quantum-oracles-and-hadamard-transform_zh#3. 单量子比特上的 Hadamard 变换|II-B-06 预言机与 Hadamard 变换 §3]]。

## 3. 投影测量

要测量一个量子比特，你得选一组用来对照测量的状态，也就是 **测量基**（measurement basis）。其中的状态互不重叠，而且大小都是 1（它们是 **正交归一的**，orthonormal）。测量结果总是其中的一个状态，具体是哪一个是随机的。**玻恩规则**（Born rule）给出每个结果 $k$ 的概率：

$$
p(k)=\left|\langle x_k|\psi\rangle\right|^2.
$$

那两道竖线（取数的大小再平方）很重要，因为振幅可以是复数，而概率必须是正的实数。得到结果 $k$ 之后，这个量子比特*就是* $|x_k\rangle$ 这个状态了（最多差一个看不出来的整体相位）。它之前是怎样的混合，这些信息都已经没了。

测量一个 Pauli 可观测量，就是对照它的本征态来测量：

| 可观测量 | 结果 $+1$ 对应的本征态 | 结果 $-1$ 对应的本征态 |
| --- | --- | --- |
| $Z$ | $\lvert0\rangle$ | $\lvert1\rangle$ |
| $X$ | $\lvert+\rangle$ | $\lvert-\rangle$ |
| $Y$ | $\lvert+i\rangle$ | $\lvert-i\rangle$ |

在计算基里测量，通常报告的是比特 $0$ 和 $1$，它们分别代表 $Z$ 的结果 $+1$ 和 $-1$。

## 4. 施加 Pauli 门与测量 Pauli 可观测量

作用一个 Pauli 门和测量这个 Pauli 可观测量，听起来差不多，其实完全不是一回事：

| | 施加 $X$（门） | 测量 $X$（可观测量） |
|---|---|---|
| 发生了什么 | 状态被幺正算符 $X$ 改变 | 状态跳到（坍缩为）$\lvert+\rangle$ 或 $\lvert-\rangle$ |
| 结果 | 没有可读的结果 | $+1$ 或 $-1$，概率由玻恩规则给出 |
| 是否可逆 | 是（$X^2=I$） | 否 |
