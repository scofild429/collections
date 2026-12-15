---
title: "II-B-03 Single-Qubit Gates"
permalink: notes/quantum_computation/quantum_single_qubit_gates_and_measurement_en
---

[[quantum-single-qubit-gates-and-measurement_zh|II-B-03 中文版]] · [[computing/quantum-computing/index|II-B Quantum computing]] · [[quantum-computation-overview_en|II-B-01 Quantum Computation]]

A **gate** is an operation that changes the state of qubits, much like AND or NOT changes ordinary bits. This page covers the gates that act on one qubit (Pauli $X$, $Y$, $Z$, Hadamard $H$ and phase $S$) and what happens when you measure a qubit: its amplitudes turn into odds for each result. The states and bases used here are explained in [[quantum-qubit-states-and-dirac-notation_en|II-B-02 Qubit States and Dirac Notation]].

## 1. Pauli gates

The three Pauli matrices do double duty. As gates they're **unitary**, which means they never change a state's total size and can always be undone. As things you can measure (**observables**) they're **Hermitian**, which guarantees real-number results:

$$
X=\sigma_x=\begin{pmatrix}0&1\\1&0\end{pmatrix},
\qquad
Y=\sigma_y=\begin{pmatrix}0&-i\\i&0\end{pmatrix},
\qquad
Z=\sigma_z=\begin{pmatrix}1&0\\0&-1\end{pmatrix}.
$$

| Gate | Effect | On the computational basis |
|---|---|---|
| $X$ | **Bit flip** | $X\lvert0\rangle=\lvert1\rangle$, $X\lvert1\rangle=\lvert0\rangle$ |
| $Z$ | **Phase flip** | $Z\lvert0\rangle=\lvert0\rangle$, $Z\lvert1\rangle=-\lvert1\rangle$; consequently, $Z\lvert+\rangle=\lvert-\rangle$ |
| $Y=iXZ$ | **Bit and phase flip** | $Y\lvert0\rangle=i\lvert1\rangle$, $Y\lvert1\rangle=-i\lvert0\rangle$ |

In particular, $Y|+i\rangle=|+i\rangle$ and $Y|-i\rangle=-|-i\rangle$. $Y$ leaves these two states pointing the same way and only multiplies them by a number, which makes them **eigenstates** of $Y$. So $Y$ doesn't swap them.

## 2. Hadamard and phase gates

The **Hadamard gate** switches between the computational basis and the $X$ basis:

$$
H=\frac{1}{\sqrt{2}}\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad
H|0\rangle=|+\rangle,
\qquad
H|1\rangle=|-\rangle.
$$

Applying $H$ twice does nothing ($H^2=I$, where $I$ is the "do nothing" gate). So it also turns $|+\rangle$ back into $|0\rangle$ and $|-\rangle$ into $|1\rangle$.

The **phase gate** changes only the number in front of $|1\rangle$:

$$
S=\begin{pmatrix}1&0\\0&i\end{pmatrix},
\qquad
S|+\rangle=|+i\rangle,
\qquad
S|-\rangle=|-i\rangle.
$$

Here $S$ is a gate. Later, a small $S$ written below the line is the name of a separate qubit in the teleportation steps ([[quantum-teleportation_en#1. Setup|II-B-05 Teleportation §1]]). They're unrelated.

```mermaid
flowchart LR
  Z["Z basis<br/>|0⟩, |1⟩"] <-->|"H (H² = I)"| X["X basis<br/>|+⟩, |−⟩"]
  X -->|"S"| Y["Y basis<br/>|+i⟩, |−i⟩"]
```

The Hadamard transform on many qubits is in [[quantum-oracles-and-hadamard-transform_en#3. Hadamard on one qubit|II-B-06 Oracles and Hadamard Transform §3]].

## 3. Projective measurements

To measure a qubit, you pick a set of states to measure against, a **measurement basis**. The states in it must not overlap and must each have size 1 (they're **orthonormal**). The result is always one of those states, chosen at random. The **Born rule** gives the chance of each result $k$:

$$
p(k)=\left|\langle x_k|\psi\rangle\right|^2.
$$

The bars (the size of the number, squared) matter because amplitudes can be complex numbers, and a chance has to be a positive real number. After result $k$, the qubit *is* in the state $|x_k\rangle$ (up to an overall phase, which can't be observed). Whatever blend it was in before is gone.

Measuring a Pauli observable means measuring against its eigenstates:

| Observable | Eigenstate for outcome $+1$ | Eigenstate for outcome $-1$ |
| --- | --- | --- |
| $Z$ | $\lvert0\rangle$ | $\lvert1\rangle$ |
| $X$ | $\lvert+\rangle$ | $\lvert-\rangle$ |
| $Y$ | $\lvert+i\rangle$ | $\lvert-i\rangle$ |

A measurement in the computational basis usually reports the bits $0$ and $1$. These stand for the $Z$ results $+1$ and $-1$.

## 4. Applying a Pauli versus measuring it

Applying a Pauli gate and measuring that Pauli observable sound alike, but they're completely different:

| | Applying $X$ (a gate) | Measuring $X$ (an observable) |
|---|---|---|
| What happens | The state is changed by the unitary $X$ | The state jumps (collapses) to $\lvert+\rangle$ or $\lvert-\rangle$ |
| Outcome | You get no result to read | $+1$ or $-1$, with odds from the Born rule |
| Reversible | Yes ($X^2=I$) | No |
