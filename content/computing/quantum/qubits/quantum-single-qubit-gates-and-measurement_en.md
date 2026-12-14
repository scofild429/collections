---
title: "II.E.03 Single-Qubit Gates and Measurement"
permalink: notes/quantum_computation/quantum_single_qubit_gates_and_measurement_en
---

[[quantum-single-qubit-gates-and-measurement_zh|II.E.03 中文版]] · [[computing/quantum/qubits/index|II.E.00 Qubits and gates]] · [[quantum-computation-overview_en|II.E.01 Quantum Computation]]

The gates that act on one qubit (Pauli $X$, $Y$, $Z$, Hadamard $H$, phase $S$) and how measurement turns amplitudes into probabilities. The states and bases used here are defined in [[quantum-qubit-states-and-dirac-notation_en|II.E.02 Qubit States and Dirac Notation]].

## 1. Pauli gates

The Pauli matrices are unitary gates and Hermitian observables:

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

In particular, $Y|+i\rangle=|+i\rangle$ and $Y|-i\rangle=-|-i\rangle$: these are eigenstates of $Y$, so $Y$ does not exchange them.

## 2. Hadamard and phase gates

The **Hadamard gate** changes between the computational and $X$ bases:

$$
H=\frac{1}{\sqrt{2}}\begin{pmatrix}1&1\\1&-1\end{pmatrix},
\qquad
H|0\rangle=|+\rangle,
\qquad
H|1\rangle=|-\rangle.
$$

Since $H^2=I$, it also maps $|+\rangle$ to $|0\rangle$ and $|-\rangle$ to $|1\rangle$.

The **phase gate** is

$$
S=\begin{pmatrix}1&0\\0&i\end{pmatrix},
\qquad
S|+\rangle=|+i\rangle,
\qquad
S|-\rangle=|-i\rangle.
$$

Here $S$ denotes a gate; the subscript $S$ later denotes a separate qubit in the teleportation protocol ([[quantum-teleportation_en#1. Setup|II.F.01 Teleportation §1]]).

```mermaid
flowchart LR
  Z["Z basis<br/>|0⟩, |1⟩"] <-->|"H (H² = I)"| X["X basis<br/>|+⟩, |−⟩"]
  X -->|"S"| Y["Y basis<br/>|+i⟩, |−i⟩"]
```

The Hadamard transform on many qubits is in [[quantum-oracles-and-hadamard-transform_en#3. Hadamard on one qubit|II.G.01 Oracles and Hadamard Transform §3]].

## 3. Projective measurements

For a normalized state $|\psi\rangle$ and an orthonormal measurement basis $\{|x_k\rangle\}$, the **Born rule** gives

$$
p(k)=\left|\langle x_k|\psi\rangle\right|^2.
$$

The modulus is essential because amplitudes can be complex. After outcome $k$, the state is $|x_k\rangle$, up to an overall phase.

Measuring a Pauli observable means measuring in its eigenbasis:

| Observable | Eigenstate for outcome $+1$ | Eigenstate for outcome $-1$ |
| --- | --- | --- |
| $Z$ | $\lvert0\rangle$ | $\lvert1\rangle$ |
| $X$ | $\lvert+\rangle$ | $\lvert-\rangle$ |
| $Y$ | $\lvert+i\rangle$ | $\lvert-i\rangle$ |

A computational-basis measurement commonly reports the bit labels $0$ and $1$, corresponding to the $Z$ eigenvalues $+1$ and $-1$.

## 4. Applying a Pauli versus measuring it

Applying a Pauli gate and measuring that Pauli observable are different operations:

| | Applying $X$ (a gate) | Measuring $X$ (an observable) |
|---|---|---|
| What happens | The state is transformed by the unitary $X$ | The state collapses to $\lvert+\rangle$ or $\lvert-\rangle$ |
| Outcome | No classical result | $+1$ or $-1$, with probabilities from the Born rule |
| Reversible | Yes ($X^2=I$) | No |
