---
title: "II-B-04 双量子比特门"
unlisted: true
permalink: notes/quantum_computation/quantum_two_qubit_gates_and_entanglement_zh
---

[[quantum-two-qubit-gates-and-entanglement_en|II-B-04 English]] · [[computing/quantum-computing/index|II-B 量子计算]] · [[quantum-computation-overview_zh|II-B-01 量子计算]]

有了两个或更多量子比特，事情才变得有意思。这一篇讲怎么把几个量子比特的状态放在一起写（用张量积），量子比特 **纠缠**（entangled）是什么意思，制造纠缠的 CNOT 门，以及四个 Bell 态，也就是最简单的纠缠对。 [[quantum-teleportation_zh|II-B-05 量子隐形传态]] 要用掉一对 Bell 态来完成它的任务。

## 1. 张量积

要把两个量子比特放在一起描述，就用 **张量积**（tensor product）$\otimes$ 把它们的状态组合起来。结果里的每一项，都是第一个状态的一项乘以第二个状态的一项：

$$
|a\rangle\otimes|b\rangle
=
\begin{pmatrix}a_1\\a_2\end{pmatrix}
\otimes
\begin{pmatrix}b_1\\b_2\end{pmatrix}
=
\begin{pmatrix}a_1b_1\\a_1b_2\\a_2b_1\\a_2b_2\end{pmatrix}.
$$

$|a\rangle\otimes|b\rangle$ 常常简写成 $|a\rangle|b\rangle$ 或 $|ab\rangle$。在这组笔记里，四个基本的双量子比特状态总是按这个顺序排列：

$$
|00\rangle,\ |01\rangle,\ |10\rangle,\ |11\rangle.
$$

下面的符号 $\oplus$ 表示一种比特加法，其中 1 + 1 = 0（模二加法，也叫异或，XOR）。它不是张量积。

## 2. 积态与纠缠态

拿两个量子比特的一个（纯）态来看。如果你能把它写成一个量子比特的状态 $\otimes$ 另一个的状态，也就是 $|a\rangle\otimes|b\rangle$，它就是一个 **积态**（product state）：每个量子比特都有自己的状态。如果写不成，这两个量子比特就是 **纠缠** 的：它们各自都不再有自己的状态，只有这一对才有。（对于包含普通随机性的“混合”态，两个量子比特可以有关联却没有纠缠。所以光有关联并不能证明有纠缠。）

| 态 | 能否写成 $\lvert a\rangle\otimes\lvert b\rangle$？ | 类型 |
|---|---|---|
| $\lvert0\rangle\otimes\lvert+\rangle$ | 能 | 积态 |
| $\lvert\varphi^{00}\rangle$（[[#4. Bell 态\|II-B-04 §4]]） | 不能 | 纠缠态 |

## 3. 受控非门（CNOT）

CNOT 是一个双量子比特门。只有当第一个量子比特（**控制位**）是 1 时，它才把第二个量子比特（**目标位**）翻转过来：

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

四个 Bell 态是两个量子比特能有的纠缠最强的状态。它们合在一起也构成一组完整的基，所以任何双量子比特状态都能写成它们的混合：

$$
\begin{aligned}
|\varphi^{00}\rangle &= \frac{|00\rangle+|11\rangle}{\sqrt{2}},\\
|\varphi^{01}\rangle &= \frac{|01\rangle+|10\rangle}{\sqrt{2}},\\
|\varphi^{10}\rangle &= \frac{|00\rangle-|11\rangle}{\sqrt{2}},\\
|\varphi^{11}\rangle &= \frac{|01\rangle-|10\rangle}{\sqrt{2}}.
\end{aligned}
$$

要做出 $|\varphi^{ij}\rangle$，先让两个量子比特处于 $|i\rangle_A|j\rangle_B$。对量子比特 $A$ 作用 $H$，再以 $A$ 为控制位、$B$ 为目标位作用一个 CNOT：

$$
|\varphi^{ij}\rangle
=\operatorname{CNOT}_{A\to B}(H\otimes I)|ij\rangle.
$$

```text
A: |i⟩ ──H──●──
            │
B: |j⟩ ─────⊕──
```

把这个线路倒过来运行（先 CNOT，再 $H$，然后测量），就能知道你手里是哪一个 Bell 态。这就是 [[quantum-teleportation_zh#3. 测量与纠正|II-B-05 隐形传态 §3]] 中用到的 **Bell 测量**。
