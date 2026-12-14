---
title: "II.E.02 量子比特状态与狄拉克记号"
unlisted: true
permalink: notes/quantum_computation/quantum_qubit_states_and_dirac_notation_zh
---

[[quantum-qubit-states-and-dirac-notation_en|II.E.02 English]] · [[computing/quantum/qubits/index|II.E.00 量子比特与量子门]] · [[quantum-computation-overview_zh|II.E.01 量子计算]]

后面所有笔记都要用到的记号：右矢与左矢、内积与外积、一个单量子比特状态需要满足什么条件，以及三组基（$Z$、$X$、$Y$）。这三组基在 [[quantum-single-qubit-gates-and-measurement_zh|II.E.03 单量子比特门与测量]] 中会作为 Pauli 门的本征态再次出现。

## 1. 右矢、左矢与内积

**右矢**（ket）是一个列向量。与之对应的**左矢**（bra）是它的共轭转置，记作 $\dagger$：

$$
|a\rangle = \begin{pmatrix}a_1 \\ a_2\end{pmatrix},
\qquad
\langle b| = |b\rangle^\dagger
= \begin{pmatrix}b_1^* & b_2^*\end{pmatrix}.
$$

**内积**是一个复数：

$$
\langle b|a\rangle = b_1^*a_1 + b_2^*a_2.
$$

**外积** $|a\rangle\langle b|$ 是一个矩阵，表示一个算符。

| 对象 | 写法 | 是什么 |
|---|---|---|
| 右矢 | $\lvert a\rangle$ | 列向量 |
| 左矢 | $\langle b\rvert$ | 行向量（共轭转置） |
| 内积 | $\langle b\vert a\rangle$ | 复数 |
| 外积 | $\lvert a\rangle\langle b\rvert$ | 矩阵（算符） |

## 2. 计算基与归一化

计算基由以下两个态组成：

$$
|0\rangle = \begin{pmatrix}1 \\ 0\end{pmatrix},
\qquad
|1\rangle = \begin{pmatrix}0 \\ 1\end{pmatrix}.
$$

单量子比特纯态的形式为

$$
|\psi\rangle = \alpha|0\rangle + \beta|1\rangle,
\qquad
\alpha,\beta\in\mathbb{C},
\qquad
|\alpha|^2 + |\beta|^2 = 1.
$$

最后一个条件是归一化：$\langle\psi|\psi\rangle=1$。

## 3. 其他常用的基矢

$X$ 基为

$$
|+\rangle = \frac{|0\rangle+|1\rangle}{\sqrt{2}},
\qquad
|-\rangle = \frac{|0\rangle-|1\rangle}{\sqrt{2}}.
$$

$Y$ 基为

$$
|+i\rangle = \frac{|0\rangle+i|1\rangle}{\sqrt{2}},
\qquad
|-i\rangle = \frac{|0\rangle-i|1\rangle}{\sqrt{2}}.
$$

因子 $1/\sqrt{2}$ 使这些等权叠加态都归一化。

| 基 | 态 | $\lvert1\rangle$ 的相对相位 |
|---|---|---|
| $Z$（计算基） | $\lvert0\rangle$、$\lvert1\rangle$ | — |
| $X$ | $\lvert+\rangle$、$\lvert-\rangle$ | $+1$、$-1$ |
| $Y$ | $\lvert+i\rangle$、$\lvert-i\rangle$ | $+i$、$-i$ |

在这些基之间切换的门（$H$、$S$）见 [[quantum-single-qubit-gates-and-measurement_zh#2. Hadamard 门与相位门|II.E.03 单量子比特门 §2]]。
