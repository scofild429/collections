---
title: "II.G.02 Deutsch–Jozsa Algorithm"
permalink: notes/quantum_computation/quantum_deutsch_jozsa_algorithm_en
---

[[quantum-deutsch-jozsa-algorithm_zh|II.G.02 中文版]] · [[computing/quantum/algorithms/index|II.G.00 Quantum query algorithms]] · [[quantum-computation-overview_en|II.E.01 Quantum Computation]]

The first algorithm in these notes: decide whether a promised function is constant or balanced with a single oracle query. It combines the phase oracle and the Hadamard transform from [[quantum-oracles-and-hadamard-transform_en|II.G.01 Oracles and the Hadamard Transform]].

## 1. Problem and promise

Given oracle access to $f:\{0,1\}^n\to\{0,1\}$, with $n\geq1$, determine whether $f$ is:

- **Constant:** the same output for every input.
- **Balanced:** output $0$ for exactly half the inputs and $1$ for the other half.

The algorithm assumes that one of these two cases holds.

## 2. Circuit and procedure

Using the phase oracle from [[quantum-oracles-and-hadamard-transform_en#1. Bit oracle and phase oracle|II.G.01 Oracles §1]]:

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

1. Initialize the register to $|0\rangle^{\otimes n}$.
2. Apply $H$ to every qubit.
3. Apply $U_f$ once.
4. Apply $H$ to every qubit again.
5. Measure in the computational basis. The all-zero result means constant; any other result means balanced.

With a bit oracle, use one extra target qubit initialized to $|1\rangle$ and apply $H$ to prepare $|-\rangle$. One call to $O_f$ then implements the needed phase kickback ([[quantum-oracles-and-hadamard-transform_en#2. Phase kickback|II.G.01 Oracles §2]]). See [IBM Quantum Learning: The Deutsch–Jozsa Algorithm](https://quantum.cloud.ibm.com/learning/en/modules/computer-science/deutsch-jozsa).

## 3. Derivation

Write $0^n$ for the all-zero bit string. The successive register states are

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

After the second Hadamard transform ([[quantum-oracles-and-hadamard-transform_en#4. Hadamard on an n-qubit register|II.G.01 Oracles §4]]),

$$
\begin{aligned}
|\psi_3\rangle
&=\frac{1}{2^n}\sum_x\sum_k(-1)^{f(x)+k\cdot x}|k\rangle\\
&=\sum_{k\in\{0,1\}^n}C_k|k\rangle,
\end{aligned}
$$

where

$$
C_k=\frac{1}{2^n}\sum_{x\in\{0,1\}^n}(-1)^{f(x)+k\cdot x}.
$$

The probability of measuring the all-zero string is therefore

$$
P(0^n)=|\langle0^n|\psi_3\rangle|^2
=|C_{0^n}|^2
=\left|\frac{1}{2^n}\sum_x(-1)^{f(x)}\right|^2.
$$

## 4. Result

| $f$ | Terms of $\sum_x(-1)^{f(x)}$ | $C_{0^n}$ | $P(0^n)$ |
|---|---|---|---|
| Constant | All terms have the same sign | $\pm1$ | $1$ |
| Balanced | Positive and negative terms cancel | $0$ | $0$ |

Thus, under the promise and with ideal operations, one oracle query distinguishes the two cases with certainty. Without the promise, this measurement rule does not classify arbitrary functions as constant or balanced.

The next algorithm, Grover's search, is not yet written ([[quantum-computation-overview_en#3. Not yet written: Grover's algorithm|II.E.01 Overview §3]]).
