---
title: "II.E.02 Qubit States and Dirac Notation"
permalink: notes/quantum_computation/quantum_qubit_states_and_dirac_notation_en
---

[[quantum-qubit-states-and-dirac-notation_zh|II.E.02 中文版]] · [[computing/quantum/qubits/index|II.E.00 Qubits and gates]] · [[quantum-computation-overview_en|II.E.01 Quantum Computation]]

The notation every later note uses: kets and bras, inner and outer products, what makes a single-qubit state valid, and the three bases ($Z$, $X$, $Y$) that appear again as the eigenstates of the Pauli gates in [[quantum-single-qubit-gates-and-measurement_en|II.E.03 Single-Qubit Gates and Measurement]].

## 1. Kets, bras, and inner products

A **ket** is a column vector. Its corresponding **bra** is its conjugate transpose, denoted by $\dagger$:

$$
|a\rangle = \begin{pmatrix}a_1 \\ a_2\end{pmatrix},
\qquad
\langle b| = |b\rangle^\dagger
= \begin{pmatrix}b_1^* & b_2^*\end{pmatrix}.
$$

The **inner product** is a complex number:

$$
\langle b|a\rangle = b_1^*a_1 + b_2^*a_2.
$$

The **outer product** $|a\rangle\langle b|$ is a matrix, representing an operator.

| Object | Written | Is a |
|---|---|---|
| Ket | $\lvert a\rangle$ | Column vector |
| Bra | $\langle b\rvert$ | Row vector (conjugate transpose) |
| Inner product | $\langle b\vert a\rangle$ | Complex number |
| Outer product | $\lvert a\rangle\langle b\rvert$ | Matrix (operator) |

## 2. Computational basis and normalization

The computational basis consists of

$$
|0\rangle = \begin{pmatrix}1 \\ 0\end{pmatrix},
\qquad
|1\rangle = \begin{pmatrix}0 \\ 1\end{pmatrix}.
$$

A pure single-qubit state has the form

$$
|\psi\rangle = \alpha|0\rangle + \beta|1\rangle,
\qquad
\alpha,\beta\in\mathbb{C},
\qquad
|\alpha|^2 + |\beta|^2 = 1.
$$

The last condition is normalization: $\langle\psi|\psi\rangle=1$.

## 3. Other useful basis states

The $X$ basis is

$$
|+\rangle = \frac{|0\rangle+|1\rangle}{\sqrt{2}},
\qquad
|-\rangle = \frac{|0\rangle-|1\rangle}{\sqrt{2}}.
$$

The $Y$ basis is

$$
|+i\rangle = \frac{|0\rangle+i|1\rangle}{\sqrt{2}},
\qquad
|-i\rangle = \frac{|0\rangle-i|1\rangle}{\sqrt{2}}.
$$

The factor $1/\sqrt{2}$ normalizes each of these equal-weight superpositions.

| Basis | States | Relative phase of $\lvert1\rangle$ |
|---|---|---|
| $Z$ (computational) | $\lvert0\rangle$, $\lvert1\rangle$ | — |
| $X$ | $\lvert+\rangle$, $\lvert-\rangle$ | $+1$, $-1$ |
| $Y$ | $\lvert+i\rangle$, $\lvert-i\rangle$ | $+i$, $-i$ |

Gates that switch between these bases ($H$, $S$) are in [[quantum-single-qubit-gates-and-measurement_en#2. Hadamard and phase gates|II.E.03 Single-Qubit Gates §2]].
