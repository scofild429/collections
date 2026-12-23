---
title: "II-B-05 量子隐形传态"
unlisted: true
permalink: notes/quantum_computation/quantum_teleportation_zh
---

[[quantum-teleportation_en|II-B-05 English]] · [[computing/quantum-computing/index|II-B 量子计算]] · [[quantum-computation-overview_zh|II-B-01 量子计算]]

Alice 有一个量子比特，处于一个她自己也不知道的状态，她想让 Bob 最终得到一模一样的状态。她不能直接看一眼，因为一测量，状态就毁了。

**量子隐形传态**（quantum teleportation）解决了这个问题。Alice 和 Bob 事先共享一对纠缠的量子比特（一个 Bell 对），然后 Alice 给 Bob 发两个普通的比特，比如打个电话告诉他。没有任何东西比光还快，也没有任何物质移动，移动的只是状态。

这些步骤用到 [[quantum-two-qubit-gates-and-entanglement_zh|II-B-04 双量子比特门与纠缠]] 中的 Bell 态和 CNOT，以及 [[quantum-single-qubit-gates-and-measurement_zh#1. Pauli 门|II-B-03 单量子比特门 §1]] 中用来纠正的 Pauli 门。

```mermaid
sequenceDiagram
  participant A as Alice（量子比特 S 和 A）
  participant B as Bob（量子比特 B）
  Note over A,B: §1 A 和 B 初始处于 Bell 态 φ00
  A->>A: §3 对 S、A 做 Bell 测量，得到比特 i、j
  A->>B: 发送两个经典比特 i、j
  B->>B: §3 先施加 X^j，再施加 Z^i
  Note over B: B 现在处于 ψ。Alice 不保留副本。
```

## 1. 设定

Alice 持有一个处于未知状态的量子比特 $S$：

$$
|\psi\rangle_S=\alpha|0\rangle_S+\beta|1\rangle_S.
$$

Alice 和 Bob 还共享一个 Bell 对 $|\varphi^{00}\rangle_{AB}$：Alice 拿着量子比特 $A$，Bob 拿着量子比特 $B$。按 $S,A,B$ 的顺序，三个量子比特合起来的状态是

$$
\begin{aligned}
|\Psi\rangle
&=|\psi\rangle_S\otimes|\varphi^{00}\rangle_{AB}\\
&=\frac{1}{\sqrt{2}}\left(
\alpha|000\rangle+\alpha|011\rangle
+\beta|100\rangle+\beta|111\rangle
\right).
\end{aligned}
$$

| 量子比特 | 谁拿着 | 开始时的状态 |
|---|---|---|
| $S$ | Alice | 未知的 $\lvert\psi\rangle$ |
| $A$ | Alice | $\lvert\varphi^{00}\rangle_{AB}$ 的一半 |
| $B$ | Bob | $\lvert\varphi^{00}\rangle_{AB}$ 的另一半 |

## 2. 在 Alice 的 Bell 基中展开

到这里还什么都没发生，这还是同一个状态，只是换了一种写法。把 Alice 的两个量子比特 $S,A$ 按 Bell 态归类，得到

$$
\begin{aligned}
|\Psi\rangle=\frac{1}{2}\Bigl(
&|\varphi^{00}\rangle_{SA}\otimes|\psi\rangle_B\\
+{}&|\varphi^{01}\rangle_{SA}\otimes X|\psi\rangle_B\\
+{}&|\varphi^{10}\rangle_{SA}\otimes Z|\psi\rangle_B\\
+{}&|\varphi^{11}\rangle_{SA}\otimes XZ|\psi\rangle_B
\Bigr).
\end{aligned}
$$

看看每一行里 Bob 的那部分：它已经是 $|\psi\rangle$，或者是被一个已知的门作用过的 $|\psi\rangle$。前面的数是 $1/2$，因为 Bell 态本身的大小已经是 1。四个 Bell 结果中，每一个出现的概率都是 $1/4$。

## 3. 测量与纠正

1. Alice 在 Bell 基中测量 $S,A$，得到一个结果 $(i,j)$。
2. Alice 把两个普通比特 $i,j$ 发给 Bob。
3. Bob 作用 $Z^iX^j$，就拿回了 $|\psi\rangle$。

挨在一起写的门是从右往左作用的，所以 Bob 先作用 $X^j$，再作用 $Z^i$。（一个门的 0 次方表示“什么都不做”。）

| Alice 的结果 $(i,j)$ | 纠正前 Bob 的状态 | Bob 怎么纠正 |
| --- | --- | --- |
| $(0,0)$ | $\lvert\psi\rangle$ | $I$ |
| $(0,1)$ | $X\lvert\psi\rangle$ | $X$ |
| $(1,0)$ | $Z\lvert\psi\rangle$ | $Z$ |
| $(1,1)$ | $XZ\lvert\psi\rangle$ | $ZX$ |

要做 Bell 测量，Alice 先作用 $\operatorname{CNOT}_{S\to A}$，再对 $S$ 作用 $H$，然后把两个量子比特都当作普通的 0/1 比特来测量。$S$ 给出 $i$，$A$ 给出 $j$。

## 4. 线路

```text
S: |ψ⟩ ──●──H──measure Z → i
         │
A: ──────⊕─────measure Z → j
B: ──────────────────────────X^j──Z^i── |ψ⟩
```

$A$ 和 $B$ 一开始组成一个共享的 Bell 对，Bob 用哪些门取决于他收到的两个比特。隐形传态用掉了这份纠缠，Alice 手里也不会留下这个状态的副本。（量子物理不允许复制一个未知的状态。）用线路一步步推导的过程，参见 [IBM Quantum Learning: Quantum teleportation](https://quantum.cloud.ibm.com/learning/en/courses/basics-of-quantum-information/entanglement-in-action/quantum-teleportation)。
