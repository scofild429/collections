---
title: "II-B-06 预言机与 Hadamard"
unlisted: true
permalink: notes/quantum_computation/quantum_oracles_and_hadamard_transform_zh
---

[[quantum-oracles-and-hadamard-transform_en|II-B-06 English]] · [[computing/quantum-computing/index|II-B 量子计算]] · [[quantum-computation-overview_zh|II-B-01 量子计算]]

有些量子算法要做的，是通过向一个隐藏的函数 $f$ 提问，来弄清它的某个性质。这类算法叫 **查询算法**（query algorithm），由两部分搭成。**预言机**（oracle）是线路里的一个黑盒子，回答“$f(x)$ 是多少？”，其中 $f$ 接收一串比特，返回 0 或 1（一个 **布尔函数**）。**Hadamard 变换** 把一组量子比特（一个 **寄存器**）一下子变成所有可能输入的均匀混合，之后还能帮忙读出答案。这两部分在 [[quantum-deutsch-jozsa-algorithm_zh|II-B-07 Deutsch–Jozsa 算法]] 中一起使用。

## 1. 比特预言机与相位预言机

预言机有两种做法。对函数 $f:\{0,1\}^n\to\{0,1\}$，**比特预言机**把答案加到一个额外的量子比特上：

$$
O_f|x\rangle|y\rangle=|x\rangle|y\oplus f(x)\rangle.
$$

**相位预言机**把答案放进输入本身的符号里，不需要额外的量子比特：

$$
U_f|x\rangle=(-1)^{f(x)}|x\rangle.
$$

| 预言机 | 作用在 | 把 $f(x)$ 写到哪里 |
|---|---|---|
| 比特预言机 $O_f$ | 输入寄存器 + 一个目标量子比特 | 目标比特，通过异或（$\oplus$，见 [[quantum-two-qubit-gates-and-entanglement_zh#1. 张量积\|II-B-04 双量子比特门 §1]]） |
| 相位预言机 $U_f$ | 只有输入寄存器 | 振幅的正负号 |

## 2. 相位反冲

用一个小技巧，可以把比特预言机变成相位预言机：先把那个额外的（目标）量子比特放在 $|-\rangle$ 状态。

$$
O_f\bigl(|x\rangle\otimes|-\rangle\bigr)
=(-1)^{f(x)}|x\rangle\otimes|-\rangle
=(U_f|x\rangle)\otimes|-\rangle.
$$

这叫 **相位反冲**（phase kickback）：答案从目标那里“反弹”回来，变成输入的正负号。目标仍然是 $|-\rangle$。这个技巧只对 $|-\rangle$ 管用，随便一个目标态 $|y\rangle$ 是不行的。

```mermaid
flowchart LR
  X["输入 |x⟩"] --> O["比特预言机 O_f"]
  T["目标 |−⟩"] --> O
  O --> X2["(−1)^f(x) |x⟩<br/>相位被反冲回来"]
  O --> T2["目标仍为 |−⟩"]
```

## 3. 单量子比特上的 Hadamard 变换

对 $x\in\{0,1\}$，

$$
H|x\rangle=\frac{1}{\sqrt{2}}
\sum_{k\in\{0,1\}}(-1)^{kx}|k\rangle.
$$

这就是 [[quantum-single-qubit-gates-and-measurement_zh#2. Hadamard 门与相位门|II-B-03 单量子比特门 §2]] 中的矩阵 $H$ 写成求和的形式。只有当 $k$ 和 $x$ 都是 1 时，符号才是负的。

## 4. n 量子比特寄存器上的 Hadamard 变换

对 $n$ 个量子比特中的每一个都作用 $H$，写作 $H^{\otimes n}$。对一个 $n$ 位的比特串 $x\in\{0,1\}^n$：

$$
H^{\otimes n}|x\rangle
=\frac{1}{\sqrt{2^n}}
\sum_{k\in\{0,1\}^n}(-1)^{k\cdot x}|k\rangle,
$$

其中 $k\cdot x=\sum_{r=1}^n k_rx_r\pmod 2$ 数的是 $k$ 和 $x$ 在哪些位置上都是 1，并且只保留这个个数是偶数（0）还是奇数（1）。特别地，从全 0 开始，会得到所有 $2^n$ 个可能输入的均匀混合：

$$
H^{\otimes n}|0\rangle^{\otimes n}
=\frac{1}{\sqrt{2^n}}\sum_x|x\rangle.
$$
