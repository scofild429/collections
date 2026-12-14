---
title: "II.G.01 预言机与 Hadamard 变换"
unlisted: true
permalink: notes/quantum_computation/quantum_oracles_and_hadamard_transform_zh
---

[[quantum-oracles-and-hadamard-transform_en|II.G.01 English]] · [[computing/quantum/algorithms/index|II.G.00 量子查询算法]] · [[quantum-computation-overview_zh|II.E.01 量子计算]]

查询类算法的两个基本组件：在线路中计算布尔函数 $f$ 的**预言机**（oracle），以及把寄存器展开到所有输入、之后再读出结果的 **Hadamard 变换**。两者在 [[quantum-deutsch-jozsa-algorithm_zh|II.G.02 Deutsch–Jozsa 算法]] 中组合使用。

## 1. 比特预言机与相位预言机

对布尔函数 $f:\{0,1\}^n\to\{0,1\}$，**比特预言机**的作用为

$$
O_f|x\rangle|y\rangle=|x\rangle|y\oplus f(x)\rangle.
$$

**相位预言机**作用在输入寄存器上：

$$
U_f|x\rangle=(-1)^{f(x)}|x\rangle.
$$

| 预言机 | 作用于 | 把 $f(x)$ 写入 |
|---|---|---|
| 比特预言机 $O_f$ | 输入寄存器 + 一个目标量子比特 | 目标比特，通过异或（$\oplus$，见 [[quantum-two-qubit-gates-and-entanglement_zh#1. 张量积\|II.E.04 双量子比特门 §1]]） |
| 相位预言机 $U_f$ | 只有输入寄存器 | 振幅的符号 |

## 2. 相位反冲

要用比特预言机得到相位预言机的作用，把目标量子比特制备为 $|-\rangle$：

$$
O_f\bigl(|x\rangle\otimes|-\rangle\bigr)
=(-1)^{f(x)}|x\rangle\otimes|-\rangle
=(U_f|x\rangle)\otimes|-\rangle.
$$

这就是**相位反冲**（phase kickback）。目标保持为 $|-\rangle$；对任意目标态 $|y\rangle$，并不能得到同样的相位预言机作用。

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

这就是 [[quantum-single-qubit-gates-and-measurement_zh#2. Hadamard 门与相位门|II.E.03 单量子比特门 §2]] 中的矩阵 $H$ 写成求和的形式。

## 4. n 量子比特寄存器上的 Hadamard 变换

对比特串 $x\in\{0,1\}^n$，

$$
H^{\otimes n}|x\rangle
=\frac{1}{\sqrt{2^n}}
\sum_{k\in\{0,1\}^n}(-1)^{k\cdot x}|k\rangle,
$$

其中 $k\cdot x=\sum_{r=1}^n k_rx_r\pmod 2$ 是二进制内积。特别地，

$$
H^{\otimes n}|0\rangle^{\otimes n}
=\frac{1}{\sqrt{2^n}}\sum_x|x\rangle.
$$
