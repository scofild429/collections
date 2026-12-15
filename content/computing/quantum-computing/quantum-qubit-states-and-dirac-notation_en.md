---
title: "II-B-02 Qubit States"
permalink: notes/quantum_computation/quantum_qubit_states_and_dirac_notation_en
---

[[quantum-qubit-states-and-dirac-notation_zh|II-B-02 中文版]] · [[computing/quantum-computing/index|II-B Quantum computing]] · [[quantum-computation-overview_en|II-B-01 Quantum Computation]]

Quantum computing has its own shorthand for writing down the state of a qubit, called **Dirac notation**. Every later note uses it, so this page introduces it first. It covers kets and bras, the two ways of multiplying them, what makes a qubit state valid, and three standard sets of states ($Z$, $X$ and $Y$). Those three sets come back as the states the Pauli gates leave unchanged, in [[quantum-single-qubit-gates-and-measurement_en|II-B-03 Single-Qubit Gates and Measurement]].

## 1. Kets, bras, and inner products

A **ket**, written $|a\rangle$, is a list of numbers stacked in a column (a column vector). It describes a state. Its partner, the **bra** $\langle b|$, is the same list laid out as a row, with each number replaced by its complex conjugate (the sign of its imaginary part flipped). This flip-and-conjugate step is written $\dagger$:

$$
|a\rangle = \begin{pmatrix}a_1 \\ a_2\end{pmatrix},
\qquad
\langle b| = |b\rangle^\dagger
= \begin{pmatrix}b_1^* & b_2^*\end{pmatrix}.
$$

Putting a bra in front of a ket gives the **inner product**, a single (complex) number. It measures how much two states overlap:

$$
\langle b|a\rangle = b_1^*a_1 + b_2^*a_2.
$$

Putting them the other way round, ket first, gives the **outer product** $|a\rangle\langle b|$. That's a grid of numbers (a matrix), which describes an operation on states (an operator).

| Object | Written | Is a |
|---|---|---|
| Ket | $\lvert a\rangle$ | Column vector |
| Bra | $\langle b\rvert$ | Row vector (conjugate transpose) |
| Inner product | $\langle b\vert a\rangle$ | Complex number |
| Outer product | $\lvert a\rangle\langle b\rvert$ | Matrix (operator) |

## 2. Computational basis and normalization

The two most basic states are the quantum versions of bit 0 and bit 1. Together they form the **computational basis**:

$$
|0\rangle = \begin{pmatrix}1 \\ 0\end{pmatrix},
\qquad
|1\rangle = \begin{pmatrix}0 \\ 1\end{pmatrix}.
$$

Any (pure) state of one qubit is a mix of these two:

$$
|\psi\rangle = \alpha|0\rangle + \beta|1\rangle,
\qquad
\alpha,\beta\in\mathbb{C},
\qquad
|\alpha|^2 + |\beta|^2 = 1.
$$

$\alpha$ and $\beta$ are complex numbers called **amplitudes**. The last condition, **normalization**, says the state has a total "size" of 1: $\langle\psi|\psi\rangle=1$. It's needed because $|\alpha|^2$ and $|\beta|^2$ turn out to be the chances of measuring 0 and 1, and chances have to add up to 1.

## 3. Other useful basis states

Two other pairs of states come up all the time. The $X$ basis is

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

Each of these is an equal mix (an equal **superposition**) of $|0\rangle$ and $|1\rangle$. The factor $1/\sqrt{2}$ keeps the total size at 1. The pairs differ only in the **relative phase**, the number in front of $|1\rangle$:

| Basis | States | Relative phase of $\lvert1\rangle$ |
|---|---|---|
| $Z$ (computational) | $\lvert0\rangle$, $\lvert1\rangle$ | — |
| $X$ | $\lvert+\rangle$, $\lvert-\rangle$ | $+1$, $-1$ |
| $Y$ | $\lvert+i\rangle$, $\lvert-i\rangle$ | $+i$, $-i$ |

The gates that switch between these bases ($H$ and $S$) are in [[quantum-single-qubit-gates-and-measurement_en#2. Hadamard and phase gates|II-B-03 Single-Qubit Gates §2]].
