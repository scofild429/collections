---
title: "II-B-07 Deutsch–Jozsa"
permalink: notes/quantum_computation/quantum_deutsch_jozsa_algorithm_en
---

[[quantum-deutsch-jozsa-algorithm_zh|II-B-07 中文版]] · [[computing/quantum-computing/index|II-B Quantum computing]] · [[quantum-computation-overview_en|II-B-01 Quantum Computation]]

This is the first real algorithm in these notes. You're given a hidden function and told it's one of two kinds, "constant" or "balanced". The Deutsch–Jozsa algorithm tells you which kind by asking the function just once. An ordinary computer may have to ask more than half of all possible inputs to be sure. The algorithm combines the phase oracle and the Hadamard transform from [[quantum-oracles-and-hadamard-transform_en|II-B-06 Oracles and the Hadamard Transform]].

## 1. Problem and promise

You can ask an oracle for $f:\{0,1\}^n\to\{0,1\}$, with $n\geq1$. Find out whether $f$ is:

- **Constant:** it gives the same answer for every input.
- **Balanced:** it answers $0$ for exactly half of the inputs and $1$ for the other half.

You're promised that $f$ is one of these two. The algorithm relies on that promise.

## 2. Circuit and procedure

With the phase oracle from [[quantum-oracles-and-hadamard-transform_en#1. Bit oracle and phase oracle|II-B-06 Oracles §1]], the whole circuit is short:

```text
n-qubit register: |0⟩^⊗n ──H^⊗n──U_f──H^⊗n──measure
```

```mermaid
flowchart LR
  I["|0⟩^⊗n"] -->|"step 2: H^⊗n"| P1["ψ1: equal superposition"]
  P1 -->|"step 3: U_f, one query"| P2["ψ2: phases (−1)^f(x)"]
  P2 -->|"step 4: H^⊗n"| P3["ψ3"]
  P3 --> M{"step 5: measure"}
  M -->|"all zeros"| C["constant"]
  M -->|"anything else"| B["balanced"]
```

1. Set all $n$ qubits to $|0\rangle$, written $|0\rangle^{\otimes n}$.
2. Apply $H$ to every qubit.
3. Apply $U_f$ once.
4. Apply $H$ to every qubit again.
5. Measure each qubit as 0 or 1. If you get all zeros, $f$ is constant. Anything else means balanced.

With a bit oracle instead, add one extra target qubit. Set it to $|1\rangle$ and apply $H$, which turns it into $|-\rangle$. One call to $O_f$ then does the phase kickback you need ([[quantum-oracles-and-hadamard-transform_en#2. Phase kickback|II-B-06 Oracles §2]]). See [IBM Quantum Learning: The Deutsch–Jozsa Algorithm](https://quantum.cloud.ibm.com/learning/en/modules/computer-science/deutsch-jozsa).

## 3. Derivation

Why does this work? Follow the state step by step. Write $0^n$ for the string of $n$ zeros. The register goes through these states:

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

So after step 3, each input $x$ carries a plus or minus sign that depends on $f(x)$. The second Hadamard transform ([[quantum-oracles-and-hadamard-transform_en#4. Hadamard on an n-qubit register|II-B-06 Oracles §4]]) mixes all these signs together:

$$
\begin{aligned}
|\psi_3\rangle
&=\frac{1}{2^n}\sum_x\sum_k(-1)^{f(x)+k\cdot x}|k\rangle\\
&=\sum_{k\in\{0,1\}^n}C_k|k\rangle,
\end{aligned}
$$

Here $C_k$ is the amplitude of result $k$:

$$
C_k=\frac{1}{2^n}\sum_{x\in\{0,1\}^n}(-1)^{f(x)+k\cdot x}.
$$

For the all-zero result, $k\cdot x$ is always 0, so only the signs from $f$ are left. The chance of measuring all zeros is

$$
P(0^n)=|\langle0^n|\psi_3\rangle|^2
=|C_{0^n}|^2
=\left|\frac{1}{2^n}\sum_x(-1)^{f(x)}\right|^2.
$$

## 4. Result

| $f$ | Terms of $\sum_x(-1)^{f(x)}$ | $C_{0^n}$ | $P(0^n)$ |
|---|---|---|---|
| Constant | All terms have the same sign | $\pm1$ | $1$ |
| Balanced | The plus and minus terms cancel out exactly | $0$ | $0$ |

So, as long as the promise holds and the hardware is perfect, a single question tells the two cases apart with certainty. Without the promise, the rule doesn't work: a function that's neither constant nor balanced can't be sorted this way.

The next algorithm, Grover's search, isn't written yet ([[quantum-computation-overview_en#3. Not yet written: Grover's algorithm|II-B-01 Overview §3]]).
