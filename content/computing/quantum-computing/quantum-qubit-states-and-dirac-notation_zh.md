---
title: "II-B-02 量子比特状态"
unlisted: true
permalink: notes/quantum_computation/quantum_qubit_states_and_dirac_notation_zh
---

[[quantum-qubit-states-and-dirac-notation_en|II-B-02 English]] · [[computing/quantum-computing/index|II-B 量子计算]] · [[quantum-computation-overview_zh|II-B-01 量子计算]]

量子计算有一套自己的简写法，用来写下一个量子比特的状态，叫 **狄拉克记号**（Dirac notation）。后面每一篇都要用到它，所以这一篇先介绍它：右矢和左矢、把它们相乘的两种方式、一个合格的量子比特状态要满足什么条件，以及三组标准状态（$Z$、$X$ 和 $Y$）。这三组状态在 [[quantum-single-qubit-gates-and-measurement_zh|II-B-03 单量子比特门与测量]] 中会再次出现，它们是 Pauli 门作用后保持不变的那些状态。

## 1. 右矢、左矢与内积

**右矢**（ket）写作 $|a\rangle$，是竖着排成一列的一串数（列向量），用来描述一个状态。它的搭档 **左矢**（bra）$\langle b|$ 是同一串数横着排成一行，并且每个数都换成它的复共轭（虚部的正负号翻过来）。这个“转过来再取共轭”的步骤记作 $\dagger$：

$$
|a\rangle = \begin{pmatrix}a_1 \\ a_2\end{pmatrix},
\qquad
\langle b| = |b\rangle^\dagger
= \begin{pmatrix}b_1^* & b_2^*\end{pmatrix}.
$$

把左矢放在右矢前面，得到 **内积**（inner product），它是一个（复）数，衡量两个状态重叠了多少：

$$
\langle b|a\rangle = b_1^*a_1 + b_2^*a_2.
$$

反过来，右矢在前，得到 **外积** $|a\rangle\langle b|$。它是排成方格的一组数（一个矩阵），描述对状态做的一个操作（算符）。

| 对象 | 写法 | 是什么 |
|---|---|---|
| 右矢 | $\lvert a\rangle$ | 列向量 |
| 左矢 | $\langle b\rvert$ | 行向量（共轭转置） |
| 内积 | $\langle b\vert a\rangle$ | 复数 |
| 外积 | $\lvert a\rangle\langle b\rvert$ | 矩阵（算符） |

## 2. 计算基与归一化

最基本的两个状态，是比特 0 和比特 1 的量子版本。它们合在一起叫 **计算基**（computational basis）：

$$
|0\rangle = \begin{pmatrix}1 \\ 0\end{pmatrix},
\qquad
|1\rangle = \begin{pmatrix}0 \\ 1\end{pmatrix}.
$$

单个量子比特的任何（纯）态，都是这两个状态的一种混合：

$$
|\psi\rangle = \alpha|0\rangle + \beta|1\rangle,
\qquad
\alpha,\beta\in\mathbb{C},
\qquad
|\alpha|^2 + |\beta|^2 = 1.
$$

$\alpha$ 和 $\beta$ 是复数，叫 **振幅**（amplitude）。最后一个条件叫 **归一化**（normalization），意思是状态的总“大小”是 1：$\langle\psi|\psi\rangle=1$。之所以需要它，是因为 $|\alpha|^2$ 和 $|\beta|^2$ 正好是测量得到 0 和 1 的概率，而概率加起来必须是 1。

## 3. 其他常用的基矢

还有两对状态经常出现。$X$ 基是

$$
|+\rangle = \frac{|0\rangle+|1\rangle}{\sqrt{2}},
\qquad
|-\rangle = \frac{|0\rangle-|1\rangle}{\sqrt{2}}.
$$

$Y$ 基是

$$
|+i\rangle = \frac{|0\rangle+i|1\rangle}{\sqrt{2}},
\qquad
|-i\rangle = \frac{|0\rangle-i|1\rangle}{\sqrt{2}}.
$$

它们每一个都是 $|0\rangle$ 和 $|1\rangle$ 的等量混合（等权 **叠加**，superposition）。因子 $1/\sqrt{2}$ 让总大小保持为 1。这几对状态之间的区别只在于 **相对相位**（relative phase），也就是 $|1\rangle$ 前面的那个数：

| 基 | 状态 | $\lvert1\rangle$ 的相对相位 |
|---|---|---|
| $Z$（计算基） | $\lvert0\rangle$、$\lvert1\rangle$ | — |
| $X$ | $\lvert+\rangle$、$\lvert-\rangle$ | $+1$、$-1$ |
| $Y$ | $\lvert+i\rangle$、$\lvert-i\rangle$ | $+i$、$-i$ |

在这些基之间切换的门（$H$、$S$）见 [[quantum-single-qubit-gates-and-measurement_zh#2. Hadamard 门与相位门|II-B-03 单量子比特门 §2]]。
