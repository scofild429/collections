---
title: "II-B-06 Oracles and Hadamard"
permalink: notes/quantum_computation/quantum_oracles_and_hadamard_transform_en
---

[[quantum-oracles-and-hadamard-transform_zh|II-B-06 中文版]] · [[computing/quantum-computing/index|II-B Quantum computing]] · [[quantum-computation-overview_en|II-B-01 Quantum Computation]]

Some quantum algorithms are about finding out a property of a hidden function $f$ by asking it questions. They're called **query algorithms**, and they're built from two parts.

The **oracle** is a black box inside the circuit that answers "what is $f(x)$?", where $f$ takes a string of bits and returns 0 or 1 (a **Boolean function**). The **Hadamard transform** puts a group of qubits (a **register**) into an equal mix of every possible input at once, and later helps read out the answer. The [[quantum-deutsch-jozsa-algorithm_en|II-B-07 Deutsch–Jozsa Algorithm]] combines the two.

## 1. Bit oracle and phase oracle

There are two ways to build the oracle. For a function $f:\{0,1\}^n\to\{0,1\}$, a **bit oracle** adds the answer onto an extra qubit:

$$
O_f|x\rangle|y\rangle=|x\rangle|y\oplus f(x)\rangle.
$$

A **phase oracle** puts the answer into the sign of the input itself, with no extra qubit:

$$
U_f|x\rangle=(-1)^{f(x)}|x\rangle.
$$

| Oracle | Acts on | Writes $f(x)$ into |
|---|---|---|
| Bit oracle $O_f$ | Input register + one target qubit | The target bit, by XOR ($\oplus$, see [[quantum-two-qubit-gates-and-entanglement_en#1. Tensor products\|II-B-04 Two-Qubit Gates §1]]) |
| Phase oracle $U_f$ | Input register only | The sign of the amplitude |

## 2. Phase kickback

You can turn a bit oracle into a phase oracle with a trick: put the extra (target) qubit in the state $|-\rangle$ first.

$$
O_f\bigl(|x\rangle\otimes|-\rangle\bigr)
=(-1)^{f(x)}|x\rangle\otimes|-\rangle
=(U_f|x\rangle)\otimes|-\rangle.
$$

This is called **phase kickback**: the answer gets "kicked back" from the target into the sign of the input. The target stays $|-\rangle$. The trick only works with $|-\rangle$, not with just any target state $|y\rangle$.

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

This is the same $H$ as the matrix in [[quantum-single-qubit-gates-and-measurement_en#2. Hadamard and phase gates|II-B-03 Single-Qubit Gates §2]], just written as a sum. The sign is minus only when both $k$ and $x$ are 1.

## 4. Hadamard on an n-qubit register

Applying $H$ to each of $n$ qubits is written $H^{\otimes n}$. For a string of $n$ bits $x\in\{0,1\}^n$:

$$
H^{\otimes n}|x\rangle
=\frac{1}{\sqrt{2^n}}
\sum_{k\in\{0,1\}^n}(-1)^{k\cdot x}|k\rangle,
$$

Here $k\cdot x=\sum_{r=1}^n k_rx_r\pmod 2$ counts the positions where both $k$ and $x$ have a 1, and keeps only whether that count is even (0) or odd (1). In particular, starting from all zeros gives an equal mix of all $2^n$ possible inputs:

$$
H^{\otimes n}|0\rangle^{\otimes n}
=\frac{1}{\sqrt{2^n}}\sum_x|x\rangle.
$$
