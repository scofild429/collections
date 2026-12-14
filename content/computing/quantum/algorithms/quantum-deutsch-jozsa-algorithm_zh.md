---
title: "II.G.02 Deutsch–Jozsa 算法"
unlisted: true
permalink: notes/quantum_computation/quantum_deutsch_jozsa_algorithm_zh
---

[[quantum-deutsch-jozsa-algorithm_en|II.G.02 English]] · [[computing/quantum/algorithms/index|II.G.00 量子查询算法]] · [[quantum-computation-overview_zh|II.E.01 量子计算]]

这组笔记中的第一个算法：对一个满足承诺的函数，只查询一次预言机就判断它是常数函数还是平衡函数。它组合了 [[quantum-oracles-and-hadamard-transform_zh|II.G.01 预言机与 Hadamard 变换]] 中的相位预言机和 Hadamard 变换。

## 1. 问题与承诺

给定对 $f:\{0,1\}^n\to\{0,1\}$（$n\geq1$）的预言机访问，判断 $f$ 是：

- **常数函数：** 对所有输入输出都相同。
- **平衡函数：** 恰好一半输入输出 $0$，另一半输出 $1$。

算法假设这两种情况必有其一成立。

## 2. 线路与步骤

使用 [[quantum-oracles-and-hadamard-transform_zh#1. 比特预言机与相位预言机|II.G.01 预言机 §1]] 中的相位预言机：

```text
n-qubit register: |0⟩^⊗n ──H^⊗n──U_f──H^⊗n──measure
```

```mermaid
flowchart LR
  I["|0⟩^⊗n"] -->|"第 2 步：H^⊗n"| P1["ψ1：等权叠加"]
  P1 -->|"第 3 步：U_f，一次查询"| P2["ψ2：相位 (−1)^f(x)"]
  P2 -->|"第 4 步：H^⊗n"| P3["ψ3"]
  P3 --> M{"第 5 步：测量"}
  M -->|"全零"| C["常数函数"]
  M -->|"其他任何结果"| B["平衡函数"]
```

1. 把寄存器初始化为 $|0\rangle^{\otimes n}$。
2. 对每个量子比特施加 $H$。
3. 施加一次 $U_f$。
4. 再对每个量子比特施加 $H$。
5. 在计算基中测量。全零结果表示常数函数；其他任何结果表示平衡函数。

如果使用比特预言机，就额外用一个初始化为 $|1\rangle$ 的目标量子比特，并施加 $H$ 制备出 $|-\rangle$。这样调用一次 $O_f$ 就实现了所需的相位反冲（[[quantum-oracles-and-hadamard-transform_zh#2. 相位反冲|II.G.01 预言机 §2]]）。参见 [IBM Quantum Learning: The Deutsch–Jozsa Algorithm](https://quantum.cloud.ibm.com/learning/en/modules/computer-science/deutsch-jozsa)。

## 3. 推导

用 $0^n$ 表示全零比特串。寄存器依次经历的状态为

$$
|\psi_0\rangle=|0^n\rangle=|0\rangle^{\otimes n},
$$

$$
|\psi_1\rangle=H^{\otimes n}|\psi_0\rangle
=\frac{1}{\sqrt{2^n}}\sum_{x\in\{0,1\}^n}|x\rangle,
$$

$$
|\psi_2\rangle=U_f|\psi_1\rangle
=\frac{1}{\sqrt{2^n}}\sum_{x\in\{0,1\}^n}(-1)^{f(x)}|x\rangle.
$$

经过第二次 Hadamard 变换（[[quantum-oracles-and-hadamard-transform_zh#4. n 量子比特寄存器上的 Hadamard 变换|II.G.01 预言机 §4]]）之后，

$$
\begin{aligned}
|\psi_3\rangle
&=\frac{1}{2^n}\sum_x\sum_k(-1)^{f(x)+k\cdot x}|k\rangle\\
&=\sum_{k\in\{0,1\}^n}C_k|k\rangle,
\end{aligned}
$$

其中

$$
C_k=\frac{1}{2^n}\sum_{x\in\{0,1\}^n}(-1)^{f(x)+k\cdot x}.
$$

因此测得全零串的概率为

$$
P(0^n)=|\langle0^n|\psi_3\rangle|^2
=|C_{0^n}|^2
=\left|\frac{1}{2^n}\sum_x(-1)^{f(x)}\right|^2.
$$

## 4. 结果

| $f$ | $\sum_x(-1)^{f(x)}$ 的各项 | $C_{0^n}$ | $P(0^n)$ |
|---|---|---|---|
| 常数函数 | 所有项符号相同 | $\pm1$ | $1$ |
| 平衡函数 | 正项与负项相互抵消 | $0$ | $0$ |

因此，在承诺成立且操作理想的情况下，一次预言机查询就能确定地区分这两种情况。没有这个承诺时，这条测量规则并不能把任意函数归类为常数函数或平衡函数。

下一个算法 Grover 搜索尚未编写（[[quantum-computation-overview_zh#3. 尚未编写：Grover 算法|II.E.01 总览 §3]]）。
