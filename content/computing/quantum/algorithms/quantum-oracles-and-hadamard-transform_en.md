---
title: "II.G.01 Oracles and the Hadamard Transform"
permalink: notes/quantum_computation/quantum_oracles_and_hadamard_transform_en
---

[[quantum-oracles-and-hadamard-transform_zh|II.G.01 中文版]] · [[computing/quantum/algorithms/index|II.G.00 Quantum query algorithms]] · [[quantum-computation-overview_en|II.E.01 Quantum Computation]]

The two building blocks of query algorithms: an **oracle** that evaluates a Boolean function $f$ inside a circuit, and the **Hadamard transform** that spreads a register over all inputs and later reads out the result. Both are combined in the [[quantum-deutsch-jozsa-algorithm_en|II.G.02 Deutsch–Jozsa Algorithm]].

## 1. Bit oracle and phase oracle

For a Boolean function $f:\{0,1\}^n\to\{0,1\}$, a **bit oracle** acts as

$$
O_f|x\rangle|y\rangle=|x\rangle|y\oplus f(x)\rangle.
$$

A **phase oracle** acts on the input register as

$$
U_f|x\rangle=(-1)^{f(x)}|x\rangle.
$$

| Oracle | Acts on | Writes $f(x)$ into |
|---|---|---|
| Bit oracle $O_f$ | Input register + one target qubit | The target bit, by XOR ($\oplus$, see [[quantum-two-qubit-gates-and-entanglement_en#1. Tensor products\|II.E.04 Two-Qubit Gates §1]]) |
| Phase oracle $U_f$ | Input register only | The sign of the amplitude |

## 2. Phase kickback

To obtain the phase-oracle action using the bit oracle, prepare the target qubit in $|-\rangle$:

$$
O_f\bigl(|x\rangle\otimes|-\rangle\bigr)
=(-1)^{f(x)}|x\rangle\otimes|-\rangle
=(U_f|x\rangle)\otimes|-\rangle.
$$

This is **phase kickback**. The target remains $|-\rangle$; the same phase-oracle action does not follow for an arbitrary target state $|y\rangle$.

```mermaid
flowchart LR
  X["input |x⟩"] --> O["bit oracle O_f"]
  T["target |−⟩"] --> O
  O --> X2["(−1)^f(x) |x⟩<br/>phase kicked back"]
  O --> T2["target still |−⟩"]
```

## 3. Hadamard on one qubit

For $x\in\{0,1\}$,

$$
H|x\rangle=\frac{1}{\sqrt{2}}
\sum_{k\in\{0,1\}}(-1)^{kx}|k\rangle.
$$

This is the matrix $H$ from [[quantum-single-qubit-gates-and-measurement_en#2. Hadamard and phase gates|II.E.03 Single-Qubit Gates §2]] written as a sum.

## 4. Hadamard on an n-qubit register

For a bit string $x\in\{0,1\}^n$,

$$
H^{\otimes n}|x\rangle
=\frac{1}{\sqrt{2^n}}
\sum_{k\in\{0,1\}^n}(-1)^{k\cdot x}|k\rangle,
$$

where $k\cdot x=\sum_{r=1}^n k_rx_r\pmod 2$ is the binary inner product. In particular,

$$
H^{\otimes n}|0\rangle^{\otimes n}
=\frac{1}{\sqrt{2^n}}\sum_x|x\rangle.
$$
