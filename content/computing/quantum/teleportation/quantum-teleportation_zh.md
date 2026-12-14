---
title: "II.F.01 量子隐形传态"
unlisted: true
permalink: notes/quantum_computation/quantum_teleportation_zh
---

[[quantum-teleportation_en|II.F.01 English]] · [[computing/quantum/teleportation/index|II.F.00 量子隐形传态]] · [[quantum-computation-overview_zh|II.E.01 量子计算]]

Alice 利用一个共享的 Bell 对和两个经典比特，把一个未知的量子比特状态转移给 Bob。该协议用到 [[quantum-two-qubit-gates-and-entanglement_zh|II.E.04 双量子比特门与纠缠]] 中的 Bell 态和 CNOT，以及 [[quantum-single-qubit-gates-and-measurement_zh#1. Pauli 门|II.E.03 单量子比特门 §1]] 中的 Pauli 纠正操作。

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

Alice 和 Bob 还共享 $|\varphi^{00}\rangle_{AB}$：Alice 持有 $A$，Bob 持有 $B$。按量子比特顺序 $S,A,B$，联合态为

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

| 量子比特 | 持有者 | 初始状态 |
|---|---|---|
| $S$ | Alice | 未知的 $\lvert\psi\rangle$ |
| $A$ | Alice | $\lvert\varphi^{00}\rangle_{AB}$ 的一半 |
| $B$ | Bob | $\lvert\varphi^{00}\rangle_{AB}$ 的另一半 |

## 2. 在 Alice 的 Bell 基中展开

把同一个态按 $S,A$ 的 Bell 基重新组合，得到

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

前置因子是 $1/2$，因为 Bell 态本身已经归一化。每个 Bell 测量结果的概率都是 $1/4$。

## 3. 测量与纠正

1. Alice 在 Bell 基中测量 $S,A$，得到标签 $(i,j)$。
2. Alice 把两个经典比特 $i,j$ 发送给 Bob。
3. Bob 施加 $Z^iX^j$ 以恢复 $|\psi\rangle$。

算符乘积从右往左作用：Bob 先施加 $X^j$，再施加 $Z^i$。

| Alice 的结果 $(i,j)$ | 纠正前 Bob 的态 | Bob 的纠正操作 |
| --- | --- | --- |
| $(0,0)$ | $\lvert\psi\rangle$ | $I$ |
| $(0,1)$ | $X\lvert\psi\rangle$ | $X$ |
| $(1,0)$ | $Z\lvert\psi\rangle$ | $Z$ |
| $(1,1)$ | $XZ\lvert\psi\rangle$ | $ZX$ |

Alice 实现 Bell 测量的方法是：先施加 $\operatorname{CNOT}_{S\to A}$，再对 $S$ 施加 $H$，然后在计算基中测量两个量子比特。$S$ 和 $A$ 上的结果分别是 $i$ 和 $j$。

## 4. 线路

```text
S: |ψ⟩ ──●──H──measure Z → i
         │
A: ──────⊕─────measure Z → j
B: ──────────────────────────X^j──Z^i── |ψ⟩
```

这里 $A,B$ 初始处于共享的 Bell 态；Bob 的门取决于收到的经典比特。隐形传态消耗了这份纠缠，并且不会给 Alice 留下未知态的副本。基于线路的推导参见 [IBM Quantum Learning: Quantum teleportation](https://quantum.cloud.ibm.com/learning/en/courses/basics-of-quantum-information/entanglement-in-action/quantum-teleportation)。
