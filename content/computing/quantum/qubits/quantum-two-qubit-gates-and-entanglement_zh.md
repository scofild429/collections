---
title: "II.E.04 双量子比特门与纠缠"
unlisted: true
permalink: notes/quantum_computation/quantum_two_qubit_gates_and_entanglement_zh
---

[[quantum-two-qubit-gates-and-entanglement_en|II.E.04 English]] · [[computing/quantum/qubits/index|II.E.00 量子比特与量子门]] · [[quantum-computation-overview_zh|II.E.01 量子计算]]

如何用张量积组合多个量子比特，什么样的态是纠缠态，CNOT 门，以及四个 Bell 态。Bell 态正是 [[quantum-teleportation_zh|II.F.01 量子隐形传态]] 所消耗的资源。

## 1. 张量积

复合系统用张量积 $\otimes$ 来描述：

$$
|a\rangle\otimes|b\rangle
=
\begin{pmatrix}a_1\\a_2\end{pmatrix}
\otimes
\begin{pmatrix}b_1\\b_2\end{pmatrix}
=
\begin{pmatrix}a_1b_1\\a_1b_2\\a_2b_1\\a_2b_2\end{pmatrix}.
$$

我们把 $|a\rangle\otimes|b\rangle$ 简写为 $|a\rangle|b\rangle$ 或 $|ab\rangle$。在这组笔记中，双量子比特的基矢顺序始终为

$$
|00\rangle,\ |01\rangle,\ |10\rangle,\ |11\rangle.
$$

下文的符号 $\oplus$ 表示模二加法（异或，XOR），而不是张量积。

## 2. 积态与纠缠态

一个两体**纯态**如果能写成 $|a\rangle\otimes|b\rangle$，就是积态；否则就是纠缠态。对于混合态，没有纠缠也可以存在经典关联，所以仅凭关联并不能定义纠缠。

| 态 | 能否写成 $\lvert a\rangle\otimes\lvert b\rangle$？ | 类型 |
|---|---|---|
| $\lvert0\rangle\otimes\lvert+\rangle$ | 能 | 积态 |
| $\lvert\varphi^{00}\rangle$（[[#4. Bell 态\|II.E.04 §4]]） | 不能 | 纠缠态 |

## 3. 受控非门（CNOT）

以第一个量子比特为控制位、第二个为目标位，

$$
\operatorname{CNOT}|x\rangle|y\rangle
=|x\rangle|y\oplus x\rangle,
\qquad x,y\in\{0,1\}.
$$

按上面的基矢顺序，

$$
\operatorname{CNOT}=
\begin{pmatrix}
1&0&0&0\\
0&1&0&0\\
0&0&0&1\\
0&0&1&0
\end{pmatrix}.
$$

```text
control: |x⟩ ──●── |x⟩
               │
target:  |y⟩ ──⊕── |y ⊕ x⟩
```

## 4. Bell 态

四个 Bell 态构成双量子比特最大纠缠态的一组正交归一基：

$$
\begin{aligned}
|\varphi^{00}\rangle &= \frac{|00\rangle+|11\rangle}{\sqrt{2}},\\
|\varphi^{01}\rangle &= \frac{|01\rangle+|10\rangle}{\sqrt{2}},\\
|\varphi^{10}\rangle &= \frac{|00\rangle-|11\rangle}{\sqrt{2}},\\
|\varphi^{11}\rangle &= \frac{|01\rangle-|10\rangle}{\sqrt{2}}.
\end{aligned}
$$

要从 $|i\rangle_A|j\rangle_B$ 制备 $|\varphi^{ij}\rangle$，先对 $A$ 施加 $H$，再以 $A$ 为控制位、$B$ 为目标位施加 CNOT：

$$
|\varphi^{ij}\rangle
=\operatorname{CNOT}_{A\to B}(H\otimes I)|ij\rangle.
$$

```text
A: |i⟩ ──H──●──
            │
B: |j⟩ ─────⊕──
```

把这个线路倒过来运行（先 CNOT，再 $H$，然后测量）就是 [[quantum-teleportation_zh#3. 测量与纠正|II.F.01 隐形传态 §3]] 中使用的 Bell 测量。
