---
title: "II-B-07 Deutsch–Jozsa 算法"
unlisted: true
permalink: notes/quantum_computation/quantum_deutsch_jozsa_algorithm_zh
---

[[quantum-deutsch-jozsa-algorithm_en|II-B-07 English]] · [[computing/quantum-computing/index|II-B 量子计算]] · [[quantum-computation-overview_zh|II-B-01 量子计算]]

这是这组笔记里第一个真正的算法。给你一个隐藏的函数，并告诉你它属于两类之一：“常数”或“平衡”。Deutsch–Jozsa 算法只向这个函数提问一次，就能告诉你它是哪一类。普通电脑要确定答案，可能得问遍一半以上的输入。这个算法组合了 [[quantum-oracles-and-hadamard-transform_zh|II-B-06 预言机与 Hadamard 变换]] 中的相位预言机和 Hadamard 变换。

## 1. 问题与承诺

你可以向函数 $f:\{0,1\}^n\to\{0,1\}$（$n\geq1$）的预言机提问。你要弄清 $f$ 属于哪一类：

- **常数函数：** 不管输入什么，它都给出同一个答案。
- **平衡函数：** 恰好一半的输入得到 $0$，另一半得到 $1$。

有人向你保证（承诺）$f$ 一定是这两种之一。这个算法依赖这个承诺。

## 2. 线路与步骤

使用 [[quantum-oracles-and-hadamard-transform_zh#1. 比特预言机与相位预言机|II-B-06 预言机 §1]] 中的相位预言机，整个线路很短：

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

1. 把 $n$ 个量子比特都设为 $|0\rangle$，写作 $|0\rangle^{\otimes n}$。
2. 对每个量子比特作用 $H$。
3. 作用一次 $U_f$。
4. 再对每个量子比特作用一次 $H$。
5. 把每个量子比特当作 0 或 1 来测量。如果得到全是 0，$f$ 就是常数函数。其他任何结果都表示平衡函数。

如果用的是比特预言机，就再加一个额外的目标量子比特。把它设为 $|1\rangle$，再作用 $H$，它就变成了 $|-\rangle$。这样调用一次 $O_f$，就完成了你需要的相位反冲（[[quantum-oracles-and-hadamard-transform_zh#2. 相位反冲|II-B-06 预言机 §2]]）。参见 [IBM Quantum Learning: The Deutsch–Jozsa Algorithm](https://quantum.cloud.ibm.com/learning/en/modules/computer-science/deutsch-jozsa)。

## 3. 推导

为什么这样就行？一步一步跟着状态走。用 $0^n$ 表示 $n$ 个 0 组成的比特串。寄存器依次经过这些状态：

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

所以第 3 步之后，每个输入 $x$ 都带着一个由 $f(x)$ 决定的正号或负号。第二次 Hadamard 变换（[[quantum-oracles-and-hadamard-transform_zh#4. n 量子比特寄存器上的 Hadamard 变换|II-B-06 预言机 §4]]）把所有这些符号混合在一起：

$$
\begin{aligned}
|\psi_3\rangle
&=\frac{1}{2^n}\sum_x\sum_k(-1)^{f(x)+k\cdot x}|k\rangle\\
&=\sum_{k\in\{0,1\}^n}C_k|k\rangle,
\end{aligned}
$$

其中 $C_k$ 是结果 $k$ 的振幅：

$$
C_k=\frac{1}{2^n}\sum_{x\in\{0,1\}^n}(-1)^{f(x)+k\cdot x}.
$$

对于全零的结果，$k\cdot x$ 总是 0，所以只剩下来自 $f$ 的符号。测到全是 0 的概率是

$$
P(0^n)=|\langle0^n|\psi_3\rangle|^2
=|C_{0^n}|^2
=\left|\frac{1}{2^n}\sum_x(-1)^{f(x)}\right|^2.
$$

## 4. 结果

| $f$ | $\sum_x(-1)^{f(x)}$ 的各项 | $C_{0^n}$ | $P(0^n)$ |
|---|---|---|---|
| 常数函数 | 所有项的符号都相同 | $\pm1$ | $1$ |
| 平衡函数 | 正项和负项正好完全抵消 | $0$ | $0$ |

所以，只要承诺成立、硬件完美，问一次就能百分之百地分清这两种情况。没有这个承诺，这条规则就不管用了：一个既不是常数也不是平衡的函数，没法用这种办法归类。

下一个算法 Grover 搜索还没有写（[[quantum-computation-overview_zh#3. 尚未编写：Grover 算法|II-B-01 总览 §3]]）。
